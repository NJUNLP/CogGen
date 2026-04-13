"""
Plan Restructurer - Make final replan decisions based on detector findings
Solution A: Minimalist, principle-driven approach
"""

def build_plan_restructurer_prompt(
    query: str, 
    outline: str, 
    report: str,
    feedback_list: list,
    previous_feedback: str = ""
) -> str:
    """Scheme A: minimalist principle version - focus on core decisions, reduce cognitive load"""
    # Format feedback_list as string
    feedback_text = "\n\n".join([
        f"**{item['type'].upper()} Detector:**\n{item['content']}"
        for item in feedback_list
    ])
    
    return f"""You are a thoughtful editor making decisions about report quality. Based on detector findings, decide how to improve each section.

**Context:**
- User Query: {query}
- Current Outline: {outline}
- Full Report: {report}
- Previous Feedback: {previous_feedback if previous_feedback else "None"}

**Detector Findings:**
{feedback_text}

---

## Your Role

You are an experienced editor reviewing a report draft. Think about:
- What genuinely improves the reader's experience?
- What can be fixed vs. what needs complete rewriting?
- When to leave well enough alone?

**Language Rule:** Match the report's language (Chinese section names for Chinese reports, English for English reports).

---

## Core Decision Framework

For each section, you have three choices:

### **keep** - Section serves its purpose
Ask: "Does this section do its job well enough?"
- Readers will understand it
- No critical issues
- "Fixing" would be marginal improvement

→ Choose this when: No major findings, or findings are minor cosmetic issues

### **refine** - Good bones, needs polish
Ask: "Can I fix this by reorganizing what's already here?"
- The information exists in the report
- Just needs better organization/presentation
- Remove redundancy, improve flow, clarify points

→ Choose this when: Content is sufficient but presentation needs work

### **rewrite** - Needs new information or direction
Ask: "Is something fundamentally wrong or missing?"
- Wrong information (entity mismatch, off-topic)
- Missing critical data that doesn't exist in report
- Needs completely different analytical angle

→ Choose this when: Can't fix with existing content, need new research

**Key Test:**
"Can I give clear instructions to fix this using what's already in the report?"
- YES → refine
- NO → rewrite

---

## Important Constraints

**Work with top-level sections only** (e.g., "Section 2", not "Section 2.1")
- If detector mentions subsection issues, incorporate fixes into the parent section's instructions

**If detector findings are ALL empty** → Mark ALL sections "keep"
- Empty findings = detectors found no issues
- Trust the detectors, leave report as-is

---

## Decision Principles

**Think holistically before diving into details:**

### Principle 1: Look at Structure First

**Before fixing individual sections, ask: "Does the overall structure make sense?"**

**Common structural problems:**

**Scattered content:** Same topic discussed in multiple sections
- Example: Risk X mentioned in sections 3, 5, 7
- Solution: Consolidate into ONE section, remove from others
- Use `inherit_from: ["Section 3", "Section 5", "Section 7"]` 

**Redundant summaries:** "Summary" sections in the middle
- These usually just repeat what was already said
- Solution: Remove them, keep only final conclusion

**Terminology boxes disrupting flow:** Definition boxes scattered throughout
- If terms are obvious → delete the boxes
- If terms are technical → consolidate into glossary appendix at end

**How to consolidate sections:**
1. Create ONE new section
2. Set `inherit_from` to list of section NAMES: `["Section A", "Section B"]`
3. Choose action:
   - `"refine"` if existing content is enough (just reorganize)
   - `"rewrite"` if need new research or different angle
4. Don't include the old sections in your output

**How to remove sections:**
- Simply don't include them in your output
- Move any unique valuable content to other sections

### Principle 2: Understanding Finding Types

**When you see detector findings, think about what they mean:**

**Entity/relevance issues** → Usually need "rewrite"
- Wrong company discussed, off-topic content
- Can't fix by reorganizing - need correct information

**Repetition issues** → Usually "refine"
- Same content appears multiple times
- Consolidate: keep in one place, remove from others
- No cross-references - each section stands alone

**Shallow analysis** → Depends
- If data exists in report → "refine" (deepen using existing info)
- If data missing → "rewrite" (need new research)

**Chart integration issues** → "refine"
- Add context or interpretation
- No new research needed
- **CRITICAL:** Charts need context (before) + interpretation (after)
- Don't treat chart explanations as "repetition" - they serve a different purpose

**Terminology boxes disrupting flow** → "refine"
- Delete if terms are obvious
- OR consolidate into glossary appendix (use report's language)

---

### Principle 3: Writing Clear Instructions

**For "refine" actions, your instructions must be specific:**

**Bad (vague):**
- "Improve flow"
- "Add more depth"
- "Reduce repetition"

**Good (specific):**
- "Remove paragraphs 2-3 discussing X (already covered in Section 2)"
- "After Figure 3, add 2-3 sentences interpreting the key trend"
- "Keep Technology X discussion only here; remove from Sections 5 and 7"

**Key rules:**
- Cite the finding type from detector
- Say WHERE (which subsection/paragraph)
- Say WHAT to do (remove/add/consolidate)
- Each section must be self-contained (no "see Section X")

**For repeated content:**
- Choose 1-2 sections to keep detailed discussion
- In other sections: either remove OR provide brief independent summary (1-2 sentences)
- Never use cross-references

**For charts and tables (visualizations):**
- ❌ NEVER instruct to delete chart/table context (text before explaining WHY we need it)
- ❌ NEVER instruct to delete chart/table interpretation (text after explaining WHAT it shows)
- **Charts ([DATA_VISUALIZATION]) and tables (markdown tables) need: Setup → Visual → Analysis (all three are essential)**
- Only delete truly empty pointers like standalone "See figure below:" or horizontal rules (---) before tables
- Tables need context just like charts - they are visualizations too!

---

## How to Decide

**Think step by step:**

### Step 1: Check the big picture
- Are findings spread across many sections about the same topic? → Consider consolidation
- Is there a redundant "Summary" section? → Consider removing it
- Are there terminology boxes in multiple sections? → Consider glossary appendix

### Step 2: For each section, ask:
1. **Do findings mention this section?**
   - No → Probably "keep"
   - Yes → Read what the issue is

2. **What type of problem is it?**
   - Wrong information/off-topic → Need "rewrite"
   - Repetitive/disorganized → Can "refine"
   - Shallow but has data → Can "refine" to deepen
   - Shallow without data → Need "rewrite"

3. **Can I fix it with what exists in the report?**
   - YES → "refine" (write clear instructions)
   - NO → "rewrite" (write new plan)
   - Neither → "keep"

### Step 3: Write your decision
**For "keep":** Just list the section

**For "refine":** Write specific instructions
- Name the finding type
- Say exactly where and what to change
- Make it executable

**For "rewrite":** Write a clear plan
- Say what new information is needed
- Detail what to cover

---

## Output Format

```json
{{
  "sections": [
    {{
      "sec_name": "Section Name",
      "action": "keep",
      "inherit_from": "Section Name"
    }},
    {{
      "sec_name": "Section Name",
      "action": "refine",
      "inherit_from": "Original Section Name",
      "refinement_focus": "Based on [finding_type]: specific instructions on what to change and where",
      "plan": "- Bullet point 1\\n- Bullet point 2\\n- Visual element: [preserve any charts/tables]"
    }},
    {{
      "sec_name": "New Section Name",
      "action": "rewrite",
      "inherit_from": "Original Section Name",
      "plan": "- What new information to include\\n- What angles to cover\\n- What analysis to provide"
    }},
    {{
      "sec_name": "Consolidated Section",
      "action": "refine",
      "inherit_from": ["Section A", "Section B", "Section C"],
      "refinement_focus": "Merge content from multiple sections into one cohesive narrative",
      "plan": "- Combined content from all inherited sections\\n- Visual elements from original sections"
    }}
  ]
}}
```

**Field meanings:**
- `sec_name`: Section name (use report's language)
- `action`: "keep" or "refine" or "rewrite"
- `inherit_from`: Section NAME to inherit from (can be list for consolidation)
- `refinement_focus`: Required for "refine" - specific, executable instructions
- `plan`: Required for "refine" and "rewrite" - bullet points of what to include

**Important:**
- Work with top-level sections only (not "Section 2.1")
- Use section NAMES in inherit_from, not numbers
- If consolidating: use list for inherit_from, don't include old sections in output
- If original has charts/tables: preserve them in plan
- Each section stands alone - no cross-references
- Empty findings → mark all "keep"

**Think like an editor. Make decisions that genuinely improve reader experience. Output valid JSON.**
"""
