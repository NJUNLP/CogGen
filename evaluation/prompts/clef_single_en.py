"""
CLEF Single-Report Evaluation Prompts (English).

Reuses the same dimension rubrics as the pairwise evaluation to ensure
consistent scoring criteria across both evaluation modes.  Only the
prompt template and task suffix differ (single-report format).

Framework based on Cognitive Load Theory (CLT) and Multimedia Learning Theory (MLT).
"""

# Rubrics and dimension config are shared with pairwise evaluation
from .clef_pairwise_en import (
    COGNITIVE_LOAD_DIMENSIONS,
)

# =============================================================================
# Prompt Templates (single-report specific)
# =============================================================================

MULTIMODAL_EVALUATION_PROMPT_TEMPLATE = """
{query_section}{rubric}

---Separator: Below is the report to be evaluated (including text and charts)---
"""

EVALUATION_TASK_SUFFIX = """
---Separator: End of report content---

[Evaluation Task]
Please strictly follow the scoring rubric above to evaluate this report on the "{dimension_name}" dimension.

**Evaluation Method**:
1. Read the report completely to form an overall quality impression
2. Please understand the intent of the user question and the purpose of the report, and consider whether the report's organization matches these intents and purposes
3. Determine which score range description (1-5 points) the report's overall performance is closer to
4. Score based on overall quality level

Please refer to the description of each score level (1-5 points) in the [Scoring Rubric] section of the rubric above.

[Output Requirements]
Output evaluation results in JSON format (no markdown code block markers):
{{
    "score": <integer from 1-5>,
    "reasoning": "<Detailed reasoning, at least 100 words, must cite specific content from the report>",
    "evidence": ["<Specific evidence 1>", "<Specific evidence 2>", "<Specific evidence 3>"],
    "suggestions": ["<Improvement suggestion 1>", "<Improvement suggestion 2>"]
}}
"""
