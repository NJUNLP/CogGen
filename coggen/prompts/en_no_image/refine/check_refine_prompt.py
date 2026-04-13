"""
Check Refine Quality Prompt - Comparative evaluation based on 5C writing principles
"""

def build_check_refine_prompt(
    query: str,
    original_report: str,
    refined_report: str,
    outline_with_focus: str = None
) -> str:
    """
    Build prompt for checking refined report quality using comparative evaluation.
    
    Strategy: Compare original vs refined report from reader's perspective.
    Pass criteria: Quality improved or maintained (no degradation).
    
    Args:
        query: User's original query
        original_report: Original report before refinement
        refined_report: Report after refinement
        outline_with_focus: Section plans with refinement focus (used to check for missing visualizations)
    
    Returns:
        Prompt string for LLM evaluation
    """
    
    outline_section = ""
    if outline_with_focus:
        outline_section = f"""
**Section Plans (for reference - check if planned visualizations are present):**
{outline_with_focus}
    """
    
    return f"""You are a strict quality gatekeeper evaluating a report revision.

**User Query:**
{query}

**Original Version:**
{original_report}

**Revised Version:**
{refined_report}
{outline_section}

---

## Your Task: Strict Quality Gate

Ensure NO quality degradation occurs. Answer: **"Did ANYTHING get worse?"**

As a demanding reader, check if:
- Important information was lost
- Specific details became vague
- Explanations became less clear
- **Understanding depth decreased:** Content that explained WHY/HOW/WHAT IT MEANS was replaced with simple fact-listing
- Evidence or citations disappeared
- **Visualizations specified in section plans are missing** (if plan says "Table X.Y" or "Figure X.Y" but report doesn't have it → FAIL)

**Standard: Pass only if ALL parts improved or maintained quality AND all planned visualizations are present.**

---

## What Makes a Good Revision?

**✅ ACCEPTABLE (Pass):**
- Improved: Clearer, better organized, easier to understand
- Maintained: Same level of detail, specificity, and evidence
- Less repetitive WITHOUT losing key information
- Facts and numbers stay consistent with citations preserved

**❌ UNACCEPTABLE (Fail) - Any of these means REJECTION:**
- **Vagueness:** Specific data → vague words ("increased 35%" → "improved significantly")
- **Lost information:** Detailed explanation → brief mention; concrete examples removed
- **Lost citations:** Facts kept but their source tags (<ref:...>) removed
- **Lost understanding depth:** Content that explained WHY/HOW/WHAT IT MEANS was replaced with simple fact-listing. Example: Original explained "CUDA was a pivotal mechanism that democratized GPU parallelism, triggering a cascade effect: X → Y → Z" but revision just says "CUDA was introduced. These innovations led to market growth" → FAIL (lost understanding of HOW and WHY)
- **Lost context/depth:** Thorough analysis → oversimplified summary
- **Inconsistency:** Contradicting numbers or facts between sections
- **Missing planned visualizations:** Section plan specifies "Table X.Y" or "Figure X.Y" but report doesn't have it

---

## How to Decide

**Read both versions naturally, then ask yourself:**

1. **Understanding Depth:** Which version helps me understand WHY and HOW, not just WHAT?
   - Does the revised version still explain **why** things happened or matter?
   - Does it still explain **how** mechanisms work or what they enable?
   - Does it still explain **what it means** or what the implications are?
   - If the original explained causal relationships ("X led to Y because..."), does the revision still do that, or did it become just a list of facts?
   - **Key question:** After reading the revision, do I understand the "why" and "how" as well as I did from the original?

2. **Completeness:** Is everything I need still there?
   - Are key facts missing?
   - Did evidence disappear?
   - Are numbers still consistent?
   - **CRITICAL:** If section plans specify visualizations (Table X.Y, Figure X.Y), are they present in the revised version? If plan says "Table 1.1" but report has no Table 1.1 → FAIL

3. **Readability:** Which is easier to read?
   - Less repetition?
   - Better organized?
   - Still has substance (not just facts, but understanding)?

**Critical thinking for Synthesis sections:**

If this is a Synthesis section, ask:
- Did the original explain HOW facts connect (causal chains, mechanisms)?
- Does the revision still do that, or did it become just a re-listing of facts?
- Example: If original said "NVIDIA's ascent is best understood as a tightly-woven causal chain... The chain operates as follows: X → Y → Z" but revision just lists "GeForce 256 was launched, Pascal was launched, CUDA was introduced" → This is a FAIL (lost understanding of relationships)

**Final judgment:**
"Did ANYTHING get worse? Did I lose understanding of WHY/HOW/WHAT IT MEANS? If yes → FAIL. If everything improved or maintained → PASS."

---

## Output Format

Provide your evaluation as JSON:

```json
{{
  "what_improved": "Brief description of what got better (if anything). Examples: less repetition, clearer organization, better flow",
  "what_stayed_same": "Brief description of what remained at similar quality",
  "what_got_worse": "Specific description of any quality degradation. Be concrete: quote examples, cite sections, explain WHY it's worse. Leave empty if nothing got worse.",
  "overall_pass": true or false,
  "summary": "1-2 sentence overall assessment",
  "feedback": "If overall_pass is false, what needs to be fixed? Be specific."
}}
```

**Decision rule:**
- `overall_pass = true` ONLY if `what_got_worse` is empty
- `overall_pass = false` if ANY degradation exists

**Key principles:**
- Be specific when describing problems (quote examples, cite sections)
- Focus on reader impact, not rule compliance
- Trust your judgment as a thoughtful reader

**Examples:**

❌ **FAIL - Lost specificity:**
"Section 3 became vague: Original stated 'Response time decreased from 450ms to 280ms (38% improvement)' but revision changed to 'performance improved noticeably' - lost all metrics."

❌ **FAIL - Lost understanding depth:**
"Section 5.1 lost analytical depth: Original explained 'NVIDIA's ascent is best understood as a tightly-woven causal chain... The chain operates as follows: hardware innovation → platform democratization → enterprise adoption' but revision just lists facts: 'GeForce 256 was launched, Pascal was launched, CUDA was introduced' - lost all understanding of HOW and WHY these innovations connected."

❌ **FAIL - Lost citations:**
"Section 4 removed <ref:12>, <ref:15> tags from key claims about efficacy rates, making the scientific findings unverifiable."

✅ **PASS - Only improvements:**
Leave `what_got_worse` empty: "Reorganized sections for better flow, removed repetitive transitions, preserved all data, citations, and analytical depth (causal chains and mechanism explanations)."

**Now evaluate both versions and output your JSON:**
"""
