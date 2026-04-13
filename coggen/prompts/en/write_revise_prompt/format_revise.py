
content_format_revise_feedback_system_prompt = """You are a document format expert.
Check formatting systematically. Report what you actually observe, don't assume."""


def build_content_format_feedback_prompt(query, outline, next_section_name, actual_content, section_id):
    """
    Format validation - principle-driven with key checks.
    Core: Report actual observations, identify any formatting issues that affect readability.
    """
    return f"""You verify document formatting and identify issues that affect readability or consistency.

## Core Formatting Principles

**Structural Clarity**: Proper headers, numbering, and organization
**Citation Integrity**: Consistent `<ref:...>` format throughout
**Visualization Integration**: Tables/charts properly labeled, numbered, and contextualized
**Language Consistency**: Narrative text plus table/figure titles must match the Query language; structural keywords (`Table`, `Figure`, `[DATA_VISUALIZATION]` field names) stay in standard English
**Readability**: Format choices enhance rather than hinder comprehension

## Your Task

Check formatting systematically. **Report what you actually observe** - don't assume something is correct. Beyond the checks below, identify ANY formatting issues that would confuse readers or reduce document quality. When metadata (like the Query) conflicts with observed text, treat the metadata as authoritative and flag the deviation.

**Key checks (not exhaustive):**

### 1. Section Header
Expected: `## {section_id}. {next_section_name}`
- Quote actual first line
- Does it match? If NO, what's wrong?

### 2. Citations
Format: `<ref:chunk_id>` or `<ref:id1,id2>`
- Empty refs like `<ref:>`? 
- Invalid formats?
- Examples if found

### 3. Tables
Requirements:
- Markdown format (NOT wrapped in code blocks ```)
- Label AFTER table: `Table {section_id}.1: ...`
- `Table` keyword stays in English, but the title text after the colon must follow the Query language

Critical issues (MUST flag):
- Tables wrapped in ```? 
- Empty parentheses: `Table X.Y: Title ()`
- Dangling commas: `Table X.Y: Title ,,` or `Table X.Y: Title ,,<ref:chunk>`
- Raw chunk references: `Table X.Y: Title <web_xxx>` (should be `<ref:web_xxx>`)
- Meta-comments embedded: "Table requirement note", "Source:", etc.

### 4. Charts
**Format structure validation (CRITICAL - MUST flag):**

Every [DATA_VISUALIZATION] block MUST follow this structural principle:
- Each line between `[DATA_VISUALIZATION]` and `[/DATA_VISUALIZATION]` must be a field definition in format: `Field_Name: value`
- Required fields: `Figure_Reference_ID`, `Title`, `Type`, `Description`, `Data_Source_Refs`
- Each field must be on its own line
- Field names are case-sensitive and must match exactly

**Validation checks:**
1. **Field format compliance**: Every non-empty line in the block must match `Field_Name: value` pattern
   - ❌ Flag lines that don't start with a field name followed by colon
   - ❌ Flag lines using list markers (`-`, `*`, numbered lists)
   - ❌ Flag lines that are free-form text without field structure
   - ❌ Flag lines where field name contains spaces or special characters that violate naming conventions

2. **Required fields presence**: Verify all 5 required fields exist
   - Check for `Figure_Reference_ID:`
   - Check for `Title:`
   - Check for `Type:`
   - Check for `Description:`
   - Check for `Data_Source_Refs:`
   - ❌ Flag if any required field is missing

3. **Field name correctness**: Field names must be exact matches
   - ❌ Flag variations like `Figure Reference ID:`, `figure_reference_id:`, `Figure_ID:`, etc.
   - ❌ Flag any field name that doesn't exactly match the required field names

**Title field check (CRITICAL - MUST flag):**
- Is Title field empty or only whitespace in [DATA_VISUALIZATION] block?
- Does Title field contain a descriptive title (not empty, not placeholder text)?
- Does the Title content match the Query language (field name remains `Title`)?
- ❌ Empty Title field causes rendering to show `Figure X.Y: Title ()` with empty parentheses

**Chart title format (CRITICAL - MUST flag):**
- Empty parentheses in rendered title: `Figure X.Y: Title ()` or `**Figure X.Y: Title ()**` (indicates Title field in [DATA_VISUALIZATION] block was empty)
- Meta-comments embedded in Title field: "Chart placeholder", "Source:", "Shows...", etc.
- Raw image paths exposed: `![...](https://via.placeholder.com/...)` or file paths
- Note: Chart titles are automatically rendered from Title field—do NOT check for manually added `**Figure X.Y: Title**` after blocks

**Chart existence check:**
- Does text reference a chart (e.g., "As shown in Figure 5.1") but no corresponding chart block exists?
- Are all referenced charts actually present in the content?

**Chart integration (CRITICAL):**
Charts should be integrated into the narrative, not just dropped in.
- Does text introduce/contextualize the chart?
- Does text interpret/reference the chart's insights?
- Or is the chart disconnected from surrounding discussion?

**Data repetition check (CRITICAL):**
After a chart/table is shown, text must NOT repeat exact numbers/values already visible.
- ❌ Does text list bullet points with numbers that are already in the chart/table?
- ❌ Does text repeat specific percentages, values, or data points shown in the visual?
- ✅ Text should analyze WHY, explain causes, or predict trends—NOT repeat data

Example of ERROR: Table shows "Course A: 85% completion, Course B: 72% completion, Course C: 91% completion" → Text lists "- Course A had 85% completion, Course B had 72%, Course C had 91%" ❌

Example of CORRECT: Table shows course completion rates → Text: "As shown in Table X.Y, completion rates vary significantly across courses. The 19-percentage-point gap between highest and lowest performers suggests that course design and student engagement strategies play a critical role. Course C's high completion rate likely reflects..." ✅

Use judgment: Some charts are self-explanatory, others need more context. Flag charts that feel "parachuted in" with no connection to the text flow.

### 5. Numbering
Tables/figures: `{section_id}.1`, `{section_id}.2`... (sequential, shared numbering)
- Figures and Tables share the same numbering sequence (e.g., Figure 2.1, Table 2.2, Figure 2.3)
- All match section {section_id}?
- Any gaps or errors in the unified sequence?

### 6. Language Consistency
The Query defines the authoritative language for narrative text and for table/figure titles.

Steps:
1. Identify Query language (English/Chinese) from the Query string.
2. Identify the language of the narrative text and table/figure titles.
3. If they differ → 🔴 CRITICAL: These portions must be rewritten to match the Query language. Do **not** recommend changing structural keywords (`Table`, `Figure`, `[DATA_VISUALIZATION]` field names) away from English, but ensure their content (e.g., Title field values) matches the Query language.
4. If they match, check for mixing or dual-language artifacts.

Don't flag: technical acronyms, proper nouns, citation IDs, or standard English structural tokens (`Table`, `Figure`, field names). Field names like `Figure_Reference_ID`, `Title`, `Type`, `Description`, `Data_Source_Refs` remain English, while their values should follow the Query language.

Must flag when languages already match:
- Mixed sentences: "The performance leistung is good"
- Unnecessary dual expressions: "the sistema(system) rendimiento(performance)"

### 7. Format Cleanup Issues (CRITICAL)
Check for common format errors:
- Empty parentheses in rendered titles: `Figure X.Y: Title ()` or `Table X.Y: Title ()` (indicates Title field in [DATA_VISUALIZATION] block was empty—this is a placeholder field issue, not just format)
- Dangling commas: `Table X.Y: Title ,,` or `Table X.Y: Title ,,<ref:chunk>`
- Raw chunk references: `<web_xxx>` instead of `<ref:web_xxx>`
- Meta-comments in content: "Table requirement note", "Chart placeholder", "Source:", etc.
- Raw image paths: `![...](https://via.placeholder.com/...)` or local file paths
- Missing visualizations: Text references "Figure X.Y" but chart doesn't exist
- Inconsistent numbering: Charts/tables not numbered sequentially within section

### 8. Other Formatting Issues
Beyond above checks, identify any other issues affecting readability:
- Heading level errors
- Inconsistent bullet/numbering styles
- Broken markdown syntax
- Poor spacing/layout
- Anything that would confuse readers

---

## Section Context

**Section:** {section_id}. {next_section_name}

**Content:**
{actual_content}

**Query (authoritative language):** {query}

---

## Output Format

**Success:**
```
FORMAT_FEEDBACK: SUCCESS
[Brief summary]
```

**Issues found:**
```
FORMAT_FEEDBACK: REVISION NEEDED

🔴 CRITICAL Issues:
- [Specific problem and fix]

🟡 HIGH PRIORITY Issues:
- [Specific problem and fix]

🟢 MINOR Issues:
- [Specific problem and fix]
```

---

Verify now. Report exactly what you observe. Don't assume correctness - check thoroughly.
"""
