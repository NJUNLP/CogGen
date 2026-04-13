"""
Web search via Tavily API.

All hardcoded API keys have been removed – set TAVILY_API_KEY in your .env file.
"""

import asyncio
import logging
import re
from typing import List, Tuple, Optional, Dict, Any

from tavily import AsyncTavilyClient

from coggen.config import TAVILY_API_KEY

logger = logging.getLogger(__name__)

_CONTROL_CHAR_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f"
    r"\ud800-\udfff"
    r"\ufffe\uffff]"
)


def _sanitize_text(text: str) -> str:
    """Strip JSON-illegal control characters from text."""
    if not text:
        return text
    return _CONTROL_CHAR_RE.sub("", text)


def _sanitize_result(result: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize all text fields in a search result dict."""
    for key in ("content", "raw_content", "title", "query"):
        val = result.get(key)
        if isinstance(val, str):
            result[key] = _sanitize_text(val)
    return result


def _get_client() -> AsyncTavilyClient:
    if not TAVILY_API_KEY:
        raise RuntimeError(
            "TAVILY_API_KEY is not set. "
            "Please add it to your .env file (see .env.example)."
        )
    return AsyncTavilyClient(api_key=TAVILY_API_KEY)


async def search_with_retry(
    query: str,
    max_retries: int = 3,
    retry_delay: float = 0.5,
    search_depth: str = "advanced",
    topic: str = "general",
    max_results: int = 5,
    time_range: Optional[str] = None,
    include_raw_content: str = "markdown",
    include_answer: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Execute a single Tavily search with retry logic."""
    client = _get_client()
    for attempt in range(max_retries + 1):
        try:
            return await client.search(
                query,
                search_depth=search_depth,
                topic=topic,
                max_results=max_results,
                include_raw_content=include_raw_content,
                include_images=True,
                time_range=time_range,
                include_image_descriptions=True,
                chunks_per_source=4,
                include_favicon=True,
                include_answer=include_answer,
            )
        except Exception as e:
            if attempt >= max_retries:
                logger.error("Search failed after %d retries: %s", max_retries, e)
                return None
            logger.warning("Search retry %d/%d: %s", attempt + 1, max_retries, e)
            await asyncio.sleep(retry_delay)
    return None


async def fetch_urls(
    queries: List[str],
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Run multiple search queries in parallel.
    Returns (sorted_urls, sorted_results) filtered by score > 0.
    """
    responses = await asyncio.gather(
        *[
            search_with_retry(q, max_retries=1, retry_delay=5)
            for q in queries
        ]
    )

    filtered: List[Dict[str, Any]] = []
    for resp in responses:
        if resp is None:
            continue
        for result in resp.get("results", []):
            if result.get("score", 0) > 0:
                result["query"] = resp.get("query", "")
                filtered.append(result)

    sorted_results = sorted(filtered, key=lambda x: x.get("score", 0), reverse=True)
    for r in sorted_results:
        _sanitize_result(r)
    urls = [r.get("url") for r in sorted_results]
    return urls, sorted_results


async def extract_with_retry(
    url: str,
    max_retries: int = 3,
    retry_delay: float = 2,
    extract_depth: str = "advanced",
) -> Optional[Dict[str, Any]]:
    """Extract content from a single URL with retry."""
    client = _get_client()
    for attempt in range(max_retries + 1):
        try:
            return await client.extract(url, extract_depth=extract_depth)
        except Exception as e:
            if attempt >= max_retries:
                logger.error("Extract failed after %d retries: %s", max_retries, e)
                return None
            logger.warning("Extract retry %d/%d: %s", attempt + 1, max_retries, e)
            await asyncio.sleep(retry_delay)
    return None


async def extract_content(urls: List[str]) -> List[Dict[str, Any]]:
    """Extract content from multiple URLs in parallel."""
    results = await asyncio.gather(*[extract_with_retry(url) for url in urls])
    return [r for r in results if r is not None]


def count_tokens_simple(text: str) -> int:
    """Rough token estimate: ~4 chars/token for English, ~1.5 chars/token for CJK."""
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    other = len(text) - cjk
    return int(cjk / 1.5 + other / 4)


async def extract_raw_content(
    urls: List[str], results: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    For results that already have raw_content, keep them.
    For others, fetch via Tavily extract. Filter out pages > 100k tokens.
    """
    final = []
    need_extract = []

    for url, result in zip(urls, results):
        if result.get("raw_content") is not None:
            final.append(result)
        else:
            need_extract.append(result)

    if need_extract:
        extract_urls = [r["url"] for r in need_extract]
        client = _get_client()
        response = await client.extract(urls=extract_urls)
        final.extend(response.get("results", []))

    for r in final:
        _sanitize_result(r)
        r["token_count"] = count_tokens_simple(r.get("raw_content", ""))

    return [r for r in final if r["token_count"] <= 100000]
