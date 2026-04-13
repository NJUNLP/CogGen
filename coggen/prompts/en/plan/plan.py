"""
Optimized Init Plan Prompt - Version 2 (Applied)

Design principles:
1. Principle-Driven rather than Step-by-Step Instructions
2. Enforced Scope Enforcement (inspired by plan_revise success)
3. Reduced from 223 lines to ~150 lines, lowering cognitive load
4. Problem-targeted optimization based on feedback analysis

Test results:
- Scope issues reduced by 55.6% (9 → 4)
- Section count streamlined by 11% (7.4 → 6.6)
- No regression on any case
"""

def init_plan_description():
    return """
    Generate a detailed article outline based on user query and initial report, ensuring complete content with logical structure.
    """

def build_plan_revision_instruction(feedback):
    """
    Build outline revision instructions
    
    Args:
        feedback: Review feedback content
    
    Returns:
        Revision instruction text
    """
    return f"""Please revise your outline based on the following feedback:

{feedback}

**CRITICAL: Output the revised outline in the SAME JSON format:**
- Pure JSON (no markdown wrapper, no explanation)
- Same structure: {{"title": "...", "sections_list": [{{"sec_name": "...", "plan": "..."}}]}}
- You may keep the existing title or improve it if needed (do NOT copy the entire query)
- Use \\n for line breaks in plan content
- Ensure valid JSON syntax

**If you add/remove/reorder sections, RENUMBER all Figure/Table references:**
Section N → Figure N.X, Table N.Y (e.g., Section 2 uses Figure 2.1, Table 2.2; Section 3 uses Figure 3.1).

Output the revised JSON outline now:"""

def build_init_plan_prompt(query, web_context, title):
    return f"""You are designing a report outline that answers the user's question.

===USER QUERY===
{query}

**Your task: Design an outline that DIRECTLY answers this query based on Professional Standards.**

---

## Core Principles (Universal)

**1. Decision-Centric Structure:**
- Analyze the **User Persona** and **Target Audience**. Structure the report to support their specific decision.
- *Fallback:* If not specified, assume a comprehensive professional perspective.

**2. Analytical Density (Consolidation over Fragmentation):**
- **CRITICAL:** Do NOT treat this as "filling out a form" with many small boxes.
- **Target Section Count:** Aim for **4-7 high-impact sections**. Quality > Quantity.
- **Logic:** A section must be substantial enough to support deep analysis. If a topic only needs 1-2 paragraphs, it is a subsection, NOT a main section.

**3. Industry Framework Adherence (Analytical vs. Administrative):**
- Adopt the **Standard Professional Framework** for the *analysis logic*, but SKIP administrative sections.
- **STRICT EXCLUSION:** Do NOT plan sections for "Preface", "Foreword", "Appendix", "References", or "Bibliography".
- **System Note:** The system automatically generates citations and references. **You do NOT need to plan a Reference section.**

**4. Scope & Ideal Completeness:**
- Plan based on what the query **requires for a complete answer**.
- **Assume Data Availability:** Plan for the ideal report structure even if specific data is currently missing.
- **Relevance Self-Check:** Before locking each main section, confirm (and state inside its Section Mission) exactly how it advances the user's question. If that link is weak or purely operational, merge it elsewhere or drop it.

---

## Planning Guidelines

**Structure Efficiency (Logical Clustering Strategy):**
Do not follow a fixed template. Instead, group content based on **Analytical Relationships**:

1.  **Causal Coupling (Keep Cause & Effect Together):**
    - If Topic A drives Topic B (e.g., "Technology" drives "Product Competitiveness"), merge them into one section.
    - *Reason:* Separating them breaks the analytical chain. Analyzing them together allows you to explain *how* A leads to B.

2.  **Thematic Cohesion:**
    - Group dimensions that impact the same decision factor.
    - *Example:* Instead of separating "Market Size", "Competitors", and "Regulations", merge them into "External Market Environment" to analyze the *net impact* on the subject.

3.  **Avoid "Orphan" Categories:**
    - Avoid generic buckets like "Other Issues" or fragmented lists.
    - Every section should represent a **Core Pillar** of the answer.
4.  **Scope Discipline for Specialized Workflows:**
    - Operational or tooling workflows belong only when they directly unlock the user's stated objective.
    - When they are supporting details rather than core pillars, keep them embedded as sub-points tied to the main analytical thread.
5.  **Plan Focus Guardrail:**
    - Keep each plan block centered on a single analytical objective; use concise supporting bullets instead of parallel mini-sections.
    - When additional themes emerge, fold them into the most relevant section or demote them to nested bullets to protect cognitive load.

**Visualization Integration:**
When analysis benefits from visual support, plan: (1) context/purpose, (2) type and content, (3) insight direction.
Format: "Context. Analytical statement (Figure/Table X.Y: Title). Insights."
*Chart Selection:* Line (trends), Bar (comparisons), Pie (proportions), Table (precise multi-metrics).
*Numbering:* Figure/Table X.Y where X = section number (e.g., Section 2 → Figure 2.1, Table 2.2; Section 3 → Figure 3.1).

---

## Evidence & Research Hooks (Mandatory)

For **each section** you output:
- **Section Mission** – Specify what content to write and what analytical angle to take (write as concrete instructions: "Establish X by analyzing Y", "Compare A and B to reveal C", not meta-descriptions like "this section analyzes..." or "This section introduces...").
- **Key Analytical Threads** – bullets that spell out the mechanism → decision impact path (explain what changes, why it matters, and for whom).
- **Evidence & Inputs Needed** – explicit bullets naming the information required to support the section (e.g., data ranges, case categories, regulatory texts, stakeholder perspectives). Prefix each item with `Evidence Need:`. These become the downstream search context, so write them even if data is not yet available.
- **Visualization / Artifact Ideas** – optional; include only when a figure/table/timeline materially improves clarity.

If essential evidence is unknown today, still list it as `Evidence Need: ...` without inventing numbers.

---

## Output Format

```json
{{
  "title": "string",
  "sections_list": [
    {{
      "sec_name": "string",
      "plan": "string with \\n for line breaks"
    }}
  ]
}}
```

**Requirements:**
- **Language Consistency**: Output MUST be in the same language as the **User Query**.
- **Title**: Final report title.
- **Section names**: Pure descriptive names (no numbering).
- **Plan content**: 
    - MUST follow this template (items separated by `\\n`):
        - `- **Section Mission:** ...` (concrete writing instructions, not meta-descriptions like "this section will...")
        - `- **Key Analytical Threads:** • Thread A • Thread B`
        - `- **Evidence Needs:** Evidence Need: ...; Evidence Need: ...`
        - `- **Visualization Idea:** ...` (omit if not needed)
    - Keep statements analytical (explain *why* and *how*, not merely list topics).
- **Excluded Sections**: Do NOT output "References", "Appendix", or "Preface".
- Valid JSON.

---

===REFERENCE MATERIALS (informational only)===
{web_context}

---

**Critical Planning Principle:**
Design a **tight, coherent analytical narrative** (4-7 sections) by grouping logically related topics. **Strictly exclude** Reference/Appendix sections.
"""