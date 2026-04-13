"""
Content Cleanup Utilities
Clean meta-commentary and self-referential statements from section content
"""

from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts.en.write.content_cleanup import build_content_cleanup_prompt


async def cleanup_section_meta_commentary(
    section_name: str,
    section_content: str
) -> str:
    """
    Remove meta-commentary and self-referential statements from section content (async version)
    
    Args:
        section_name: Section identifier for context
        section_content: Raw section content
        
    Returns:
        Cleaned section content
    """
    if not section_content or not section_content.strip():
        return section_content
    
    prompt = build_content_cleanup_prompt(section_name, section_content)
    
    try:
        client = get_llm_client()
        messages = [{"role": "user", "content": prompt}]
        cleaned = await client.generate_completion_async(
            messages,
            model=REASONING_MODEL
        )
        
        if cleaned and cleaned.strip():
            original_length = len(section_content)
            cleaned_length = len(cleaned)
            # If cleaned length is shortened by more than 50%, return original content
            if cleaned_length < original_length * 0.5:
                print(f"⚠️ Cleanup shortened content by >50% for {section_name}, using original")
                return section_content
            else:
                print(f"🧹 Cleaned meta-commentary for section: {section_name}")
                return cleaned
        else:
            print(f"⚠️ Cleanup returned empty for {section_name}, using original")
            return section_content
            
    except Exception as e:
        print(f"⚠️ Cleanup failed for {section_name}: {e}")
        return section_content  # Fallback to original content on error
