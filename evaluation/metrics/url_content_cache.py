"""
URL content cache manager.
Fetches web page content via Tavily Extract API with dual-layer caching
(in-memory + file-based).
"""

import json
import hashlib
import asyncio
import os
import logging
from pathlib import Path
from typing import Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class URLContentCache:
    """
    URL content cache with Tavily Extract API backend.

    Features:
    - Dual-layer cache (memory + filesystem)
    - Caches both successful and failed results
    - Supports retrying previously failed URLs
    """

    def __init__(
        self,
        cache_dir: str = ".cache/citations",
        tavily_api_key: str = None,
    ):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.memory_cache = {}

        self.tavily_api_key = tavily_api_key or os.getenv('TAVILY_API_KEY')
        self.tavily_client = None

        if self.tavily_api_key:
            try:
                from tavily import TavilyClient
                self.tavily_client = TavilyClient(api_key=self.tavily_api_key)
                logger.info("Tavily client initialized")
            except ImportError:
                logger.warning("tavily package not installed — URL content extraction will be limited")
            except Exception as e:
                logger.warning("Tavily client init failed: %s", e)
        else:
            logger.warning("No Tavily API key — URL content extraction will be limited")

    def _get_cache_key(self, url: str) -> str:
        return hashlib.md5(url.encode()).hexdigest()

    def _get_cache_path(self, url: str) -> Path:
        return self.cache_dir / f"{self._get_cache_key(url)}.json"

    async def get_content(self, url: str, retry_failed: bool = False) -> Dict:
        """Fetch URL content with caching."""
        if url in self.memory_cache:
            cached = self.memory_cache[url]
            if cached['accessible'] or not retry_failed:
                return cached

        cache_path = self._get_cache_path(url)
        if cache_path.exists():
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
                    self.memory_cache[url] = cached
                    if cached['accessible'] or not retry_failed:
                        return cached
            except (json.JSONDecodeError, IOError):
                pass

        content_data = await self._fetch_url_content(url)
        self._save_to_cache(url, content_data)
        return content_data

    async def _fetch_url_content(self, url: str) -> Dict:
        result = {
            'url': url, 'accessible': False, 'status_code': None,
            'content': None, 'title': None,
            'fetched_at': datetime.now().isoformat(), 'error': None,
        }

        if not self.tavily_client:
            result['error'] = "Tavily client not initialized (missing API key)"
            return result

        try:
            response = await asyncio.to_thread(self.tavily_client.extract, urls=[url])
            if response and 'results' in response and response['results']:
                extracted = response['results'][0]
                if 'raw_content' in extracted and extracted['raw_content']:
                    result['accessible'] = True
                    result['status_code'] = 200
                    result['content'] = extracted['raw_content']
                    result['title'] = extracted.get('title', '')
                else:
                    result['error'] = "Failed to extract web content"
            else:
                result['error'] = "Tavily API returned empty results"
        except Exception as e:
            result['error'] = f"Fetch failed: {e}"

        return result

    def _save_to_cache(self, url: str, content_data: Dict):
        self.memory_cache[url] = content_data
        cache_path = self._get_cache_path(url)
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(content_data, f, indent=2, ensure_ascii=False)
        except IOError as e:
            logger.warning("Failed to save cache for %s: %s", url, e)

    def get_cache_stats(self) -> Dict:
        cache_files = list(self.cache_dir.glob("*.json"))
        accessible = failed = 0
        for cf in cache_files:
            try:
                with open(cf, 'r', encoding='utf-8') as f:
                    if json.load(f).get('accessible'):
                        accessible += 1
                    else:
                        failed += 1
            except Exception:
                continue
        return {
            'total_cached': len(cache_files),
            'accessible': accessible,
            'failed': failed,
            'cache_dir': str(self.cache_dir),
        }

    def clear_failed_cache(self):
        cleared = 0
        for cf in self.cache_dir.glob("*.json"):
            try:
                with open(cf, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if not data.get('accessible'):
                        cf.unlink()
                        cleared += 1
                        url = data.get('url')
                        if url in self.memory_cache:
                            del self.memory_cache[url]
            except Exception:
                continue
        logger.info("Cleared %d failed cache entries", cleared)
