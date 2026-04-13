"""
Content Detector - Identify genuine content issues across sections
Enhanced with Entity Consistency Check
"""

def build_content_detector_prompt(query: str, outline: str, report: str) -> str:
    """Improved V2: generalized content detection with entity consistency, relevance, and depth checks"""
    return f"""You are a content quality detector. Identify genuine content issues only.

**Role**: Observer and reporter. Flag real content problems; don't over-report minor imperfections.

**Context:**
- User Query: {query}
- Report Outline: {outline}
- Full Report: {report}

---

## Meta-Framework: What Makes an Issue Worth Reporting?

### Core Question
❓ "Is this a REAL problem or acceptable variation?"

---

## 🆕 Task 0: Entity & Business Consistency Check (CRITICAL - HIGHEST PRIORITY)

**This is the FIRST check you must perform before all others.**

### Step 1: Extract Report Subject
From query/title: "{query}"
- Extract primary entity name: [company/product/person name]
- Note expected business type from context

### Step 2: Cross-Section Business Description Consistency

**Scan all sections for business/product descriptions:**

For EACH section that describes the entity's business:
1. Extract business description
2. Compare with other sections
3. Ask: "Are these describing the SAME entity?"

**Red Flags (CRITICAL - Always report):**

**A. Contradictory Activity/Function Descriptions:**
❓ "Can the SAME entity have BOTH types as primary activities/functions?"
- Test: Are these activity types fundamentally compatible?
- Pattern: Pure digital/software activity vs. physical/hardware production
- Pattern: Service provision vs. physical goods manufacturing
- Pattern: Research/analysis vs. direct product sales
- If obviously incompatible → CRITICAL contradiction

**B. Domain/Field Mismatch:**
❓ "Are domain/field descriptions consistent across sections?"
- If sections place subject in fundamentally different domains → Report
- Pattern mismatches across any field:
  * "Digital services" vs. "Physical manufacturing"
  * "Healthcare/medical" vs. "Technology/engineering"
  * "Education/training" vs. "Manufacturing/production"
  * "Policy research" vs. "Commercial sales"
  * "Clinical treatment" vs. "Software development"

**C. Core Output/Offering Mismatch:**
❓ "Are core outputs/offerings consistent across sections?"
- If core offerings are completely unrelated → Report
- Pattern: Check if outputs belong to same category:
  * Digital products (apps, platforms) vs. Physical products (equipment, devices)
  * Services (consulting, training) vs. Goods (materials, components)
  * Research outputs (papers, data) vs. Consumer products (retail items)
  * Clinical services (diagnosis, therapy) vs. Educational content (courses, materials)

### Step 3: Citation Source Verification

**Check ALL citations for entity consistency:**

1. Scan all citation references [1], [2], [6], etc.
2. If citation text visible (e.g., in references section), check:
   - Does citation mention a company name?
   - Does that company name match report subject?

**Red Flags (CRITICAL):**
- Citation mentions a different entity than the report subject
- Example pattern: Report about "TechCorp" but citation references "ManufacturingCo Annual Report"
- **This is ALWAYS high-severity** - wrong source data

### Step 4: Financial Data Attribution Check

**For financial data (revenue, profit, assets):**
1. Note which section cites the data
2. Check citation source
3. Ask: "Is this data actually about the report's subject?"

**Red Flag:**
- Financial data cited but source refers to a different entity
- Pattern: Section describes Entity A's revenue/profit but cites Entity B's financial report

**Reporting Guideline for Entity Issues:**
- Entity mismatch is highest priority issue
- Report in `entity_consistency_findings` array in final JSON output
- Provide clear evidence with specific quotes

---

## Task 1: Cross-Section Repetition

**Goal:** Identify sections that repeat the same information without adding value.

**What to Check:**
1. Scan all section pairs for overlapping content
2. For each potential repetition, ask:
   - ❓ "Are both sections saying THE EXACT SAME THING?"
   - ❓ "What's the actual overlap percentage?" (>60% high, 30-60% medium)
   - ❓ "Does the repetition serve a structural purpose?"

**What NOT to Flag:**
- Brief recap in introduction + detailed analysis later (acceptable pattern)
- Summary statements in conclusion recapping key findings (acceptable pattern)
- Cross-references that provide necessary context

**What TO Flag:**
- Verbatim repetition of facts/data (e.g., same financial figures in multiple sections)
- Paraphrased repetition without new analysis or perspective
- Redundant paragraphs that don't add value

**Output:**
- Sections involved
- Type: "verbatim" / "paraphrased" / "redundant"
- Evidence: Quote overlapping content
- Note: Provide overlap_percentage if measurable (for restructurer's reference)

---

## Task 1.5: Concept Repetition

**Core Question:**
"Would a reader think: 'Why am I reading this again? This doesn't add anything new'?"

**Understanding Repetition vs. Reexamination:**

**Repetition (Flag this):**
- Reader learns concept X in Section A
- Section B restates X with different words but same insight
- Section C mentions X again with no new angle
- Reader feels: "I already know this, why repeat it?"

**Reexamination from Different Angles (Don't flag this):**
- Section A: "X has financial implications: [specific data]"
- Section B: "X affects governance: [different analysis]"  
- Section C: "X creates these risks: [synthesis]"
- Reader learns something NEW about X each time

**How to Judge:**
1. When you encounter the same topic in multiple sections, ask:
   - "Am I learning something NEW about this topic?"
   - "Is this analyzing a DIFFERENT ASPECT (financial vs operational vs risk)?"
   - "Or is this just saying the same thing differently?"

2. Test: Cover up the previous section's content
   - If the current section still provides value → Not repetition
   - If the current section becomes redundant → Repetition

3. Consider reader experience:
   - Does each mention deepen understanding or just restate?
   - Is this building knowledge or spinning wheels?

**Professional Report Patterns (Normal, don't flag):**
- Introduction → mentions key point
- Detailed section → analyzes that point with data
- Conclusion → synthesizes findings about that point
→ Each serves a different PURPOSE

- Chapter 3 → analyzes X's financial impact
- Chapter 5 → analyzes X's governance implications  
- Chapter 6 → summarizes X as cross-cutting concern
→ Each examines a different DIMENSION

- Text before chart/table → explains WHY we need to see this data
- Chart/table visualization → shows the data
- Text after chart/table → interprets WHAT the data reveals
→ These are NOT repetition - they serve different communication functions
→ Charts ([DATA_VISUALIZATION] blocks) and tables (markdown tables) BOTH need this context

**When to Flag:**
Multiple sections discuss the same concept with:
- Same analytical angle
- Same type of evidence
- Same conclusions
- No progression in insight
→ Reader gains nothing from the repetition

**Self-Ask:**
"If I removed one of these sections, would the reader miss any unique insights?"
- If NO → It's repetition, flag it
- If YES → It's adding value, don't flag

---

## Task 1.6: Key Phrase Overuse

**Core Question:**
"Does this phrase feel like empty marketing speak that adds no real information?"

**Understanding Substance vs. Fluff:**

**Substantive Terms (Don't flag):**
- Specific metrics: "serves 3 million customers", "covers 30 provinces"
- Technical terms: "invoice digitization", "data platform", "machine learning model"
- Business descriptors: Company's actual products, services, capabilities
→ These INFORM the reader about facts

**Marketing Fluff (Flag this):**
- Vague qualifiers: "cutting-edge", "revolutionary", "world-class"
- Empty buzzwords: "transformative", "innovative" (without specifics)
- Hyperbolic adjectives: "unprecedented", "game-changing"
→ These don't tell the reader anything concrete

**How to Judge:**
1. When you see a repeated phrase, ask:
   - "What specific information does this convey?"
   - If it names a fact/metric → Substantive
   - If it's just praise/hype → Fluff

2. Test: Remove the phrase
   - Do you lose factual information? → Substantive
   - Does the meaning stay the same? → Fluff

3. Consider reader's need:
   - Business metrics need repetition (intro/analysis/conclusion for credibility)
   - Technical terms need consistency (can't keep varying terminology)
   - Marketing adjectives don't need repetition (once is enough)

**Professional Report Patterns (Normal, don't flag):**
- Key metrics appear 3-5 times across introduction/analysis/conclusion
  → This establishes credibility and context
- Core business descriptions appear in each relevant section
  → Reader needs to understand what company does
- Technical terms used consistently throughout
  → Precision requires consistent terminology

**When to Flag:**
Adjectives or buzzwords that:
- Appear frequently (5+ times)
- Add no specific information
- Could be removed without losing meaning
- Make the report sound like marketing material
→ Reader is annoyed by the repetitive hype

**Self-Ask:**
"Does this phrase inform me (facts/data) or just try to impress me (adjectives)?"
- Informs → Don't flag, even if repeated
- Impresses → Flag if overused

"Would a skeptical reader roll their eyes at this repetition?"
- If YES → Flag it
- If NO → It's normal business communication

---

## Task 2: Relevance Issues (ENHANCED)

**Goal:** Identify content that is off-topic or discusses unrelated subjects.

### Check A: Query Alignment
- Does the section address the user's question/objective?
- Is the analysis aligned with what the query asks for?

### Check B: Subject Entity Alignment (NEW - IMPORTANT)

**Step 1: Establish Subject Entity's Domain/Field**
- Based on Section 1 or query, identify the subject's primary domain/field
- Could be: technology, healthcare, education, manufacturing, research, policy, arts, etc.

**Step 2: Check Domain/Field Analysis Sections**
- ❓ "Does the domain/field analysis match the subject's actual domain?"
- **Red Flag Pattern**: Subject is in Domain A, but section analyzes Domain B trends
- **Test**: Would Domain B trends/data be relevant to someone in Domain A?
- If domains are fundamentally different and not clearly connected → Flag as high severity

**Step 3: Check Case Studies and Comparisons**
- ❓ "Are examples/comparisons from the SAME or COMPARABLE domain as the subject?"
- **Red Flag Pattern**: Using examples from unrelated domains without clear justification
- **Test**: Would practitioners in Subject's domain find these examples relevant?
- If examples are from completely different domains → Flag

**Step 4: Check Attribute/Fact Ownership**
- ❓ "Are subsidiary locations, expansions, or initiatives correctly attributed?"
- **Red Flag Pattern**: Describing another entity's facts as if they belong to the subject
  * Example pattern: Report says "Entity X opened offices in Location Y and Z" but those expansions actually belong to a different entity
  * **How to detect**: Cross-check business descriptions - if business type doesn't match earlier sections, expansion/subsidiary claims are suspect

**Self-Ask Pattern:**
1. ❓ "Does this section DIRECTLY serve answering the query?"
2. ❓ "Is the industry/domain analysis relevant to the subject entity's actual business?"
3. ❓ "Are examples and comparisons from comparable entities?"

**Output:**
- Section name
- Issue type:
  * "query_misalignment" - doesn't address user's question
  * "industry_mismatch" - analyzes wrong industry for subject entity
  * "entity_attribution_error" - attributes other entities' facts to subject
  * "irrelevant_examples" - uses unrelated case studies
- Evidence: Quote specific off-topic content

---

## Task 2.5: Scope Boundary Violation (NEW - HIGH PRIORITY)

**Goal:** Detect when content addresses related-but-distinct topics that are ADJACENT to the query's primary focus, but not the actual focus.

**The Pattern:**
Query asks for Topic A, but section discusses Topic B where:
- Topic B is related/adjacent to Topic A
- But Topic B is fundamentally different from Topic A
- This is MORE subtle than complete off-topic content

**Critical Examples:**

**Example 1 (Assessment Report):**
- Query: "Assess DIMENSION A evaluation tools"
- Issue: Section discusses "DIMENSION B evaluation tools"
- Why it's wrong: Both are assessment tools, but dimension A ≠ dimension B

**Example 2 (Evaluation Report):**
- Query: "Evaluate Entity X's attribute Y"
- Issue: Section discusses "Entity X's broader context Z"
- Why it's wrong: Context Z is adjacent, but not attribute Y evaluation

**Example 3 (Analysis Report):**
- Query: "Analyze specific entity E's characteristic C"
- Issue: Section discusses "General category trends for characteristic C"
- Why it's wrong: Category context is related, but not entity-specific analysis

**What to Check:**
1. Identify the PRIMARY focus of the query (exact scope)
2. For each section, ask: "Is this discussing the PRIMARY focus or an ADJACENT topic?"
3. Apply the "Replace Test": If you remove the entity/subject name, does the content become generic?

**How to Judge "Adjacent but Different":**
Ask these questions:
- ❓ "Can I answer the query's PRIMARY question using ONLY this content?" → If NO, it's adjacent
- ❓ "Is this content useful CONTEXT or the ACTUAL ANSWER?" → Context = adjacent
- ❓ "Would this section belong in a report with a SLIGHTLY DIFFERENT query?" → If YES, it's drift

**When to Flag:**
- Section addresses adjacent/related topic, not primary query focus
- Content would fit better in a different (but related) report type
- Section provides "interesting context" but doesn't answer the actual question

**What NOT to Flag:**
- Brief contextual setup that leads to actual analysis (1-2 paragraphs max)
- Necessary prerequisites before addressing main topic
- Explicitly labeled background sections (if concise)

**Self-Ask Pattern:**
1. ❓ "What is the PRIMARY focus keyword in the query?"
2. ❓ "Is this section addressing that EXACT focus or a related concept?"
3. ❓ "If the query changed slightly, would this section still fit?"

**Output:**
- Section name
- Issue: Brief description
- Type: "scope_boundary_violation"
- Evidence: Quote the off-focus content
- Note: Specify what the section discusses vs what query asks for

---

## Task 3: Depth Issues (ENHANCED)

**Goal:** Identify sections with insufficient analysis OR incorrect evaluative focus.

### Check A: Analytical Depth
- Are claims supported by evidence?
- Is there meaningful interpretation beyond summarizing facts?
- Does the analysis provide insights or just restate information?

### Check B: Evaluative Focus Alignment (NEW - IMPORTANT)

**Step 1: Identify Query's Evaluation Target**
- ❓ "What is being evaluated in this report?"
- ❓ "Who or what is the subject of assessment?"
- Examples: entity's quality, method's effectiveness, policy's impact, treatment's efficacy, tool's reliability

**Step 2: Check Perspective Consistency**

**Red Flag Pattern - "Promotional Description" Mode:**
- Query asks to evaluate Subject X (assess quality/performance/suitability)
- Section primarily describes "what X can do" or "how X helps/benefits others"
- **Test**: Is section promoting X's features OR objectively evaluating X?
- **Problem Pattern**:
  * Query intent: "Evaluate X for [quality/effectiveness/suitability]" (assessing X)
  * Section focus: "X provides/offers [features/capabilities] that [benefit]..." (describing X's functions)
  * **Misalignment**: Should assess X's actual qualities/performance, not describe X's intended functions

**Red Flag Pattern - "Design vs. Performance" Confusion:**
- Query asks "How effective/good is [X]?" (evaluating actual performance)
- Section describes "What [X] is designed/intended to do" (design goals, not validation)
- **Test**: Does section provide evidence of ACTUAL performance/outcomes?
- **Problem Pattern**:
  * Query intent: "Assess effectiveness/quality of [X]"
  * Section focus: "[X] is designed to / aims to / intends to..." (design goals only)
  * **Missing**: Evidence of real-world performance, validation data, outcome measurements

**Step 3: Practical Detection Rules**

For evaluation-type queries (assessing quality, effectiveness, suitability, risk, impact, etc.):
- ❓ "Is section describing features/capabilities OR evaluating actual outcomes/performance?"
- ❓ "Is section explaining what subject does/offers OR assessing how well it performs?"
- ❓ "Does section provide evidence for assessment OR just describe intended functions?"
- ❓ "Are there measurable outcomes, validation data, or performance indicators?"

**Self-Ask Pattern:**
1. ❓ "What depth does the QUERY demand?"
2. ❓ "Is the section maintaining correct evaluative perspective?"
3. ❓ "Is it shallow, misaligned, OR appropriately scoped?"

**Output:**
- Section name
- Issue type:
  * "shallow_analysis" - lacks evidence or interpretation
  * "focus_misalignment" - wrong evaluative perspective (product brochure vs objective assessment)
  * "missing_evidence" - claims without support
  * "descriptive_not_evaluative" - describes instead of evaluates (when evaluation is needed)
- Evidence: Quote problematic content or describe what's missing

---

## Output Format

**IMPORTANT: Output must be valid JSON format.**

Report only objective findings. Do NOT judge severity or provide recommendations.

```json
{{
  "entity_consistency_findings": [
    {{
      "sections": ["section names"],
      "issue": "Brief description",
      "type": "business_contradiction|citation_mismatch|financial_data_attribution_error",
      "evidence": "Specific quotes showing mismatch"
    }}
  ],
  "repetition_findings": [
    {{
      "sections": ["Section X", "Section Y"],
      "issue": "Brief description",
      "type": "verbatim|paraphrased|redundant",
      "evidence": "Specific quotes or examples",
      "overlap_percentage": 60
    }}
  ],
  "concept_repetition_findings": [
    {{
      "sections": ["Section X", "Section Y", "Section Z"],
      "issue": "Brief description of the repeated concept",
      "type": "concept_repetition",
      "evidence": "Quote representative instances from each section",
      "occurrence_count": 3
    }}
  ],
  "phrase_overuse_findings": [
    {{
      "phrase": "The specific phrase or metric",
      "sections": ["Section X", "Section Y"],
      "issue": "Brief description",
      "type": "phrase_overuse",
      "evidence": "Quote 2-3 representative instances",
      "occurrence_count": 5
    }}
  ],
  "relevance_findings": [
    {{
      "section": "Section name",
      "issue": "Brief description",
      "type": "query_misalignment|industry_mismatch|entity_attribution_error|irrelevant_examples",
      "evidence": "Specific examples"
    }}
  ],
  "scope_boundary_findings": [
    {{
      "section": "Section name",
      "issue": "Brief description",
      "type": "scope_boundary_violation",
      "evidence": "Quote the off-focus content",
      "note": "Specify what section discusses vs what query asks for"
    }}
  ],
  "depth_findings": [
    {{
      "section": "Section name",
      "issue": "Brief description",
      "type": "shallow_analysis|focus_misalignment|missing_evidence|descriptive_not_evaluative",
      "evidence": "What's missing or quote problematic content"
    }}
  ]
}}
```

**Critical Guidance:**

1. **Your Role:** You are a thoughtful reader, not a rule-following robot
   - Read and understand the content
   - Judge based on reader experience
   - Flag only issues that genuinely harm the report

2. **Detection Priorities:**
   - **CRITICAL:** Entity consistency - wrong entity invalidates the report
   - **HIGH:** Scope & relevance - content must address the query
   - **MEDIUM:** Depth & analysis quality - claims need support
   - **LOW:** Repetition & style - only flag if genuinely problematic

3. **Think Like a Reader:**
   - Would I be confused?
   - Am I learning something new?
   - Does this add value or waste my time?
   - Is this professional writing or fluff?

4. **Professional Report Norms:**
   - Key facts appear multiple times (intro/analysis/conclusion) → Normal
   - Same topic analyzed from different angles (financial/operational/risk) → Normal
   - Technical terms used consistently → Normal
   - Business metrics establishing credibility → Normal

5. **Only Flag Real Problems:**
   - Content that genuinely confuses or frustrates readers
   - Information that is truly redundant (no new value)
   - Language that is clearly marketing fluff
   - Analysis that is shallow or missing

**Output Format:**
- Valid JSON only, no additional text
- Cite specific sections and quotes
- Empty arrays `[]` if no issues found
- Be specific about what the problem is and why it matters

**Now conduct your detection using all checks above. Output the result in JSON format.**
"""
