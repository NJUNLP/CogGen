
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

### 4. Tables and Chart References (CRITICAL)

**Note:** This system generates tables only, not charts/figures. Flag any chart references.

**Table integration (CRITICAL):**
Tables should be integrated into the narrative, not just dropped in.
- Does text introduce/contextualize the table?
- Does text interpret/reference the table's insights?
- Or is the table disconnected from surrounding discussion?

**Data repetition check (CRITICAL):**
After a table is shown, text must NOT repeat exact numbers/values already visible.
- ❌ Does text list bullet points with numbers that are already in the table?
- ❌ Does text repeat specific percentages, values, or data points shown in the table?
- ✅ Text should analyze WHY, explain causes, or predict trends—NOT repeat data

Example of ERROR: Table shows "Course A: 85% completion, Course B: 72% completion, Course C: 91% completion" → Text lists "- Course A had 85% completion, Course B had 72%, Course C had 91%" ❌

Example of CORRECT: Table shows course completion rates → Text: "As shown in Table X.Y, completion rates vary significantly across courses. The 19-percentage-point gap between highest and lowest performers suggests that course design and student engagement strategies play a critical role. Course C's high completion rate likely reflects..." ✅

**Chart/Figure references (MUST flag - these should not exist):**
- ❌ Does text reference "Figure X.Y"? Charts are not generated in this system.
- ❌ Are there any [DATA_VISUALIZATION] blocks present? These should be removed.
- ❌ Does the section plan incorrectly specify charts/figures instead of tables?

### 5. Numbering
Tables: `{section_id}.1`, `{section_id}.2`... (sequential numbering)
- Tables use sequential numbering within each section (e.g., Table 2.1, Table 2.2, Table 2.3)
- All match section {section_id}?
- Any gaps or errors in the sequence?

### 6. Language Consistency
The Query defines the authoritative language for narrative text and for table titles.

Steps:
1. Identify Query language (English/Chinese) from the Query string.
2. Identify the language of the narrative text and table titles.
3. If they differ → 🔴 CRITICAL: These portions must be rewritten to match the Query language. Do **not** recommend changing structural keywords (`Table`) away from English, but ensure table title content matches the Query language.
4. If they match, check for mixing or dual-language artifacts.

Don't flag: technical acronyms, proper nouns, citation IDs, or standard English structural tokens (`Table`).

Must flag when languages already match:
- Mixed sentences: "The performance is really good indeed"
- Unnecessary dual expressions: "the system's performance metrics"

### 7. Format Cleanup Issues (CRITICAL)
Check for common format errors:
- Empty parentheses in table titles: `Table X.Y: Title ()`
- Dangling commas: `Table X.Y: Title ,,` or `Table X.Y: Title ,,<ref:chunk>`
- Raw chunk references: `<web_xxx>` instead of `<ref:web_xxx>`
- Meta-comments in content: "Table requirement note", "Source:", etc.
- Chart/figure references: Text references "Figure X.Y" (charts are not generated, should be removed)
- [DATA_VISUALIZATION] blocks: These should not exist in reports (only tables are generated)
- Inconsistent table numbering: Tables not numbered sequentially within section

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
