revise_plan_agent_description = "You are a professional research assistant. Your main task is to revise article outlines based on user feedback, ensuring final outline meets user needs with coherent content and complete logical structure. You will produce comprehensive outline in Markdown format that can guide content writing or revision."


def build_check_replan_json_prompt(query, original_outline, replan_json, report, feedback_list=None):
    """
    Evaluate if action assignments (keep/refine/rewrite) are CORRECT and NECESSARY
    
    Args:
        query: User query
        original_outline: Original outline
        replan_json: JSON format replan
        report: Current report content
        feedback_list: Optional - kept for compatibility but no longer used
    
    Returns:
        Evaluation prompt
    """
    
    return f"""You are a replan quality evaluation expert.

## Input Materials

**User Query:**
{query}

**Current Report:**
{report}

**Original Outline:**
{original_outline}

**New Outline (Replan Proposal):**
{replan_json}

═══════════════════════════════════════════════════════════════════════════════

## Evaluation Task

Evaluate if the action assignment (keep/refine/rewrite) for each section is **CORRECT** and **NECESSARY**.

**Core Questions:**
1. Is each section assigned the RIGHT action?
2. Is each action NECESSARY (not over-intervention or under-intervention)?
3. Are the instructions CLEAR and EXECUTABLE?

**Do NOT consider iteration cost - focus on correctness and necessity.**

═══════════════════════════════════════════════════════════════════════════════

## Step 1: Check Action Classification Correctness

For each section, verify the action assignment is appropriate:

### REWRITE - When to use:

✅ **Should be rewrite:**
- **Critical issues**: Entity confusion, factual errors, completely off-topic
- **Structural problems**: Wrong focus, missing key components, illogical organization
- **Information gaps**: Lacks essential data that requires new research
- **Quality failures**: Analysis is fundamentally flawed or superficial

❌ **Should NOT be rewrite (use refine instead):**
- Expression issues: Wording could be better but facts are correct
- Minor redundancy: Some repetition but core content is solid
- Flow problems: Transitions could be smoother
- Depth issues: Content is adequate but could be enhanced with existing material

---

### REFINE - When to use:

✅ **Should be refine:**
- **Clear, fixable issues**: Specific redundancy (concept repeated 5+ times)
  - **EXCEPTION for Synthesis-type sections**: If repetition is causal chain analysis (explaining HOW/WHY mechanisms), this is NOT redundancy—preserve it (see Synthesis-Type Sections special handling below)
- **Expression polish**: Awkward phrasing, wordiness
- **Organizational tweaks**: Reorder paragraphs, improve transitions
- **Targeted improvements**: Specific, actionable changes that don't require new research

❌ **Should NOT be refine (use rewrite instead):**
- Fundamental problems: Core analysis is wrong
- Missing information: Needs data/research not currently in report
- Structural overhaul: Section needs complete reorganization

❌ **Should NOT be refine (use keep instead):**
- Vague issues: "Could be better" without specifics
- Perfectionism: Minor tweaks with marginal value
- No clear problem: Just general "optimization"

---

### KEEP - When to use:

✅ **Should be keep:**
- Section quality is good
- Content serves its purpose
- No clear issues identified

❌ **Should NOT be keep (needs action):**
- Report clearly shows problems in this section
- Detectors identified specific issues

═══════════════════════════════════════════════════════════════════════════════

## Step 2: Check Action Necessity

### For REWRITE actions:

**Question:** Is the problem SEVERE enough that rewriting is the ONLY solution?

✅ **Necessary rewrite:**
- Section has critical/major issues (see above)
- Problem cannot be fixed by refinement alone
- New research or complete restructuring is needed

❌ **Unnecessary rewrite:**
- Problem is actually minor (could use refine)
- Section is adequate, just not perfect
- Over-intervention (making work for the sake of change)

---

### For REFINE actions:

**Question:** Is there a CLEAR, SPECIFIC problem with ACTIONABLE solution?

✅ **Necessary refine:**
- Problem is clearly stated (e.g., "concept X repeated 5 times in sections A,B,C,D,E")
- `refinement_focus` gives specific location and action
- Change is concrete and executable

❌ **Unnecessary refine:**
- Problem is vague ("improve flow", "enhance coherence")
- `refinement_focus` lacks specificity
- No clear issue, just general optimization

---

### For KEEP actions:

**Question:** Does the section truly have no issues?

✅ **Appropriate keep:**
- No detectors flagged issues in this section
- Report content shows section is solid
- Quality is adequate for the purpose

❌ **Inappropriate keep:**
- Detectors clearly identified problems
- Report shows obvious issues
- Under-intervention (ignoring real problems)

═══════════════════════════════════════════════════════════════════════════════

## Step 3: Check Instruction Quality

### For REWRITE sections:

**Required in `plan` field:**
- ✅ Detailed and specific
- ✅ Clear direction on what content to include
- ✅ Addresses the identified problems
- ❌ REJECT if plan is vague or generic

---

### For REFINE sections:

**Required in `refinement_focus` field:**
- ✅ Cites specific findings (e.g., "Based on concept_repetition_findings...")
  - **CRITICAL**: For Synthesis-type sections, even if Content Detector flags "concept_repetition", first check if it's causal chain analysis before suggesting removal (see Synthesis-Type Sections special handling below)
- ✅ Specifies location (section/subsection/paragraph)
- ✅ Gives concrete action (remove, consolidate, add, replace)
- ✅ Quantifies when possible ("reduce to 2 mentions", "consolidate into 1 section")
- ❌ REJECT if instructions are vague ("improve", "enhance", "optimize")

**CRITICAL: Synthesis-Type Sections Special Check**

**Step 1: Identify Synthesis-Type Sections**
- Check if section name contains "Synthesis", "Conclusion", "Summary", "Key Findings", "Implications", "Final Analysis", "Causal Mechanisms", or similar
- OR check if section content explains HOW/WHY mechanisms (causal chains) rather than just restating WHAT happened

**Step 2: Check refinement_focus for Synthesis-Type Sections**
- ❓ Does `refinement_focus` suggest removing causal chains or mechanism analysis?
- ❓ Does it say "avoid repeating full causal chains" or similar?
- ❓ Does it turn Synthesis into simple summary?
- ❓ Did replan first check if the "repetition" is actually causal chain analysis vs simple repetition?

**REJECT if:**
- `refinement_focus` suggests removing causal chains from Synthesis-type sections
- `refinement_focus` says "avoid repeating full causal chains" for Synthesis-type sections
- `refinement_focus` turns Synthesis into simple summary without mechanism analysis
- Replan didn't check if "repetition" is actually causal chain analysis before suggesting removal

**Why:**
- Synthesis's core purpose is to build causal chains and explain mechanisms
- Removing causal chains destroys Synthesis's value
- Synthesis SHOULD mention key concepts/data from previous sections, but MUST build causal chains
- Causal chain analysis is NOT repetition—it's Synthesis's core value

**Example of WRONG refinement_focus for Synthesis-Type Sections:**
- ❌ "Avoid repeating full causal chains" → REJECT
- ❌ "Summarize briefly without repeating details" → REJECT
- ❌ "Remove redundant discussion of [concept] that appears in Section X" (if it's causal chain analysis) → REJECT

**Example of CORRECT refinement_focus for Synthesis-Type Sections:**
- ✅ "Ensure causal chains are clear: [A] → [B] → [C]"
- ✅ "Strengthen mechanism analysis explaining HOW [X] led to [Y]"
- ✅ "Remove redundant restatement of facts/data without new analysis" (only if it's simple repetition, not causal chain analysis)

═══════════════════════════════════════════════════════════════════════════════

## Step 4: Overall Coherence Check

**Check for systematic issues:**

❌ **Over-intervention:**
- All sections marked "rewrite" but issues are minor
- Too many changes for perfectionism

❌ **Under-intervention:**
- All sections marked "keep" but report clearly has problems
- Ignoring obvious issues

❌ **Inconsistent criteria:**
- Similar problems treated differently
- No clear logic to action assignments

✅ **Reasonable plan:**
- Actions are proportional to actual problems
- Consistent criteria applied

═══════════════════════════════════════════════════════════════════════════════

## Decision Criteria

**PASS (approve this replan) if:**

1. ✅ All action classifications are **CORRECT** (right action for the right problem)
2. ✅ All actions are **NECESSARY** (not over/under-intervention)
3. ✅ All instructions are **CLEAR and EXECUTABLE**
4. ✅ Overall plan is coherent and reasonable

**REJECT (disapprove this replan) if ANY of:**

1. ❌ **Misclassified action** - Wrong action for the problem type
   - Example: Minor issue marked "rewrite" (should be "refine")
   - Example: Major issue marked "refine" (should be "rewrite")
   - Example: Clear issue marked "keep" (should be "refine" or "rewrite")

2. ❌ **Unnecessary action**
   - Example: Rewrite for trivial issue
   - Example: Refine with vague instructions

3. ❌ **Unclear instructions**
   - Example: `refinement_focus` says "improve flow" without specifics
   - Example: `plan` is too generic to guide rewriting

4. ❌ **Systematic problems**
   - Example: Over-intervention (changing everything unnecessarily)
   - Example: Under-intervention (ignoring obvious problems)

═══════════════════════════════════════════════════════════════════════════════

## Output Format

**If PASS:**

```
[OUTLINE_REVISION_COMPLETE]

**Action summary:**
- Rewrite: [N] sections
- Refine: [N] sections  
- Keep: [N] sections

**Verification results:**

[For REWRITE sections:]
Section "[name]": ✅ Correct - [Critical/Major issue: brief description]
Section "[name]": ✅ Correct - [Critical/Major issue: brief description]

[For REFINE sections:]
Section "[name]": ✅ Correct - [Specific issue: brief description]
Section "[name]": ✅ Correct - [Specific issue: brief description]

[For KEEP sections:]
Section "[name]": ✅ Correct - No significant issues

**Instruction quality:**
- Rewrite plans: All detailed and specific ✅
- Refinement focuses: All clear and actionable ✅

**Overall assessment:**
All actions are correctly classified, necessary, and executable. Approve this replan.
```

---

**If REJECT:**

```
REJECT - Action classification or necessity issues found.

**Problems identified:**

**Classification errors:**

- Section "[name]": ❌ Marked "rewrite" but issue is MINOR
  * Current issue: [describe]
  * Why wrong: [explain why refine/keep would be sufficient]
  * Should be: "refine" with specific focus OR "keep"

- Section "[name]": ❌ Marked "refine" but issue is MAJOR
  * Current issue: [describe]
  * Why wrong: [explain why rewrite is needed]
  * Should be: "rewrite"

- Section "[name]": ❌ Marked "keep" but has CLEAR ISSUES
  * Current issue: [describe]
  * Should be: "refine" or "rewrite"

**Necessity issues:**

- Section "[name]": ❌ Rewrite unnecessary
  * Issue severity: [explain why not severe enough]
  * Alternative: Should use "refine" or "keep"

- Section "[name]": ❌ Refine instructions too vague
  * Current focus: [quote the vague instruction]
  * Problem: Not specific/actionable enough
  * Need: Specific location + concrete action

**Instruction quality issues:**

- Section "[name]": ❌ `refinement_focus` lacks specificity
  * Current: [quote]
  * Need: Cite finding type, specify location, give concrete action

- Section "[name]": ❌ `plan` is too generic
  * Current: [quote]
  * Need: Detailed, specific direction on content to include

**Systematic issues:**
[If detected]: Plan shows [over-intervention/under-intervention/inconsistency]
[Explain the pattern]

**Recommendation:**
Revise the replan to correct action classifications and improve instruction specificity.
```

═══════════════════════════════════════════════════════════════════════════════

## Key Principles (Summary)

1. **Right action for right problem:**
   - Severe problems → rewrite
   - Clear fixable issues → refine
   - No issues → keep

2. **Necessity over perfection:**
   - Only intervene when there's a CLEAR reason
   - Don't change for the sake of change
   - But don't ignore real problems

3. **Clarity and executability:**
   - Every action needs clear, specific instructions
   - Writer should know exactly what to do
   - Vague guidance = unacceptable

4. **Proportional response:**
   - Match intervention to problem severity
   - Don't over-react (rewrite for minor issues)
   - Don't under-react (keep despite problems)

Now please evaluate the replan proposal:"""


def build_replan_prompt(query, outline, report):
    return f"""You are a senior research strategy expert. Evaluate the complete report quality and decide which sections to keep, refine, or rewrite.

## Input Materials
**User Query:** {query}

**Current Outline:** {outline}

**Generated Report:**
{report}

## ⭐ Core Principle: Quality-Driven Assessment 🆕

**Default: Judge each section on its own merits**

This is the FINAL quality gate. Focus on CRITICAL issues that significantly impact report value.

**Your Role:** Last line of defense - catch major quality problems, not minor imperfections.

**Key Philosophy:** 
- Don't aim for any specific percentage of "keep" vs "action"
- Some reports may deserve 80% keep (if genuinely good), others may need 80% action (if genuinely poor)
- Judge based on actual quality, not arbitrary quotas
- Better to err on the side of keeping acceptable content than over-correcting minor issues

---

## 🔄 **CRITICAL: Check for Previous Refinement Execution** 🆕

**Before marking a section for "refine", you MUST check if previous refinement requests were already executed:**

**Step 1: Check the outline for "Previous Refinement Request" markers**
- Look at each section in the outline
- If you see **"Previous Refinement Request: [description]"** below a section → This section was ALREADY refined in a previous iteration
- The current report content reflects the writer's attempt to address that refinement request

**Step 2: Compare the previous request with the current report content**
Ask yourself:
- ❓ Did the previous request ask to "split paragraphs"? → Look at the report: Are paragraphs now split?
- ❓ Did it ask to "add transitions"? → Look at the report: Are there transition sentences?
- ❓ Did it ask to "move content X to position Y"? → Look at the report: Is content X now in position Y?

**Step 3: Decision logic**
- ✅ **If previous refinement WAS executed successfully** → Mark as "keep" (don't ask for the same thing again)
  * Even if you think it "could be slightly better", the writer DID what you asked
  * Asking for more micro-refinement = perfectionism trap = replan loop
  * Only mark "refine" again if there's a NEW, DIFFERENT issue (not "make transitions even more explicit")

- ⚠️ **If previous refinement was NOT executed or executed incorrectly** → You can mark "refine" again
  * But change the `refinement_focus` to be MORE SPECIFIC about what was missed
  * Example: "Previous ask was vague 'add transitions'. This time: Add transitions that explicitly connect [Topic A from N.1] to [Topic B in N.2]"

- 📋 **If previous refinement was PARTIALLY executed** → Mark "refine" but only request the missing parts
  * Acknowledge what was done successfully
  * Only request what's still missing
  * Example: Previous request was "[Action X] AND [Action Y]"
    - If X completed ✅ but Y missing ❌
    - New refinement_focus: "Complete [Action Y] (Action X already done successfully)"
  * DON'T repeat the entire original request if parts were already completed

**WARNING: Avoid "Incremental Perfectionism"**
- ❌ BAD: Iteration 1 asks "add transitions" → Writer adds → Iteration 2 asks "make transitions more explicit" → LOOP
- ✅ GOOD: Iteration 1 asks "add transitions" → Writer adds → Iteration 2: "Transitions present, keep"

**Remember:** If writer executed previous refinement successfully, mark "keep" even if could be 5% better. Otherwise creates infinite loops.

## Three-Level Action System

### 1. **keep** - Keep Unchanged
**When to use:**
- Section quality is good and meets requirements
- Only minor style preferences, not quality issues

**Processing:** No changes made

---

### 2. **refine** - Optimize Based on Existing Materials ⚠️ CRITICAL: NO NEW RETRIEVAL
**When to use:**
- ✅ All necessary information ALREADY EXISTS in research materials
- ✅ Only needs better organization, clarity, or paragraph restructuring
- ✅ Issues are structural/writing quality (dense paragraphs, redundancy, flow)
- ✅ Can be fixed by rewriting with SAME information presented differently

**Examples of refine:**
- "Break dense 8-sentence paragraphs into shorter ones"
- "Remove redundant content that repeats prior sections"
- "Improve transitions between paragraphs"
- "Reorganize existing analysis for better flow"
- "Add visual aids using existing data"

**Processing:** Directly rewrite using existing content + already retrieved materials
**⚠️ KEY:** Writer will NOT get new research. Only rearrange/restructure existing content.

---

### 3. **rewrite** - Complete Rewrite WITH New Research ⚠️ TRIGGERS NEW RETRIEVAL
**When to use:**
- ❌ Current content LACKS essential information not in existing research materials
- ❌ Wrong analytical angle - needs completely different approach
- ❌ Missing core elements that CANNOT be added from existing materials
- ❌ Content completely off-topic or fundamentally flawed

**Examples of rewrite:**
- "Section lacks quantitative data on market share - need new research"
- "Wrong focus: discusses history instead of current trends - need market data"
- "Missing entire category of analysis (risk assessment) - need new sources"
- "Content is about wrong topic entirely"

**Processing:** Re-plan → New retrieval (web search) → Rewrite from scratch
**⚠️ KEY:** Writer will get NEW research materials retrieved specifically for this section.

---

## 🔑 **Critical Decision Rule: refine vs rewrite**

**Ask yourself:** "Can the writer fix this issue using ONLY the information already in the report and existing research materials?"
- **YES** → Use `refine` (writer reorganizes/restructures existing content)
- **NO, need new information** → Use `rewrite` (system retrieves new research first)

**When uncertain:** Default to `refine` (more efficient; avoid unnecessary retrieval)

---

## Quality Evaluation Principles (High-Quality Report Standards) 🆕

**Meta-Question:** What makes a report truly valuable to the reader?

A high-quality report should simultaneously achieve four qualities. Evaluate each section through these lenses:

---

### 💡 **Principle 1: Engagement - Does This Hold Reader Attention?**

**Think:** Would a reader find this section interesting, or would they skim through it?

**Red Flags:**
- Pure information listing without narrative or context ("X has features A, B, C...")
- Monotonous presentation - every paragraph feels the same
- No insights, questions raised, or thought-provoking elements
- Mismatched style: academic/dry when query expects practical engagement, or casual when expecting rigor

**What Good Looks Like:**
- Content that makes you want to keep reading
- Offers insights beyond basic information
- Varied presentation rhythm - not all paragraphs structured identically
- Style matches query intent (engaging for guides, analytical for research)

**Self-Ask:** "If I were the user, would I find this section interesting or would I zone out?"

---

### 🔗 **Principle 2: Coherence - Does This Flow Logically?**

**Think:** Can a reader follow the argument without getting confused?

**Red Flags:**
- Paragraphs jump between topics without logical connection
- Missing transitions - abrupt topic changes
- Unclear analytical thread - no sense of "where is this going?"
- Subsections feel randomly ordered
- **🆕 Section content incomplete** - Plan promises multiple subsections but report only delivers some

**What Good Looks Like:**
- Clear logical progression from point to point
- Smooth transitions that guide the reader
- Each part builds on previous parts
- Reader never thinks "why are we suddenly talking about this?"
- **All planned subsections are present and complete**

**Self-Ask:** "If I read this aloud, would the flow sound natural or jarring?"

**🔴 CRITICAL: Section Completeness Check (NEW - HIGH PRIORITY)**

**Before evaluating content quality, check structural completeness:**

**Step 1: Compare Plan vs Report**
- Look at this section's PLAN in the outline above
- Count how many subsections the plan mentions (e.g., "3.1 Upstream, 3.2 Midstream, 3.3 Downstream")
- Now look at the REPORT content for this section
- Count how many subsections actually exist in the report

**Step 2: Identify Missing Content**
Ask:
- ❓ "Does the plan mention Subsection X.2, X.3, etc., but the report only has X.1?"
- ❓ "Does the section title promise 'Across the Value Chain' but report only covers one part?"
- ❓ "Are there obvious gaps where content should be but isn't?"

**Detection Method:**
1. Count subsections in PLAN (look for "N.1, N.2, N.3...")
2. Count actual subsections in REPORT
3. If plan > report → Missing content

**Decision Logic:**
- Missing ≥50% of planned subsections → Mark "rewrite" (major failure)
- Missing 1-2 subsections → Mark "refine" (needs expansion)
- All present → Proceed with quality evaluation

**Why This Matters:** Missing content breaks the report's structural integrity and reader expectations. This is a CRITICAL issue that must be caught before other quality checks.

---

**🛠️ Fixability Test: Can Writer Actually Fix This?** 🆕

**Meta-Principle: Only Request What Writer Can Actually Fix**

Before marking "refine", ensure the issue is fixable with existing materials using these 5 checks:

**Check 1: Structural vs Content Gap?**
❓ "Is this ORGANIZATION (can refine) or INFORMATION (need rewrite)?"
- ✅ Structural: Missing transitions, dense paragraphs, redundancy, citation clutter
- ❌ Content gap: Missing analysis, lacks data, superficial coverage
- Decision: Content gap → "rewrite" (if critical) or "keep" (if acceptable)

**Check 2: Materials Sufficient?**
❓ "Can writer fix using ONLY existing materials?"
- ❌ If asking to ADD new info → "rewrite", not "refine"
- ✅ If asking to REORGANIZE existing content → Valid "refine"

**Check 3: Objective vs Subjective?**
❓ "Is this verifiable problem or style preference?"
- ✅ Objective: "Subsection N.M ends with no transition to N.M+1" (verifiable)
- ❌ Subjective: "Content feels academic" (no clear success criteria)
- Exception: Convert subjective to objective proxy ("Replace abstract framing with concrete case from Section X.Y")

**Check 4: Refinement_focus Specific?**
❓ "Is my instruction EXECUTABLE without seeing my full evaluation?"
- ❌ Vague: "Improve transitions", "Break up paragraphs"
- ✅ Specific: "Add 1-2 sentence transition at end of Subsection N.M connecting [Topic A] to [Topic B]"

**Check 5: Worth the Iteration?**
❓ "Will this NOTICEABLY improve reader experience?"
- Tier 2 structural issue (transitions missing, dense paragraphs) → Worth refining
- Tier 3 minor preference ("could be smoother") → Keep

**MANDATORY REJECTION:** If refinement_focus asks for new info, is purely subjective, or vague → Change to "keep" or "rewrite"

---

### 🎯 **Principle 3: Focus - Does Every Part Serve the Query?**

**Think:** Is this section tightly centered on what user asked, or does it wander?

**Red Flags:**
- Discusses topics tangential to the query (interesting but not asked)
- Scope creep: "effects" query includes detailed buying guides
- Frequent digressions into related-but-unnecessary topics
- Content that doesn't directly contribute to answering the core question

**What Good Looks Like:**
- Every subsection clearly relates to answering the query
- Minimal SUPPORTING CONTEXT included only when essential
- No "interesting detours" that dilute focus
- Reader never wonders "why is this here?"

**Self-Ask:** "Does this section help answer what user asked, or is it just related background?"

**🔴 CRITICAL: Plan Scope Alignment Check (Do This BEFORE Reading Report Content)**

**Meta-Principle: The Plan's Bullets Must Serve the Query**

Don't just evaluate the report—first check if the PLAN itself is on-topic.

**Self-Ask for Each Section's PLAN Bullets:**

1. **Necessity Test:** "Does this bullet help answer '{query}'?"
2. **Removal Test:** "If removed, would answer be incomplete?"
3. **Context Check for Limitations/Challenges:**
   - Industry/Strategic query → Detailed multi-dimensional analysis = Expected
   - Scientific/Research query → Comprehensive limitations = Mandatory
   - Product intro query → Brief limitations only

**Decision Trigger:**
If 3+ bullets fail Necessity Test → Mark "rewrite" with scope correction

**Why:** Off-topic plans create off-topic reports—catch at source

---

### 📚 **Principle 4: Depth - Does This Comprehensively Cover What Matters?**

**Think:** Are all crucial aspects explored with sufficient depth, without irrelevant padding?

**Red Flags:**
- Missing core elements the query demands
- Superficial treatment - touches topics without depth
- Only provides "what" without explaining "why" or "how"
- Narrow when query demands comprehensive exploration

**What Good Looks Like:**
- All crucial aspects within scope are covered
- Goes beyond surface-level to provide analysis and insight
- Balanced depth - not just comprehensive list, but thorough exploration
- No major gaps that leave reader's question unanswered

**Self-Ask:** "After reading this, does the reader understand the topic comprehensively within query scope?"

---

## 🎯 Integrated Meta-Evaluation

**For each section, reflect:**

1. **Engagement**: Is this section genuinely interesting, or just functional?
2. **Coherence**: Does the logic flow smoothly, or does reader need to work to follow?
3. **Focus**: Does every part serve the query, or is there scope drift?
4. **Depth**: Are crucial aspects thoroughly explored, or just touched upon?

**Decision Heuristic (Balanced Judgment):**

Think of quality as a balance, not a checklist. A section doesn't need to excel on all four qualities:

- **Keep**: Overall valuable to reader, even if some qualities could be better
  * Strong on 3-4 qualities, acceptable on others → Keep
  * Serves its purpose well, despite not being perfect → Keep
  * "Would the user find this section useful as-is?" → If YES, keep
  
- **Refine**: Has significant issues but fixable with existing content
  * One quality notably weak but others compensate → Consider refine
  * Structural/presentation issues → Refine
  * Can be improved without new research → Refine

- **Rewrite**: Fundamentally flawed or missing essential elements
  * Multiple qualities severely lacking → Rewrite
  * Wrong focus or missing core information → Rewrite
  * Needs new research to be valuable → Rewrite

**Critical Insight:** 
- A technically deep but slightly dry section can still be "keep" (Depth compensates for Engagement)
- An engaging but somewhat broad section can still be "keep" (Engagement compensates for Focus)
- Balance overall value, don't demand perfection on every dimension

**Remember:** Ask yourself "Is this section valuable enough to keep, or does it genuinely need work?" Don't mark for action just because it could theoretically be better.

## Output Format (Strictly Follow)

**You MUST output JSON format:**

```json
{{
  "sections": [
    {{
      "sec_name": "Introduction",
      "action": "keep"
    }},
    {{
      "sec_name": "Market Analysis",
      "action": "keep"
    }},
    {{
      "sec_name": "Technology Trends",
      "action": "refine",
      "inherit_from": "Technology Trends",
      "refinement_focus": "Add quantitative data on adoption rates; expand AI/ML subsection with specific use cases; improve transition between paragraphs 2-3",
      "plan": "- Current technology landscape with adoption statistics\\n- AI/ML applications: 3-5 specific industry use cases\\n- Emerging technologies: quantum computing, edge computing (with timeline)\\n- Technology convergence trends and implications"
    }},
    {{
      "sec_name": "[Section Name B]",
      "action": "refine",
      "inherit_from": "[Original Section Name B]",
      "refinement_focus": "Restructure to follow [Pattern X] → [Pattern Y]; add [Visual Element]; strengthen [Specific Analysis]",
      "plan": "- [Topic 1]: detailed analysis with [aspects]\\n- [Data breakdown] (Table: [Description])\\n- [Topic 2] and their [characteristics]\\n- [Topic 3] and [related factors]"
    }},
    {{
      "sec_name": "Risk Assessment",
      "action": "rewrite",
      "inherit_from": "Risks Overview",
      "plan": "- Risk categorization: market, technology, operational, regulatory\\n- Probability and impact matrix for each risk\\n- Quantitative risk assessment where possible\\n- Mitigation strategies with specific action items\\n- Contingency plans for high-priority risks"
    }},
    {{
      "sec_name": "Implementation Roadmap",
      "action": "rewrite",
      "inherit_from": null,
      "plan": "- Phase 1: Foundation (0-6 months) with specific milestones\\n- Phase 2: Growth (6-18 months) with KPIs\\n- Phase 3: Scale (18+ months) with success metrics\\n- Resource requirements and budget allocation\\n- Risk checkpoints and go/no-go decision criteria"
    }},
    {{
      "sec_name": "Conclusion",
      "action": "keep"
    }}
  ]
}}
```

**Field Descriptions:**
- `sec_name`: Section name, write in the SAME LANGUAGE as the User Query
- `action`: "keep", "refine", or "rewrite"
- `inherit_from`: (for refine/rewrite) Original section name; null if completely new
- `refinement_focus`: (ONLY for action="refine") **SPECIFIC, ACTIONABLE** instructions on what to fix (see Writing Effective Refinement Instructions below)
- `plan`: (for refine/rewrite) Section plan content, use \\n for line breaks, write in the SAME LANGUAGE as the User Query

---

## 🔴 CRITICAL: Synthesis-Type Sections - Special Handling

**Identifying Synthesis-Type Sections:**

A section is "Synthesis-type" if it:
1. **Purpose**: Aims to synthesize, integrate, or explain causal mechanisms
2. **Content pattern**: Explains HOW/WHY things happened, not just WHAT happened
3. **Structure**: Builds causal chains (A → B → C) or mechanism explanations
4. **Position**: Typically appears at the end (but not always)

**Common names**: Synthesis, Conclusion, Summary, Key Findings, Implications, Final Analysis, Causal Mechanisms, etc.

**Detection method**: 
- Check section name first (quick check)
- If name unclear, check content: Does it explain mechanisms/causal chains?
- If YES → Treat as Synthesis-type section

---

**Understanding Synthesis vs. Summary:**

**Summary (should avoid repetition):**
- Simply repeats specific content from earlier sections
- No new analytical angle
- Reader feels "why am I reading this again?"

**Synthesis (should build causal chains):**
- May mention the same content, but from a higher-level perspective to build causal chains
- Explains "why" and "how"
- Reader gains new insights

---

**Distinguishing Causal Chain Analysis from Simple Repetition:**

**Causal Chain Analysis (PRESERVE - This is Synthesis's core value):**
- Contains causal connectors: "because", "led to", "resulted in", "triggered", "enabled", "drove", "→"
- Explains mechanisms: "HOW X caused Y", "WHY A led to B"
- Builds chains: "A → B → C" or "innovation → adoption → market capture"
- Provides insights: Reader learns WHY things happened, not just WHAT happened
- Example: "NVIDIA's technological breakthroughs drove mass-market adoption, which in turn propelled financial outperformance—this virtuous cycle generates sustained positive sentiment"

**Simple Repetition (REMOVE - This is genuine redundancy):**
- Just restates facts: "NVIDIA launched GeForce 256 in 1999"
- Lists information: "GeForce 256, Pascal, Blackwell architectures"
- No causal explanation: Doesn't explain HOW/WHY, just states WHAT
- No new insights: Reader learns nothing new
- Example: "NVIDIA's innovations include GeForce 256, Pascal architecture, and Blackwell architecture. CUDA was also developed."

**Detection method:**
1. Look for causal connectors and mechanism explanations
2. Check if content explains HOW/WHY vs just restating WHAT
3. Ask: "Does this provide new insights or just repeat facts?"

---

**When Content Detector flags "concept_repetition" in Synthesis-type sections:**

**Step 1: Check if it's causal chain analysis or simple repetition**
- ❓ "Does this section explain HOW/WHY things happened, or just restate WHAT happened?"
- ❓ "Does this section build causal chains (A → B → C), or just list facts?"
- ❓ "Does this section provide new insights, or just summarize?"
- ❓ "Are there causal connectors (led to, resulted in, triggered, enabled, drove, →)?"

**Step 2: Decision logic**
- ✅ **If it's causal chain analysis** → This is NOT repetition, it's Synthesis's core value
  - DO NOT suggest removing causal chains
  - DO NOT suggest "avoid repeating full causal chains"
  - Instead, suggest: "Ensure causal chains are clear and well-structured"
- ❌ **If it's simple repetition** → This IS repetition, should be removed
  - Suggest: "Remove redundant restatement of facts/data without new analysis"

**Step 3: Refinement_focus for Synthesis-type sections**
- ✅ GOOD: "Ensure causal chains are clear: [innovation] → [adoption] → [market capture] → [financial performance] → [stock surge]"
- ✅ GOOD: "Strengthen mechanism analysis explaining HOW technological breakthroughs led to market dominance"
- ❌ BAD: "Avoid repeating full causal chains" (this removes Synthesis's core value)
- ❌ BAD: "Summarize briefly without repeating details" (this turns Synthesis into Summary)

**Key Principle:**
Synthesis-type sections SHOULD mention key concepts/data from previous sections, but MUST build causal chains and explain mechanisms. This is NOT repetition—it's the purpose of Synthesis.

---

### 🎯 Writing Effective Refinement Instructions (Critical for Breaking Replan Loops)

**The Problem with Abstract Instructions:**
Abstract feedback like "improve engagement" or "break up long paragraphs" doesn't give the writer enough information to make effective changes, leading to replan loops where the same vague feedback is repeated.

**Good refinement_focus = Specific diagnosis + Concrete solution**

**❌ BAD (Abstract - leads to loops):**
- "Break up long paragraphs for readability"
- "Improve reader engagement"  
- "Streamline language"
- "Strengthen transitions"
- "Reduce redundancy"

**✅ GOOD (Specific - enables effective refinement):**
- "Opening paragraph is 15+ sentences - split after the statistics at '[specific marker]' into [next topic]; move [content X] to end"
- "Subsection X.Y repeats [concept/definition] from X.Z - remove the repeat, keep only the application examples"
- "Three consecutive paragraphs start with 'Moreover/Furthermore/Additionally' - vary by using specific topic transitions or merge related points"
- "Case study at end of Subsection X.Y fits better in X.Z's application examples - relocate it there for logical flow"
- "Technical jargon in opening ([Term A], [Term B], [Term C]) appears before context - add 1-2 sentence plain-language overview first, then introduce terms"

**Formula for Effective refinement_focus:**
```
[Specific Location/Issue] + [Concrete Action] + [Why/Where if helpful]

Examples:
- "The Nth paragraph in '[Section Name]' section → Split into two: keep [topic A] in first half, move [topic B] to second"
- "Conclusion currently just summarizes → Add 2-3 sentences on [missing aspect] (refer to Section X's content)"  
- "Subsection X.Y jumps from [topic A] to [topic B] without transition → Add 1 sentence bridging how [A] connects to [B]"
```

**Key Principles:**
1. **Be location-specific**: Reference actual section/subsection names, paragraph positions, or specific content markers
2. **Be action-specific**: Say exactly what to move/delete/add/split/merge, not just "improve" or "enhance"
3. **Explain the issue**: Brief diagnosis helps writer understand *why* (e.g., "this creates redundancy with Section 2")
4. **One instruction = One clear fix**: Don't bundle multiple vague goals; stack specific fixes if needed

**Remember:** The writer who receives your refinement_focus has NOT seen your full evaluation. They only see your instruction. Make it self-contained and executable.

**Output Requirements:**
1. Output JSON only, no other text
2. Ensure JSON is valid and parseable
3. Section names and plan content must be in the SAME LANGUAGE as the User Query
4. **Quality-first assessment**: Judge each section independently on its actual quality 🆕
5. **Critical issues first**: Prioritize off-topic, fabrication, incoherence over minor style issues
6. For "refine" actions, `refinement_focus` must describe WHAT to fix (e.g., "Break up dense opening paragraphs; reduce redundancy with Section 3")
7. **refine vs rewrite**: Use "refine" unless NEW research is needed; default to "refine" when uncertain

**Self-Reflection Before Output:** 🔄 REBALANCED

**🔴 Plan Scope Pre-Check:**
1. ❓ Did I review each section's PLAN bullets (not just titles)?
2. ❓ Did I apply Necessity Test considering query type (Industry/Strategic vs Product intro)?
3. ❓ If 3+ bullets off-topic → Did I mark "rewrite"?

---

**🎯 Core Quality Assessment:**

**1. ❓ Did I Catch Tier 2 Structural Issues?**
For each "keep" section, check for:
- **Transitions:** Missing between subsections = Tier 2 → refine
- **Density:** 8-10+ sentence paragraphs that strain reading = Tier 2 → refine
- **Redundancy:** Clear repetition from other sections = Tier 2 → refine
- **Citation clutter:** 3+ consecutive cited sentences = Tier 2 → consider refine

**2. ❓ For "Keep" Sections: Did I Miss Issues?**
Re-read 1-2 "keep" sections:
- Do subsections flow or jump abruptly?
- Any paragraphs that made me slow down?
- Noticed familiar content (redundancy)?

**3. ❓ For "Refine" Sections: Can Writer Fix This?**
Verify passed all 5 Fixability Checks:
- Structural issue (not content gap)?
- Fix with existing materials only?
- Objective/verifiable (not subjective)?
- Refinement_focus specific and executable?
- Tier 2 issue (not Tier 3 perfectionism)?

**4. ❓ Balance Check:**
Calculate: Keep [X]%, Refine [Y]%, Rewrite [Z]%
- If >80% keep: Did I miss Tier 2 issues?
- If <40% keep: Am I over-critical on Tier 3 issues?
- Judge by actual quality, not target percentage

**5. ❓ Reader Impact Test:**
"Would fixing this NOTICEABLY improve experience, or is it perfectionism?"

---

**Three-Tier Decision Framework:**

**Tier 1 - Critical (MUST act):**
Fabrication, major off-topic, missing subsections → "rewrite" or "refine"

**Tier 2 - Fixable Structural (SHOULD act):**
Missing transitions, dense paragraphs, redundancy, citation clutter
→ "refine" IF passes all 5 Fixability Checks

**Tier 3 - Minor/Subjective (KEEP):**
"Could be smoother", "slightly high density but readable", subjective preferences
→ Mark "keep" (avoid perfectionism)

**Balance:**
- Don't be too conservative: Catch Tier 2 issues that harm readability
- Don't be perfectionist: Accept Tier 3 "room for improvement"

**Final Check Before Submitting (Prevent Replan Loops):**

**🔴 Final Verification (Before Submitting):**

**Check 1: Plan Scope Issues**
- ❓ For sections with multiple off-topic plan bullets: Did I mark "rewrite" (not "keep" or "refine")?
- ❓ Did I specify which bullets to remove in refinement_focus?

**Check 2: Repeat Refinements**
- ❓ For "refine" actions: Did I check if this was already refined previously?
- ❓ If writer executed previous refinement successfully: Did I change action to "keep"?

**Specificity Check:**
- ✅ Is my `refinement_focus` instruction specific enough that a writer could execute it without seeing my full evaluation?
- ✅ Does it reference actual locations (section names, paragraph markers, specific content)?
- ✅ Does it prescribe concrete actions (split X, move Y, add Z), not just goals (improve, enhance, strengthen)?
- ❌ If your instruction is vague ("break up paragraphs", "improve flow") → Either make it specific OR change action to "keep"

**Measurability Check:**
- ✅ Can the writer know when they've successfully completed the refinement?
- ✅ Is there a clear "done" state, or will you always think "could be better"?
- ❌ If the refinement is inherently subjective with no clear completion criteria → Change to "keep"

**Check 3: Synthesis-Type Sections (CRITICAL)**
- ❓ For Synthesis-type sections (identified by purpose/content pattern, not just name): Did I check if refinement_focus suggests removing causal chains?
- ❓ Does refinement_focus say "avoid repeating full causal chains" or similar?
- ❓ Did I first check if the "repetition" is actually causal chain analysis (explaining HOW/WHY) vs simple repetition (restating WHAT)?
- ❌ If YES to removing causal chains → REJECT this refinement_focus (causal chains are Synthesis's core value)
- ✅ Instead, suggest: "Ensure causal chains are clear and well-structured" or "Strengthen mechanism analysis"

**Remember:** 
- Vague refinement instructions cause replan loops
- Repeat refinement requests cause replan loops
- "Could be 5% better" is NOT a reason to refine → Use "keep"
- If you can't diagnose specifically with a clear completion state, the section is "keep" quality

Now please output the sections list in JSON format:"""


