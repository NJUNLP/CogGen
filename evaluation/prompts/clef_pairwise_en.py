"""
CLEF Pairwise Evaluation Prompts (English).

Cognitive Load Evaluation Framework — 5-dimensional pairwise comparison prompts.
Used to compare Report A (Model) vs Report B (Reference) with positive scoring (1-5).

Framework based on Cognitive Load Theory (CLT) and Multimedia Learning Theory (MLT):
  - Dimensions 1-2: Core — evaluate multimodal integration quality
  - Dimensions 3-5: Control — evaluate general report quality
"""

# =============================================================================
# Dimension 1: Visual-Text Semantic Alignment (Core)
# =============================================================================

VISUAL_TEXT_ALIGNMENT_RUBRIC = """
[Evaluation Dimension] Visual-Text Semantic Alignment

[Definition] Evaluate the formal integrity of visual-text integration, focusing on: (1) Reference clarity — whether text explicitly references figures (e.g., "as shown in Figure X", "the chart above illustrates"); (2) Transition smoothness — whether text naturally leads into figures and provides interpretation afterward; (3) Reading flow — whether visual-text switching feels natural and integrated into the narrative.

[Scoring Rubric] 1-5 points

5 points: Seamless visual-text integration with excellent referencing and transitions
Text explicitly references each figure with clear pointers. Figures are naturally introduced by preceding text and followed by interpretation/discussion. The reading flow is smooth — figures feel like integral parts of the narrative, not insertions. Readers never wonder "why is this figure here?"

4 points: Good visual-text integration with clear referencing
Most figures have explicit text references. Transitions into and out of figures are generally smooth. Minor instances where a figure appears without clear introduction or follow-up discussion, but overall the integration is coherent.

3 points: Basic visual-text integration with inconsistent referencing
Some figures have explicit references, others appear without clear textual connection. Transitions are uneven — some figures flow naturally, others feel inserted. Readers can follow along but occasionally lose the connection between text and visuals.

2 points: Weak visual-text integration with poor referencing
Few explicit figure references. Figures often appear abruptly without introduction or interpretation. Text and visuals feel like separate elements rather than an integrated narrative. Readers must work to understand how figures relate to surrounding text.

1 point: Disconnected visual-text presentation
Almost no explicit figure references. Figures appear randomly with no textual connection. Text and visuals are essentially independent — removing figures would not disrupt text flow (indicating poor integration). Readers cannot understand the visual-text relationship.
"""

# =============================================================================
# Dimension 2: Multi-modal Synergy (Core)
# =============================================================================

MULTIMODAL_SYNERGY_RUBRIC = """
[Evaluation Dimension] Multi-modal Synergy

[Definition] Evaluate whether visuals and text work together to create understanding that exceeds what either could achieve alone. Key aspects: (1) Information increment — whether figures provide NEW information/perspectives beyond what text states (not just visual repetition of text content); (2) Complementary roles — whether text explains concepts while figures show data/relationships/patterns; (3) Synergistic effect — whether combining text and figures produces 1+1>2 understanding.

[Key Distinction]
- HIGH synergy: Figure shows data patterns/comparisons that text describes in words -> reader gains both conceptual understanding AND visual evidence
- LOW synergy: Figure merely visualizes what text already fully explains -> figure is decorative, removing it loses nothing
- Ask: "If I remove this figure, would the reader lose important information?" If NO, the figure lacks information increment.

[Scoring Rubric] 1-5 points

5 points: Excellent synergy with strong information increment
Figures provide substantial information beyond text — showing patterns, comparisons, or relationships that text alone cannot efficiently convey. Text and figures have clear division of labor: text explains "why" and "what it means", figures show "what the data looks like". Removing figures would significantly reduce reader understanding. True 1+1>2 effect.

4 points: Good synergy with meaningful information increment
Most figures contribute information beyond text repetition. Text and figures generally complement each other. Some figures may slightly overlap with text content, but overall the combination enhances understanding noticeably.

3 points: Moderate synergy with limited information increment
Figures and text have some complementarity, but several figures mainly visualize what text already states. Information increment is inconsistent — some figures add value, others feel redundant. Removing some figures would not significantly impact understanding.

2 points: Weak synergy, figures largely repeat text
Most figures are visual restatements of text content without adding new information or perspectives. Little division of labor — text and figures say the same things in different formats. Figures feel like illustrations rather than information carriers.

1 point: No synergy, figures are purely decorative
Figures provide no information increment — they simply convert text statements into visual form. Removing all figures would not reduce information content. Text and figures are redundant rather than complementary. No 1+1>2 effect achieved.
"""

# =============================================================================
# Dimension 3: Information Organization Clarity
# =============================================================================

INFORMATION_ORGANIZATION_RUBRIC = """
[Evaluation Dimension] Information Organization Clarity

[Definition] Evaluate whether the report's structure, layout, and logical connections are clear. This includes: (1) Static structure — whether hierarchy is clear and complete; (2) Dynamic flow — whether sections have natural logical progression and smooth transitions. Clear organization can reduce the cognitive cost of visual search and comprehension.

[Scoring Rubric] 1-5 points

5 points: Perfect structure with excellent logical flow
Report structure is complete, hierarchy is clear, sections progress in a natural logical order with smooth transitions between them. Readers can easily follow the reasoning from beginning to end.

4 points: Good structure with reasonable flow
Report structure is basically complete, hierarchy is basically clear, sections have reasonable logical order. Transitions between sections are adequate though not always seamless.

3 points: Average structure, weak logical flow
Report has basic structure, but logical progression between sections is weak. Some sections feel disconnected or the order seems arbitrary. Readers can understand individual sections but may struggle to see how they connect.

2 points: Messy structure, poor flow
Report has some structural elements but lacks clear logical progression. Sections appear randomly ordered, transitions are missing or abrupt. Readers have difficulty following the overall argument.

1 point: No organization, fragmented
Report has almost no structure, sections are like fragments randomly pieced together with no logical connection. Readers cannot understand the overall framework or how parts relate.
"""

# =============================================================================
# Dimension 4: Content Depth and Insight
# =============================================================================

CONTENT_DEPTH_RUBRIC = """
[Evaluation Dimension] Content Depth and Insight

[Definition] Evaluate whether the report provides appropriate depth across all important aspects of the topic. This dimension assesses: (1) Coverage completeness — whether all important facets of the topic are addressed (not just some aspects); (2) Depth balance — whether analysis depth is evenly distributed (not deep on some parts while shallow on others); (3) Analytical quality — whether the report provides mechanism explanations and causal reasoning, not just facts.

[Key Principle]
A well-planned report should comprehensively cover the topic with balanced depth across sections. Signs of poor planning include: some sections with rich analysis while others are superficial; important aspects of the topic missing entirely; depth that doesn't match section importance.

[Important Clarification]
- Depth != Length: A long report with only surface-level facts is NOT deep; a concise report with insightful analysis IS deep
- Focus on analytical quality: mechanism explanations, causal reasoning, and meaningful insights — not word count or section length

[Scoring Rubric] 1-5 points

5 points: Comprehensive coverage with balanced, high-quality depth
Report covers all important aspects of the topic thoroughly. Depth is well-balanced across sections — no section feels significantly more superficial or detailed than others relative to its importance. Each section provides meaningful analysis with mechanism explanations and causal reasoning. Readers gain complete understanding of the topic.

4 points: Good coverage with mostly balanced depth
Report covers most important aspects with good analytical depth. Depth distribution is reasonable, though minor imbalances exist (e.g., one section slightly more detailed than necessary, another slightly thin). Overall, readers get a solid understanding of the topic.

3 points: Incomplete coverage or unbalanced depth
Report has noticeable gaps: either some important aspects of the topic are missing, OR depth is clearly unbalanced (some sections have rich analysis while others are superficial lists). Readers understand parts of the topic well but lack insight into other parts.

2 points: Poor coverage or severely unbalanced depth
Report has significant coverage gaps — multiple important aspects are missing or barely touched. OR depth is severely unbalanced: detailed analysis on minor points while core aspects receive only surface treatment. Readers get fragmented, incomplete understanding.

1 point: Minimal coverage, shallow throughout
Report barely covers the topic — most important aspects are missing. What is covered lacks analytical depth (just facts, no mechanism explanations). Readers cannot form meaningful understanding of the topic.
"""

# =============================================================================
# Dimension 5: Content Relevance and Adaptation
# =============================================================================

CONTENT_RELEVANCE_RUBRIC = """
[Evaluation Dimension] Content Relevance and Adaptation

[Definition] Evaluate whether the report's content is relevant to its stated topic and appropriately structured as a comprehensive report. This dimension assesses: (1) Topic relevance — whether all substantive content relates to the report's subject matter; (2) Appropriate depth — whether the report provides sufficient context, background, and analysis expected of a quality report; (3) Non-redundancy — whether information is presented without excessive repetition across sections.

[Important Clarification]
- Background sections, methodology explanations, data source descriptions, and contextual information are LEGITIMATE parts of a quality report — they should NOT be penalized as "unnecessary content"
- Only penalize content that is truly OFF-TOPIC (unrelated to the subject) or EXCESSIVELY REPETITIVE (same points repeated verbatim multiple times)
- Meta-elements like citations, acknowledgments, and licensing notices are standard academic/journalistic conventions and should be IGNORED in this evaluation (neither rewarded nor penalized)

[Scoring Rubric] 1-5 points

5 points: Highly relevant and well-structured report
All substantive content directly relates to the report topic. Background, analysis, and conclusions form a coherent whole. No off-topic digressions, no excessive repetition. The report covers the topic comprehensively without wandering.

4 points: Mostly relevant with minor issues
Report content is well-aligned with the topic. May have minor digressions or slight repetition, but these do not detract significantly from the overall coherence and relevance.

3 points: Moderately relevant with noticeable issues
Report addresses the topic but includes some off-topic sections or noticeable repetition of the same points across different sections. The core content is relevant but diluted by tangential material.

2 points: Poorly focused on the topic
Report has significant relevance problems: substantial off-topic content, major digressions from the subject matter, or excessive repetition that makes the report feel padded. Readers struggle to extract the relevant information.

1 point: Largely irrelevant or incoherent
Report barely addresses its stated topic. Dominated by off-topic content or so repetitive that little new information is conveyed. The report fails to deliver on its subject matter.
"""

# =============================================================================
# Dimension Configuration
# =============================================================================

COGNITIVE_LOAD_DIMENSIONS = [
    {
        'id': 'visual_text_alignment',
        'name': 'Visual-Text Semantic Alignment',
        'name_en': 'Visual-Text Semantic Alignment',
        'category': 'extraneous_load',
        'role': 'core',
        'rubric': VISUAL_TEXT_ALIGNMENT_RUBRIC,
        'weight': 1.0,
    },
    {
        'id': 'multimodal_synergy',
        'name': 'Multi-modal Synergy',
        'name_en': 'Multi-modal Synergy',
        'category': 'extraneous_load+germane_load',
        'role': 'core',
        'rubric': MULTIMODAL_SYNERGY_RUBRIC,
        'weight': 1.0,
    },
    {
        'id': 'information_organization',
        'name': 'Information Organization Clarity',
        'name_en': 'Information Organization Clarity',
        'category': 'extraneous_load',
        'role': 'control',
        'rubric': INFORMATION_ORGANIZATION_RUBRIC,
        'weight': 1.0,
    },
    {
        'id': 'content_depth',
        'name': 'Content Depth and Insight',
        'name_en': 'Content Depth and Insight',
        'category': 'germane_load',
        'role': 'control',
        'rubric': CONTENT_DEPTH_RUBRIC,
        'weight': 1.0,
    },
    {
        'id': 'content_relevance',
        'name': 'Content Relevance and Adaptation',
        'name_en': 'Content Relevance and Adaptation',
        'category': 'extraneous_load+intrinsic_load',
        'role': 'control',
        'rubric': CONTENT_RELEVANCE_RUBRIC,
        'weight': 1.0,
    },
]


# Pairwise evaluation prompt template
# Order: Rubric (beginning) -> Two reports (middle, inserted via _call_llm) -> Task instruction (end)
PAIRWISE_MULTIMODAL_EVALUATION_PROMPT_TEMPLATE = """
{query_section}{rubric}

---Separator: Below are two reports to be compared on the same dimension (including text and charts)---
"""


# Pairwise evaluation task instruction
PAIRWISE_EVALUATION_TASK_SUFFIX = """
---Separator: End of two report contents---

[Evaluation Task]
You need to **simultaneously** evaluate Report A (Model Report) and Report B (Reference Report) on the "{dimension_name}" dimension, and provide relative advantage judgment.

**Evaluation Method**:
1. Read both reports completely to form an overall quality impression
2. Please understand the intent of the user question and the purpose of the report, and consider whether the report's organization matches these intents and purposes
3. Determine which score range description (1-5 points) each report's overall performance is closer to
4. Score based on overall quality level

Please refer to the description of each score level (1-5 points) in the [Scoring Rubric] section of the rubric above, and determine:
- Which score range (integer between 1-5) Report A's overall performance on this dimension is closer to
- Which score range Report B's overall performance on this dimension is closer to
- Which one is overall better on this dimension, and what are the reasons

[Output Requirements]
Please output the comparison results in JSON format (do not include markdown code block markers):
{{
    "model_score": <integer from 1-5>,
    "reference_score": <integer from 1-5>,
    "reasoning": "<Detailed comparison reasoning process, at least 150 words, comprehensively explaining the advantages and disadvantages of both reports and overall differences>",
    "evidence_model": ["<Specific evidence 1 from model report>", "<Specific evidence 2 from model report>"],
    "evidence_reference": ["<Specific evidence 1 from reference report>", "<Specific evidence 2 from reference report>"],
    "suggestions_model": ["<Specific improvement suggestion 1 for model report>", "<Specific improvement suggestion 2>"],
    "suggestions_reference": ["<Specific improvement suggestion 1 for reference report>", "<Specific improvement suggestion 2>"]
}}
"""
