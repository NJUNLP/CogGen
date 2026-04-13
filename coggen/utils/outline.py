"""
Outline and plan manipulation utilities.

Pure data operations for converting, parsing, and updating
report outline structures.
"""

import re
from typing import Optional


def convert_outline_dict2text(outline: dict):
    """
    Convert an outline dictionary to Markdown format text, including #PLAN/#END markers and status.
    Content sections (actual_summary, plan) are output as-is.
    """
    if not outline or not isinstance(outline, dict):
        return ""
    
    text = "#PLAN\n"
    
    title = outline.get("title", "Untitled Article")
    sections = outline.get("sections_list", [])
    
    if not isinstance(sections, list):
        sections = []
    
    text += f"# {title}\n\n"
    
    if sections:
        for i, section in enumerate(sections, 1):
            if not isinstance(section, dict):
                continue
            
            section_name = section.get("sec_name", f"Unnamed Section {i}")
            plan_content = str(section.get("plan", "")).strip()
            actual_content = str(section.get("content", "")).strip()

            status = "[Completed]" if actual_content else "[Planned]"
            text += f"## Section {i}: {section_name} {status}\n\n"

            if actual_content:
                text += "### Completed Content Summary\n\n"
                text += actual_content + "\n\n"
            
            if plan_content:
                text += "### Planned Content\n\n"
                text += plan_content + "\n\n"
            
            if not actual_content and not plan_content:
                text += "- No content yet\n\n"
    else:
        text += "<!-- No sections found in the outline -->\n\n"

    text += "#END\n"
    return text


def convert_outline_dict2text_wo_summary(outline: dict):
    """
    Convert an outline dictionary to Markdown format text matching model output requirements (without completed content summary).
    """
    if not outline or not isinstance(outline, dict):
        return ""
    
    text = ""
    text += "#PLAN\n"
    
    title = outline.get("title", "Untitled Article")
    sections = outline.get("sections_list", [])
    
    if not isinstance(sections, list):
        sections = []

    text += f"# {title}\n\n"
    
    if sections:
        for i, section in enumerate(sections, 1):
            if not isinstance(section, dict):
                continue
            
            section_name = section.get("sec_name", f"Unnamed Section {i}")
            text += f"## Section {i}: {section_name}\n\n"
            
            planned_content_str = ""
            if section.get("plan"):
                planned_content_str = str(section["plan"]).strip()
            elif section.get("content"):
                planned_content_str = str(section["content"]).strip()
            
            if planned_content_str:
                text += planned_content_str + "\n" 
            else:
                text += "- Content to be developed\n"
            
            refinement_focus = section.get("refinement_focus", "")
            if refinement_focus:
                text += f"\n**Previous Refinement Request:** {refinement_focus}\n"
            
            text += "\n"
    else:
        text += "<!-- No sections found in the outline -->\n\n"

    text += "#END\n"
    
    return text


def get_section_plan(outline: dict, section_name: str):
    """Get the plan content for the specified section."""
    section_plan = ""
    sections = outline.get("sections_list", [])
    for section in sections:
        if section.get("sec_name") == section_name:
            section_plan = section.get("plan", "")
            break
    return section_plan


def update_section_plan(outline: dict, target_section_name: str, section_plan: str):
    """Update the plan content for the specified section."""
    sections = outline.get("sections_list", [])
    for section in sections:
        if section.get("sec_name") == target_section_name:
            section["plan"] = section_plan
            break
    return outline


def update_section_actual_summary(outline: dict, target_section_name: str, section_actual_summary: str):
    """Update the actual content summary for the specified section."""
    sections = outline.get("sections_list", [])
    for section in sections:
        if section.get("sec_name") == target_section_name:
            section["content"] = section_actual_summary
            break
    return outline


def get_report_with_outline(state: dict):
    """Generate the full report from the state dictionary and outline."""
    outline = state['outline']
    title = outline.get("title", "Untitled Report")
    sections = outline.get("sections_list", [])
    report = f'# {title}\n\n'
    for section in sections:
        section_name = section.get("sec_name", "")
        if section_name:
            content = section.get("content", "")
            if not content:
                content = state.get(section_name, "")
            if not content:
                content = f"##{section_name}\n\n Content to be developed\n"
            report += content
            report += '\n\n'
    return report


def split_sec_plan(section_plan):
    """Extract the content between #PLAN and #END markers."""
    try:
        section_plan = section_plan.split("#PLAN")[1].split("#END")[0]
    except:
        section_plan = section_plan
    return section_plan


def parse_outline_txt(outline_txt: str):
    """
    Parse Markdown format outline text into a dictionary.

    Returns:
        Parsed outline dictionary:
        {
            "title": "Article title",
            "sections_list": [
                {"sec_name": "Section name", "plan": "Plan content", "content": "", "webcontext": ""},
                ...
            ]
        }
    """
    if not outline_txt or not outline_txt.strip():
        return {"title": "", "sections_list": []}

    lines = outline_txt.strip().split('\n')

    article_title = ""
    current_section_name = None
    current_section_content_lines = []
    sections_list = []

    for raw_line in lines:
        line = raw_line.strip()

        if not line or line.upper() == "#PLAN" or line.upper() == "#END":
            continue

        if line.startswith('# ') and not line.startswith('##'):
            if current_section_name:
                sections_list.append({
                    "sec_name": current_section_name,
                    "plan": '\n'.join(current_section_content_lines).strip(),
                    "content": "",
                    "webcontext": ""
                })
                current_section_name = None
                current_section_content_lines = []
            
            if not article_title:
                article_title = line[2:].strip()
            continue

        if line.startswith('## '):
            if current_section_name:
                sections_list.append({
                    "sec_name": current_section_name,
                    "plan": '\n'.join(current_section_content_lines).strip(),
                    "content": "",
                    "webcontext": ""
                })
            
            raw_section_header = line[3:].strip()
            match = re.match(r'(?:Section)\s*[\w\.\s-]*:\s*(.+)', raw_section_header)
            if match and match.group(1).strip():
                current_section_name = match.group(1).strip()
            else:
                current_section_name = raw_section_header if raw_section_header else "Untitled Section"
            
            if not current_section_name:
                 current_section_name = "Untitled Section"

            current_section_content_lines = []
            continue

        if article_title and current_section_name:
            current_section_content_lines.append(line)

    if current_section_name:
        sections_list.append({
            "sec_name": current_section_name,
            "plan": '\n'.join(current_section_content_lines).strip(),
            "content": "",
            "webcontext": ""
        })

    return {
        "title": article_title,
        "sections_list": sections_list
    }


def keep_outline_title(outline: dict, title: str):
    """Keep or update the outline title."""
    if outline and title:
        outline["title"] = title
    else:
        outline = {"title": "", "sections_list": []}
    return outline


__all__ = [
    "convert_outline_dict2text",
    "convert_outline_dict2text_wo_summary",
    "get_section_plan",
    "update_section_plan",
    "update_section_actual_summary",
    "get_report_with_outline",
    "split_sec_plan",
    "parse_outline_txt",
    "keep_outline_title",
]
