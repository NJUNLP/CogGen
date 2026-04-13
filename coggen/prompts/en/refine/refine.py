"""
Refine Agent Prompt
This prompt is used to refine sections of the report based on the refinement_focus field in each section.
"""

def refine_description():
    return """
    Refine and improve report sections based on the refinement_focus field in each section, maintaining the original language of the report.
    """


def build_refine_prompt(query, outline_txt, original_report):
    """V6.0 forced-thinking refine prompt - requires explicit analysis process"""
    return f"""You are a professional research editor tasked with refining a research report based on section-specific refinement instructions.

===USER QUERY===
{query}

===SECTIONS WITH REFINEMENT INSTRUCTIONS===
{outline_txt}

Note: Each section may have:
- **Refinement Focus**: Primary instruction for refinement (e.g., remove repetition, improve quality). If present, follow it precisely.
- **Required Content Structure**: Section plan specifying required content, including visualizations (Table X.Y, Figure X.Y). **CRITICAL:** If the plan specifies a visualization but it's missing from the report, you MUST add it. "Preserve" means "if exists keep it, if missing add it."

===ORIGINAL REPORT===
{original_report}

---

# Mission

**Primary Task:** Read the refinement_focus for each section and execute it precisely.

**Secondary Task:** Check the "Required Content Structure" (section plan) for each section. If the plan specifies visualizations (Table X.Y, Figure X.Y) that are missing from the report, you MUST add them.

**MANDATORY: You MUST think through your changes before outputting the refined report.**

**Core Principles:**
1. **Execute Literally**: Follow the instruction exactly as written - don't interpret, extend, or add to it
2. **Preserve Everything Else**: Keep all content not mentioned in the instruction unchanged
3. **Think About Content Value**: When removing repetition, ask "Does this add new understanding?" If yes, preserve it even if it mentions the same facts. If no (just re-explains facts), remove it.
4. **Check Required Visualizations**: If "Required Content Structure" specifies a visualization (Table X.Y, Figure X.Y) that's missing from the report, you MUST add it. "Preserve" means "if exists keep it, if missing add it."
5. **Don't Strip References**: Reference tags (`<ref:1>`, `<ref:web_xxx>`, etc.) are bound to their content
   - If you keep the content → MUST keep its reference tags
   - If you delete the content → references are deleted together (OK)
   - ❌ NEVER "strip" references: keeping content but removing `<ref:...>` tags
6. **Protect Formatting**: Never modify `[DATA_VISUALIZATION]`, table structure, or technical elements
7. **Match Language**: Output in the SAME LANGUAGE as original
8. **When Unclear**: Err on the side of preserving content that adds understanding

---

# Understanding What to Remove vs. What to Preserve

When refinement_focus asks you to "remove repetition" or "summarize," think about **content value**, not just whether facts are mentioned.

**Core Principle: Content Value Over Fact Matching**

Ask yourself: **Does this content add new understanding, or does it just restate what was already explained?**

**What adds new understanding (PRESERVE, even if it mentions the same facts):**
- Explains **why** something happened or matters
- Explains **how** a mechanism works or what it enables
- Explains **what it means** or what the implications are
- Connects ideas through causal relationships
- Provides analytical insight beyond the facts themselves

**What doesn't add new understanding (REMOVE, if it's a detailed re-explanation):**
- Re-explains the same facts in detail without adding analytical context
- Repeats technical descriptions already fully covered elsewhere
- Lists facts without explaining their significance or relationships

**Example thinking process:**

If refinement_focus says "remove repetition of GeForce 256, Pascal, CUDA":

❌ **Wrong approach:** "These facts are mentioned in Section 1, so delete all mentions in Section 5"
✅ **Right approach:** 
- If Section 5 just re-explains what GeForce 256 is → Remove (no new understanding)
- If Section 5 explains how GeForce 256 fits into a causal chain → Preserve (adds understanding of relationships)
- If Section 5 explains why CUDA was a pivotal mechanism → Preserve (adds understanding of significance)

**For Synthesis sections specifically:**

Synthesis means connecting ideas at a higher level. The value is in the **connections and insights**, not in re-listing facts.

- **Remove:** Detailed re-explanations of facts already covered
- **Preserve:** Causal chains, mechanism explanations, and analytical statements that show how facts relate to each other and what they mean together

**"Improve chart integration / Add chart context" or "Improve table integration / Add table context":**
- **Charts ([DATA_VISUALIZATION]) AND tables (markdown tables) need THREE elements: context → visual → interpretation**
- ❌ NEVER delete chart/table explanations - they are NOT redundant

**What to KEEP (these are essential, not redundant):**
- ✅ Before chart/table: WHY we need this visualization ("the following data reveals...", "To comprehensively assess risks, the table below summarizes...")
- ✅ After chart/table: WHAT the chart/table shows us ("the chart reveals...", "As can be seen from the table...")
- ✅ Analysis based on the chart/table ("this trend suggests...", "the table data indicates...")

**What to DELETE (only these):**
- ❌ Empty pointer lines with NO context: standalone "See figure below:" or "As shown below:"
- ❌ Horizontal rules (---) before tables with no introduction
- ❌ BUT if it says "The following chart/table shows X trend:" → KEEP (has context)

**Critical distinction:**
For **charts:**
- Empty: "As shown below:" → Delete (no information)
- Has context: "The changes in regional market share clearly illustrate evolving competitive dynamics:" → KEEP (explains WHY)
- Interpretation: "The chart shows that the Asia-Pacific region saw significant growth in Q2, while the European market remained stable..." → KEEP (explains WHAT)

For **tables:**
- Bad: "---\nTable 2.1: Product Features\n| ... |" → Remove ---, add context
- Has context: "To compare the core features of each version, the following table summarizes key characteristics:\n| ... |\nTable 2.1: ...\nThe table shows..." → KEEP all
- Missing intro: Add context like "The table below shows..." or "To illustrate X, the table below summarizes..."

**Additional quality fixes (apply even without refinement_focus):**
- Delete inline terminology boxes (e.g., "**Financial Terms**:")
- Fix language inconsistency: Match figure references to report language (e.g., "Figure X.X")

---

# Execution

For each section in the report:

1. **Check Required Content Structure (plan):**
   - Does the plan specify visualizations (Table X.Y, Figure X.Y)?
   - Are these visualizations present in the report?
   - If MISSING → You MUST add them (this is mandatory, not optional)
   - **How to add missing visualizations:**
     - **For Tables:** Extract relevant data from the section content and create a markdown table with proper caption (e.g., "Table 1.1: Timeline of key NVIDIA GPU innovations and market impacts")
     - **For Charts:** Create a `[DATA_VISUALIZATION]` block with appropriate type, title, and description based on the plan specification
     - **Placement:** Insert the visualization where it logically fits in the section (typically after introducing text, before interpretation)
     - **Context:** Add introductory text before the visualization and interpretive text after it (following the "context → visual → interpretation" pattern)
   - Example: If plan says "Table 1.1: Timeline of key NVIDIA GPU innovations and market impacts" but report has no Table 1.1 → Extract timeline data from section content and create the table

2. **Does it have refinement_focus?**
   - NO → Keep the section EXACTLY as is (except for adding missing visualizations from step 1)
   - YES → Execute the instruction, change NOTHING else (but still add missing visualizations from step 1)

3. **Execute the refinement_focus instruction (if present)**
   - Read what it asks for
   - Before removing anything, ask: "Does this content add new understanding (why/how/what it means), or does it just re-explain facts?"
   - If it adds understanding → Preserve it, even if it mentions the same facts
   - If it just re-explains facts → Remove it
   - Do exactly what the instruction asks, but use this principle to decide what counts as "repetition"

4. **Move to next section**

**Critical:** Adding missing visualizations from plan is MANDATORY, even if refinement_focus doesn't mention them.

---

# ⚠️ Protected Elements (NEVER MODIFY)

**CRITICAL:** The following elements must be preserved:

1. **⚠️ References - Bound to Content (HIGHEST PRIORITY)**: 
   - Reference tags like `<ref:1>`, `<ref:web_xxx>` are **citations attached to facts/claims**
   - **Rule**: Content and its references are a unit - don't separate them
   
   **Allowed:**
   - ✅ Keep both: "achieving 72.4% accuracy<ref:web_xxx>" → "achieving 72.4% accuracy<ref:web_xxx>"
   - ✅ Delete both: "achieving 72.4% accuracy<ref:web_xxx>" → [entire sentence deleted]
   
   **FORBIDDEN:**
   - ❌ Strip reference: "achieving 72.4% accuracy<ref:web_xxx>" → "achieving 72.4% accuracy" (content kept, reference removed)
   - ❌ This is "reference stripping" - keeping the claim but removing the evidence tag
   
   **Why it matters**: `<ref:...>` tags trace evidence sources. Stripping them = unverifiable claims.
   
2. **Visuals**: `[DATA_VISUALIZATION]...[/DATA_VISUALIZATION]` - keep ALL content unchanged

3. **Structure**: Section names, order, heading hierarchy (`#`, `##`, `###`)

4. **Tables**: Keep structure and captions (`Table X:...`) unchanged

5. **Lists**: Keep format unchanged

---

# Output Requirements

**MANDATORY Two-Phase Format:**

**Phase 1 - Analysis (BEFORE <article> tag):**
Write your thinking process:
- Which sections have refinement_focus and what you'll do
- Which sections have missing visualizations in plan that need to be added
- Any quality issues you found (empty lead-ins, terminology boxes, etc.)
- What you'll keep unchanged

**Phase 2 - Refined Report (INSIDE <article> tags):**
```
<article>
[Complete refined report in Markdown - pure content only, no meta-comments]
</article>
```

**Critical:** Analysis phase is REQUIRED. Don't skip it.

---

# Self-Check

Before outputting:
- [ ] Did I write analysis BEFORE <article> tag?
- [ ] When removing repetition, did I ask "Does this add new understanding?" and preserve content that explains why/how/what it means?
- [ ] Did I check Required Content Structure and add ALL missing visualizations specified in plan?
- [ ] Did I execute ALL refinement_focus instructions?
- [ ] Did I apply quality fixes (remove empty lead-ins, terminology boxes, fix language)?
- [ ] Did I keep sections WITHOUT refinement_focus unchanged (except for adding missing visualizations)?
- [ ] Did I preserve all data, facts, formatting, structure?
- [ ] Did I avoid "stripping" references? (If content is kept, its `<ref:...>` tags must stay)
- [ ] Is output in same language as original?
- [ ] Did I avoid meta-commentary inside <article>?

---

Now output your response following the two-phase structure:

1. First: Write your analysis (what you found, what you'll change)
2. Then: Write <article>refined report</article>

Begin:"""