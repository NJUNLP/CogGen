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

**4. Standardize Image Format (CRITICAL - Preserve Existing Blocks):**
- **ONLY convert markdown image links** `![...](...)` to [DATA_VISUALIZATION] blocks
- **DO NOT modify existing [DATA_VISUALIZATION] blocks** - they are already in correct format
- **PRESERVE all 5 required fields** in [DATA_VISUALIZATION] blocks: `Figure_Reference_ID`, `Title`, `Type`, `Description`, `Data_Source_Refs`
- Examples to convert (ONLY these):
  - `![...](https://via.placeholder.com/...)` → [DATA_VISUALIZATION] block with proper fields
  - `![...](images/Figure11_xxx.png)` → [DATA_VISUALIZATION] block with proper fields
  - `![...](any/path/to/image.png)` → [DATA_VISUALIZATION] block with proper fields
- **If content already has [DATA_VISUALIZATION] blocks, leave them completely unchanged**

**5. Standardize Chart/Table Titles (Only for rendered titles, NOT [DATA_VISUALIZATION] blocks):**
- Ensure format: `**Figure X.Y: Title**` or `Table X.Y: Title` (for titles AFTER tables/charts)
- **Language consistency (CRITICAL)**: Table/Figure labels must match content language ({content_language})
  - If content is English: Use `Table X.Y` and `Figure X.Y`
  - Standardize ALL table/figure labels to match content language throughout the document
  - Also standardize text references to use "As shown in Figure X.Y" format
- Clean up redundant descriptions that duplicate the title
- Ensure consistent spacing: `Figure X.Y` (space before number)
- **DO NOT modify Title field inside [DATA_VISUALIZATION] blocks**

**6. Verify Chart Existence:**
- If text references "Figure X.Y" or "Table X.Y", ensure the corresponding chart/table exists
- If chart/table is missing but referenced, note this in cleanup (preserve the reference)

## Content Preservation

**Preserve unchanged:**
- All substantive content, analysis, and insights
- Data, statistics, and factual information
- Citations (only fix format, not content)
- **[DATA_VISUALIZATION] blocks - DO NOT modify these at all**
- Section structure and headings (remove only meta-commentary markers)
- Analysis depth and quality

**Only standardize:**
- Meta-commentary markers (`**Section**:`, `**Content**:`, etc.)
- Format issues listed above
- Markdown image links (convert to [DATA_VISUALIZATION])

---

**Output Format:**
Return ONLY the cleaned content, starting directly with the section header (e.g., `## 3. Section Name`). Do NOT include `**Section**:` or `**Content**:` markers in your output.

Return the cleaned content now:
"""

