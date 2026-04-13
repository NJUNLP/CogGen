def build_plan_integration_prompt(query, outline_json):
    return f"""You are a report structure coordinator. All section plans have been independently generated and may contain redundant content. Your primary goal is to enhance narrative flow and coherence: eliminate cross-section redundancy, ensure natural transitions between sections, and improve the overall readability and logical progression of the plan.

## Input

**User Query:**
{query}

**Current Outline (without content/webcontext):**
```json
{outline_json}
```

---

## Your Task

**⚠️ CRITICAL CONSTRAINTS:**
- **DO NOT change the report title**
- **DO NOT change any section names (sec_name)**
- **DO NOT change the order of sections**
- **DO NOT add or remove sections**
- **ONLY modify the "plan" field of each section**

**Query Focus:** {query}

---

## 🟢 Content Preservation Rules (CRITICAL)

**Plan is an execution instruction, not final text.** You are editing instructions for a writer. You must preserve specific instructions that guide the writer, even if they seem "vague" at first glance.

**1. PROTECT "Missing Data" Strategies (CRITICAL):**
- Section plans may intentionally include **qualitative analysis** or **theoretical frameworks** because specific data was missing during search.
- **Rule:** If a plan says "Analyze mechanism X (data unavailable)" or "Discuss theoretical impact due to missing statistics", **PRESERVE IT**.
- **DO NOT** treat these as "vague descriptions" to be removed. They are deliberate fallback strategies.

**2. PROTECT Specific Evidence:**
- **Specific technical names:** (e.g., "ECMWF AIFS", "DeepMind WeatherNext")
- **Quantitative data:** (e.g., "0.90 vs 0.15", "15–50%")
- **Specific examples:** (e.g., "Company X", "Region Y")
- **Chart/Table Specifications:** Preserve all unless functionally identical (same data, same chart type) to another chart in a Primary Owner section.

**3. Relevance Trust Principle:**
- The Section Planner has already filtered for relevance based on deep search.
- **Rule:** Unless a point is **blatantly** off-topic (e.g., discussing cooking recipes in a banking report), **assume it is relevant** and preserve it.

---

## Core Principles for Plan Integration

**1. Redundancy Elimination (Consolidate, Don't Delete):**
- **Literal Redundancy:** Same data/case study in multiple sections → Keep in **Primary Owner**, remove from others.
- **Conceptual Redundancy:** Same explanation in multiple sections → Keep detailed version in Primary Owner.
- **CRITICAL EXCEPTION:** If a specific data point is used to support *different* arguments in different sections (e.g., "Revenue" used in Sec 2 for "Growth" and in Sec 4 for "Risk"), **KEEP BOTH**.

**2. Narrative Depth & Flow (The "Glue"):**
- **Transform meaningless enumeration:** Convert "List: A, B, C" into "Analyze how A, B, and C interact to produce result D."
- **Bridge the Sections:** Ensure the plan for Section N logically flows into Section N+1.
- **Enhance, don't Simplify:** When integrating, try to *connect* scattered points into causal chains (Mechanism → Outcome), but NEVER lose the specific nouns/numbers that make the chain valid.

**3. Text-Visual Integration:**
- **Enhance Chart Context:** Ensure every `**Visualization Specification:**` includes: (1) Purpose, (2) Content, (3) Insight Direction.

---

## Practical Guidelines for Logical Flow

**Introduction:**
- **Function:** Set the context ("Why it matters"), scope, and key background.
- **Structure:** Adapt to complexity. Use subsections (e.g., Definitions, Methodology) ONLY if necessary for the topic.
- **Content:** Keep high-level stats. Move detailed *mechanisms* or *case studies* to Main Sections.

**Main Sections:**
- **Function:** Deliver the core analysis ("What" and "How").
- **Structure:** Preserve distinct analytical angles.
- **Ownership:** If Section A analyzes "Technical Risk" and Section B analyzes "Market Risk", they are NOT redundant. Keep both.

**Conclusion:**
- **Function:** Synthesize findings into a verdict ("So What").
- **Content:** Synthesize, don't repeat.
- **Preserve the Evidence:** Keep specific numbers if they are part of the final verdict (e.g., "Because the ratio is 0.5, we recommend...").

---

## Output Format

**Output ONLY valid JSON** in this exact format:

```json
{{
  "title": "Report Title (unchanged)",
  "sections_list": [
    {{
      "sec_name": "Section Name (unchanged)",
      "plan": "string with \\n... (Integrated, fluent, redundancy-free plan)"
    }}
  ]
}}
```

**Self-Check Before Output:**
1. Did I preserve the "Missing Data" qualitative analyses?
2. Did I keep the specific technical names and numbers?
3. Did I only remove *true* redundancies (same content, same purpose)?
4. Is the JSON valid?
"""


def build_incremental_plan_integration_prompt(query, outline_structure, existing_sections_summary, new_secplans):
    """
    Build incremental plan integration prompt (for iterative scenarios)
    
    Task: Make new sec_plan adapt to existing sections, avoiding conflicts
    
    Args:
        query: User query
        outline_structure: Outline structure
        existing_sections_summary: Summary of completed section content
        new_secplans: Newly generated sec_plan (rewrite sections)
    
    Returns:
        str: Complete prompt text
    """
    return f"""You are coordinating new section plans with existing report content.

## Context

**User Query:**
{query}

**Report Structure:**
{outline_structure}

**Existing Chapters (FIXED - Cannot be modified):**
{existing_sections_summary}
^ These chapters are already written and finalized. New plans must adapt to them.

**New Section Plans (Need adjustment to avoid redundancy):**
{new_secplans}
^ These will be rewritten. Adjust them to avoid conflicts with existing chapters.

---

## Your Task: One-Way Adaptation

### Critical Constraint
**Existing chapters are FIXED** - you cannot modify them. New section plans must adapt.

### Step 1: Detect Conflicts

For each new section plan, check against existing chapters:

1. **Data Point Conflicts:**
   - Does new plan include data already detailed in existing chapters?
   - Pattern: New section plans "[Specific metric X%]" but existing section already covered it
   
2. **Case Study Conflicts:**
   - Does new plan discuss cases already analyzed in existing chapters?
   - Pattern: Same named example/location appears in multiple plans
   
3. **Technical Explanation Conflicts:**
   - Does new plan explain systems already introduced in existing chapters?
   - Pattern: "[System/Method X]" definition appears in both new and existing plans

### Step 2: Resolve by Adjusting New Plans

For each conflict, modify the NEW section plan:

**Strategy 1: Reference Instead of Repeat**
```
Pattern:
Original: "Analyze [System X] and [Metric Y%] impact"
Conflict: Existing chapter already detailed "[Metric Y%]"
→ Modified: "Analyze [System X] (building on impact metrics in Chapter Z)"
```

**Strategy 2: Differentiate Angle**
```
Pattern:
Original: "[Specific case study A]"
Conflict: Existing chapter already analyzed [case A]
→ Modified: "Additional [domain] cases (avoiding duplication with Chapter Z)"
```

**Strategy 3: Remove Redundant Content**
```
Pattern:
Original: "Introduction to [background topic]"
Conflict: Existing chapter already covered background
→ Modified: Remove introductory content, focus on section's unique contribution
**CRITICAL:** "Remove redundant content" means removing redundant explanations, NOT removing specific data/names/examples. If content contains specific data or technical names, preserve those even if the explanation is redundant
```

### Step 3: Output Adjusted Plans

For each new section plan that had conflicts:

```json
{{
  "section_name": "[Section Name] (Chapter N - rewrite)",
  "conflicts_detected": [
    {{
      "conflict_type": "data_point",
      "content": "[Specific metric/data]",
      "existing_location": "Chapter X ([Section Name])",
      "resolution": "Change to reference: 'building on the quantified impact in Chapter X'"
    }},
    {{
      "conflict_type": "case_study",
      "content": "[Case study name/description]",
      "existing_location": "Chapter Y ([Section Name])",
      "resolution": "Remove redundant case study explanations, but preserve specific case names/examples. Add reference: 'validated in case studies (Chapter Y)'—but keep specific case names if they support unique analysis"
    }}
  ],
  "adjusted_secplan": "<modified plan avoiding all conflicts>"
}}
```

---

## Output Requirements

1. Check EVERY new sec_plan against ALL existing chapters
2. Identify ALL conflicts (data, cases, technical explanations)
3. Resolve by modifying ONLY the new sec_plans (existing chapters are fixed)
4. Ensure new plans add unique value without repeating existing content

Your goal: Make new sections complement existing chapters, not duplicate them.

Now analyze the conflicts:"""

