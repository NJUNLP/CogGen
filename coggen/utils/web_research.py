"""
Web research utilities.

LLM-based web content processing: relevance filtering, URL deduplication,
content sufficiency checks, and research query generation.
"""

import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

import json_repair

from coggen.tools.llm import get_llm_client
from coggen.config import HIGH_CONTEXT_MODEL, REASONING_MODEL
from coggen.prompts import (
    build_relevance_batch_messages,
    build_is_related_to_query_batch_prompt,
    build_check_content_sufficiency_messages,
    build_generate_queries_from_gaps_messages,
    build_get_report_name_messages,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Section-level relevance
# ---------------------------------------------------------------------------

async def is_related_batch(contexts, query, section_name, batch_size=5):
    """
    Batch evaluate the relevance of multiple content items to a topic, reducing API calls.
    Uses a globally unique ID system to avoid matching errors.
    """
    rejected_urls = set()

    enriched_contexts = []
    for idx, context in enumerate(contexts):
        enriched_context = context.copy()
        enriched_context['_global_id'] = idx
        enriched_contexts.append(enriched_context)

    query_groups = defaultdict(list)
    for enriched_context in enriched_contexts:
        context_query = enriched_context.get('query', query)
        query_groups[context_query].append(enriched_context)

    results_dict = {}

    for group_query, group_contexts in query_groups.items():
        for i in range(0, len(group_contexts), batch_size):
            batch_all = group_contexts[i:i + batch_size]

            batch = []
            for ctx in batch_all:
                ctx_url = ctx.get('url', '')
                if ctx_url in rejected_urls:
                    results_dict[ctx['_global_id']] = False
                    print(f"Material {ctx['_global_id']}: False (URL already rejected: {ctx_url})")
                else:
                    batch.append(ctx)

            if not batch:
                continue

            messages = build_relevance_batch_messages(group_query, section_name, batch)

            client = get_llm_client()
            response = await client.generate_completion_async(model=REASONING_MODEL, messages=messages)

            print("section_name: ", section_name, ", query: ", group_query)
            print('\n***\n'.join([f"[ID:{item['_global_id']}] {item['content'][:500]}" for item in batch]))
            print("--------------------------------")
            print(f"response: {response}")
            print("--------------------------------")

            try:
                json_data = json_repair.loads(response)

                for item in json_data:
                    global_id = item.get('id')
                    if global_id is not None and 0 <= global_id < len(contexts):
                        is_relevant = item.get('relevant', False)
                        results_dict[global_id] = is_relevant

                        if not is_relevant:
                            ctx_url = enriched_contexts[global_id].get('url', '')
                            if ctx_url:
                                rejected_urls.add(ctx_url)

                        repeated_query = item.get('query', '')
                        if repeated_query and repeated_query != group_query:
                            print(f"⚠️ Query mismatch for Material {global_id}: expected '{group_query}', got '{repeated_query}'")

                        if 'reason' in item:
                            print(f"Material {global_id}: {is_relevant} - {item.get('reason')}")
                    else:
                        print(f"Warning: received invalid ID: {global_id}")

            except Exception as e:
                print(f"Failed to parse JSON response: {e}")
                print(f"Raw response: {response}")

    all_results = [results_dict.get(i, False) for i in range(len(contexts))]
    return all_results


async def judge_relevant_web_context_section_batch(results, query, section_name):
    """
    Optimized relevance judgment function using batch processing to reduce API calls.
    """
    filtered_results = []
    urls = []

    if results:
        relevant_results = await is_related_batch(results, query, section_name)

        for idx, result in enumerate(results):
            if relevant_results[idx]:
                filtered_results.append(result)

    for result in filtered_results:
        urls.append(result['url'])

    return urls, filtered_results


# ---------------------------------------------------------------------------
# Query-level relevance
# ---------------------------------------------------------------------------

async def is_related_to_query_batch(contexts, query, batch_size=5):
    """
    Batch evaluate the relevance of multiple content items to a query, reducing API calls.
    Uses JSON output format with a globally unique ID system.
    """
    rejected_urls = set()

    enriched_contexts = []
    for idx, context in enumerate(contexts):
        enriched_context = context.copy()
        enriched_context['_global_id'] = idx
        enriched_contexts.append(enriched_context)

    query_groups = defaultdict(list)
    for enriched_context in enriched_contexts:
        context_query = enriched_context.get('query', query)
        query_groups[context_query].append(enriched_context)

    results_dict = {}

    for group_query, group_contexts in query_groups.items():
        for i in range(0, len(group_contexts), batch_size):
            batch_all = group_contexts[i:i + batch_size]

            batch = []
            for ctx in batch_all:
                ctx_url = ctx.get('url', '')
                if ctx_url in rejected_urls:
                    results_dict[ctx['_global_id']] = False
                    print(f"Material {ctx['_global_id']}: False (URL already rejected: {ctx_url})")
                else:
                    batch.append(ctx)

            if not batch:
                continue

            prompt, messages = build_is_related_to_query_batch_prompt(batch, group_query)

            client = get_llm_client()
            response = await client.generate_completion_async(
                model=REASONING_MODEL,
                messages=messages
            )

            try:
                data = json_repair.loads(response)

                if not isinstance(data, list):
                    raise ValueError("Response is not a JSON array")

                for item in data:
                    global_id = item.get("id")
                    if global_id is not None and 0 <= global_id < len(contexts):
                        is_relevant = item.get("relevant", False)
                        results_dict[global_id] = is_relevant

                        repeated_query = item.get('query', '')
                        if repeated_query and repeated_query != group_query:
                            print(f"⚠️ Query mismatch for Material {global_id}: expected '{group_query}', got '{repeated_query}'")

                        if 'reason' in item:
                            print(f"Material {global_id}: {is_relevant} - {item.get('reason')}")

                        if not is_relevant:
                            ctx_url = enriched_contexts[global_id].get('url', '')
                            if ctx_url:
                                rejected_urls.add(ctx_url)
                    else:
                        print(f"Warning: received invalid ID: {global_id}")

                print(f"JSON parsing successful: {len(data)}/{len(batch)}")

            except Exception as e:
                print(f"Warning: JSON parsing failed: {e}")
                print(f"Raw output: {response[:200]}...")

                for ctx in batch:
                    results_dict[ctx['_global_id']] = False
                    ctx_url = ctx.get('url', '')
                    if ctx_url:
                        rejected_urls.add(ctx_url)
                print(f"Warning: fallback - marking all as False")

    all_results = [results_dict.get(i, False) for i in range(len(contexts))]
    return all_results


async def judge_relevant_web_context_query_batch(results, query):
    """
    Optimized query relevance judgment function using batch processing to reduce API calls.
    Simplified version that only uses query without section_name.
    """
    filtered_results = []
    urls = []
    temp_results = []

    for data in results:
        if data['url'].startswith('local_url'):
            filtered_results.append(data)
            urls.append(data['url'])
        else:
            temp_results.append(data)

    if temp_results:
        relevant_results = await is_related_to_query_batch(temp_results, query)

        for idx, result in enumerate(temp_results):
            if relevant_results[idx]:
                filtered_results.append(result)

    for result in filtered_results:
        urls.append(result['url'])

    return urls, filtered_results


# ---------------------------------------------------------------------------
# Result simplification & deduplication
# ---------------------------------------------------------------------------

def simplify_results_for_frontend(results, max_content_length=500):
    """
    Simplify search result data for sending to the frontend.
    """
    simplified_results = []

    for result in results:
        if not isinstance(result, dict):
            continue

        url = result.get('url', '') or ''
        title = result.get('title', '') or ''
        content = result.get('content', '') or ''

        if not content:
            content = result.get('snippet', '') or result.get('description', '') or result.get('raw_content', '') or ''

        url = str(url) if url else ''
        title = str(title) if title else ''
        content = str(content) if content else ''

        if len(content) > max_content_length:
            content = content[:max_content_length] + '...'

        content = content.replace('\x00', '').replace('\r', '').replace('\n', ' ')
        title = title.replace('\x00', '').replace('\r', '').replace('\n', ' ')

        simplified_results.append({
            'url': url,
            'title': title,
            'content': content
        })

    return simplified_results


def combine_same_result(results):
    """
    Combine results with the same URL.
    """
    combined = {}

    for result in results:
        url = result['url']

        if url in combined:
            combined[url]['content'] += ' ' + result['content']
            if combined[url]['raw_content'] is None and result['raw_content'] is not None:
                combined[url]['raw_content'] = result['raw_content']
        else:
            combined[url] = {
                'url': result['url'],
                'content': result['content'],
                'title': result['title'],
                'raw_content': result['raw_content']
            }

    return list(combined.values())


# ---------------------------------------------------------------------------
# Content sufficiency & query generation (two-stage)
# ---------------------------------------------------------------------------

async def check_content_sufficiency_unified(
    user_query: str,
    web_context_orign: str,
    history_queries: List[str],
    search_context: str = ""
) -> tuple[bool, Optional[List[str]], Optional[str]]:
    """
    Unified content sufficiency check function (first model call).
    """
    if not web_context_orign or not web_context_orign.strip():
        return False, ["No web content has been collected yet"], "No content available"

    current_date_str = datetime.now(timezone.utc).strftime('%B %d, %Y')

    messages = build_check_content_sufficiency_messages(
        current_date_str,
        user_query,
        web_context_orign,
        history_queries,
        search_context
    )

    llm_output_text = ""
    try:
        client = get_llm_client()
        llm_output_text = await client.generate_completion_async(messages, model=REASONING_MODEL)

        data = json_repair.loads(llm_output_text)

        if data.get("status") == "sufficient":
            reason = data.get("reason", "Content is complete")
            return True, None, reason
        elif data.get("status") == "insufficient":
            missing_aspects = data.get("missing_aspects", [])
            reason = data.get("reason", "Content has gaps")

            if not missing_aspects or not isinstance(missing_aspects, list):
                print(f"Invalid missing_aspects format: {missing_aspects}")
                return False, ["General information gaps detected"], reason

            return False, missing_aspects, reason
        else:
            print(f"Invalid status from sufficiency check: {data.get('status')}")
            return False, ["Unable to determine content gaps"], "Invalid response format"
    except Exception as e:
        print(f"Error in sufficiency check: {e}")
        print(f"LLM Raw Output:\n{llm_output_text}")
        return False, ["Unexpected error occurred"], str(e)


async def generate_queries_from_gaps_unified(
    user_query: str,
    missing_aspects: List[str],
    history_queries: List[str],
    search_context: str = "",
    max_queries: int = 5
) -> List[str]:
    """
    Unified function to generate precise queries from missing information points (second model call).
    """
    current_date_str = datetime.now(timezone.utc).strftime('%B %d, %Y')

    messages = build_generate_queries_from_gaps_messages(
        current_date_str,
        user_query,
        missing_aspects,
        history_queries,
        search_context,
        max_queries
    )

    llm_output_text = ""
    try:
        client = get_llm_client()
        llm_output_text = await client.generate_completion_async(messages, model=HIGH_CONTEXT_MODEL)

        data = json_repair.loads(llm_output_text)

        queries = data.get("queries", [])

        if not queries or not isinstance(queries, list):
            print(f"Invalid queries format: {queries}")
            return []

        return queries[:max_queries]
    except Exception as e:
        print(f"Error in query generation: {e}")
        print(f"LLM Raw Output:\n{llm_output_text}")
        return []


async def generate_research_queries_unified(
    user_query: str,
    web_context_orign: str,
    history_queries: List[str],
    search_context: str = ""
) -> tuple[bool, Optional[List[str]]]:
    """
    Unified query generation function using a two-stage approach: first check sufficiency, then generate queries.
    """
    is_sufficient, missing_aspects, reason = await check_content_sufficiency_unified(
        user_query,
        web_context_orign,
        history_queries,
        search_context
    )

    if is_sufficient:
        return True, None

    if not missing_aspects:
        print("Content insufficient but no specific gaps identified")
        return False, []

    queries = await generate_queries_from_gaps_unified(
        user_query,
        missing_aspects,
        history_queries,
        search_context
    )

    if not queries:
        print(f"Failed to generate queries for missing aspects: {missing_aspects}")
        return False, []

    return False, queries


# ---------------------------------------------------------------------------
# Report naming
# ---------------------------------------------------------------------------

async def get_report_name(tool_context):
    """
    Generate article title based on user query intent.
    """
    query = tool_context.state['query']
    web_context = tool_context.state['init_web_search']

    prompt, messages = build_get_report_name_messages(query, web_context)

    client = get_llm_client()
    title = await client.generate_completion_async(messages, model=REASONING_MODEL)

    title = title.strip().strip('"').strip("'")

    tool_context.state['task'] = query
    tool_context.state['title'] = title

    return {"status": "success", "title": title}


__all__ = [
    "is_related_batch",
    "judge_relevant_web_context_section_batch",
    "is_related_to_query_batch",
    "judge_relevant_web_context_query_batch",
    "simplify_results_for_frontend",
    "combine_same_result",
    "check_content_sufficiency_unified",
    "generate_queries_from_gaps_unified",
    "generate_research_queries_unified",
    "get_report_name",
]
