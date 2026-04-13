"""
Shared utility functions for agent callbacks.

Extracts common patterns used across multiple agent files to avoid duplication.
"""

import re

from coggen.utils.context import get_context_manager

_CONTROL_CHAR_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f"
    r"\ud800-\udfff"
    r"\ufffe\uffff]"
)


def sanitize_llm_text(text: str) -> str:
    """Strip control characters and broken surrogates that break JSON serialization."""
    if not text:
        return text
    return _CONTROL_CHAR_RE.sub("", text)


def sanitize_llm_contents(contents):
    """Sanitize all text parts in an ADK Content list in-place."""
    if not contents:
        return contents
    for content in contents:
        if not hasattr(content, "parts") or not content.parts:
            continue
        for part in content.parts:
            if hasattr(part, "text") and isinstance(part.text, str):
                part.text = sanitize_llm_text(part.text)
    return contents


def get_section_name_from_agent(agent_name: str, prefix: str, state: dict) -> str:
    """
    Extract section name from agent name pattern '{prefix}{section_id}'.

    Args:
        agent_name: the agent's name string, e.g. "write_next_section_agent_3"
        prefix: the naming prefix, e.g. "write_next_section_agent_"
        state: session state dict containing 'write_section_list'

    Returns:
        Section name string
    """
    write_section_list = state.get('write_section_list', {})
    section_id = int(agent_name.split(prefix)[-1])
    return write_section_list[section_id]


def chunks_to_facts(all_chunks: list) -> list:
    """
    Convert raw search chunks to fact dicts without calling LLM.

    Deduplicates the identical logic in init_research.py and section_search.py.

    Args:
        all_chunks: nested list of chunk dicts from search results
            Each chunk has 'semantic_id'/'chunk_id', 'title', 'content'.

    Returns:
        List of fact dicts: [{"chunk_id": ..., "fact": ...}, ...]
    """
    context_manager = get_context_manager()
    facts = []
    for chunks_group in all_chunks:
        for chunk in chunks_group:
            chunk_id = (
                chunk.get('semantic_id')
                if context_manager.USE_SEMANTIC_IDS
                else chunk.get('chunk_id')
            )
            title = chunk.get('title', '')
            content = chunk.get('content', '')
            fact_text = f"{title}: {content}" if title else content
            facts.append({'chunk_id': chunk_id, 'fact': fact_text})
    return facts


def match_and_update_sections(
    sections_list: list, refined_sections: dict, normalize_fn
) -> int:
    """
    Match refined sections to outline and update content.

    Deduplicates the section-matching logic in refine.py and refine_loop.py.

    Args:
        sections_list: outline['sections_list'] to update in-place
        refined_sections: dict mapping section_name -> content
        normalize_fn: function to normalize section names

    Returns:
        Number of sections updated
    """
    updated_count = 0
    for section in sections_list:
        sec_name = section.get('sec_name', '')
        normalized = normalize_fn(sec_name)

        if normalized in refined_sections:
            section['content'] = refined_sections[normalized]
            updated_count += 1
        else:
            for refined_name, refined_content in refined_sections.items():
                if normalized.lower() == refined_name.lower():
                    section['content'] = refined_content
                    updated_count += 1
                    break

    return updated_count
