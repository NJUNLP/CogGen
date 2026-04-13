"""
Citation accuracy evaluator.
Assesses citation count, URL accessibility (recall), and content relevance (precision).
"""

import asyncio
import re
import json
import logging
from typing import Dict, List, Optional, Any

from .base import BaseEvaluator, EvaluationResult
from .citation_extractors import get_citation_extractor, BaseCitationExtractor
from .url_content_cache import URLContentCache

logger = logging.getLogger(__name__)


class CitationAccuracyEvaluator(BaseEvaluator):
    """
    Citation accuracy evaluator.

    Metrics:
    1. citation_count: Total number of citations
    2. citation_recall: Accessible URL ratio
    3. citation_precision: Content-relevant citation ratio (via LLM)
    4. f1_score: Harmonic mean of precision and recall
    """

    def __init__(
        self,
        extractor: Optional[BaseCitationExtractor] = None,
        url_cache: Optional[URLContentCache] = None,
        model_name: str = "gpt-4o",
        temperature: float = 0.1,
        retry_failed_urls: bool = False,
        cache_dir: str = ".cache/citations",
    ):
        if extractor is None:
            extractor = get_citation_extractor("coggen")
        self.extractor = extractor

        if url_cache is None:
            url_cache = URLContentCache(cache_dir=cache_dir)
        self.url_cache = url_cache

        self.model_name = model_name
        if "gpt-5" in model_name.lower():
            self.temperature = None
        else:
            self.temperature = temperature

        self.retry_failed_urls = retry_failed_urls

    @property
    def name(self) -> str:
        return "citation_accuracy"

    async def evaluate(self, ground_truth: Dict, model_output: Dict) -> EvaluationResult:
        citations = self.extractor.extract(model_output)

        if not citations:
            logger.warning("No citations extracted")
            return EvaluationResult(
                metric_name=self.name, score=0.0,
                details={
                    'citation_count': 0, 'citation_recall': 0.0,
                    'citation_precision': 0.0, 'f1_score': 0.0, 'citations': [],
                },
            )

        unique_urls = list(set(c.url for c in citations))
        logger.info("Extracted %d citations (%d unique URLs), fetching content…",
                     len(citations), len(unique_urls))

        fetch_results = await asyncio.gather(
            *[self.url_cache.get_content(url, retry_failed=self.retry_failed_urls) for url in unique_urls],
            return_exceptions=True,
        )
        url_content_map = dict(zip(unique_urls, fetch_results))

        citation_details = []
        accessible_count = relevant_count = 0

        for cite_idx, citation in enumerate(citations, 1):
            url_data = url_content_map[citation.url]
            if isinstance(url_data, Exception):
                url_data = {'url': citation.url, 'accessible': False, 'error': str(url_data)}

            detail = {
                'citation_id': citation.citation_id,
                'original_citation_id': citation.original_citation_id,
                'url': citation.url, 'title': citation.title,
                'context': citation.context, 'is_accessible': url_data.get('accessible', False),
                'is_relevant': None, 'relevance_score': None, 'reason': None,
                'error': url_data.get('error'),
            }

            if detail['is_accessible']:
                accessible_count += 1
                if citation.contexts:
                    rel = await self._check_relevance(
                        contexts=citation.contexts,
                        web_content=url_data.get('content', ''),
                        web_title=url_data.get('title', ''),
                        url=citation.url,
                    )
                    detail['is_relevant'] = rel['is_relevant']
                    detail['relevance_score'] = rel['score']
                    detail['reason'] = rel['reason']
                    if rel['is_relevant']:
                        relevant_count += 1

            citation_details.append(detail)

        total = len(citations)
        recall = accessible_count / total if total > 0 else 0.0
        precision = relevant_count / total if total > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

        return EvaluationResult(
            metric_name=self.name,
            score=f1,
            details={
                'citation_count': total,
                'accessible_count': accessible_count,
                'relevant_count': relevant_count,
                'citation_recall': round(recall, 4),
                'citation_precision': round(precision, 4),
                'f1_score': round(f1, 4),
                'citations': citation_details,
                'llm_check_enabled': True,
            },
        )

    async def _check_relevance(
        self, contexts: List[str], web_content: str, web_title: str, url: str,
    ) -> Dict[str, Any]:
        combined_context = "\n\n".join(contexts[:5])
        if len(combined_context) > 3000:
            combined_context = combined_context[:3000] + "\n...(truncated)"
        if len(web_content) > 5000:
            web_content = web_content[:5000] + "\n...(truncated)"

        prompt = f"""A report paragraph cites a webpage as a reference. Determine whether the webpage supports the paragraph.

**Report Paragraph:**
{combined_context}

**Cited Webpage:**
Title: {web_title}
URL: {url}
Content: {web_content}

**Evaluation Criteria:**
The citation is ACCURATE (is_relevant=true) if:
- The webpage content supports or verifies AT LEAST ONE argument/claim in the paragraph
- The specific data, facts, or statements from the paragraph can be found in the webpage
- The webpage provides evidence or context that substantiates part of the paragraph's claims

The citation is INACCURATE (is_relevant=false) if:
- The webpage does NOT support ANY argument in the paragraph
- The webpage content contradicts or misrepresents the paragraph's claims
- The webpage is entirely unrelated to the paragraph's topic and arguments

Note: The webpage does NOT need to support ALL claims in the paragraph — supporting at least one substantive argument is sufficient.

Return ONLY a valid JSON object (no markdown, no code blocks):
{{"is_relevant": true, "reason": "Brief explanation (max 100 chars)"}}
or
{{"is_relevant": false, "reason": "Brief explanation (max 100 chars)"}}"""

        try:
            from coggen.tools.llm import AIClient

            client = AIClient(model=self.model_name)
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are an expert citation accuracy evaluator. "
                        "Verify whether cited sources actually contain the specific claims made in the report."
                    ),
                },
                {"role": "user", "content": prompt},
            ]

            kwargs: Dict = {}
            if self.temperature is not None:
                kwargs["temperature"] = self.temperature

            response = await client.generate_completion_async(
                messages=messages, model=self.model_name, **kwargs,
            )

            response_clean = response.strip()
            if response_clean.startswith('```json'):
                response_clean = response_clean[7:]
            elif response_clean.startswith('```'):
                response_clean = response_clean[3:]
            if response_clean.endswith('```'):
                response_clean = response_clean[:-3]
            response_clean = response_clean.strip()

            try:
                result = json.loads(response_clean)
            except json.JSONDecodeError:
                json_match = re.search(r'\{[^}]+\}', response_clean, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                else:
                    return {'is_relevant': False, 'score': 0.0, 'reason': f'JSON parse error: {response[:100]}'}

            is_relevant = result.get('is_relevant', False)
            if isinstance(is_relevant, str):
                is_relevant = is_relevant.lower() in ['true', 'yes', '1']

            return {
                'is_relevant': bool(is_relevant),
                'score': 1.0 if is_relevant else 0.0,
                'reason': result.get('reason', '')[:100],
            }

        except Exception as e:
            return {'is_relevant': False, 'score': 0.0, 'reason': f'LLM check failed: {str(e)[:50]}'}
