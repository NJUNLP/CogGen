import sys
import hashlib
import threading
from typing import List, Dict, Any, Optional
from pathlib import Path
import os

from coggen.tools.llm import get_llm_client
from coggen.tools.chunker import get_text_chunks


def _count_tokens_simple(text: str) -> int:
    chinese_chars = len([c for c in text if '\u4e00' <= c <= '\u9fff'])
    english_chars = len(text) - chinese_chars
    estimated_tokens = chinese_chars / 1.5 + english_chars / 4
    return int(estimated_tokens)


def _truncate_by_tokens(text: str, max_tokens: int) -> tuple[str, int]:
    current_tokens = _count_tokens_simple(text)
    if current_tokens <= max_tokens:
        return text, current_tokens
    truncated_text = text
    while _count_tokens_simple(truncated_text) > max_tokens and len(truncated_text) > 0:
        reduce_chars = max(1, int(len(truncated_text) * 0.1))
        truncated_text = truncated_text[:-reduce_chars]
    return truncated_text, _count_tokens_simple(truncated_text)


_registry: Dict[str, "ContextManager"] = {}
_lock = threading.Lock()
_current_session = threading.local()


def set_current_session(session_id: str):
    """Bind the active session for the current thread so callers of
    ``get_context_manager()`` do not need to pass it explicitly."""
    _current_session.id = session_id


def get_context_manager(session_id: str = None) -> "ContextManager":
    """Return the ``ContextManager`` for *session_id*.

    If *session_id* is ``None``, the value previously set via
    :func:`set_current_session` on the current thread is used.
    A new instance is created on first access for a given id.
    """
    sid = session_id or getattr(_current_session, "id", None)
    if sid is None:
        raise RuntimeError(
            "No session_id set. Call set_current_session() first."
        )
    with _lock:
        if sid not in _registry:
            _registry[sid] = ContextManager()
        return _registry[sid]


def cleanup_context_manager(session_id: str):
    """Remove the ``ContextManager`` for *session_id*, freeing memory."""
    with _lock:
        _registry.pop(session_id, None)


def detect_url_type(url: str, content: str = None) -> tuple[str, str]:
    """
    Detect the type and source of a URL.
    
    Args:
        url: URL string.
        content: Optional content for further classification.
        
    Returns:
        (url_type, source): URL type and source.
    """
    # Determine source
    if url.startswith('http://') or url.startswith('https://'):
        source = 'web'
    else:
        source = 'unknown'
    
    # Determine file type based on URL extension or path
    url_lower = url.lower()
    
    # Remove query params and anchors, keep only the path for classification
    url_path = url_lower.split('?')[0].split('#')[0]
    
    if url_path.endswith('.pdf') or '.pdf' in url_path:
        url_type = 'pdf'
    elif url_path.endswith('.doc') or url_path.endswith('.docx') or '.doc' in url_path:
        url_type = 'doc'
    elif url_path.endswith('.ppt') or url_path.endswith('.pptx') or '.ppt' in url_path:
        url_type = 'ppt'
    elif url_path.endswith('.xls') or url_path.endswith('.xlsx') or '.xls' in url_path:
        url_type = 'excel'
    elif url_path.endswith('.md') or url_path.endswith('.markdown'):
        url_type = 'markdown'
    elif url_path.endswith('.txt'):
        url_type = 'text'
    else:
        url_type = 'webpage'
    
    return url_type, source


class ContextManager:
    """
    Global context manager - manages storage and retrieval of retrieved content.
    Uses singleton pattern to ensure global access.
    """
    
    USE_SEMANTIC_IDS = os.getenv('USE_SEMANTIC_CHUNK_IDS', 'true').lower() == 'true'
    
    def __init__(self):
        self.shared_context_pool = {
            'chunks': {},
            'url_set': set(),
        }
        
        self.index_context_pool = {
            'chunks': {},
            'resources': {},
            'next_chunk_id': 1
        }
        
        self.query_cache = {}

    def process_search_results(self, sorted_results: List[Dict[str, Any]], add_to_pool: bool = False) -> List[Dict[str, Any]]:
        """
        Process a list of search results, chunking each result's content and determining the source by URL.
        """
        all_chunks = []
        
        for result in sorted_results:
            url = result.get('url', '')
            source = 'web'
            
            chunks = self._chunk_content(result)
            all_chunks.extend(chunks)
            
            if add_to_pool:
                self._add_chunks_to_shared_pool(chunks, source=source)
        
        return all_chunks
    

    def process_search_results_url(self, sorted_results: List[Dict[str, Any]], add_to_pool: bool = False, use_full_search: bool = False) -> List[Dict[str, Any]]:
        """
        Process a list of search results, chunking each result's content and determining the source by URL.
        """
        all_chunks = []
        
        for result in sorted_results:
            url = result.get('url', '')
            source = 'web'
            
            if use_full_search:
                chunks = self._chunk_content(result)
            else:
                chunks = self._create_single_chunk(result)
            
            all_chunks.append(chunks)
            
            if add_to_pool:
                self._add_chunks_to_shared_pool(chunks, source=source)
        
        return all_chunks


    
    async def init_sec_context(self, section_name: str, outline: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Return relevant content from the shared context pool based on section and outline.
        Uses a model for relevance judgment.
        """
        if not self.shared_context_pool['chunks']:
            return []
        
        chunks_text = ""
        chunk_map = {}
        id_to_chunk = {}
        
        for chunk_id, chunk_data in self.shared_context_pool['chunks'].items():
            display_id = chunk_data.get('semantic_id') if self.USE_SEMANTIC_IDS else chunk_data.get('chunk_id')
            
            if display_id in id_to_chunk:
                continue
                
            chunks_text += f"[{display_id}] {chunk_data['content']}\n\n"
            chunk_map[chunk_id] = chunk_data
            id_to_chunk[display_id] = chunk_data
        
        example_id_format = "web_doc2024_0" if self.USE_SEMANTIC_IDS else "123"
        
        prompt = f"""
Select the most relevant content chunks for the "{section_name}" section from the list below.

Section name: {section_name}
Section outline: {outline}

Available content chunks:
{chunks_text}

Rank by relevance (highest first) and output the top {max_results} chunk IDs. Return only the chunk ID list in the following format:
[
  "{example_id_format}",
  "...",
  ...
]
        """
        
        client = get_llm_client()
        messages = [
            {"role": "system", "content": "You are a professional content retrieval assistant skilled at judging text relevance to a given topic."},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await client.generate_completion_async(messages)
            
            import re
            import json
            
            if self.USE_SEMANTIC_IDS:
                id_pattern = r'"([a-z]+_[a-zA-Z0-9_]+_\d+)"'
            else:
                id_pattern = r'"(?:chunk_)?(\d+)"'
            
            relevant_chunks = []
            chunk_ids = []
            
            try:
                json_match = re.search(r'\[[\s\S]*?\]', response)
                if json_match:
                    parsed_ids = json.loads(json_match.group())
                    if isinstance(parsed_ids, list):
                        chunk_ids = [str(id) for id in parsed_ids if id]
            except:
                pass
            
            if not chunk_ids:
                for match in re.finditer(id_pattern, response):
                    chunk_id = match.group(1)
                    if chunk_id not in chunk_ids:
                        chunk_ids.append(chunk_id)
            
            for chunk_id in chunk_ids[:max_results]:
                if chunk_id in id_to_chunk:
                    relevant_chunks.append(id_to_chunk[chunk_id])
            
            if not relevant_chunks:
                return self._fallback_keyword_search(section_name, outline, max_results)
            
            return self._group_by_url_and_reorder(relevant_chunks, max_results)
            
        except Exception as e:
            print(f"Model call failed: {e}")
            return self._fallback_keyword_search(section_name, outline, max_results)
            
    
    
    
    def _extract_doc_name(self, url: str, title: str) -> str:
        """
        Extract document name from URL or title, used for generating semantic chunk_id.
        """
        import re
        
        doc_name = ""
        
        if url:
            url_path = url.split('?')[0].split('#')[0]
            parts = url_path.rstrip('/').split('/')
            if parts:
                filename = parts[-1]
                doc_name = filename.rsplit('.', 1)[0]
        
        if not doc_name or len(doc_name) < 3:
            if title:
                doc_name = title
        
        if not doc_name:
            doc_name = hashlib.md5(url.encode()).hexdigest()[:8]
        
        doc_name = re.sub(r'[^a-zA-Z0-9_]', '_', doc_name)
        doc_name = re.sub(r'_+', '_', doc_name).strip('_')
        doc_name = doc_name.lower()
        if len(doc_name) > 20:
            doc_name = doc_name[:20]
        
        return doc_name or "doc"
    
    def _chunk_content(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Chunk a single result and store it in the index pool.
        """
        content = result.get('raw_content') or result.get('content', '')
        if not content:
            return []
        content, _ = _truncate_by_tokens(content, 20000)
        
        url = result.get('url', '')
        title = result.get('title', '')
        
        if url in self.index_context_pool['resources']:
            return [chunk for chunk in self.index_context_pool['chunks'].values() 
                   if chunk['url'] == url]
        
        self.index_context_pool['resources'][url] = result
        
        url_type, source = detect_url_type(url, content)
        
        text_chunks = get_text_chunks(content)
        
        doc_name = self._extract_doc_name(url, title)
        
        chunks = []
        for chunk_index, chunk_text in enumerate(text_chunks):
            if not chunk_text.strip():
                continue
                
            with _lock:
                numeric_id = self.index_context_pool['next_chunk_id']
                self.index_context_pool['next_chunk_id'] += 1
            
            semantic_id = f"{source}_{doc_name}_{chunk_index}"
            
            chunk = {
                'chunk_id': str(numeric_id),
                'semantic_id': semantic_id,
                'url': url,
                'title': title,
                'content': chunk_text.strip(),
                'chunk_index': chunk_index,
                'metadata': {
                    'url_type': url_type
                },
                'source': source
            }
            chunks.append(chunk)
            self.index_context_pool['chunks'][str(numeric_id)] = chunk
            self.index_context_pool['chunks'][semantic_id] = chunk
        
        return chunks
    
    def _create_single_chunk(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Create a single chunk for a result without splitting the content.
        """
        content = result.get('content', '')
        if not content:
            return []
        
        url = result.get('url', '')
        title = result.get('title', '')
        
        content_hash = hashlib.md5(content.encode('utf-8')).hexdigest()
        
        for chunk in self.index_context_pool['chunks'].values():
            if chunk.get('url') == url and chunk.get('metadata', {}).get('single_chunk'):
                existing_content = chunk.get('content', '')
                existing_hash = hashlib.md5(existing_content.encode('utf-8')).hexdigest()
                if existing_hash == content_hash:
                    return [chunk]
        
        resource_key = f"{url}#{content_hash}"
        self.index_context_pool['resources'][resource_key] = result
        
        url_type, source = detect_url_type(url, content)
        
        doc_name = self._extract_doc_name(url, title)
        
        with _lock:
            numeric_id = self.index_context_pool['next_chunk_id']
            self.index_context_pool['next_chunk_id'] += 1
        
        hash_suffix = content_hash[:6]
        semantic_id = f"{source}_{doc_name}_{hash_suffix}"
        
        chunk = {
            'chunk_id': str(numeric_id),
            'semantic_id': semantic_id,
            'url': url,
            'title': title,
            'content': content.strip(),
            'chunk_index': 0,
            'metadata': {
                'url_type': url_type,
                'single_chunk': True,
                'content_hash': content_hash
            },
            'source': source
        }
        
        self.index_context_pool['chunks'][str(numeric_id)] = chunk
        self.index_context_pool['chunks'][semantic_id] = chunk
        
        return [chunk]
    
    def _add_chunks_to_shared_pool(self, chunks: List[Dict[str, Any]], source: str = None):
        """
        Add chunks to the shared context pool.
        """
        for chunk in chunks:
            chunk_id = chunk['chunk_id']
            url = chunk['url']
            
            chunk_with_source = chunk.copy()
            if source:
                chunk_with_source['source'] = source
            
            if chunk_id not in self.shared_context_pool['chunks']:
                self.shared_context_pool['chunks'][chunk_id] = chunk_with_source
                self.shared_context_pool['url_set'].add(url)
    
    def _group_by_url_and_reorder(self, chunks: List[Dict[str, Any]], max_results: int) -> List[Dict[str, Any]]:
        """
        Group chunks by URL and sort each group by index order.
        """
        for i, chunk in enumerate(chunks):
            chunk['relevance_weight'] = len(chunks) - i
        
        url_groups = {}
        for chunk in chunks:
            url = chunk['url']
            if url not in url_groups:
                url_groups[url] = []
            url_groups[url].append(chunk)
        
        for url, group in url_groups.items():
            group.sort(key=lambda x: x.get('chunk_index', 0))
        
        group_weights = {}
        for url, group in url_groups.items():
            group_weights[url] = sum(chunk.get('relevance_weight', 0) for chunk in group) / len(group)
        
        sorted_groups = sorted(url_groups.items(), key=lambda x: group_weights.get(x[0], 0), reverse=True)
        
        result = []
        for url, group in sorted_groups:
            result.extend(group)
            
        return result[:max_results]
    
    def _fallback_keyword_search(self, section_name: str, outline: str, max_results: int) -> List[Dict[str, Any]]:
        """
        Keyword search fallback strategy.
        """
        terms = section_name.lower().split()
        
        scored_chunks = []
        for chunk_id, chunk_data in self.shared_context_pool['chunks'].items():
            content = (chunk_data['title'] + ' ' + chunk_data['content']).lower()
            
            score = 0
            for term in terms:
                if term in content:
                    score += 1
            
            if score > 0:
                chunk_copy = chunk_data.copy()
                chunk_copy['score'] = score
                scored_chunks.append(chunk_copy)
        
        scored_chunks.sort(key=lambda x: x.get('score', 0), reverse=True)
        
        return self._group_by_url_and_reorder(scored_chunks[:max_results*2], max_results)
    
    def format_chunk_for_llm(self, chunk: Dict[str, Any]) -> str:
        """
        Format a single chunk for LLM input.
        """
        chunk_id = chunk.get('semantic_id') if self.USE_SEMANTIC_IDS else chunk.get('chunk_id')
        content = chunk.get('content', '')
        return f"[{chunk_id}] {content}"
    
    def build_id_mapping(self) -> Dict[str, str]:
        """
        Build a mapping from semantic_id to numeric_id.
        """
        mapping = {}
        for chunk_data in self.index_context_pool['chunks'].values():
            if 'semantic_id' in chunk_data and 'chunk_id' in chunk_data:
                semantic_id = chunk_data['semantic_id']
                numeric_id = chunk_data['chunk_id']
                if semantic_id != numeric_id:
                    mapping[semantic_id] = numeric_id
        return mapping
    
    @staticmethod
    def convert_refs_to_numeric(text: str, id_mapping: Dict[str, str]) -> str:
        """
        Convert semantic ID references in text to numeric ID references.
        """
        import re
        
        def replace_ref(match):
            ref_content = match.group(1)
            
            if ',' in ref_content:
                ref_ids = [rid.strip() for rid in ref_content.split(',')]
                numeric_ids = []
                for ref_id in ref_ids:
                    if ref_id in id_mapping:
                        numeric_ids.append(id_mapping[ref_id])
                
                if numeric_ids:
                    return f"<ref:{','.join(numeric_ids)}>"
                else:
                    return ""
            else:
                ref_id = ref_content.strip()
                if ref_id in id_mapping:
                    return f"<ref:{id_mapping[ref_id]}>"
                else:
                    return ""
        
        text = re.sub(r'<ref>([^<]+)</ref>', r'<ref:\1>', text)
        
        converted_text = re.sub(r'<ref:([^>]+)>', replace_ref, text)
        
        sorted_semantic_ids = sorted(id_mapping.keys(), key=len, reverse=True)
        
        for semantic_id in sorted_semantic_ids:
            numeric_id = id_mapping[semantic_id]
            pattern = r'(?<![a-zA-Z0-9_])' + re.escape(semantic_id) + r'(?![a-zA-Z0-9_])'
            
            def replace_unwrapped_id(match):
                start_pos = match.start()
                
                before_text = converted_text[:start_pos]
                last_ref_start = before_text.rfind('<ref:')
                
                if last_ref_start != -1:
                    ref_to_current = before_text[last_ref_start:]
                    if '>' not in ref_to_current:
                        after_text = converted_text[start_pos:]
                        next_close = after_text.find('>')
                        if next_close != -1:
                            return match.group(0)
                
                return f"<ref:{numeric_id}>"
            
            converted_text = re.sub(pattern, replace_unwrapped_id, converted_text)
        
        return converted_text
    
    def get_stats(self) -> Dict[str, Any]:
        """Get context pool statistics."""
        return {
            'shared_total_chunks': len(self.shared_context_pool['chunks']),
            'shared_unique_urls': len(self.shared_context_pool['url_set']),
            'index_total_chunks': len(self.index_context_pool['chunks']),
            'index_resources': len(self.index_context_pool['resources']),
            'cache_size': len(self.query_cache),
        }

    def save(self, target_folder: str):
        """
        Save both context pools to files.
        """
        import json
        from pathlib import Path
        
        target_path = Path(target_folder)
        target_path.mkdir(parents=True, exist_ok=True)
        
        try:
            shared_data = {
                'chunks': self.shared_context_pool['chunks'],
                'url_set': list(self.shared_context_pool['url_set'])
            }
            
            shared_file = target_path / 'shared_context_pool.json'
            with open(shared_file, 'w', encoding='utf-8') as f:
                json.dump(shared_data, f, ensure_ascii=False, indent=2)
            
            index_data = {
                'chunks': self.index_context_pool['chunks'],
                'resources': self.index_context_pool['resources'],
                'next_chunk_id': self.index_context_pool['next_chunk_id']
            }
            
            index_file = target_path / 'index_context_pool.json'
            with open(index_file, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, ensure_ascii=False, indent=2)
            
            state_data = {
                'query_cache': self.query_cache
            }
            
            state_file = target_path / 'context_state.json'
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state_data, f, ensure_ascii=False, indent=2)
            
            print(f"Context data successfully saved to: {target_folder}")
            print(f"- shared_context_pool: {len(self.shared_context_pool['chunks'])} chunks")
            print(f"- index_context_pool: {len(self.index_context_pool['chunks'])} chunks") 
            print(f"- query cache: {len(self.query_cache)} entries")
            
        except Exception as e:
            print(f"Error saving context data: {e}")
            raise

    def load(self, source_folder: str):
        """
        Load both context pools from files.
        """
        import json
        from pathlib import Path
        
        source_path = Path(source_folder)
        
        if not source_path.exists():
            raise FileNotFoundError(f"Source folder does not exist: {source_folder}")
        
        try:
            shared_file = source_path / 'shared_context_pool.json'
            if shared_file.exists():
                with open(shared_file, 'r', encoding='utf-8') as f:
                    shared_data = json.load(f)
                
                self.shared_context_pool['chunks'] = shared_data.get('chunks', {})
                self.shared_context_pool['url_set'] = set(shared_data.get('url_set', []))
            
            index_file = source_path / 'index_context_pool.json'
            if index_file.exists():
                with open(index_file, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                self.index_context_pool['chunks'] = index_data.get('chunks', {})
                self.index_context_pool['resources'] = index_data.get('resources', {})
                self.index_context_pool['next_chunk_id'] = index_data.get('next_chunk_id', 1)
            
            state_file = source_path / 'context_state.json'
            if state_file.exists():
                with open(state_file, 'r', encoding='utf-8') as f:
                    state_data = json.load(f)
                
                self.query_cache = state_data.get('query_cache', {})
            
            print(f"Context data successfully loaded from: {source_folder}")
            print(f"- shared_context_pool: {len(self.shared_context_pool['chunks'])} chunks")
            print(f"- index_context_pool: {len(self.index_context_pool['chunks'])} chunks")
            print(f"- query cache: {len(self.query_cache)} entries")
            
        except Exception as e:
            print(f"Error loading context data: {e}")
            raise
