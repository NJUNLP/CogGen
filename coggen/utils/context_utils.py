import json
import asyncio
import re
import json_repair

from coggen.tools.llm import get_llm_client
from coggen.config import MINI_MODEL
from coggen.prompts import (
    build_section_summary_messages,
    build_filter_facts_messages,
    create_section_aggregation_prompt,
    create_section_aggregation_messages,
    create_report_info_aggregation_messages,
    create_web_context_summary_prompt_query,
    create_web_context_summary_messages,
)
from coggen.utils.context import get_context_manager


async def summarize_web_context_for_webpage(
    data: list[dict]
) -> list:
    """
    Extract facts from multiple chunks from the same webpage.
    Returns a list of fact dictionaries (neutral extraction, no relevance filtering).

    Args:
        data (list[dict]): List of chunks from the same webpage

    Returns:
        list: List of fact dictionaries [{"chunk_id": ..., "fact": ...}, ...]
              Returns empty list if parsing fails or no facts extracted
    """
    page_title = data[0].get('title', 'Unknown') if data else 'Unknown'
    page_url = data[0].get('url', 'Unknown') if data else 'Unknown'
    
    context_manager = get_context_manager()
    chunks_content = ""
    for chunk in data:
        chunk_id = chunk.get('semantic_id') if context_manager.USE_SEMANTIC_IDS else chunk.get('chunk_id')
        chunks_content += f"[{chunk_id}] {chunk['content']}\n\n"
    
    messages = build_section_summary_messages(
        chunks_content, 
        page_title,
        page_url
    )
    client = get_llm_client()
    response_text = await client.generate_completion_async(messages, model=MINI_MODEL)
    
    try:
        result = json_repair.loads(response_text)
        
        if isinstance(result, list):
            valid_facts = []
            for idx, fact in enumerate(result):
                if not isinstance(fact, dict):
                    print(f"Warning: skipping invalid fact[{idx}]: not a dict type")
                    continue
                
                if 'chunk_id' not in fact:
                    print(f"Warning: skipping invalid fact[{idx}]: missing chunk_id field")
                    continue
                
                if 'fact' not in fact:
                    print(f"Warning: skipping invalid fact[{idx}]: missing fact field")
                    continue
                
                if not isinstance(fact['fact'], str) or not fact['fact'].strip():
                    print(f"Warning: skipping invalid fact[{idx}]: fact field is empty or not a string")
                    continue
                
                valid_facts.append(fact)
            
            if len(valid_facts) < len(result):
                print(f"Validation complete: {len(valid_facts)}/{len(result)} facts valid")
            
            return valid_facts
        
        return []
        
    except Exception as e:
        print(f"Warning: JSON parsing failed: {e}")
        print(f"Raw output: {response_text[:200]}...")
        return []


async def summarize_web_context_for_page_section(
    data: list[dict]
) -> list:
    """
    Aggregate facts from all webpages (neutral extraction, no relevance filtering).
    
    Args:
        data: List of webpage chunks (each element is a list of chunks from one webpage)
    
    Returns:
        list: Combined list of all fact dictionaries from all pages
    """
    tasks = []
    for chunks in data:
        tasks.append(summarize_web_context_for_webpage(chunks))
    
    fact_lists = await asyncio.gather(*tasks)
    
    all_facts = []
    for fact_list in fact_lists:
        all_facts.extend(fact_list)
    
    return all_facts


def quick_deduplicate_facts(facts: list[dict]) -> list[dict]:
    """
    Quickly remove obviously duplicate facts (based on exact text matching).
    """
    if not facts:
        return []
    
    seen = set()
    deduplicated = []
    
    for fact_obj in facts:
        fact_text = fact_obj.get('fact', '').strip()
        if not fact_text:
            continue
        
        if fact_text not in seen:
            seen.add(fact_text)
            deduplicated.append(fact_obj)
    
    removed_count = len(facts) - len(deduplicated)
    if removed_count > 0:
        print(f"Quick dedup: removed {removed_count} exactly duplicated facts")
    
    return deduplicated


async def filter_facts_for_section(
    facts: list[dict],
    section_name: str,
    section_plan: str,
    query: str
) -> list[dict]:
    """
    AI batch filter + aggregation: semantic dedup + relevance judgment + information aggregation.
    """
    if not facts:
        return []
    
    facts_list_text = json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
    
    messages = build_filter_facts_messages(query, section_name, section_plan, facts_list_text, len(facts))
    
    try:
        client = get_llm_client()
        response = await client.generate_completion_async(messages, model=MINI_MODEL)
        print(f"[Aggregation] {section_name} AI response: {response[:500]}...")
        
        result = json_repair.loads(response)
        
        filtered_facts_list = result.get("filtered_facts", [])
        statistics = result.get("statistics", {})
        
        original_count = statistics.get("original", len(facts))
        kept_count = statistics.get("kept", len(filtered_facts_list))
        removed_count = statistics.get("removed_irrelevant", 0)
        merged_groups = statistics.get("merged_groups", 0)
        
        print(f"[Aggregation stats] {section_name}:")
        print(f"  Original: {original_count} items -> After aggregation: {kept_count} items (reduced by {original_count - kept_count})")
        print(f"  Irrelevant removed: {removed_count} items, Merge operations: {merged_groups} times")
        
        aggregated_facts = []
        for item in filtered_facts_list:
            fact_text = item.get("fact", "")
            chunk_ids = item.get("chunk_id", [])
            
            if not isinstance(chunk_ids, list):
                chunk_ids = [chunk_ids] if chunk_ids else []
            
            aggregated_facts.append({
                "fact": fact_text,
                "chunk_id": chunk_ids
            })
        
        return aggregated_facts
        
    except Exception as e:
        print(f"[Error] filter_facts_for_section failed: {e}")
        import traceback
        traceback.print_exc()
        return [
            {
                "fact": fact["fact"],
                "chunk_id": [fact["chunk_id"]] if fact["chunk_id"] else []
            }
            for fact in facts
        ]


def format_facts_to_context(facts: list[dict]) -> str:
    """
    Convert a list of facts to a model-friendly JSON string format.
    """
    if not facts or not isinstance(facts, list):
        return "[]"
    
    return json.dumps(facts, ensure_ascii=False, indent=2)


async def aggregate_section_information(
    query: str,
    outline: str,
    next_section_name: str,
    web_context: str
) -> str:
    """
    Orchestrates the aggregation and summarization of content for a specific report section.
    """
    prompt_text = create_section_aggregation_prompt(
        query=query,
        outline=outline,
        next_section_name=next_section_name,
        web_context=web_context
    )

    messages = create_section_aggregation_messages(prompt_text)
    client = get_llm_client()
    aggregated_summary = await client.generate_completion_async(messages, model=MINI_MODEL)
    
    return aggregated_summary.strip()


async def aggregate_init_report_information(
    query: str,
    web_context: str
) -> str:
    """
    Orchestrates the aggregation and summarization of content for initial report generation.
    """
    messages = create_report_info_aggregation_messages(
        query=query,
        web_context=web_context
    )
    client = get_llm_client()
    aggregated_summary = await client.generate_completion_async(messages, model=MINI_MODEL)
    
    return aggregated_summary.strip()


async def aggregate_query_information(
    query: str,
    web_context: list[dict]
) -> list:
    """
    Extracts facts from web content chunks and returns them as a structured list.
    """
    page_title = web_context[0].get('title', '') if web_context else ''
    page_url = web_context[0].get('url', '') if web_context else ''
    
    context_manager = get_context_manager()
    chunks_content = ""
    for chunk in web_context:
        chunk_id = chunk.get('semantic_id') if context_manager.USE_SEMANTIC_IDS else chunk.get('chunk_id')
        chunks_content += f"[{chunk_id}] {chunk['content']}\n\n" 
    
    prompt_text = create_web_context_summary_prompt_query(
        query=query,
        web_context=chunks_content,
        page_title=page_title,
        page_url=page_url
    )

    messages = create_web_context_summary_messages(prompt_text)

    try:
        client = get_llm_client()
        print(messages)
        response = await client.generate_completion_async(messages, model=MINI_MODEL)
        print(f"aggregate_query_information response: {response}")
        
        facts_list = json_repair.loads(response)
        
        if not isinstance(facts_list, list):
            print(f"Warning: Expected list but got {type(facts_list)}, returning empty list")
            return []
        
        return facts_list
        
    except Exception as e:
        print(f"Error in aggregate_query_information: {e}")
        return []


async def summarize_web_context_for_page(
    query: str,
    data: list[dict]
) -> list:
    """
    Aggregates facts from multiple web pages by collecting all fact lists.
    """
    all_facts = []
    tasks = []
    
    for chunks in data:
        tasks.append(aggregate_query_information(query, chunks))
    
    facts_lists = await asyncio.gather(*tasks)
    
    for facts_list in facts_lists:
        if isinstance(facts_list, list):
            all_facts.extend(facts_list)
    
    return all_facts
