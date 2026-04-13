"""
Content Cleanup Prompt
Format cleanup and meta-commentary removal while preserving all substantive content
"""

def build_content_cleanup_prompt(section_name: str, section_content: str, query_language: str = None) -> str:
    """
    Generate prompt for cleaning up format issues and removing meta-commentary
    
    Args:
        section_name: Section identifier for context
        section_content: Raw section content
        
    Returns:
        Prompt for LLM to clean up the content
    """
    # Determine content language from query_language or infer from content
    content_language = query_language or ("Chinese" if any(ord(c) > 127 for c in section_content[:500]) else "English")
    
    return f"""Clean up format issues in this content while preserving all substantive content unchanged.

**Section to clean**: {section_name}
**Content language**: {content_language}

**Content to clean**:
{section_content}

---

## Format Cleanup Tasks

**1. Remove Meta-Commentary (CRITICAL):**
Remove ALL meta-commentary markers and self-referential statements, including:
- `**Section**: ...` and `**Content**:` markers at the beginning
- "Table requirement note"
- "Chart placeholder"
- "Source:" (when not part of citation)
- "Shows..." (when redundant with title)
- Any author self-commentary about structure or writing process

**2. Clean Up Dangling References:**
- `Table X.Y: Title ,,` → `Table X.Y: Title`
- `Table X.Y: Title ,,<ref:chunk>` → `Table X.Y: Title<ref:chunk>`
- Clean up double commas before citations

**3. Fix Raw Chunk References:**
- `<web_xxx>` → `<ref:web_xxx>` (if valid reference) or clean up if not needed
- Ensure all references use proper `<ref:chunk_id>` format

**4. Remove Image/Chart Links (CRITICAL):**
- **Remove all markdown image links** `![...](...)` from the content
- **Remove any chart placeholder references** that may have been mistakenly generated
- Examples to remove:
  - `![...](https://via.placeholder.com/...)` → Remove completely
  - `![...](images/Figure11_xxx.png)` → Remove completely
  - `![...](any/path/to/image.png)` → Remove completely
- **Note:** This system only generates tables, not charts or images

**5. Standardize Table Titles:**
- Ensure format: `Table X.Y: Title` (for titles AFTER tables)
- **Language consistency (CRITICAL)**: Table labels must match content language ({content_language})
  - If content is English: Use `Table X.Y` (NOT other formats)
  - Standardize ALL table labels to match content language throughout the document
  - Also standardize text references to use "As shown in Table X.Y" format (if English)
- Clean up redundant descriptions that duplicate the title
- Ensure consistent spacing: `Table X.Y` (space before number)

**6. Verify Table Existence:**
- If text references "Table X.Y", ensure the corresponding table exists
- If table is missing but referenced, note this in cleanup (preserve the reference)
- Remove any references to "Figure X.Y" as charts are not generated in this system

## Content Preservation

**Preserve unchanged:**
- All substantive content, analysis, and insights
- Data, statistics, and factual information
- Citations (only fix format, not content)
- Tables (standard Markdown format)
- Section structure and headings (remove only meta-commentary markers)
- Analysis depth and quality

**Only standardize:**
- Meta-commentary markers (`**Section**:`, `**Content**:`, etc.)
- Format issues listed above
- Remove markdown image links and chart references completely

---

**Output Format:**
Return ONLY the cleaned content, starting directly with the section header (e.g., `## 3. Section Name`). Do NOT include `**Section**:` or `**Content**:` markers in your output.

Return the cleaned content now:
"""

