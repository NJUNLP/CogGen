"""
Replan utilities for parsing JSON-formatted replan output and normalizing section names.

Used by replan_loop.py for the macro-cognitive loop (global restructuring).
"""

import re


def merge_webcontexts(webcontexts: list):
    """
    Merge multiple webcontexts, supporting both new format (fact_list) and old format (string).

    Args:
        webcontexts: list of webcontext items, each may be list (new) or str (old)

    Returns:
        Merged webcontext (list if any list items, otherwise joined string)
    """
    if not webcontexts:
        return []

    merged_facts = []
    has_list = False
    string_parts = []

    for wc in webcontexts:
        if isinstance(wc, list):
            has_list = True
            merged_facts.extend(wc)
        elif isinstance(wc, str) and wc:
            string_parts.append(wc)

    if has_list:
        return merged_facts
    elif string_parts:
        return "\n\n".join(string_parts)

    return []


def normalize_section_name(sec_name: str) -> str:
    """
    Normalize a section name by stripping leading numbering.

    Examples:
    - "1. Introduction" -> "Introduction"
    - "1.1 Background" -> "Background"
    - "Section 2: Overview" -> "Overview"
    - "Chapter 1: Introduction" -> "Introduction"
    """
    if not sec_name:
        return ""

    sec_name = sec_name.strip()

    patterns = [
        r'^(Section|Chapter|Part|Appendix)\s+\d+\s*:\s*',
        r'^(Section|Chapter|Part|Appendix)\s+[A-Z]\s*:\s*',
        r'^\d+\.\d+\.\d+\s*',
        r'^\d+\.\d+\s*',
        r'^\d+\.\s*',
        r'^\d+\s+',
        r'^\([0-9]+\)\s*',
        r'^\[[0-9]+\]\s*',
    ]

    for pattern in patterns:
        sec_name = re.sub(pattern, '', sec_name, flags=re.IGNORECASE)

    return sec_name.strip()


def _resolve_inherit_from(section_spec: dict, old_sections: list, state: dict) -> tuple:
    """
    Resolve inherit_from for a replan section, returning (content, webcontext).

    Shared logic for both 'refine' and 'rewrite' actions.
    """
    sec_name = normalize_section_name(section_spec.get("sec_name", ""))
    inherit_from_raw = section_spec.get("inherit_from")
    inherit_from_list = []

    if inherit_from_raw:
        if isinstance(inherit_from_raw, list):
            inherit_from_list = [normalize_section_name(item) for item in inherit_from_raw if item]
        elif isinstance(inherit_from_raw, str):
            normalized = normalize_section_name(inherit_from_raw)
            if normalized:
                inherit_from_list = [normalized]

    if inherit_from_list:
        inherited_contents = []
        inherited_webcontexts = []

        for inherit_from in inherit_from_list:
            found_in_outline = False
            for old_section in old_sections:
                if normalize_section_name(old_section.get("sec_name", "")) == inherit_from:
                    old_content = old_section.get("content", "")
                    if old_content:
                        inherited_contents.append(old_content)
                        print(f"  Inherited content: '{sec_name}' <- outline '{inherit_from}'")
                    old_webcontext = old_section.get("webcontext", [])
                    if old_webcontext:
                        inherited_webcontexts.append(old_webcontext)
                        print(f"  Inherited webcontext: '{sec_name}' <- outline '{inherit_from}'")
                    found_in_outline = True
                    break

            if not found_in_outline:
                inherited_content = state.get(inherit_from, "")
                if inherited_content:
                    inherited_contents.append(inherited_content)
                    print(f"  Inherited content: '{sec_name}' <- state '{inherit_from}'")
                webcontext_key = f'{inherit_from}_web_search'
                inherited_webcontext = state.get(webcontext_key, "")
                if inherited_webcontext:
                    inherited_webcontexts.append(inherited_webcontext)
                    print(f"  Inherited webcontext: '{sec_name}' <- state '{webcontext_key}'")
                if not inherited_content and not inherited_webcontext:
                    print(f"  Warning: inherit source '{inherit_from}' not found for '{sec_name}'")

        content = "\n\n".join(inherited_contents) if inherited_contents else ""
        webcontext = merge_webcontexts(inherited_webcontexts) if inherited_webcontexts else []
        return content, webcontext

    # No inherit_from: try same-name section in old outline, then fallback to state
    for old_section in old_sections:
        if normalize_section_name(old_section.get("sec_name", "")) == sec_name:
            content = old_section.get("content", "")
            webcontext = old_section.get("webcontext", [])
            if content:
                print(f"  Restored same-name content: '{sec_name}'")
            return content, webcontext

    fallback_content = state.get(sec_name, "")
    if fallback_content:
        print(f"  Restored content from state: '{sec_name}'")
    fallback_wc_key = f'{sec_name}_web_search'
    fallback_wc = state.get(fallback_wc_key, [])
    return fallback_content, fallback_wc


def parse_replan_json(json_text: str, state: dict, current_outline: dict) -> dict:
    """
    Parse JSON-formatted replan output and populate content based on action/inherit_from.

    Args:
        json_text: JSON text from LLM
        state: session state dict containing section content
        current_outline: current outline dict

    Returns:
        New outline dict with sections_list, each section having:
        - sec_name, plan, content, webcontext
        - need_write (bool): whether section needs writing
        - needs_new_research (bool): whether section needs new search
    """
    import json

    try:
        for section in current_outline["sections_list"]:
            section["need_write"] = False
            section["needs_new_research"] = False

        json_start = json_text.find('{')
        json_end = json_text.rfind('}') + 1
        if json_start == -1 or json_end == 0:
            print("No JSON found in replan output")
            return current_outline

        json_str = json_text[json_start:json_end]
        replan_data = json.loads(json_str)

        if "sections" not in replan_data:
            print("Missing 'sections' field in replan JSON")
            return current_outline

        title = current_outline.get("title", "")
        old_sections = current_outline.get("sections_list", [])
        new_sections = []

        for section_spec in replan_data["sections"]:
            sec_name = normalize_section_name(section_spec.get("sec_name", ""))
            action = section_spec.get("action", "rewrite")

            new_section = {
                "sec_name": sec_name,
                "plan": "",
                "content": "",
                "webcontext": [],
                "refinement_focus": "",
                "need_write": False,
                "needs_new_research": False,
            }

            if action == "keep":
                for old_section in old_sections:
                    if normalize_section_name(old_section.get("sec_name", "")) == sec_name:
                        new_section["plan"] = old_section.get("plan", "")
                        new_section["content"] = old_section.get("content", "")
                        new_section["webcontext"] = old_section.get("webcontext", [])
                        new_section["refinement_focus"] = old_section.get("refinement_focus", "")
                        print(f"  Keep section: '{sec_name}'")
                        break

            elif action == "refine":
                new_section["plan"] = section_spec.get("plan", "")
                new_section["refinement_focus"] = section_spec.get("refinement_focus", "")
                new_section["need_write"] = True
                new_section["needs_new_research"] = False
                content, webcontext = _resolve_inherit_from(section_spec, old_sections, state)
                new_section["content"] = content
                new_section["webcontext"] = webcontext

            elif action == "rewrite":
                new_section["plan"] = section_spec.get("plan", "")
                new_section["need_write"] = True
                new_section["needs_new_research"] = True
                content, _ = _resolve_inherit_from(section_spec, old_sections, state)
                new_section["content"] = content
                # rewrite does not inherit webcontext (needs fresh research)

            new_sections.append(new_section)

        return {
            "title": title,
            "sections_list": new_sections,
        }

    except json.JSONDecodeError as e:
        print(f"JSON parse error: {e}")
        print(f"JSON text: {json_text[:200]}...")
        return current_outline
    except Exception as e:
        print(f"Replan parse error: {e}")
        return current_outline
