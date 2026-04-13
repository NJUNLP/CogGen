"""
Citation extractors for different report formats.
Extracts citation references from markdown reports into a standardized format.

Supported formats: coggen, mmdr, writehere, gemini.
"""

import re
from typing import Dict, List
from abc import ABC, abstractmethod


class StandardCitation:
    """Standardized citation record (one per occurrence location)."""

    def __init__(
        self,
        citation_id: str,
        url: str,
        title: str = "",
        contexts: List[str] = None,
        context: str = "",
        original_citation_id: str = "",
    ):
        self.citation_id = citation_id
        self.url = url
        self.title = title
        self.context = context
        self.contexts = contexts or ([context] if context else [])
        self.original_citation_id = original_citation_id or citation_id

    def to_dict(self) -> Dict:
        return {
            'citation_id': self.citation_id,
            'original_citation_id': self.original_citation_id,
            'url': self.url,
            'title': self.title,
            'context': self.context,
            'contexts': self.contexts,
        }


class BaseCitationExtractor(ABC):
    """Abstract base class for citation extractors."""

    @abstractmethod
    def extract(self, report_data: Dict) -> List[StandardCitation]:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass


class CoggenCitationExtractor(BaseCitationExtractor):
    """
    CogGen format: [N] in body text, with ## References section at the end.
    e.g. [1]: Title, (https://example.com)
    """

    def __init__(self, context_window: int = 200):
        self.context_window = context_window

    @property
    def name(self) -> str:
        return "coggen"

    def extract(self, report_data: Dict) -> List[StandardCitation]:
        content = report_data.get('content', {})
        markdown = content.get('markdown', '') if isinstance(content, dict) else str(content)
        if not markdown:
            return []

        references_dict = self._extract_references_section(markdown)
        if not references_dict:
            return []

        main_text = self._extract_main_text(markdown)
        return self._extract_citation_contexts(main_text, references_dict)

    def _extract_references_section(self, markdown: str) -> Dict[str, Dict]:
        references = {}
        ref_match = re.search(r'##\s*References\s*\n', markdown, re.IGNORECASE)
        if not ref_match:
            return references
        ref_section = markdown[ref_match.end():]
        pattern = r'\[(\d+)\]:\s*([^,\(]+?)[\s,]*\(([^\)]+)\)'
        for cid, title, url in re.findall(pattern, ref_section):
            references[cid] = {'url': url.strip(), 'title': title.strip()}
        return references

    def _extract_main_text(self, markdown: str) -> str:
        ref_match = re.search(r'##\s*References\s*\n', markdown, re.IGNORECASE)
        return markdown[:ref_match.start()] if ref_match else markdown

    def _extract_citation_contexts(self, main_text: str, references_dict: Dict) -> List[StandardCitation]:
        paragraphs = [p.strip() for p in re.split(r'\n\s*\n', main_text) if p.strip()]
        citations = []
        for cid, ref_info in references_dict.items():
            cite_pattern = rf'\[{cid}\](?!\()'
            found = []
            for para in paragraphs:
                if re.search(cite_pattern, para):
                    ctx = re.sub(r'\s+', ' ', para).strip()
                    if ctx not in found:
                        found.append(ctx)
            if found:
                for idx, ctx in enumerate(found):
                    citations.append(StandardCitation(
                        citation_id=f"{cid}_{idx+1}", url=ref_info['url'],
                        title=ref_info['title'], context=ctx, contexts=[ctx],
                        original_citation_id=cid,
                    ))
            else:
                citations.append(StandardCitation(
                    citation_id=cid, url=ref_info['url'], title=ref_info['title'],
                    context="", contexts=[], original_citation_id=cid,
                ))
        return citations


class MMDRCitationExtractor(BaseCitationExtractor):
    """MMDR format: inline markdown links [Title](URL) in body text."""

    def __init__(self, context_window: int = 200):
        self.context_window = context_window

    @property
    def name(self) -> str:
        return "mmdr"

    def extract(self, report_data: Dict) -> List[StandardCitation]:
        content = report_data.get('content', {})
        markdown = content.get('markdown', '') if isinstance(content, dict) else str(content)
        if not markdown:
            return []
        return self._extract_markdown_links(markdown)

    def _extract_markdown_links(self, markdown: str) -> List[StandardCitation]:
        pattern = r'\[([^\]]+)\]\((https?://[^\)]+)\)'
        url_info = {}
        url_order = []
        for match in re.finditer(pattern, markdown):
            title, url = match.group(1).strip(), match.group(2).strip()
            if '/images/' in url or url.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg')):
                continue
            if url not in url_info:
                url_info[url] = title
                url_order.append(url)

        if not url_info:
            return []

        paragraphs = [p.strip() for p in re.split(r'\n\s*\n', markdown) if p.strip()]
        citations = []
        for url_idx, url in enumerate(url_order, 1):
            title = url_info[url]
            link_pattern = rf'\[[^\]]+\]\({re.escape(url)}\)'
            found = []
            for para in paragraphs:
                if re.search(link_pattern, para):
                    ctx = re.sub(r'\s+', ' ', para).strip()
                    if ctx not in found:
                        found.append(ctx)
            if found:
                for idx, ctx in enumerate(found):
                    citations.append(StandardCitation(
                        citation_id=f"{url_idx}_{idx+1}", url=url, title=title,
                        context=ctx, contexts=[ctx], original_citation_id=str(url_idx),
                    ))
            else:
                citations.append(StandardCitation(
                    citation_id=str(url_idx), url=url, title=title,
                    context="", contexts=[], original_citation_id=str(url_idx),
                ))
        return citations


class GeminiCitationExtractor(BaseCitationExtractor):
    """Gemini format: bare numeric citations in body, reference list at end."""

    def __init__(self, context_window: int = 200):
        self.context_window = context_window

    @property
    def name(self) -> str:
        return "gemini"

    def extract(self, report_data: Dict) -> List[StandardCitation]:
        content = report_data.get('content', {})
        markdown = content.get('markdown', '') if isinstance(content, dict) else str(content)
        if not markdown:
            return []
        refs = self._extract_references_section(markdown)
        if not refs:
            return []
        main_text = self._extract_main_text(markdown)
        return self._extract_citation_contexts(main_text, refs)

    def _find_references_header(self, markdown: str):
        patterns = [
            r'#{1,6}\s*\**引用的著作\**\s*\n',
            r'#{1,6}\s*\**References\**\s*\n',
            r'#{1,6}\s*\**参考文献\**\s*\n',
            r'#{1,6}\s*\**Works\s+Cited\**\s*\n',
        ]
        for pat in patterns:
            match = re.search(pat, markdown, re.IGNORECASE)
            if match:
                return match
        return None

    def _extract_references_section(self, markdown: str) -> Dict[str, Dict]:
        references = {}
        ref_match = self._find_references_header(markdown)
        if not ref_match:
            return references
        for line in markdown[ref_match.end():].split('\n'):
            line = line.strip()
            if not line:
                continue
            match = re.match(r'^(\d+)\.\s+(.*?)\[([^\]]*)\]\((https?://[^\)]+)\)', line)
            if match:
                cid = match.group(1)
                title_raw = match.group(2).strip()
                url = match.group(4).strip()
                title = re.sub(r',?\s*访问时间为.*$', '', title_raw).strip().rstrip(',').rstrip('，').strip()
                if not title:
                    title = match.group(3).strip()
                references[cid] = {'url': url, 'title': title}
        return references

    def _extract_main_text(self, markdown: str) -> str:
        ref_match = self._find_references_header(markdown)
        return markdown[:ref_match.start()] if ref_match else markdown

    def _extract_citation_contexts(self, main_text: str, refs: Dict) -> List[StandardCitation]:
        paragraphs = [p.strip() for p in re.split(r'\n\s*\n', main_text) if p.strip()]
        citations = []
        for cid, ref_info in refs.items():
            esc = re.escape(cid)
            cite_pattern = '|'.join([
                rf'(?:(?<!\d)\.{esc}(?!\d))',
                rf'(?:(?<=\s){esc}(?=,)(?!\d))',
                rf'(?:(?<=[""\u201d])\s*{esc}(?!\d|%))',
            ])
            found = []
            for para in paragraphs:
                if re.search(cite_pattern, para):
                    ctx = re.sub(r'\s+', ' ', para).strip()
                    if ctx not in found:
                        found.append(ctx)
            if found:
                for idx, ctx in enumerate(found):
                    citations.append(StandardCitation(
                        citation_id=f"{cid}_{idx+1}", url=ref_info['url'],
                        title=ref_info['title'], context=ctx, contexts=[ctx],
                        original_citation_id=cid,
                    ))
            else:
                citations.append(StandardCitation(
                    citation_id=cid, url=ref_info['url'], title=ref_info['title'],
                    context="", contexts=[], original_citation_id=cid,
                ))
        return citations


def get_citation_extractor(format_name: str = "coggen") -> BaseCitationExtractor:
    """Factory function to get a citation extractor by format name."""
    extractors = {
        'coggen': CoggenCitationExtractor,
        'mmdr': MMDRCitationExtractor,
        'gemini': GeminiCitationExtractor,
    }
    if format_name not in extractors:
        raise ValueError(
            f"Unsupported citation format: {format_name}. "
            f"Supported: {list(extractors.keys())}"
        )
    return extractors[format_name]()
