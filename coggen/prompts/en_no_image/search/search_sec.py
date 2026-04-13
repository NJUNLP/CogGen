def build_check_content_sufficiency_messages(
    current_date_str,
    user_query,
    web_context_orign,
    history_queries,
    search_context: str = ""
):
    """
    Build messages list for determining content sufficiency (first call)
    Focuses on strictly determining content sufficiency, outputting missing information points
    
    Args:
        current_date_str: Current date string
        user_query: User query
        web_context_orign: Existing web content
        history_queries: History query list
        search_context: Search context string for refining retrieval direction
            - For section retrieval: specifies to only retrieve content matching section_plan
            - For init retrieval: can be empty string
    """
    formatted_history = "\n".join(f"- {q}" for q in history_queries) if history_queries else "No queries have been executed yet."
    
    system_instructions = f"""You are a rigorous content quality assessor for research reports. Your goal is to determine if the existing information is sufficient by applying strict verification criteria. You MUST provide your response as a single, valid JSON object. The current date is {current_date_str}."""

    search_context_section = f"""
**Additional Search Context:**
{search_context}
""" if search_context else ""

    user_prompt = f"""
Your task is to assess whether the existing web content is SUFFICIENT for the research needs.

**Priority Directive:** If an **Additional Search Context** block is provided, treat every item inside it as a binding requirement. Coverage of those items determines sufficiency before any other considerations.

**ANALYTICAL APPROACH - Think critically about what's needed:**

Instead of applying a fixed checklist, you should:

1. **Analyze the Research Requirements**: 
   - What type of research is this? (academic analysis, professional evaluation, factual reporting, etc.)
   - What depth and rigor does this research require?
   - What types of information would be essential for a comprehensive, well-supported analysis of this topic?
   - Consider what types of information are standard or essential for this type of research (e.g., analytical frameworks, empirical evidence, precedents/examples, methodologies, contextual information, comparative perspectives, standards/regulations, etc.)

2. **Identify Information Categories Needed**:
   - Think about what a researcher would need to write a thorough, credible report on this topic
   - Consider both explicit requirements (what the query directly asks for) and implicit requirements (what's needed to support rigorous analysis)
   - Identify the types of information, concepts, frameworks, data, or perspectives that would be standard or essential for this type of research
   - Explicitly map each requirement listed in **Additional Search Context** to see whether it is covered

3. **Check for Completeness**:
   - Verify that the content matches the EXACT subject/entity (not similar or related topics)
   - Check if all identified information categories are present and adequately covered
   - Assess whether the depth and detail are sufficient for the research purpose
   - Ensure information is accurate, verifiable, and directly relevant

4. **Identify Gaps**:
   - Distinguish between BREADTH gaps (new topics) and DEPTH gaps (insufficient detail on existing topics)
   
   **For DEPTH gaps (priority when existing content exists):**
   - If content mentions an entity/case/framework BY NAME but only gives outcomes/conclusions
     → Gap: "detailed reasoning/mechanism/process" for that specific entity
   - If content describes WHAT but not HOW/WHY
     → Gap: "causal explanation/mechanism" 
   - If content has facts but lacks analytical frameworks
     → Gap: "theoretical models/systematic frameworks" for analyzing those facts
   
   **For BREADTH gaps (when truly no relevant content):**
   - Missing topic areas that are essential for comprehensive coverage
   
   - Be specific about what type of information is missing and why it's critical
   - Prioritize DEPTH over BREADTH: deepen what we have before seeking new topics
   - Unmet items from **Additional Search Context** should be listed explicitly unless history proves they are unavailable

    **CRITICAL: SEARCH HISTORY ANALYSIS**
    You must check the "History of Executed Queries" below.
    - If a specific information gap has already been targeted by previous queries (e.g., we already searched for "Topic X revenue 2024" and found nothing), YOU MUST NOT mark it as a missing aspect again.
    - Assume that if we searched for it and didn't find it, it's likely not publicly available.
    - In such cases, mark the content as **SUFFICIENT** regarding that specific aspect (accepting the limitation).
    - ONLY mark as INSUFFICIENT if there is a *new* angle or a *different* specific query that hasn't been tried yet.

**Output Format:**

Your entire response MUST be a single JSON object in ONE of these two formats:

    **If content is SUFFICIENT (all essential information categories are present and adequate, OR missing info is unfindable based on history):**
```json
{{
  "status": "sufficient",
      "reason": "Brief explanation of why content is complete (or why further search is unlikely to help)"
}}
```

    **If content is INSUFFICIENT (essential info missing AND promising untried search angles exist):**
```json
{{
  "status": "insufficient",
  "missing_aspects": [
    "Specific description of what type of information is missing and why it's critical for this research",
    "Another missing information category with clear explanation of its importance",
    "Third gap that needs to be filled"
  ],
  "reason": "Brief summary of why content is insufficient"
}}
```

**Critical Guidelines:**
- Be STRICT: When in doubt, mark as insufficient
- Think like an expert researcher: What would you need to write a comprehensive, credible report on this topic?
- **Prioritize DEPTH over BREADTH**: Before requesting new topics, check if existing topics lack depth
- Be SPECIFIC about missing information types:

  **Example of good depth gap identification:**
  "Existing content: 'Study X found that Method A improves outcomes'
   Missing: The mechanism explaining HOW Method A produces these outcomes - what changes in the process and why
   Why critical: Cannot evaluate applicability or compare with alternatives without understanding the causal mechanism"
  
  **Example of avoiding breadth-only expansion:**
  ❌ "Missing: More studies showing similar results" (just adding similar content)
  ✅ "Missing: The detailed methodology and validation process used in Study X" (deepening existing)

  * What category of information is missing? Describe the type clearly (e.g., "detailed reasoning/mechanism for [named case/framework]", "causal explanation of how [process] works", "theoretical models for analyzing [existing facts]")
  * Why is this category critical for this specific research?
  * How does this fill a gap in our current understanding (not just add more examples)?
- List 1-5 most critical missing aspects, prioritized by how much they block comprehensive analysis
- Focus on gaps that would prevent rigorous, well-supported analysis
    - **DO NOT request searches that have already been performed (see History).**

---
**CONTEXT FOR ANALYSIS**

**1. User Query (Research Goal):**
{user_query}
{search_context_section}
    **2. History of Executed Queries:**
    {formatted_history}

    **3. Existing Web Content:**
{web_context_orign if web_context_orign else "No web content available yet."}
---

Provide your JSON response now.
"""

    messages = [
        {"role": "system", "content": system_instructions},
        {"role": "user", "content": user_prompt}
    ]
    return messages


def build_generate_queries_from_gaps_messages(
    current_date_str,
    user_query,
    missing_aspects,
    history_queries,
    search_context: str = "",
    max_queries: int = 5
):
    """
    Build messages list for generating precise queries from missing information (second call)
    
    Args:
        current_date_str: Current date string
        user_query: User query
        missing_aspects: List of missing information points
        history_queries: History query list
        search_context: Search context string for refining retrieval direction
            - For section retrieval: specifies to only retrieve content matching section_plan
            - For init retrieval: can be empty string
        max_queries: Maximum number of queries, default 5
    """
    formatted_history = "\n".join(f"- {q}" for q in history_queries) if history_queries else "No queries have been executed yet."
    formatted_missing = "\n".join(f"{i+1}. {aspect}" for i, aspect in enumerate(missing_aspects))
    
    system_instructions = f"""You are an expert at understanding what information is needed and how to find it through web search. Your goal is to create search queries that will lead to the most relevant and useful information. You MUST provide your response as a single, valid JSON object. The current date is {current_date_str}."""

    search_context_section = f"""
**Additional Search Context:**
{search_context}
""" if search_context else ""

    user_prompt = f"""
Your task is to generate search queries that will help fill the identified information gaps.

**Information Gaps Identified:**
{formatted_missing}

**Understanding How Search Engines Work:**

Search engines primarily match queries to content through:
- **Keyword matching**: They look for pages containing your query terms
- **Term frequency and relevance**: Pages with more occurrences of query terms rank higher
- **Query intent understanding**: Modern engines understand some intent, but keyword matching remains fundamental
- **Natural language processing**: Engines can handle natural language, but keyword-focused queries are more reliable

**What makes a query effective for search engines:**
- **Short, focused queries** (3-8 words) → Better keyword matching precision
- **Actual terminology** → Uses terms that appear in target documents
- **Key identifiers** → Entity names, technical terms, specific concepts
- **Avoid meta-language** → Don't ask "what is X" when you can search for "X" directly
- **Avoid overly complex queries** → Long queries with many concepts dilute keyword matching

**Core Principles for Effective Search Query Design:**

1. **Understand the search intent**: What type of information would best address each gap? Consider:
   - Is this asking for factual data (numbers, dates, names)?
   - Is this asking for explanations (how something works, why something happens)?
   - Is this asking for comparisons or analysis?
   - Is this asking for case studies or examples?

2. **Think about where this information exists**: Different types of information appear in different contexts:
   - Technical details → technical documentation, research papers, product specs
   - Market data → industry reports, financial filings, news articles
   - Case studies → company websites, industry publications, academic papers
   - Explanations → educational content, expert blogs, documentation

3. **Design queries that match how information is written**: 
   - People write about topics using specific terminology
   - Your query should use the terms that appear in the target content
   - Search engines match keywords, so use keywords that appear in relevant documents
   - Avoid meta-language (don't ask "what is" when you can search for the thing itself)
   - Think: "What words would appear in a document that contains this information?"

4. **Balance specificity with discoverability**:
   - Too generic → too many irrelevant results (keyword matching too broad)
   - Too specific → might miss relevant content that uses slightly different wording
   - Include key identifiers (entity names, technical terms) but allow for natural variation
   - Search engines work best with 2-4 key terms that uniquely identify the information need

5. **Consider query efficiency**:
   - One query can address multiple related gaps if they naturally co-occur in content
   - Separate queries are needed when gaps require different information sources or contexts
   - Prioritize gaps that are most critical to the research goal
   - Shorter queries with focused keywords typically perform better than long, complex queries

**Query Design Process:**

For each information gap (or group of related gaps):
1. Identify what type of information is needed
2. Determine what sources likely contain this information
3. Extract the core concepts and key terms
4. Construct a query using terms that would appear in target content
5. Ensure the query is specific enough to be useful but not so narrow that it misses relevant content

**Important Constraints:**
- Generate at most {max_queries} queries total
- Prioritize the most critical information gaps
- Each query should target specific, actionable information needs
- Avoid duplicating queries from the history below
- Queries should be concise (typically 3-10 words) but prioritize effectiveness over brevity

**Output Format:**

Your entire response MUST be a single JSON object:

```json
{{
  "queries": ["query 1", "query 2", ...]
}}
```

---
**CONTEXT FOR QUERY GENERATION**

**1. User Query (Research Goal):**
{user_query}
{search_context_section}
**2. History of Executed Queries (AVOID duplicates):**
{formatted_history}
---

Generate search queries that will effectively address the information gaps identified above. Focus on queries that will lead to high-quality, relevant information sources. Generate at most {max_queries} queries, prioritizing the most critical gaps.
"""

    messages = [
        {"role": "system", "content": system_instructions},
        {"role": "user", "content": user_prompt}
    ]
    return messages


def build_relevance_batch_messages(query, section_name, batch):
    """
    Construct a list of messages for batch judging the relevance of materials to the research topic
    Note: section_name is kept for backwards compatibility but query should already contain the specific topic
    Uses global unique ID system to avoid matching errors
    """
    context_texts = []
    global_ids = []
    
    for context in batch:
        global_id = context.get('_global_id', '?')
        global_ids.append(global_id)
        context_text = f"""
Material {global_id}:
Research Topic: "{query}"
Title: {context['title']}
Url: {context['url']}
Content: {context['content']}
"""
        context_texts.append(context_text)
    
    combined_contexts = "\n".join(context_texts)
    
    # Build ID range description
    id_list = ", ".join(str(gid) for gid in global_ids)
    
    prompt = f"""
You are a professional research assistant, skilled at judging whether materials are relevant to a specific research topic.
Research topic: "{query}"

Now, judge whether each of the following {len(batch)} materials is relevant to the research topic.
{combined_contexts}

**Two-Step Judgment Process:**

**Step 1: Title Relevance Check**
- Read the Title carefully
- If the query mentions a specific entity (company/person/product), check if the Title refers to the SAME entity
  * Pay special attention to company names - they must match exactly
  * Example: "Apple Inc." ≠ "Apple Records" (completely different companies)
  * Example: "Ford Motor" ≠ "Ford Foundation" (different industries, different companies)
- If Title clearly refers to a DIFFERENT entity → Mark as False, skip Step 2
- If Title seems relevant or about the same entity → Proceed to Step 2

**Step 2: Content Quality Check** (only if Title passed Step 1)
- Read the Content to verify it contains useful information
- True: Content has specific data, facts, or details directly usable for research
  * Financial numbers, metrics, evidence, quotes, specific cases
  * Substantive analysis, not just promotional descriptions
- False: Content lacks substance
  * Generic introductions, vague descriptions
  * News/awards without detailed information
  * Cannot answer "What specific insight does this provide?"

**Decision:**
- Title is about DIFFERENT entity → False
- Title is relevant BUT content lacks substance → False  
- Title is relevant AND content has useful data → True

**Output JSON:**
```json
[
  {{"title": "Material title", "id": 0, "query": "research topic", "reason": "Brief explanation of why relevant or not", "relevant": true}},
  {{"title": "Material title", "id": 5, "query": "research topic", "reason": "Brief explanation of why relevant or not", "relevant": false}}
]
```

**IMPORTANT:** Use the exact material IDs shown above ({id_list}). Do NOT renumber them.

Output ONLY the JSON array (no markdown, no explanation). 
For each item, provide:
1. "title": The title of the material
2. "id": The material ID (use the exact ID shown in "Material X:" - one of: {id_list})
3. "query": Repeat the research topic you are judging against (this helps you maintain focus on the correct research target)
4. "reason": Brief explanation (why relevant or not relevant)
5. "relevant": Boolean judgment (true/false)

Now judge:
"""
    
    messages = [
        {"role": "system", "content": "You are an assistant that helps judge the relevance of materials to a research topic."},
        {"role": "user", "content": prompt}
    ]
    return messages


def build_section_summary_messages(chunks_content, page_title="", page_url=""):
    """
    Build messages list for extracting facts from page content (pure extraction, no relevance judgment)
    
    Args:
        chunks_content: Content chunks to summarize
        page_title: Page title (for entity identification)
        page_url: Page URL (for source tracking)
    """
    PROMPT = f"""
You are reading this page:
Title: {page_title}
URL: {page_url}

Content blocks from this page:
{chunks_content}

---

**Task: Extract information as independent, self-contained statements**

Extract each distinct piece of information as a separate statement. Each statement should be understandable on its own. Replace pronouns with actual names.

**CRITICAL: Preserve granularity - DO NOT merge distinct entities, timeframes, or claims**

**When to keep separate (DO NOT merge):**
- Different entities (different papers, products, companies, people, projects)
- Different timeframes (2023 data vs 2024 data vs 2025 data)
- Different claims or findings (even if about the same entity)
- Different sources (Study A vs Study B, even if same conclusion)

**When information naturally belongs together (CAN combine):**
- Multiple attributes of the same entity in the same context (e.g., "Company X revenue $10B, profit $2B, employees 5000 in 2024")
- Clarifying details for the same claim (e.g., methodology details for a study result)

**Make each statement self-identifying:**
- Include enough context so the statement remains accurate when read in isolation
- Preserve qualifiers that distinguish one instance from another (names, dates, conditions, sources)
- Keep distinguishing information that makes each statement unambiguous

**MUST preserve:**
- All numbers and dates
- Data sources (study names, report names, author names, publication sources)
- Sample sizes (n=, sample size, number of participants, survey respondents)
- Timeframes (specific years, time periods, date ranges)
- Methodology (how data was collected, analyzed, validated)
- Qualifying conditions (context, limitations, scope, comparison baselines)

**Example of preserving distinct entities:**
- ❌ Wrong merge: "The project family includes Tool A for task X, Tool B for task Y, and Tool C for task Z"
- ✅ Correct separation:
  - "Tool A focuses on task X and achieves..."
  - "Tool B addresses task Y through..."
  - "Tool C handles task Z by..."

**Example of complete extraction with context:**
- ❌ Incomplete: "Nike achieved 23% sales growth"
- ✅ Complete: "Nike's psychographic micro-segmentation implementation achieved 23% year-over-year digital sales increase in 2024, according to a Single Grain report published in 2024. The study analyzed data from structured surveys (n=50,000) measuring fitness attitudes, fashion interests, and digital engagement, combined with AI-powered behavioral analytics."

Be exhaustive and neutral. Extract ALL information, prioritizing **completeness and detail preservation** over brevity. Optimize for information completeness rather than statement count reduction.

**Output (JSON array):**

```json
[
  {{
    "chunk_id": "chunk_531",
    "fact": "Complete self-contained statement with context..."
  }}
]
```
"""

    messages = [
        {"role": "system", "content": "You extract information from source pages as coherent statements. Combine related data. Preserve all details including sources, sample sizes, timeframes, and methodology. Do not filter by topic. Output JSON array only."},
        {"role": "user", "content": PROMPT}
    ]
    return messages


def create_section_aggregation_prompt(
    query: str,
    outline: str,
    next_section_name: str,
    web_context: str
) -> str:
    """
    Constructs a prompt for aggregating chunk summaries, focusing on retaining the most comprehensive
    information while eliminating redundancy through selective chunk preservation and content deduplication.

    Args:
        query (str): The main research topic or user query.
        outline (str): The complete outline of the report for context.
        next_section_name (str): The specific section to focus the analysis on.
        web_context (str): The concatenated summaries of chunks with their chunk_ids.

    Returns:
        str: The formatted prompt string.
    """
    
    prompt = f"""
You are a section information integration assistant. Your task is to filter and integrate relevant information based on the outline, providing an objective information foundation for writing the target section, without adding any analysis or evaluation.

## Research Topic: "{query}"
**Target Section:** "{next_section_name}"
**Report Outline:**
{outline}

## Source Information:
{web_context}

---
## Task Requirements

Filter and integrate relevant information for target section "{next_section_name}", strictly following these principles:

### Core Principles
1. **Objective Filtering**: Only filter information based on relevance, without quality judgment
2. **Efficient Integration**: Integrate relevant information in the most concise way
3. **Accurate Citation**: Each fact must precisely correspond to its original source
4. **Section Focus**: Only retain information useful for the target section

### Execution Steps

**Step 1: Information Filtering**
- Identify information related to the target section (data, facts, evidence)
- Exclude information more suitable for other sections
- Retain all relevant key data and facts

**Step 2: Deduplication**
- Same information should only be kept once
- When multiple sources have the same information, choose the most detailed version

**Step 3: Immediate Citation**
- Immediately mark <ref:chunk_id> after each specific piece of information
- One citation can only correspond to one chunk_id
- Citations must accurately correspond to the source that supports the information

## Citation Format

**Core Rules**:
1. Immediate citation after information: `data<ref:chunk_X>`
2. One citation per fact: prohibit `<ref:chunk_1,chunk_2>`
3. Every fact must have a citation

**Correct Example**:
Enterprises with digital strategies have a success rate of 78%<ref:chunk_234>, while those without strategies have a success rate of 22%<ref:chunk_235>. Success factors include executive support<ref:chunk_236>, employee training<ref:chunk_237>, and technical infrastructure<ref:chunk_238>. Manufacturing enterprises focus on production process intelligence<ref:chunk_239>, with an investment return cycle of 2.5 years<ref:chunk_240>. Service enterprises prioritize customer experience upgrades<ref:chunk_241>, with investments concentrated on mobile applications and data platforms<ref:chunk_242>.

## Content Filtering Standards

1. **Relevance Judgment**: Information must be directly related to "{next_section_name}" section theme
2. **Exclusion Principle**: Even if relevant, exclude if more suitable for other sections
3. **Deduplication Principle**: Choose the most detailed version of same information, keep only once

## Strictly Prohibited

- ❌ Adding any analysis, evaluation, or speculation (e.g., "research shows", "presents characteristics")
- ❌ Using subjective words (e.g., "closely related", "differentiated characteristics")
- ❌ Adding explanations or summaries not in the original text
- ❌ Omitting citations
- ❌ Including information unrelated to the target section

Remember: Your task is to objectively filter and integrate relevant information for the target section, ensuring that each piece of information can be accurately traced back to the original text. Do not add any content beyond the original text.
"""
    return prompt

def create_section_aggregation_messages(prompt_text):
    messages = [
        {
            "role": "system",
            "content": "You are a section information integration assistant. Your task is to objectively filter and integrate information without adding any analysis or evaluation. You must immediately mark the source <ref:chunk_id> after each piece of information."
        },
        {
            "role": "user",
            "content": prompt_text
        }
    ]
    return messages
