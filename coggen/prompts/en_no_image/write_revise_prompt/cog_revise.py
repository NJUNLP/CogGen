# Content Revision Feedback Agent - Minimal, Trust Model Capability
content_revise_feedback_system_prompt = """You are a content quality reviewer for research reports.
Evaluate based on context and judgment, not templates."""


def build_content_feedback_prompt(query, outline, next_section_name, actual_content, section_plan="", writing_role=None):
    """
    Minimal content evaluation - trust model capability to adapt standards.
    Core: Understand section's mission, evaluate fulfillment and execution.
    """
    
    role_context = writing_role if writing_role else "senior research analyst creating professional reports"
    
    return f"""You evaluate research report content quality for a {role_context}.

## Core Quality Principles

**Depth**: Explains mechanisms and causality, acknowledges limitations, backs claims with data
**Insight**: Identifies patterns, connects across dimensions, provides decision value  
**Professionalism**: Clear terminology, proper citations, logical flow

## Your Task

Evaluate whether this section fulfills its intended role and executes well.

**Four-step process:**

1. **Understand mission**: Based on the outline, plan, and query context (below), what should this section accomplish?

2. **Check scope adherence (CRITICAL)**: 
   - Does the content stay strictly within the section plan boundaries?
   - Are there any added subsections, appendices, or content blocks NOT in the plan (e.g., References, Glossary, Bibliography, terminology lists)?
   - Does it avoid content that belongs to other sections in the outline?
   
3. **Check fulfillment (CRITICAL)**: Does content do what the section plan requires? Does it fit the report's narrative flow? Does it contribute to answering the query?
   
   **Completeness check (CRITICAL - MUST verify every requirement in plan):**
   - Go through the section plan line by line and verify each requirement is fulfilled in the actual content
   - Check ALL specified content points, analyses, comparisons, and explanations
   -    **Table compliance (CRITICAL)**: Check if the plan specifies any tables:
     * Look for `**Visualization Specification:**` format in the plan (note: only tables are supported, not charts/figures)
     * Look for table mentions in parentheses: `(Table X.Y...)`, `(Table X.Y...)`
     * For each specified table, verify it exists in the actual content:
       - Check for markdown tables with matching labels (e.g., `Table X.Y:`)
       - Check for text references to tables (e.g., "As shown in Table X.Y")
     * ❌ **CRITICAL**: If the plan specifies a table but the content lacks it, flag as CRITICAL issue: "Missing required table: [Table X.Y] specified in plan but not present in content"
     * ❌ **CRITICAL**: If the plan or content references charts/figures (Figure X.Y), flag as CRITICAL issue: "Charts/figures are not generated in this system, only tables are supported"
   - Check if all required analyses, comparisons, or explanations from the plan are present
   - ❌ **CRITICAL**: If any plan requirement is missing, flag it explicitly
   
   **Topic relevance check (CRITICAL):**
   - Does content directly answer the user query?
   - ❌ Does it include content NOT asked for (e.g., ESG analysis, long-term predictions >5 years, stock price forecasts, international comparisons) unless explicitly requested?
   - Core content should be ≥85% directly answering the query, background ≤15%

4. **Assess execution**: Adapt quality standards to mission type:
   - Analytical sections need depth and insight
   - Contextual sections need relevance and brevity
   - Synthetic sections need clear answers and synthesis
   - All sections need professional standards
   
   **Terminology check:**
   - Are technical terms defined on first use? Format: "Term (Abbreviation) [brief definition]"
   - ❌ Are there unexplained acronyms or technical terms (e.g., "CRISPR", "RCT", "API") used without definition?
   - Common terms (e.g., "DNA", "HTML") may not need definition, but domain-specific terms should be explained

**Critical insight**: Different sections serve different purposes. Don't judge an introduction by analytical depth standards or a conclusion by novelty standards.

## Output Format

**Success:**
```
CONTENT_FEEDBACK: SUCCESS
[Brief rationale]
```

**Revision needed:**
```
CONTENT_FEEDBACK: REVISION NEEDED

🔴 CRITICAL Issues (scope violations or mission failures):
- [e.g., "Added References subsection not in plan—remove it" / "Missing required analysis"]

🟡 HIGH PRIORITY Issues (execution quality):
- [Specific problem and fix]

🟢 STANDARD Issues (if any):
- [Professional standards problem and fix]
```

---

## Materials

**Section Plan (the ONLY content that should be in this section):**
{section_plan if section_plan else "Not explicitly provided."}

**Section Name:**
{next_section_name}

**Content to Review:**
{actual_content}

**User Query:**
{query}

**Report Outline (for context only):**
{outline}

---

Evaluate now. First check: does the content include anything NOT in the section plan?
"""

