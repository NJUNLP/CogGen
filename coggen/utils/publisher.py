import json
import re
import os
import asyncio
from collections import OrderedDict
from urllib.parse import urlparse
from pathlib import Path

from coggen.tools.llm import get_llm_client
from coggen.config import WRITING_MODEL
from coggen.prompts import build_model_format_prompt
from coggen.utils.context import get_context_manager


def extract_chunk_ids_from_refs(text):
    """
    Extract all chunk IDs (pure numeric format) from reference text.
    """
    context_manager = get_context_manager()
    processed_text = text
    if context_manager.USE_SEMANTIC_IDS:
        id_mapping = context_manager.build_id_mapping()
        if id_mapping:
            processed_text = context_manager.convert_refs_to_numeric(text, id_mapping)
    
    pattern = r'<ref:\s*((?:id="\d+"|chunk_?\d+|\d+\s*[\-–—]\s*\d+|\d+)(?:\s*,\s*(?:id="\d+"|chunk_?\d+|\d+\s*[\-–—]\s*\d+|\d+))*)\s*>'
    
    all_numbers = []
    
    for match in re.finditer(pattern, processed_text):
        refs_str = match.group(1)
        
        ref_items = [item.strip() for item in refs_str.split(',')]
        
        for item in ref_items:
            id_match = re.match(r'id="(\d+)"', item)
            if id_match:
                all_numbers.append(id_match.group(1))
                continue
            
            range_match = re.match(r'(\d+)\s*[\-–—]\s*(\d+)', item)
            if range_match:
                all_numbers.append(range_match.group(1))
                all_numbers.append(range_match.group(2))
                continue
            
            chunk_underscore_match = re.match(r'chunk_(\d+)', item)
            if chunk_underscore_match:
                all_numbers.append(chunk_underscore_match.group(1))
                continue
            
            chunk_match = re.match(r'chunk(\d+)', item)
            if chunk_match:
                all_numbers.append(chunk_match.group(1))
                continue
            
            number_match = re.match(r'(\d+)', item)
            if number_match:
                all_numbers.append(number_match.group(1))
    
    seen = set()
    unique_numbers = []
    for num in all_numbers:
        if num not in seen:
            seen.add(num)
            unique_numbers.append(num)
    
    return unique_numbers


def convert_to_pure_number_refs(text):
    """
    Unify all reference formats and replace them with the standard format.
    """
    context_manager = get_context_manager()
    if context_manager.USE_SEMANTIC_IDS:
        id_mapping = context_manager.build_id_mapping()
        if id_mapping:
            text = context_manager.convert_refs_to_numeric(text, id_mapping)
    
    pattern = r'<ref:\s*((?:id="\d+"|chunk_?\d+|\d+\s*[\-–—]\s*\d+|\d+)(?:\s*,\s*(?:id="\d+"|chunk_?\d+|\d+\s*[\-–—]\s*\d+|\d+))*)\s*>'
    
    def process_refs(match):
        refs_str = match.group(1)
        
        numbers = []
        
        ref_items = [item.strip() for item in refs_str.split(',')]
        
        for item in ref_items:
            id_match = re.match(r'id="(\d+)"', item)
            if id_match:
                numbers.append(id_match.group(1))
                continue
            
            range_match = re.match(r'(\d+)\s*[\-–—]\s*(\d+)', item)
            if range_match:
                numbers.append(range_match.group(1))
                numbers.append(range_match.group(2))
                continue
            
            chunk_underscore_match = re.match(r'chunk_(\d+)', item)
            if chunk_underscore_match:
                numbers.append(chunk_underscore_match.group(1))
                continue
            
            chunk_match = re.match(r'chunk(\d+)', item)
            if chunk_match:
                numbers.append(chunk_match.group(1))
                continue
            
            number_match = re.match(r'(\d+)', item)
            if number_match:
                numbers.append(number_match.group(1))
        
        seen = set()
        unique_numbers = []
        for num in numbers:
            if num not in seen:
                seen.add(num)
                unique_numbers.append(num)
        
        return ''.join(f'<ref:{num}>' for num in unique_numbers)
    
    text = re.sub(pattern, process_refs, text)
    
    text = re.sub(r'<ref:[^>]*chunk[^>]*>', '', text)
    
    text = re.sub(r'((?:<ref:\d+>)+)\s*[,;，；]\s*(?=<ref:\d+>)', r'\1', text)
    
    return text


def move_refs_to_paragraph_end(text: str) -> str:
    """
    Move reference markers within a paragraph to the end of the paragraph.
    """
    paragraphs = text.split('\n\n')
    processed_paragraphs = []
    
    for paragraph in paragraphs:
        if not paragraph.strip():
            processed_paragraphs.append(paragraph)
            continue
        
        lines = paragraph.split('\n')
        first_line = lines[0].strip()
        
        table_lines = [line for line in lines if '|' in line]
        has_table = len(table_lines) >= 2
        
        if (first_line.startswith('#') or 
            first_line.startswith('```') or 
            first_line.startswith('|') or
            paragraph.startswith('```') or
            has_table):
            processed_paragraphs.append(paragraph)
            continue
        
        ref_pattern = r'<ref:\d+>'
        refs = re.findall(ref_pattern, paragraph)
        
        if not refs:
            processed_paragraphs.append(paragraph)
            continue
        
        seen = set()
        unique_refs = []
        for ref in refs:
            if ref not in seen:
                seen.add(ref)
                unique_refs.append(ref)
        
        cleaned_paragraph = re.sub(ref_pattern, '', paragraph)
        
        lines = cleaned_paragraph.split('\n')
        cleaned_lines = []
        for line in lines:
            line = re.sub(r'[ \t]+', ' ', line)
            line = re.sub(r'\s+([,\.;:，。；：])', r'\1', line)
            cleaned_lines.append(line.strip())
        cleaned_paragraph = '\n'.join(cleaned_lines)
        
        refs_string = ''.join(unique_refs)
        processed_paragraph = cleaned_paragraph + refs_string
        
        processed_paragraphs.append(processed_paragraph)
    
    return '\n\n'.join(processed_paragraphs)

def detect_language(text: str) -> str:
    """
    Detect the primary language of the text.
    """
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    chinese_ratio = len(chinese_chars) / len(text) if text else 0
    
    return 'zh' if chinese_ratio > 0.1 else 'en'


def remove_standalone_horizontal_rules(content: str) -> str:
    """
    Remove standalone horizontal rule separators (---, ***, ___) in Markdown,
    but preserve separator lines within tables.
    """
    lines = content.splitlines()
    result_lines = []
    
    horizontal_rule_pattern = re.compile(r'^\s*([-*_])\s*\1\s*\1+\s*$')
    
    for line in lines:
        if '|' not in line and horizontal_rule_pattern.match(line):
            continue
        result_lines.append(line)
    
    return '\n'.join(result_lines)

def generate_references_section(report: str, context_pool: dict, language: str) -> tuple[str, dict]:
    """
    Extract references from the report and generate a references section.
    """
    pattern = r'<ref:(\d+)>'
    chunk_ids = re.findall(pattern, report)
    
    unique_chunk_ids = list(OrderedDict.fromkeys(chunk_ids))
    
    used_chunks = {}
    url_to_id = {}
    url_counter = 1
    
    for chunk_id in unique_chunk_ids:
        if chunk_id in context_pool:
            chunk_info = context_pool[chunk_id].copy()
            url = chunk_info.get('url', '')
            
            if url:
                if url not in url_to_id:
                    url_to_id[url] = url_counter
                    url_counter += 1
                
                chunk_info['url_id'] = url_to_id[url]
                used_chunks[chunk_id] = chunk_info
    
    if not used_chunks:
        return "", used_chunks
    
    url_references = {}
    for chunk_id, chunk_info in used_chunks.items():
        url = chunk_info.get('url', '')
        url_id = chunk_info.get('url_id')
        title = chunk_info.get('title', '').replace('[PDF] ', '').strip()
        
        if url_id not in url_references:
            url_references[url_id] = {
                'url': url,
                'title': title
            }
    
    references_section = "\n\n## References\n\n"
    
    for url_id, ref_info in sorted(url_references.items()):
        if ref_info['title'] == '':
            ref_info['title'] = ref_info['url']
        if 'database_file' in ref_info['url'] or 'local_url' in ref_info['url']:
            references_section += f"[{url_id}]: {ref_info['title']}\n\n"
        else:
            references_section += f"[{url_id}]: {ref_info['title']}, ({ref_info['url']})\n\n"
    
    return references_section, used_chunks


def generate_references_section_interleaved(report: str, context_pool: dict, language: str) -> tuple[str, dict]:
    """
    Extract references from the report and generate a references section (interleaving same-URL entries).
    """
    pattern = r'<ref:(\d+)>'
    chunk_ids = re.findall(pattern, report)
    unique_chunk_ids = list(OrderedDict.fromkeys(chunk_ids))
    
    url_groups = {}
    chunk_info_map = {}
    
    for chunk_id in unique_chunk_ids:
        if chunk_id in context_pool:
            chunk_info = context_pool[chunk_id].copy()
            url = chunk_info.get('url', '')
            
            if url:
                chunk_info_map[chunk_id] = chunk_info
                if url not in url_groups:
                    url_groups[url] = []
                url_groups[url].append(chunk_id)
    
    interleaved_chunks = []
    url_lists = list(url_groups.values())
    
    while url_lists:
        url_lists = [lst for lst in url_lists if lst]
        if not url_lists:
            break
        for url_list in url_lists:
            if url_list:
                interleaved_chunks.append(url_list.pop(0))
    
    used_chunks = {}
    for idx, chunk_id in enumerate(interleaved_chunks, start=1):
        chunk_info = chunk_info_map[chunk_id].copy()
        chunk_info['url_id'] = idx
        used_chunks[chunk_id] = chunk_info
    
    if not used_chunks:
        return "", used_chunks
    
    references_section = "\n\n## References\n\n"
    
    for chunk_id in interleaved_chunks:
        if chunk_id not in used_chunks:
            continue
        chunk_info = used_chunks[chunk_id]
        url_id = chunk_info['url_id']
        url = chunk_info['url']
        title = chunk_info.get('title', '').replace('[PDF] ', '').strip()
        
        if title == '':
            title = url
        if 'database_file' in url or 'local_url' in url:
            references_section += f"[{url_id}]: {title}\n\n"
        else:
            references_section += f"[{url_id}]: {title}, ({url})\n\n"
    
    return references_section, used_chunks


def _replace_refs_with_footnotes(report: str, used_chunks: dict) -> str:
    """
    Replace ``<ref:chunk_id>`` markers in *report* with ``[url_id]``
    footnote numbers derived from *used_chunks*.

    Consecutive duplicate footnotes are collapsed (e.g. ``[3][3]`` → ``[3]``).
    Refs whose chunk_id has no mapping are silently removed.
    """
    chunk_to_url_id: dict[str, int] = {}
    for chunk_id, info in used_chunks.items():
        url_id = info.get('url_id')
        if url_id is not None:
            chunk_to_url_id[chunk_id] = url_id

    def _ref_replacer(m: re.Match) -> str:
        cid = m.group(1)
        uid = chunk_to_url_id.get(cid)
        if uid is None:
            return ""
        return f"[{uid}]"

    result = re.sub(r'<ref:(\d+)>', _ref_replacer, report)

    # Collapse consecutive duplicate footnote numbers
    result = re.sub(r'(\[\d+\])(?:\s*\1)+', r'\1', result)

    return result


async def add_sources_chunk(report: str, context_pool: dict, move_refs_to_end: bool = False) -> tuple[str, dict]:
    """
    Append a normalized URL reference list at the end of the report.
    Also replaces inline <ref:N> tags with [url_id] footnotes.
    """
    report = convert_to_pure_number_refs(report)
    
    if move_refs_to_end:
        report = move_refs_to_paragraph_end(report)
    
    report = remove_standalone_horizontal_rules(report)

    language = detect_language(report)

    references_section, used_chunks = generate_references_section_interleaved(report, context_pool, language)
    
    if not used_chunks:
        return report, used_chunks
    
    # Replace <ref:chunk_id> with [url_id] in the report body
    report = _replace_refs_with_footnotes(report, used_chunks)
    
    complete_report = report + references_section
    
    return complete_report, used_chunks


async def add_sources_chunk_local(report: str, context_pool: dict, move_refs_to_end: bool = False) -> tuple[str, dict]:
    """
    Append a normalized URL reference list at the end of the report.
    Also replaces inline <ref:N> tags with [url_id] footnotes.
    """
    report = convert_to_pure_number_refs(report)
    
    if move_refs_to_end:
        report = move_refs_to_paragraph_end(report)
    
    report = remove_standalone_horizontal_rules(report)

    language = detect_language(report)

    references_section, used_chunks = generate_references_section(report, context_pool, language)
    
    if not used_chunks:
        return report, used_chunks
    
    # Replace <ref:chunk_id> with [url_id] in the report body
    report = _replace_refs_with_footnotes(report, used_chunks)
    
    complete_report = report + references_section
    
    return complete_report, used_chunks


async def model_format(report: str, language: str, model='gpt-4.1'):
    """
    Use a model to normalize the formatting of the report.
    """
    client = get_llm_client()
    try:
        messages = build_model_format_prompt(report)
        response = await client.generate_completion_async(
            messages=messages,
            model=model
        )
        return response
    except Exception as e:
        print(f"Error formatting document: {str(e)}")
        return report


def remove_image_blocks(text):
    """
    Remove all [IMAGE]...[/IMAGE] text blocks from the given text.
    """
    pattern = re.compile(r"\[IMAGE\](.*?)\[/IMAGE\]", re.DOTALL)
    cleaned_text = pattern.sub("", text)
    return cleaned_text


def remove_mermaid_blocks(text):
    """
    Remove all <MERMAID>...</MERMAID> text blocks from the given text.
    """
    pattern = re.compile(r"<MERMAID>(.*?)</MERMAID>", re.DOTALL)
    cleaned_text = pattern.sub("", text)
    return cleaned_text


def process_markdown_string(doc_content: str) -> str:
    """
    Process a Markdown string: add blank lines before table captions that lack spacing,
    and renumber them sequentially.
    """
    caption_regex = re.compile(r'^Table\s*\d+[:.]\s.*')

    lines = doc_content.splitlines()

    lines_with_spacing = []
    for i, line in enumerate(lines):
        if caption_regex.match(line):
            if i > 0 and lines_with_spacing and lines_with_spacing[-1].strip() != '':
                lines_with_spacing.append('')
        
        lines_with_spacing.append(line)

    final_lines = []
    table_counter = 1
    for line in lines_with_spacing:
        if caption_regex.match(line):
            modified_line = re.sub(r'^(Table\s*)\d+([:.]\s)', fr'\g<1>{table_counter}\g<2>', line, count=1)
            final_lines.append(modified_line)
            table_counter += 1
        else:
            final_lines.append(line)
            
    return os.linesep.join(final_lines)
