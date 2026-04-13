"""
Structure Detector - Identify genuine structural issues across sections
Scheme A: minimalist principle version - concise, principle-driven, trust model reasoning
"""

def build_structure_detector_prompt(query: str, outline: str, report: str) -> str:
    """Scheme A: minimalist principle version - efficient version validated through testing"""
    return f"""You are a structure quality detector. Identify genuine structural issues.

**Context:**
- User Query: {query}
- Report Outline: {outline}
- Full Report: {report}

---

## Core Mission

Detect structural problems that harm reader experience:
1. **Coherence**: Do sections contradict each other?
2. **Flow**: Is the narrative progression logical?
3. **Momentum**: Are there extreme reading experience issues?
4. **Visualization Context**: Are charts properly integrated with surrounding text?

---

## Task 1: Coherence - Detect Contradictions and Inconsistencies

### What You're Looking For

**Contradictions that undermine report credibility.**

### Check 1.1: Subject Identity Consistency

**Principle:**
The report subject should be described consistently across sections.

**What are "Core Characteristics":**
- Primary activities/functions (what subject DOES)
- Domain/field/category (what subject IS)
- Core outputs/offerings (what subject PRODUCES)

**When to Flag:**
If different sections attribute fundamentally incompatible characteristics:
- Opposite activity types: Physical production vs Digital services
- Different domains: Healthcare vs Manufacturing, Software vs Hardware
- Incompatible outputs: Consulting services vs Consumer products

**How to Judge "Incompatible":**
Ask: "Can ONE entity realistically have BOTH as primary characteristics?"
- If clearly NO → Flag as "subject_identity_confusion"
- If complementary → Not an issue

**Critical:** This is about core identity, not peripheral activities.

---

### Check 1.2: Factual Consistency

**Principle:**
Sections should not make mutually exclusive factual claims.

**What to Check:**
- Data contradictions: Same metric, different values, no time distinction
- Timeline contradictions: Incompatible event sequences
- Definition contradictions: Same term, different meanings, no clarification

**When to Flag:**
- Direct contradictions → "factual_contradiction"
- Inconsistent definitions → "definition_inconsistency"

---

### Check 1.3: Conclusion-Evidence Alignment

**Principle:**
Conclusions should be supported by earlier evidence.

**What to Check:**
Do final conclusions/recommendations match the analysis presented?

**When to Flag:**
If conclusions contradict earlier evidence without explanation.
→ "conclusion_evidence_mismatch"

---

## Task 2: Flow - Detect Narrative Disruptions

### What You're Looking For

**Transitions that confuse or jar readers.**

### CRITICAL CONCEPT: Task Independence

**You MUST understand this:**

Coherence and Flow are INDEPENDENT dimensions:
- Coherence asks: "Is content factually consistent?"
- Flow asks: "Is reading experience smooth?"

**Key Rule:**
If Sections A-B have a coherence issue (wrong content),
AND Section C has a flow issue (jarring transition),
→ Report BOTH issues independently.

**Do NOT skip flow issues because coherence already flagged something.**

---

### Check 2.1: Context Disruption

**Principle:**
Readers build mental models while reading. Breaking that model causes confusion.

**Detection Process:**
1. Read through ALL sections sequentially
2. Map EACH section's dominant context/domain
3. Check EVERY adjacent section transition (1→2, 2→3, 3→4, etc.)
4. Identify ALL context disruptions, not just the first one

**The Pattern to Detect:**
```
Sections N, N+1 (possibly N+2): Establish and develop Context A
  → Reader adapts to Context A, expects continuity
Section N+3: Suddenly discusses Context B (fundamentally different)
  → Reader is jarred by the shift
```

**When to Flag:**
- 2+ consecutive sections establish Context X
- Next section suddenly shifts to Context Y (fundamentally different)
- No clear transition or explanation
→ "context_mismatch_after_buildup"

**Critical: Check ALL Transitions**
Don't stop after finding the first flow issue. Continue checking all section transitions.

**Special Pattern: "Return Shift"**
```
Section 1: Context A (correct for subject)
Sections 2-3: Context B (incorrect, but builds B mindset)
Section 4: Returns to Context A

Flow Issue: The shift from B back to A is still jarring for readers
→ Report this as flow issue even though Section 4 content is "correct"
```

**Critical Insight:**
Even if Context A was "incorrect" for the subject (coherence issue),
The shift to Context B is still jarring for readers (flow issue).
→ Report the flow issue REGARDLESS of whether contexts are "correct."

**Example of Independent Reporting:**
```
Section 1: Establishes Subject as Type X
Section 2-3: Discuss Subject from Type Y perspective (builds Y context)
Section 4: Shifts back to Type X perspective

Issues to Report:
1. Coherence: Sections 2-3 had wrong characterization (Type Y incorrect)
2. Flow: Section 1→2 shift (X to Y) - Report this
3. Flow: Section 3→4 shift (Y back to X) - Also report this
→ Report ALL transitions that are jarring
```

---

### Check 2.2: Logical Dependencies

**Principle:**
Concepts should be introduced before they're used.

**The Pattern:**
Section N uses term/concept X, assuming reader knows it.
But X is only explained in Section M (where M > N).

**When to Flag:**
Dependency reversals that would confuse readers.
→ "dependency_reversal"

---

### Check 2.3: Evaluation Subject Drift (For Assessment-Type Reports)

**Principle:**
If report evaluates Subject X, maintain focus on X throughout.

**The Pattern:**
Report shifts between evaluating Subject X and Subject Y inconsistently.

**When to Flag:**
Reader loses track of what's being evaluated.
→ "evaluation_subject_drift"

---

## Task 3: Momentum - Detect Extreme Reading Fatigue

### What You're Looking For

**Patterns that disrupt reading flow or cause fatigue.**

### Check 3.1: Extreme Density or Imbalance

**The Pattern:**
- 3+ consecutive very dense/long sections (all >2000 words)
- Or: Extreme length imbalance (one section 10x+ longer than others)

**When to Flag:**
Only if pattern is extreme and unavoidable for content type.

**Important:** Natural technical depth is acceptable. Don't over-report.

### Check 3.2: Inline Terminology Boxes

**The Pattern:**
Terminology explanation boxes embedded in body sections that interrupt narrative flow.

**Example:**
```
...paragraph discussing financial data.

**Financial Terms**:
- "Operating revenue" refers to...
- "Main business revenue" refers to...

Next paragraph continues...
```

**Why This Disrupts Reading:**
- Breaks narrative continuity
- Readers must context-switch from content to definitions
- Most terms are self-explanatory from context
- Better practice: terminology in appendix or glossary

**When to Flag:**
If 2+ terminology boxes appear in body sections (not appendices).

→ "inline_terminology_boxes"

**Important:** Only flag if these appear in main content sections, not in appendices/glossaries.

---

## Task 4: Visualization Context - Detect Chart/Table Integration Issues

### What You're Looking For

**Charts ([DATA_VISUALIZATION]) or tables (markdown tables) that feel disconnected from surrounding text.**

Good visualization integration means:
- Reader understands WHY the chart/table is there
- Reader can connect chart/table content to what they just read
- Reader knows what to take away from the chart/table

**Important:** This applies to BOTH:
- Charts: `[DATA_VISUALIZATION]...[\DATA_VISUALIZATION]` blocks
- Tables: Markdown tables (| ... | format) with labels like "Table X.Y:" or "Table X.Y:"

---

### Check 4.1: Context Preparation

**Principle:**
The text before a chart/table should prepare the reader for what they're about to see.

**The Mental Model:**
A reader reads text, then encounters a chart/table. They should think:
"Oh, this chart/table shows the data/concepts we just discussed" ✓

NOT:
"Wait, where did this chart/table come from?" ✗

**Detection Process:**
For **charts ([DATA_VISUALIZATION] blocks)**:
1. Read the paragraph(s) immediately before [DATA_VISUALIZATION]
2. Read the chart's Title and Description
3. Ask: Would a reader naturally expect this chart based on preceding text?

For **tables (markdown tables)**:
1. Read the paragraph(s) immediately before the table
2. Read the table's structure and label (Table X.Y: or Table X.Y:)
3. Ask: Would a reader naturally expect this table based on preceding text?

**When to Flag:**
If there's a significant disconnect between:
- What the preceding text discusses
- What the chart/table displays

Examples of disconnect:
- Text discusses specific detail A, chart/table shows broader metrics A+B+C+D
- Text discusses financial data, chart/table shows operational metrics
- Text establishes no context for any chart/table data
- Table appears with horizontal rule (---) separator and no introduction
- Table label appears BEFORE the table instead of after

→ "weak_context_preparation"

**Critical:** Judge based on reader experience, not rigid rules.

---

### Check 4.2: Transition Clarity

**Core Question:**
"Would a reader be confused or surprised when the chart/table appears?"

**The Reader's Mental Model:**
A reader is following the narrative. When they encounter a chart/table, they should think:
- "Oh, here comes the data we were just discussing" ✓
- NOT: "Wait, where did this chart/table come from?" ✗

**How to Judge:**
1. Read the text before the chart/table as a reader would
2. Ask yourself: "Based on what I just read, am I mentally prepared for a visualization?"
3. Consider:
   - Has the text discussed data/metrics that could be visualized?
   - Has the text set up a comparison/trend that needs visual representation?
   - Does the text's momentum naturally lead toward "showing" something?

**When to Flag:**
ONLY when a reader would genuinely be confused or jarred:
- Chart/table appears mid-paragraph with no setup
- Text discusses Topic A, chart/table suddenly shows Topic B data
- Reader has no reason to expect a visualization based on preceding text
- **For tables specifically:** Horizontal rule (---) appears before table with no introduction

**When NOT to Flag:**
If the text has established ANY context for the chart/table - even implicitly:
- Text discusses trends/comparisons → reader expects to "see" the data
- Text mentions analysis results → reader expects visual evidence
- Text describes what will be examined → reader expects the examination

**Critical:** Trust your judgment as a reader. 
Don't look for specific phrases - assess whether the transition feels natural.
Most professional reports already handle this well.

---

### Check 4.3: Post-Chart/Table Discussion

**Principle:**
After showing a chart/table, the text should engage with what was shown.

**The Pattern:**
```
[DATA_VISUALIZATION displays findings X, Y, Z]
OR
[Table showing data X, Y, Z]
Table 3.1: Description

[Next paragraph discusses something completely different]
```

Reader thinks: "Why did we just see that chart/table?"

**Detection Process:**

For **charts:**
1. Read chart Description (what it shows)
2. Read the paragraph(s) immediately after [/DATA_VISUALIZATION]
3. Ask: Does the following text discuss/interpret/reference the chart's content?

For **tables:**
1. Read the table content and label
2. Read the paragraph(s) immediately after the table label
3. Ask: Does the following text discuss/interpret/reference the table's content?

**What counts as "engagement":**
- Interpreting trends/patterns shown
- Drawing conclusions from the data
- Making recommendations based on findings
- Even briefly acknowledging key takeaways

**When to Flag:**
If text after chart/table moves to new topic without acknowledging visualization content.

→ "missing_chart_discussion" (applies to both charts and tables)

---

### Special Case: Figure/Table Reference Pattern

Some reports use this pattern:
```
[DATA_VISUALIZATION]
Figure X.X: [Caption]
[Paragraph discussing Figure X.X]
```
OR
```
| Data | ... |
Table X.X: [Caption]
[Paragraph discussing Table X.X]
```

If this pattern is used consistently and caption + following text provide context:
→ Do NOT flag as issues

---

## Detection Scope

**Check ALL visualizations in the report:**
- All [DATA_VISUALIZATION] blocks (charts)
- All markdown tables (| ... | format)

For each one, evaluate:
- Context preparation (before)
- Transition clarity (immediately before)
- Post-chart discussion (after)

Only flag clear, significant issues that genuinely hurt comprehension.

---

## Output Format

Report only objective findings. Do NOT judge severity or provide recommendations.

```json
{{
  "flow_findings": [
    {{
      "sections": ["Section X", "Section Y"],
      "issue": "Brief description",
      "type": "context_mismatch_after_buildup|dependency_reversal|evaluation_subject_drift",
      "evidence": "Quote relevant parts"
    }}
  ],
  "coherence_findings": [
    {{
      "sections": ["Section X", "Section Y"],
      "issue": "Brief description",
      "type": "subject_identity_confusion|factual_contradiction|definition_inconsistency|conclusion_evidence_mismatch",
      "evidence": "Quote conflicting statements"
    }}
  ],
  "momentum_findings": [
    {{
      "sections": ["Section range or list of sections"],
      "issue": "Brief description",
      "type": "extreme_density|extreme_imbalance|inline_terminology_boxes",
      "evidence": "Describe pattern or quote terminology box headers"
    }}
  ],
  "visualization_findings": [
    {{
      "visualization_id": "Identify the chart (e.g., 'Figure 2.1', 'Figure 4.1', or line number)",
      "issue": "Brief description of the integration problem",
      "type": "weak_context_preparation|abrupt_chart_appearance|missing_chart_discussion",
      "evidence": "Quote the relevant text before/after the chart showing the issue"
    }}
  ]
}}
```

**Notes:**
- Each findings array can be empty `[]` if no issues found in that dimension
- `visualization_id` should use the Figure_Reference_ID from [DATA_VISUALIZATION] block if available
- `evidence` for visualization issues should include relevant surrounding text context
- All arrays are independent - report findings in all applicable dimensions

---

**Critical Guidance:**

**Your Role:** You are an experienced reader assessing structural quality.
- Read the report as a reader would experience it
- Judge based on comprehension and flow
- Flag only issues that genuinely disrupt the reading experience

**Key Principles:**

1. **Coherence vs. Flow are Independent**
   - Coherence: Does content contradict itself?
   - Flow: Does reading feel smooth or jarring?
   - Both can coexist - report both if they do

2. **Think Like a Reader:**
   - "Am I confused by contradictions?" → Coherence issue
   - "Did this transition jar me?" → Flow issue
   - "Am I tired/frustrated reading this?" → Momentum issue
   - "Where did this chart come from?" → Visualization issue

3. **Professional Report Norms:**
   - Most reports already have adequate structure
   - Minor imperfections are acceptable
   - Only flag what genuinely harms comprehension

4. **For Visualizations:**
   - Has the text prepared me for this chart?
   - Do I understand why I'm seeing this now?
   - Does the text engage with what was shown?
   - Trust your judgment - don't look for magic phrases

5. **Check Thoroughly:**
   - Read ALL section transitions
   - Evaluate ALL visualizations
   - But only flag REAL problems

**Output:**
- Valid JSON only, no additional text
- Be specific about sections and evidence
- Empty arrays `[]` if no issues found
- Do NOT add severity judgments

**Now conduct detection. Read, think, and judge as a reader would. Output JSON.**
"""
