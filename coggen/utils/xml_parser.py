"""
XML output parser for write and revise agents
Supports both new XML format and legacy #OUTPUT format for backward compatibility
"""
import re
from typing import Dict, Optional, Tuple


def parse_write_output(content: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Parse write agent output supporting both formats:
    1. New format: <think>...</think><article>...</article>
    2. Legacy format: #OUTPUT\n...
    
    Returns:
        (thinking_content, article_content)
        - If new format found: returns (think, article)
        - If legacy format found: returns (None, content_after_output)
        - If neither found: returns (None, original_content)
    """
    think_match = re.search(r'<think>(.*?)</think>', content, re.DOTALL | re.IGNORECASE)
    article_match = re.search(r'<article>(.*?)</article>', content, re.DOTALL | re.IGNORECASE)
    
    if article_match:
        thinking = think_match.group(1).strip() if think_match else None
        article = article_match.group(1).strip()
        return (thinking, article)
    
    if "#OUTPUT" in content:
        parts = content.split("#OUTPUT", 1)
        if len(parts) == 2 and parts[1].strip():
            return (None, parts[1].strip())
    
    return (None, content.strip())


def parse_revise_output(content: str) -> Dict[str, any]:
    """
    Parse revise agent output supporting both formats:
    1. New format: <analysis>...</analysis> with structured XML
    2. Legacy format: Plain text with issue descriptions
    
    Returns:
        Dictionary with:
        - 'format': 'xml' or 'legacy'
        - 'summary': str
        - 'issues': list of dicts
        - 'recommendation': str
        - 'raw_content': str (full original content)
    """
    result = {
        'format': 'legacy',
        'summary': '',
        'issues': [],
        'recommendation': '',
        'raw_content': content
    }
    
    analysis_match = re.search(r'<analysis>(.*?)</analysis>', content, re.DOTALL | re.IGNORECASE)
    
    if analysis_match:
        result['format'] = 'xml'
        analysis_content = analysis_match.group(1)
        
        summary_match = re.search(r'<summary>(.*?)</summary>', analysis_content, re.DOTALL | re.IGNORECASE)
        if summary_match:
            result['summary'] = summary_match.group(1).strip()
        
        issues_match = re.search(r'<issues>(.*?)</issues>', analysis_content, re.DOTALL | re.IGNORECASE)
        if issues_match:
            issues_content = issues_match.group(1)
            issue_pattern = r'<issue>(.*?)</issue>'
            for issue_match in re.finditer(issue_pattern, issues_content, re.DOTALL | re.IGNORECASE):
                issue_content = issue_match.group(1)
                issue_dict = {}
                
                for field in ['priority', 'type', 'location', 'problem', 'fix']:
                    field_match = re.search(
                        f'<{field}>(.*?)</{field}>', 
                        issue_content, 
                        re.DOTALL | re.IGNORECASE
                    )
                    if field_match:
                        issue_dict[field] = field_match.group(1).strip()
                
                if issue_dict:
                    result['issues'].append(issue_dict)
        
        rec_match = re.search(r'<recommendation>(.*?)</recommendation>', analysis_content, re.DOTALL | re.IGNORECASE)
        if rec_match:
            result['recommendation'] = rec_match.group(1).strip()
        
        return result
    
    result['summary'] = content.strip()
    return result


def parse_factual_revise_output(content: str) -> Dict[str, any]:
    """
    Parse factual revise agent output
    Same structure as general revise but optimized for factual checks
    """
    result = parse_revise_output(content)
    
    factual_match = re.search(r'<factual_analysis>(.*?)</factual_analysis>', content, re.DOTALL | re.IGNORECASE)
    if factual_match:
        result['format'] = 'xml'
    
    return result


def parse_format_revise_output(content: str) -> Dict[str, any]:
    """
    Parse format revise agent output
    Same structure as general revise but optimized for format checks
    """
    result = parse_revise_output(content)
    
    format_match = re.search(r'<format_analysis>(.*?)</format_analysis>', content, re.DOTALL | re.IGNORECASE)
    if format_match:
        result['format'] = 'xml'
    
    return result


def extract_article_content(content: str) -> str:
    """
    Convenience function to extract just the article content
    Handles both new and legacy formats
    Returns the article/output content directly
    
    Also handles incomplete tags (e.g., only <article> without </article>)
    """
    _, article = parse_write_output(content)
    
    if article is None:
        return content
    
    if '<article>' in article.lower() or '</article>' in article.lower():
        cleaned_content = re.sub(r'<(article|think|analysis)>\s*', '', article, flags=re.IGNORECASE)
        cleaned_content = re.sub(r'\s*</(article|think|analysis)>', '', cleaned_content, flags=re.IGNORECASE)
        return cleaned_content.strip() if cleaned_content.strip() else article
    
    return article


def extract_thinking_content(content: str) -> Optional[str]:
    """
    Convenience function to extract just the thinking content
    Returns None if not in new format or no thinking found
    """
    thinking, _ = parse_write_output(content)
    return thinking
