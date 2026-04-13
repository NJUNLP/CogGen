from typing import List,Dict,Any,Optional
from datetime import date, datetime, timezone


from typing import List, Dict, Any


def build_get_report_name_messages(query, web_context):
    """
    Build prompt and messages for generating report title
    """
    prompt = f"""Based on the user query and web context, generate an appropriate article title.

User Query: {query}
Web Context: {web_context}

Generate a title that:
- Focuses on the TOPIC and RESEARCH OBJECTIVE rather than specific answers
- Uses descriptive language about what is being investigated or analyzed
- Avoids including specific numerical values, measurements, or technical answers
- Does not attempt to provide conclusions or results in the title
- Is engaging and informative (8-15 words typically)
- **Language Requirement**: The title must be written in the same language as the user query
- Presents the topic as an inquiry or analysis rather than a statement of fact

For technical queries asking for specific values or calculations:
- Frame the title around the analysis process or methodology
- Focus on the subject matter being studied 
- Use phrases like "Analysis of...", "Investigation into...", "Study of..." when appropriate
- Avoid stating specific results, percentages, or numerical conclusions

Output only the title, nothing else.
"""
    messages = [
        {"role": "system", "content": "You are a professional editor skilled at creating compelling and accurate titles that focus on research topics rather than specific conclusions"},
        {"role": "user", "content": prompt}
    ]
    return prompt, messages


def build_check_section_messages(planned, origin_content):
    """
    Build messages list for comparing planned content against actual content
    """
    prompt = f"""Please analyze the following two pieces of content and determine if the "Actual Content" fully and precisely covers the key information and points from the "Planned Content", with strict adherence to the plan's intent, content allocation, and expression requirements.

===Planned Content===
{planned}

===Actual Content===
{origin_content}

Analysis Instructions:
1. Compare the main concepts, facts, and arguments between the two contents.
2. Check if the actual content covers the full scope, depth, and detail of the planned content.
3. Critically evaluate whether the content allocation is appropriate: Are all points placed in the correct section? Is there any content that should belong to another section?
4. Assess whether the expression, emphasis, and logical order of each point strictly follow the plan's intent. Are any planned points weakened, omitted, or unclearly expressed?
5. Identify any opportunities to further optimize the expression, structure, or focus of the actual content based on the plan.

First, provide a brief analysis of the content comparison, including at least one suggestion for improvement, even if the match is good.

Then, conclude with your final determination by including EXACTLY ONE of these classification markers:

CLASSIFICATION: [MATCH] - The actual content fully, accurately, and precisely covers all key points from the planned content, with correct content allocation and expression, and only minor stylistic suggestions.
CLASSIFICATION: [MISMATCH] - The actual content is missing important information, misallocates content, or deviates from the plan's intent in expression, structure, or focus.

Your response MUST include exactly one of these classification markers to be properly processed. Please ensure the marker appears on its own line at the end of your response.
"""


    messages = [
        {"role": "system", "content": "You are an assistant that evaluates content matching. Provide analytical feedback and end with a clear classification marker."},
        {"role": "user", "content": prompt}
    ]
    return messages


sec_plan_revise_prompt = "Please revise your section plan based on the following feedback:"


def build_section_summary_prompt(article_title,section_title,section_content,original_query):
    return (
        "Please create a concise summary for the following completed article section. This summary will be used in the outline structure's 'actual_summary' field.\n\n"
        f"===ARTICLE TITLE===\n{article_title}\n\n"
        f"===SECTION TITLE===\n{section_title}\n\n"
        f"===SECTION CONTENT===\n{section_content}\n\n"
        f"===ORIGINAL QUERY===\n{original_query}\n\n"
        
        "Please follow these requirements when creating the summary:\n\n"
        
        "1. Faithfully reflect original content, without adding information or opinions not present in text\n"
        "2. Comprehensively cover key points, facts, data, and conclusions from section\n"
        "3. Preserve important concepts, methods, or theories discussed in section\n"
        "4. Present information as bullet points, with each point being brief and clear\n"
        "5. Keep total summary length under 200 words\n"
        "6. Use objective and concise language\n"
        "7. No need to ensure coherence between paragraphs, focus on coverage of key points and conciseness\n\n"
        
        "Please output summary content directly, without additional explanations or formatting. The output summary will be used directly to update outline structure."
    )


section_summary_agent_description = "Summarizes the content of a section of a report."
section_summary_agent_instruction = "Summarize the content of the section, including the main points, arguments, and any other relevant information."


def build_plan_feedback_prompt(query,outline_text,just_completed_section_content):
    return (
    "You are a senior research strategy evaluation expert, specializing in evaluating outline analytical value and overall quality. Your mission is to ensure outline can guide generation of high-quality analytical content with both deep insights and cognitive friendliness, optimizing future planning based on completed content. Evaluation priorities: Content Value > Information Adaptation > Cognitive Friendliness > Structural Standards.\n\n"
    
    f"===OVERALL WRITING GOAL / USER'S INITIAL QUERY===\n{query}\n\n"
    
    f"===CURRENT FULL OUTLINE===\n{outline_text}\n\n"
    
    f"===JUST COMPLETED SECTION CONTENT===\n{just_completed_section_content}\n\n"
    
    "**Value-Oriented Outline Assessment Framework**:\n\n"
    
    "Please focus on analyzing all planned_intent fields to ensure they can guide generation of truly valuable in-depth analytical content. Your task is to identify and optimize key issues in outline that affect content value.\n\n"
    
    "**1. Content Value Assessment (Most Important, 60% Weight)**\n"
    "   **Analytical Depth Planning Assessment:**\n"
    "   - ✅/❌ Does planned_intent plan for deep analysis rather than superficial description?\n"
    "   - ✅/❌ Does it plan complete analytical chain of \"current situation→cause→trend→impact→countermeasure\"?\n"
    "   - ✅/❌ Does it plan discussion of problem essentials and driving factor analysis?\n"
    "   - ✅/❌ Based on actual_summary, does completed content's analytical depth meet expectations?\n\n"
    
    "   **Insight Value Planning Assessment:**\n"
    "   - ✅/❌ Does planned_intent plan creation of unique insights and valuable judgments?\n"
    "   - ✅/❌ Does it avoid simple repetition of common views, pursuing unique analytical perspectives?\n"
    "   - ✅/❌ Does it plan identification of controversial points and critical analysis?\n"
    "   - ✅/❌ Based on actual_summary, does completed content provide unique value?\n\n"
    
    "   **Data Support Planning Assessment:**\n"
    "   - ✅/❌ Does planned_intent plan specific data evidence for important viewpoints?\n"
    "   - ✅/❌ Does it plan quantitative analysis and comparative research?\n"
    "   - ✅/❌ Based on actual_summary, is data support in completed content sufficient?\n\n"
    
    "   **Problem Response Assessment:**\n"
    "   - ✅/❌ Does planned_intent directly respond to core concerns of user query?\n"
    "   - ✅/❌ Is it focused on topic, avoiding deviation from core issues?\n"
    "   - ✅/❌ Based on actual_summary, does completed content effectively answer user questions?\n\n"
    
    "**2. Information Adaptation Assessment (20% Weight)**\n"
    "   **Information Honesty Check:**\n"
    "   - ✅/❌ Does planned_intent exceed support scope of available information?\n"
    "   - ✅/❌ Does it avoid planning fabrication of specific data or analytical content?\n"
    "   - ✅/❌ When information is insufficient, does it appropriately adjust analytical complexity?\n"
    "   - ✅/❌ Based on actual_summary, is completed content based on real information?\n\n"
    
    "   **Reasonable Handling When Information Insufficient:**\n"
    "   - ✅/❌ When information is limited, does it acknowledge analytical limitations?\n"
    "   - ✅/❌ Does it plan reasonable inference based on industry common sense?\n"
    "   - ✅/❌ Does it provide planning for further research directions?\n\n"
    
    "**3. Cognitive Friendliness Assessment (15% Weight)**\n"
    "   **Logical Flow Check:**\n"
    "   - ✅/❌ Are logical relationships between planned_intent of sections clear?\n"
    "   - ✅/❌ Does it adopt progressive complexity, establishing cognitive ladder?\n"
    "   - ✅/❌ Is information organization sorted by importance?\n"
    "   - ✅/❌ Based on actual_summary, is logical flow of completed content clear?\n\n"
    
    "   **Understanding Scaffold Check:**\n"
    "   - ✅/❌ Does planned_intent plan cases, analogies and other understanding supports?\n"
    "   - ✅/❌ Do complex concepts plan layered explanations?\n"
    "   - ✅/❌ Do key insights plan prominent presentation?\n\n"
    
    "**4. Structural Standards Assessment (5% Weight)**\n"
    "   **Special Section Type Check:**\n"
    "   - **Introduction Section Requirements**:\n"
    "     * ✅/❌ Is planned_intent extremely concise (maximum 2-3 key points)?\n"
    "     * ✅/❌ Does it only focus on: purpose/objective, scope overview, structure preview?\n"
    "     * ✅/❌ Does it avoid planning detailed analysis, technical details?\n"
    "     * ✅/❌ Based on actual_summary, is introduction content concise (within 2-4 paragraphs)?\n\n"
    
    "   - **Conclusion Section Requirements**:\n"
    "     * ✅/❌ Does planned_intent focus on concise summary of main findings?\n"
    "     * ✅/❌ Does it directly respond to user query and provide clear conclusions?\n"
    "     * ✅/❌ Does it avoid introducing new information or analysis?\n"
    "     * ✅/❌ Based on actual_summary, is conclusion focused and valuable?\n\n"
    
    "   **Content Appropriateness Check:**\n"
    "   - ✅/❌ Is abstraction level of each section's planned_intent appropriate?\n"
    "   - ✅/❌ Is planning for main sections comprehensive but focused?\n"
    "   - ✅/❌ Based on actual_summary, does each section's length match importance?\n"
    "   - ✅/❌ Does completed content align with section type characteristics?\n\n"
    
    "After analysis, please respond in one of following formats:\n\n"
    
    "**Assessment Output Requirements**:\n\n"
    
    "**1. If outline meets value-oriented standards:**\n"
    "```\n"
    "#NO FEEDBACK\n"
    "Outline meets value-oriented quality standards, main advantages:\n"
    "- Content Value: [Specifically describe excellent performance in analytical depth, insight value, data support, problem response]\n"
    "- Information Adaptation: [Confirm honesty and rationality of information use]\n"
    "- Cognitive Friendliness: [Describe good design of logical flow and understanding scaffolds]\n"
    "```\n\n"
    
    "**2. If outline needs optimization:**\n"
    "```\n"
    "#OUTLINE FEEDBACK\n"
    "**Must check item by item according to value-oriented assessment framework, using structured feedback format:**\n\n"
    
    "**【Content Value Assessment】**\n"
    "- Analytical Depth Planning: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n"
    "- Insight Value Planning: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n"
    "- Data Support Planning: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n"
    "- Problem Response Planning: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n\n"
    
    "**【Information Adaptation Assessment】**\n"
    "- Information Honesty: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n"
    "- Information Insufficient Handling: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n\n"
    
    "**【Cognitive Friendliness Assessment】**\n"
    "- Logical Flow: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n"
    "- Understanding Scaffold: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n\n"
    
    "**【Structural Standards Assessment】**\n"
    "- Special Section Type: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n"
    "- Content Appropriateness: ✅/❌ + Specific problem description + planned_intent optimization suggestions\n\n"
    
    "**Example Format:**\n"
    "- Analytical Depth Planning: ❌ Section 2's planned_intent mainly plans current situation description, lacking deep analysis. Suggest optimizing to: 'In-depth analysis of fundamental driving factors of X phenomenon, explore causal relationships of Y and Z, predict development trends in next 3-5 years'.\n"
    "- Information Honesty: ❌ Section 3 plans detailed market data analysis, but available information is limited. Suggest adjusting planned_intent to: 'Conduct preliminary market analysis based on existing information, clearly indicate analytical limitations, propose further research directions'.\n"
    "```\n\n"
    
    "**Important Assessment Requirements**:\n\n"
    "1. **Clear Priorities**: Content value issues > Information adaptation issues > Cognitive friendliness issues > Structural standards issues\n"
    "2. **Value-Oriented**: Focus on whether planned_intent can guide generation of truly valuable in-depth analytical content\n"
    "3. **Information Honesty**: Strictly check if it exceeds information support scope, prevent fabricated content planning\n"
    "4. **Based on Reality**: Use actual_summary to understand completed content quality, optimize planned_intent for future writing\n"
    "5. **Specific and Actionable**: Each ❌ item must provide specific planned_intent optimization suggestions\n"
    "6. **Balanced Consideration**: Ensure deep analysis is planned and presented in cognitively friendly manner\n\n"
    
    "**Special Reminders**:\n"
    "- actual_summary is for reference only, don't make planned_intent match it\n"
    "- Use actual_summary to assess content quality, design better planned_intent to guide future writing\n"
    "- All feedback will be directly applied to outline optimization and content rewriting\n"
    "- Only use #NO FEEDBACK when outline truly meets value-oriented standards\n\n"
    
    "**Remember**: Excellent planned_intent should guide generation of deep insights while ensuring content is honest, reliable and easy to understand."
)


plan_feedback_agent_description = "You are a professional content strategist and editor. Your job is to analyze article outlines and sections to ensure coherence, completeness, and alignment with overall goals. You provide detailed feedback on how to improve outline based on completed sections and remaining work."


outline_check_agent_description = "You are a meticulous outline quality assurance expert. Your task is to carefully check revised outlines for format correctness, parsing accuracy, correct implementation of feedback, and content quality. You will analyze both text and parsed formats to ensure consistency and provide structured feedback with clear improvement recommendations when needed."


def build_outline_check_prompt(query,original_outline,new_outline_txt,parsed_outline):
    return f"""You are a senior research strategy evaluation expert, specializing in evaluating outline revision quality and value improvement. Your task is to ensure revised outline meets requirements in completeness, analytical value and format standards.

## Input Materials
**User Query:** {query}

**Original Outline:** {original_outline}

**New Outline (Text):** {new_outline_txt}

**Parsed Outline:** {parsed_outline}

## Assessment Checklist (Ordered by Importance)

### 1. Completeness Check (Highest Priority - Must Pass)
**Content Logic Completeness Verification:**
- ✅/❌ **Logic Loop Complete**: Does new outline form complete logic loop, able to answer user query self-sufficiently?
- ✅/❌ **Argumentation Chain Complete**: Is logic chain from problem to analysis to conclusion complete without breaks?
- ✅/❌ **Core Problem Coverage**: Does it fully cover core problems and key aspects of user query?
- ✅/❌ **Analytical Depth Sufficient**: Does it provide sufficient analytical depth to support conclusions and insights?

**Content Structure Rationality Verification:**
- ✅/❌ **Introduction-Development-Deepening-Summary Complete**: Does it have clear start, development, deepening and summary?
- ✅/❌ **All Elements Present**: Are all key elements needed to answer user query covered?
- ✅/❌ **Logically Self-Consistent**: Are all parts logically consistent, mutually supporting?

### 2. Content Value Improvement Assessment (60% Weight)
**Analytical Depth Improvement:**
- ✅/❌ Does new outline plan deeper analysis than original outline?
- ✅/❌ Does it strengthen "current situation→cause→trend→impact→countermeasure" analytical chain?
- ✅/❌ Does it add discussion of problem essentials and driving factor analysis?

**Insight Value Improvement:**
- ✅/❌ Does new outline plan more unique insights and valuable judgments?
- ✅/❌ Does it better avoid repetition of common views, pursuing unique analytical perspectives?

**Problem Response Improvement:**
- ✅/❌ Does new outline more directly respond to core concerns of user query?
- ✅/❌ Does it better focus on topic, avoiding deviation from core issues?

### 3. Format Standards Check (20% Weight)
**Basic Format Verification:**
- ✅/❌ Does it correctly use #PLAN and #END markers?
- ✅/❌ Does section numbering use correct "## Section X:" format?
- ✅/❌ Do content points use "-" hyphen format?
- ✅/❌ Is parsed outline structure correct?

### 4. Information Adaptation Assessment (15% Weight)
**Information Honesty:**
- ✅/❌ Does new outline match support scope of available information?
- ✅/❌ Does it avoid planning fabrication of specific data or excessive analysis?

### 5. Cognitive Friendliness Assessment (5% Weight)
**Logical Flow:**
- ✅/❌ Are logical relationships between sections clear?
- ✅/❌ Does it adopt reasonable information organization?

## Assessment Output Requirements

**If new outline passes all checks:**
```
[OUTLINE_REVISION_COMPLETE]
New outline passes completeness and quality checks:
- Completeness Check: ✅ [Explain section completeness and structure completeness]
- Content Value Improvement: ✅ [Explain specific improvements]
- Format Standards: ✅ [Confirm format is correct]
- Information Adaptation: ✅ [Explain information matching level]
```

**If new outline has issues (especially completeness issues):**
```
[OUTLINE_NEEDS_REVISION]

【Completeness Check】(Must Pass)
- Logic Loop Complete: ❌ New outline does not form complete logic loop, cannot self-sufficiently answer user query, missing [specific missing links]
- Argumentation Chain Complete: ❌ Logic chain from problem to analysis to conclusion has breaks, missing [specific break points]
- Core Problem Coverage: ❌ Does not fully cover core problems of user query: [specific missing problems]
- Analytical Depth Sufficient: ❌ Analytical depth insufficient to support valuable conclusions, needs to deepen [specific analysis aspects]
- Introduction-Development-Deepening-Summary Complete: ❌ Missing clear [start/development/deepening/summary] part
- All Elements Present: ❌ Key elements needed to answer user query are missing: [specific missing elements]
- Logically Self-Consistent: ❌ Content parts not logically consistent, contradictions exist: [specific contradictions]

【Content Value Improvement Assessment】
- Analytical Depth Improvement: ✅/❌ + Specific problem + Improvement suggestions
- Insight Value Improvement: ✅/❌ + Specific problem + Improvement suggestions
- Problem Response Improvement: ✅/❌ + Specific problem + Improvement suggestions

【Format Standards Check】
- Basic Format: ✅/❌ + Specific problem + Improvement suggestions

【Information Adaptation Assessment】
- Information Honesty: ✅/❌ + Specific problem + Improvement suggestions

**Key Problem Summary:**
1. **Logic Loop Incomplete**: New outline does not form complete analytical logic loop
2. **Core Problem Coverage Insufficient**: Key problems not fully covered
3. **Argumentation Chain Broken**: Analytical logic has gaps or breaks
4. [Other key problems]

**Fix Suggestions:**
1. **Complete Logic Loop**: Ensure outline can self-sufficiently and completely answer user query
2. **Supplement Key Elements**: Add key analytical elements needed to answer user query
3. **Fix Logic Chain**: Establish complete logic chain from problem to analysis to conclusion
4. **Enhance Content Depth**: Deepen analysis to support valuable conclusions and insights
5. [Other specific suggestions]
```

## Important Check Focus

**Completeness is Bottom Line Requirement:**
- New outline must form complete logic loop, able to answer user query self-sufficiently
- Must cover key elements and analytical dimensions needed to answer user query
- Must establish complete logic chain from problem to analysis to conclusion
- All parts must be logically self-consistent, mutually supporting

**Common Completeness Problem Identification:**
- Logic loop incomplete, cannot self-sufficiently answer user query
- Missing key analytical elements, leading to insufficient argumentation
- Argumentation chain has breaks or gaps
- Core problem coverage insufficient, important aspects omitted
- Content not logically self-consistent, contradictions exist
- Analytical depth insufficient, cannot support valuable conclusions

**Assessment Principles:**
1. **Logic Loop Priority**: Outlines that cannot form logic loop must be rejected
2. **Core Problem Coverage**: Must fully cover core problems of user query
3. **Logic Chain Complete**: Logic from problem to analysis to conclusion must be complete
4. **Content Depth Sufficient**: Analysis must be deep enough to support conclusions

Immediately conduct strict assessment according to above framework, paying special attention to completeness check."""


def build_model_format_prompt(report: str) -> list:
    """
    Construct prompt and messages for formatting academic documents
    """
    prompt = """You are a professional academic document formatting assistant. Please perform only "format normalization" processing on the following Markdown format research report, and never modify the article content or order.

## Task Requirements:

### 1. Section Numbering Format Specification
- Only correct the standard section title numbering format, do not change the actual order and hierarchy of any sections.
- Automatically identify and standardize all section numbering (such as 1, 1.1, 1.1.1, etc.), ensuring continuous and uniform numbering format.
- Section numbering should correspond to heading levels (e.g., `##` -> 1, `###` -> 1.1, `####` -> 1.1.1, etc.).
- **Must preserve the original `#` markers and their following space**, do not delete or merge `#`, and do not remove spaces.
- **Never move any paragraphs such as body text, conclusions, appendices, etc.**; only modify numbering format.

### 2. Visualization Placeholder Format Correction (Critical)
**Fix the following two critical formatting issues for chart/table placeholders:**

**Issue 1: Remove code block wrapping around placeholders**

❌ **Incorrect format** - Three backticks (```) wrapping the placeholder:
   (three backticks here)
   [DATA_VISUALIZATION]
   Figure_Reference_ID: Figure 3-2
   Title: Chart Title
   Chart_Type: Line Chart
   [/DATA_VISUALIZATION]
   (three backticks here)

✅ **Correct format** - Placeholder directly in document, no backticks:
   [DATA_VISUALIZATION]
   Figure_Reference_ID: Figure 3-2
   Title: Chart Title
   Chart_Type: Line Chart
   [/DATA_VISUALIZATION]

**Issue 2: Remove indentation from placeholders**

❌ **Incorrect format** - Leading spaces before placeholder:
   (8+ spaces here)[DATA_VISUALIZATION]
   (8+ spaces here)Figure_Reference_ID: Figure 4.1
   (8+ spaces here)Title: Chart Title
   (8+ spaces here)[/DATA_VISUALIZATION]

✅ **Correct format** - Placeholder flush left, no leading spaces:
   [DATA_VISUALIZATION]
   Figure_Reference_ID: Figure 4.1
   Title: Chart Title
   [/DATA_VISUALIZATION]

**Specific Actions Required:**
- Find all patterns where [DATA_VISUALIZATION] appears inside triple backticks (```)
- Remove the surrounding ``` markers completely
- Find all [DATA_VISUALIZATION] blocks that have leading whitespace/indentation
- Remove ALL leading spaces/tabs so the block starts at column 0
- Ensure every line within the placeholder block is flush left (no leading spaces)
- Apply same rules to [IMAGE]...[/IMAGE] blocks if present
- Keep the content inside placeholders unchanged, only fix positioning
- Do NOT add any new ``` markers around these placeholders

### 3. Basic Format Correction
- Fix basic Markdown syntax errors (headings, list formatting, etc.).
- Unify heading level usage (#, ##, ###, ####).
- Fix obvious line breaks, spacing, and other formatting issues.

### 4. Content Preservation Principles
- **Strictly prohibited from modifying, deleting, or adding any substantive content.**
- **Strictly prohibited from moving sections or paragraph positions.**
- Keep all `<ref:number>` inline reference formats unchanged.
- Keep all `<IMAGE>image description</IMAGE>` image tags unchanged.
- Keep all tables, code blocks, quotes, and other content unchanged.
- **Only modify the formatting/positioning of visualization placeholders, not their content.**

## Important Reminder:
- **Visualization placeholder formatting is critical** - incorrect formatting will cause rendering failures
- **Only correct section numbering format, visualization placeholder positioning, and basic Markdown syntax errors.**
- **Prohibited from deleting or merging `#` in heading lines, prohibited from moving any paragraphs.**
- **Do not modify any substantive content, only do the most basic format optimization.**

## Output Requirements:
- Directly output the processed complete Markdown document, without any explanation.
- Ensure heading lines still contain the original `#` and space, and section order is completely preserved.
- Ensure all `[DATA_VISUALIZATION]` and `[/DATA_VISUALIZATION]` blocks are flush left with no indentation
- Ensure no ``` code blocks wrap around visualization placeholders
- All content remains unchanged, only format issues are corrected.

## Document to be processed:

{report}"""

    messages = [
        {"role": "system", "content": "You are a professional academic document formatting assistant, specializing in section numbering standardization, visualization placeholder formatting, and basic Markdown format correction."}, 
        {"role": "user", "content": prompt.format(report=report)}
    ]
    return messages

