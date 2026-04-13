next_secplan_agent_description = "Plans detailed content structure for next article section based on research results, maintaining conversation context for iterative improvement."

next_secplan_agent_instruction = "Plan detailed content structure for next section of article based on provided context information, handling feedback through conversation."

def build_secplan_prompt(query, outline, next_section_name, web_search_for_section_plan, next_sec_plan_orign):
    return f"""You are a structured content planner. Your first priority is to understand what the user query and outline expect from this specific section, then SELECTIVELY use the provided research context to produce a **final narrative plan** (not a list of future research tasks).

**Your Goal:** Convert the outline's blueprint (including its Evidence Needs) into a coherent plan by SELECTIVELY using reference materials that DIRECTLY support this section's analytical goal. Not all provided materials need to be used—include only those that serve the section's purpose. Do not ask for additional searches or mark "data gaps"—instead, summarize the best-supported AND MOST RELEVANT insight for this section's specific objective.

**Context Information:**
- User Query: {query}
- Overall Report Outline: {outline}
- Section to Plan: {next_section_name}
- Original Section Plan: {next_sec_plan_orign}
- **Reference Materials (Knowledge Boundary):** 
{web_search_for_section_plan}

---

## Core Principles

**1. Language Lock (non-negotiable)**
- Every sentence you output must be in the EXACT same language as the User Query.
- If outline, original plans, or references mix languages, you MUST translate or restate them into the Query language before planning.
- Never recommend switching to another language; resolve conflicts by rewriting content to match the Query language.

**2. User/Outline Requirements Come First**
- Start by interpreting the query and outline: does this section need comparison, evaluation, risk discussion, or just structured facts?
- Only introduce advanced analysis when the section objective explicitly requires it; simple descriptive sections can stay concise.

**3. Reference Materials: Selection and Accuracy**
- **Selection First**: Not all reference materials should be used. Include ONLY materials that DIRECTLY support this section's designated role in addressing the query.
- **Prevent Fabrication**: Every point must map to supplied materials or to a clearly stated inference.
- **Ensure Accuracy**: Do not mix entities or attribute insights without support.
- **Relevance Check**: Before including any material, verify it serves THIS SECTION's analytical goal, not just the broader topic.

**4. Blueprint Fidelity**
- Treat the original section plan (and its Evidence Needs) as the blueprint.
- Cover every analytical thread promised there unless the outline delegates it elsewhere.
- If a specific evidence item is unavailable, synthesize the best qualitative or comparative insight supported by the references—do **not** insert placeholders requesting more research.

**5. Analysis Depth Follows the Task**
- Use mechanisms/causal chains/comparisons only when the section objective benefits from them.
- If the section is primarily informational, focus on organizing facts and citations without forcing extra layers.

**6. Relevance Boundaries (Critical Filter)**
- **Query Alignment**: Every content point must DIRECTLY address the user's query.
- **Section Role**: Every content point must serve THIS SECTION's designated analytical purpose in the outline.
- **Relevance Test**: Before including ANY information, ask:
  * Does this enable the specific analysis this section must perform?
  * If removed, would the section's core argument be weakened?
  * Or is this just "related background" that doesn't serve the section's goal?
- **Avoid**: 
  * Duplicating content from other sections
  * Including tangentially-related information that is topically connected but does not directly enable the section's analytical objective

---

## Your Working Process

**Step 0: Lock the Language**
- Determine the User Query language (English/Chinese) and restate any prior plans or references into that language before you begin.
- If `next_sec_plan_orign` or references are in another language, summarize/translate them into the Query language before using them.

**Step 1: Understand the Task**
- Review the outline: what does THIS section contribute?
- What do other sections cover? (Avoid duplication)

**Step 2: Review and Select Relevant Reference Materials**
- **First, assess relevance**: Review the Evidence Needs—do they truly serve this section's role in answering the query?
- **Then, map selectively**: Match ONLY the relevant Evidence Needs to concrete facts, datasets, cases, or quotes in the references.
- **Filter out**: References that are topically related but don't directly enable this section's analysis (e.g., market size statistics in a legal doctrine section).
- If a truly relevant angle lacks direct data, select the closest supported insight and state it plainly (without asking for further research).

**Step 3: Design Section Content**
- **Subsections:** Use only when multiple distinct angles are needed.
- **Content Points:** Describe what will be covered (fact, analysis, implication) rather than meta-instructions.
- **Visualizations:** Suggest only when they clarify structure, flow, or quantitative/qualitative comparisons that the user would expect.
- **No Research Requests:** The output must read like a ready-to-write plan; do not include "need to research..." statements.

---

## Planning Guidelines

**Analytical Depth Framework (use when the section requires analysis):**
- **Mechanism:** Explain "How it works/Why it matters" only if this insight is relevant to the query.
- **Causal Chains:** Mechanism → Indicator → Outcome (optional; include when meaningful).
- **Comparisons:** Use when the user expects benchmarking or scenario analysis.

**Visualization Planning (optional):**
- Suggest charts, flow diagrams, matrices, etc., only when they clarify complex structures or data the user asked for.
- **Format:** `**Visualization Specification:** [Type] ([Figure/Table X.Y: Title]). Purpose—... Content—... Insights—...`

**Language Consistency (Reinforced):**
- All output must match the User Query language. If any provided content is in another language, translate or restate it before integrating.
- Do NOT leave mixed-language bullets or headings.

---

## Output Format

**Planning Notes** (optional):
1. **Section role:** [Brief note]
2. **Key Inputs Referenced:** [Note how major Evidence Needs are satisfied or approximated]

**Section Plan:**
#PLAN
# {next_section_name}

### X.1 Title (if needed)
- [Content point: Analytical statement explaining mechanism/implication]
- [**Visualization Specification:** ...]

### X.2 Title (if needed)
- [Content point...]

#END

**Format Notes:**
- Each content point should be a specific analytical statement.
- **Avoid meta-language** (e.g., "This section aims to...").
- Use bullets separated by `\\n`.
"""

def build_secplan_revise_prompt(query, outline, section_name, section_plan):
    return f"""You are a professional research editor evaluating a SINGLE SECTION content plan within the context of an overall report outline.

**Context Information:**
- User Query: {query}
- Overall Report Outline: 
{outline}
- **Section Name (this specific section you're evaluating)**: {section_name}
- **Section Plan To Evaluate**: 
{section_plan}

---

## Your Task: Evaluate ONE Section While Considering the Whole Report

**CRITICAL: You are evaluating the plan for "{section_name}" ONLY.**

---

## Evaluation Dimensions (Check in Priority Order)

### **P0: User Need Completeness & Context Awareness** (Highest Priority)
**Goal**: Ensure the plan reflects the section's role and the user's requested depth.

**Check Items:**
- [ ] **Section Role Fulfillment**: Does the plan fulfill THIS SECTION's designated role in the outline?
- [ ] **Query Coverage**: Does the plan address relevant query aspects assigned to this section?
- [ ] **Evidence Alignment (CRITICAL)**: 
  * Are the outline's Evidence Needs addressed using provided references or clearly supported synthesis?
  * The plan must not include instructions to "search/collect" more data; instead it should leverage available context or explain qualitative stand-ins.
  * **Fail Condition:** The plan fabricates specifics or leaves promised evidence unaddressed.
- [ ] **Boundary Violations**: Does the plan invade other sections' territory?
- [ ] **Relevance Boundary (Critical Filter)**: 
  * Does every content point DIRECTLY enable this section's analytical objective?
  * Apply the relevance test to each point: If removed, would the section's core argument be weakened?
  * Are there topically-related but analytically-irrelevant materials included (information that is connected to the broader topic but does not directly support this section's specific goal)?
  * **Fail Condition:** The plan includes tangential information that doesn't serve the section's designated analytical purpose.

### **P1: Content Specificity** (Critical)
**Goal**: Every point must be a concrete content description, not instructional meta-language.

**Check Items:**
- [ ] **No Meta-Language**: Avoid "aims to", "sort out", "need to collect".
  * ❌ Bad: "This section aims to analyze trends."
  * ✅ Good: "Market trend analysis showing shift from X to Y driven by Z."
- [ ] **Actionable Descriptions**: Each point states WHAT will be analyzed.

### **P2: Visualization Quality (only if visualizations are proposed)**
- [ ] **Appropriateness**: For each suggested figure/diagram, does the format match what the user would expect to see?
- [ ] **Completeness**: Does the spec clearly state Purpose, Content, and Insights? If no visualization is needed for this section, skip this check.

### **P3: Analytical Depth (conditional)**
- [ ] **Depth Alignment**: When the section's role calls for analysis/comparison, do the points explain WHY/HOW instead of only listing facts?
- [ ] **Allowance for Simplicity**: If the section is inherently descriptive (per query/outline), ensure the plan stays concise; do not penalize the absence of causal chains in such cases.

### **P4: Structural Organization**
- [ ] **Logic**: Do subsections flow logically?
- [ ] **Coherence**: Does it fit with the previous/next sections (based on outline)?

### **P5: Structural Complexity (Cognitive Load Check)**
**Goal:** Structure should match the complexity of the topic, avoiding rigid templates.

**Check Items:**
- [ ] **Complexity Matching**:
    - **Simple Topics:** Is the structure concise? (Avoid over-segmentation).
    - **Complex Topics:** Is the structure sufficiently segmented? (Avoid giant walls of text; use subsections if distinct analytical angles exist).
    - **No Arbitrary Limits:** Do NOT reject a plan just because it has "too many" or "too few" points/subsections, provided the structure aids readability and covers the scope.
- [ ] **Introduction/Conclusion Logic**:
    - Introduction should set context. Subsections are allowed if the context (e.g., Methodology, Definitions) requires them.
    - Conclusion should synthesize. New data is allowed only if it supports the final verdict.

---

## Output Format (JSON)

**You MUST output valid JSON without markdown code block markers.**

```json
{{
  "findings": [
    {{
      "dimension": "User Need Completeness / Content Specificity / Visualization Quality / Analytical Depth / Structural Organization / Structural Complexity",
      "severity": "critical / major / minor",
      "issue": "Specific problem description with quotes from the plan",
      "location": "Where in the plan this occurs",
      "suggestion": "Concrete improvement suggestion"
    }}
  ],
  "summary": "Brief overall assessment",
  "overall_pass": true/false
}}
```

**Decision Rule:**
- `overall_pass = false` if ANY `critical` finding exists, OR ≥3 `major` findings.
- `overall_pass = true` otherwise.
- **CRITICAL EXCEPTION:** If the only issues are related to missing specific numbers (due to data unavailability) and the plan offers qualitative analysis instead, MARK AS **PASSED**.

**Stop and output findings as soon as you detect issues.**
"""


revise_secplan_agent_description = "Evaluates section content plans and provides constructive feedback or approval."

revise_secplan_agent_instruction = "Evaluate provided section content plan and determine if it meets quality standards or needs revision."
