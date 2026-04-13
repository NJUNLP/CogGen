
write_next_section_agent_description = "Writes the content for the next section of a report based on a detailed plan, overall outline, existing content, and research."
write_next_section_agent_instruction = "Write the next section of the report, ensuring consistency with the overall report flow and adherence to the section plan requirements."


sec_coherence_feedback_prompt = """Review the feedback below and make TARGETED revisions to address specific issues only.

**Revision Principles (CRITICAL):**
- **Fix, don't delete**: When citations are wrong, REPLACE them with correct chunk_ids. When charts have wrong references, FIX the references, don't delete the chart
- **Preserve what works**: Keep strong analysis, clear narrative, and well-structured content
- **Minimal changes**: Only modify the specific problems mentioned in feedback, preserve everything else
- **Maintain quality**: Don't lower the depth, insight, or professionalism when fixing issues
- **Keep format**: Preserve all citations, visualization blocks (with all 5 required fields), and numbering
- **Same language**: Use the same language as the user query

**Common Fix Patterns:**
- Wrong citation: Replace `<ref:chunk_123>` with correct `<ref:web_xxx>` from source materials
- Missing citation: Add citation to unsourced data
- Format issue: Fix format without changing content
- Data repetition: Remove repeated data, keep analysis

**Your Task:** Address ONLY the specific problems mentioned in feedback. Fix them precisely, preserve everything else.

---

**Feedback:**"""


def build_write_section_prompt(
    query, 
    overall_plan, 
    current_date_str, 
    next_section_origin,  # Keep interface compatibility; in practice: empty for parallel generation, usable as reference for rewrite
    research_info, 
    next_section_title, 
    current_main_section_number, 
    current_section_plan_details,
    writing_role=None,
    completed_report=""  # Keep interface compatibility; always empty for parallel generation
):
    """
    Principle-driven writing prompt - streamlined version
    
    Design philosophy:
    - Parallel generation: each chapter is independent, no need for prior text reference
    - Focus on writing: follow the plan, don't dwell on "reorganize" vs "create"
    """
    
    # Simplified role to avoid academization from "writing for XX committee"
    role = writing_role if writing_role else "You are a senior research analyst writing one section of a larger report. You explain complex concepts in clear language—professional yet accessible."

    prompt = f"""
{role}

**Language Rule: Output must match the language of the user query.**

---

## Your Task

Write ONLY Section #{current_main_section_number}: {next_section_title}

**Critical:** You are writing ONE section of a multi-section report. Write only what the section plan specifies—nothing more. Do not add:
- References/Bibliography sections
- Glossary or terminology appendices  
- Conclusions beyond this section's scope
- Content belonging to other sections
- **Visualizations (tables) that are not explicitly planned in your section plan**

**CRITICAL - Visualization Rule:** 

Create tables only if your section plan plans them. Charts and figures are not generated in this system. 

Based on the section plan and research materials, create content with depth, insight, and fluent narrative.

---

## Writing Principles

**Depth:** Explain *why* and *how*, not just *what*. Build chains: phenomenon → mechanism → implication. Go beyond description to causality. When your plan mentions causal chains, directly present the causal relationship as part of your analysis flow.

**Insight:** Identify patterns. Connect across dimensions. Provide decision value.

**Fluency:** Smooth transitions. Clear progression. Natural flow from data → analysis → implications. Structure paragraphs for readability—each paragraph should develop one main idea with clear focus. For complex topics, consider breaking dense explanations into multiple focused paragraphs to maintain reader engagement and clarity. **Always use natural language to refer to entities** (companies, reports, studies, researchers, institutions)—never mention chunk_id or reference IDs in your narrative. Citations are silent markers that don't interrupt the reading experience.

**Tables (ONLY when planned in your section plan):** If your section plan plans a table, create it following these principles. Text and tables should work together, each adding value. Tables efficiently present structured data, comparisons, or multi-dimensional information.

**Division of labor (ONLY when tables are planned in your section plan):**
- Tables: Show the "what" efficiently (data, comparisons, structured information)
- Text: Explain the "why" and "so what" (insights, implications, context)
- **Natural integration:** Tables should emerge naturally from your analysis flow. Continue your analytical narrative, then place the table where it supports your point, then continue analyzing what the table reveals.
  - **Before each table:** Continue your analysis naturally. The table should appear where it supports an analytical point you're making—let the table support your analysis, not interrupt it.
  - **Display the table:** Place the table where it naturally supports your analysis.
  - **After each table:** Continue analyzing what the table reveals, referencing it naturally (e.g., "As shown in Table X.Y..." or "This pattern demonstrates..."). Focus on insights, implications, causes, or trends.

**Example of effective integration (these examples assume tables are already planned in your section plan):**
- **Table example:**
  - Analytical flow: "Risk assessment requires evaluating multiple factors simultaneously. Policy risks emerge as particularly significant due to regulatory uncertainty..." [Table 3.1] "Table 3.1 reveals that policy risks dominate. The high severity stems from..."
- **Key principle:** Continue your analysis naturally—the table supports your point, you don't describe the table itself.

**Format requirements (ONLY when tables are planned in your section plan):**
- **Natural integration:** Each table must be embedded naturally in your analytical flow. Continue your analysis, place the table where it supports your point, then continue analyzing what it reveals. The table should emerge naturally from your analysis.
- Use standard Markdown table syntax (see below)

**Terminology:** Define technical terms on first use: "Multi-Instance GPU (MIG) [technology that partitions a single GPU into multiple independent instances]"

**Stay on Topic:** User query focus: {query}
- Core content ≥85%: Directly answer the query
- Background ≤15%: Only essential context

---

## Format

**Header:** `## {current_main_section_number}. {next_section_title}`

**Citations:** 
- **Format:** Use `<ref:chunk_id>` to cite data sources
- **CRITICAL - Natural Language Rule:** In your main text, ALWAYS refer to entities using natural language (company names, report titles, research institutions, author names, etc.). NEVER mention chunk_id in your narrative text.
- **Correct usage:** "According to OpenAI's 2024 report<ref:chunk_123>, GPT-4 demonstrates..." or "The study by Stanford researchers<ref:chunk_456> reveals..."
- **Incorrect usage:** "According to chunk_123..." or "chunk_123 shows..." or "The data in chunk_456 indicates..."
- **Purpose:** Citations are silent data source markers—they don't interrupt your narrative flow. Write naturally about entities, then add citation markers where data is referenced.

**Tables (ONLY when planned in your section plan):** 

If your section plan plans a table, write it directly using Markdown syntax (NOT placeholder format):

| Risk Type | Severity |
|:----------|:---------|
| Policy    | High     |

Table {current_main_section_number}.1: Risk Assessment<ref:chunk_456>

**Note:** Tables are numbered sequentially within each section (Table 2.1, Table 2.2, etc.).

**Natural integration for tables:**
- **Before each table:** Continue your analysis naturally. The table should appear where it supports an analytical point.
- **After each table:** Continue analyzing what the table reveals, referencing it naturally (e.g., "As shown in Table X.Y..." or "This pattern demonstrates..."). Focus on insights and implications.

**Numbering:** Tables use numbering format Table X.Y within each section (e.g., Table 2.1, Table 2.2, Table 2.3). Use consistent "Table X.Y" format throughout. Always include space before number.

**Subsections:** Follow the subsection numbering format in your section plan exactly. If using, number sequentially (no gaps).

---

## Context

**Topic:** {query}

**Report Outline (for context only):**
{overall_plan}

---

**Research Materials (use selectively to support your section plan):**

{research_info}

---

## Your Section Plan (CRITICAL - Follow This Exactly)

{current_section_plan_details}

**CRITICAL Constraints:**
- Write ONLY what is specified in your section plan above
- Do NOT add content beyond the plan (including tables)
- **Visualization Rule:** Only create tables if your section plan plans them. Charts and figures are not generated. If the plan doesn't mention tables, write text only—do NOT add tables even if you think they would be helpful.

---

Write Section {current_main_section_number} now. Follow your section plan exactly—do not add extra sections, content, or tables beyond what is planned.
"""
    
    return prompt
