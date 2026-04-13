
def build_is_related_to_query_batch_prompt(batch, query):
    """
    Construct the prompt and messages for batch relevance judgment (JSON format)
    Uses global unique ID system to avoid matching errors
    """
    context_texts = []
    global_ids = []
    
    for context in batch:
        global_id = context.get('_global_id', '?')
        global_ids.append(global_id)
        context_text = f"""
{{
  "id": {global_id},
  "title": "{context['title']}...",
  "content": "{context['content']}..."
}}"""
        context_texts.append(context_text)
    
    combined_contexts = ",\n".join(context_texts)
    
    # Build ID range description
    id_list = ", ".join(str(gid) for gid in global_ids)
    
    prompt = f"""
You are a professional research assistant, skilled at judging whether materials are relevant to a specific research topic.
Research topic: "{query}"

**Materials:**
[
{combined_contexts}
]

**Two-Step Judgment Process:**

**Step 1: Title Relevance Check**
- Read the Title carefully
- If the query mentions a specific entity (company/person/product), check if the Title refers to the SAME entity
  * Pay special attention to Chinese company names - they must match exactly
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
  {{"title": "Material title", "id": 0, "reason": "Brief explanation of why relevant or not", "relevant": true}},
  {{"title": "Material title", "id": 5, "reason": "Brief explanation of why relevant or not", "relevant": false}}
]
```

**IMPORTANT:** Use the exact material IDs shown above ({id_list}). Do NOT renumber them.

Output ONLY the JSON array (no markdown, no explanation). 
For each item, provide:
1. "title": The title of the material
2. "id": The material ID (use the exact ID from the materials list - one of: {id_list})
3. "reason": Brief explanation (why relevant or not relevant)
4. "relevant": Boolean judgment (true/false)

Now judge:
"""
    messages = [
        {"role": "system", "content": "You are an assistant that outputs structured JSON judgments."},
        {"role": "user", "content": prompt}
    ]
    return prompt, messages


def create_report_info_aggregation_messages(query: str, web_context: str):
    """
    Generate prompts for whole report information aggregation.
    Args:
        query (str): User's research topic or question
        web_context (str): All web content to be aggregated (with chunk_id)
    Returns:
        str: Formatted prompt
    """
    prompt = f"""
You are an information integration assistant. Your task is to objectively summarize and integrate the provided information without adding any personal analysis or evaluation.

## Research Topic: "{query}"

## Source Information:
{web_context}

---
## Task Requirements

Integrate the above information efficiently, strictly following these principles:

### Core Principles
1. **Objective Summary**: Only summarize information from the original text, without adding any evaluation, analysis, or speculation
2. **Efficient Refinement**: Integrate information in the most concise way, avoiding redundancy
3. **Accurate Citation**: Each fact must precisely correspond to the original source

### Execution Steps

**Step 1: Information Integration**
- Merge similar or related information
- Retain all key data, dates, and numbers
- Organize information by logical relationships (e.g., chronological order, cause-and-effect relationships)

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
Artificial intelligence in medical diagnosis has an accuracy rate of 95%<ref:chunk_123>, using deep learning algorithms<ref:chunk_125> and large-scale medical datasets<ref:chunk_126>. The lung CT diagnosis system has an accuracy rate of 94.5% for identifying early-stage lung cancer<ref:chunk_129>, and the fundus disease screening system has been deployed in over 200 hospitals<ref:chunk_131>.

## Strictly Prohibited

- ❌ Adding evaluative words (e.g., "excellent performance", "significant importance")
- ❌ Using speculative language (e.g., "possibly", "expected", "experts believe")
- ❌ Adding analysis or explanations not present in the original text
- ❌ Using vague expressions without providing specific sources
- ❌ Omitting citations

Remember: Your task is to objectively and efficiently summarize information, ensuring that each piece of information can be accurately traced back to the original text. Do not add any content beyond the original text.
"""
    messages = [
        {
            "role": "system",
            "content": "You are an information integration assistant. Your task is to objectively summarize the provided information without adding any analysis or evaluation. You must immediately mark the source <ref:chunk_id> after each piece of information."
        },
        {
            "role": "user",
            "content": prompt
        }
    ]
    return messages


def create_web_context_summary_prompt_query(
    query: str,
    web_context: str,
    page_title: str = "",
    page_url: str = ""
) -> str:
    """
    Construct a prompt focused on extracting facts from web content chunks for research query.

    Args:
        query (str): The user's original query or research question
        web_context (str): The web content chunks to be summarized
        page_title (str): Page title (for entity verification)
        page_url (str): Page URL (for entity verification)

    Returns:
        str: Formatted prompt string
    """
    
    prompt = f"""
You are reading this page:
Title: {page_title if page_title else "Unknown"}
URL: {page_url if page_url else "Unknown"}

Content chunks from this page:
{web_context}

---

**Task: Extract independently understandable facts**

Extract facts that can be understood without context. Replace pronouns/references with actual entity names from the page. Preserve all numbers and dates exactly. Group related information efficiently.

After extraction, mark relevance to: {query}

---

## Output Format (JSON array):

```json
[
  {{
    "fact": "Stellar Manufacturing 2023 revenue $4.27B (+8.5%), net profit $780M (+12.3%), operating margin 18.3%",
    "chunk_id": "chunk_001",
    "relevance": "relevant"
  }},
  {{
    "fact": "Porter's Five Forces model evaluates five dimensions: supplier power, buyer power, threat of new entrants, threat of substitutes, and competitive rivalry",
    "chunk_id": "chunk_003",
    "relevance": "relevant"
  }},
  {{
    "fact": "Blue Ocean Energy Group headquartered in Hamburg, Germany, specializing in offshore wind equipment, 2023 revenue €6.5B",
    "chunk_id": "chunk_007",
    "relevance": "irrelevant"
  }}
]
```

**Fields:**
- `fact`: Complete statement (pure text, NO <ref:> tags)
- `chunk_id`: Source identifier (string or array for multiple sources)
- `relevance`: "relevant" or "irrelevant"

Preserve all original information. Group efficiently. Output valid JSON array.
"""
    return prompt

def create_web_context_summary_messages(prompt_text):
    messages = [
            {
                "role": "system",
                "content": "You are a professional information summarization assistant. Your task is to accurately summarize important information from text chunks that are relevant to the research topic, while clearly marking irrelevant content."
            },
            {
                "role": "user",
                "content": prompt_text
            }
        ]
    return messages


def build_filter_facts_prompt(query: str, section_name: str, section_plan: str, facts_list: str, total_count: int) -> str:
    """
    Build fact filtering and aggregation prompt (outputs refined fact text directly)
    
    Args:
        query: Research topic
        section_name: Section name
        section_plan: Section detailed plan
        facts_list: Fact list text (format per line: [chunk_id] fact content)
        total_count: Total fact count
    
    Returns:
        Prompt text
    """
    prompt = f"""
You are a research assistant tasked with filtering and aggregating facts for a specific report section.

## Research Context

**Research Topic:** {query}

**Target Section:** {section_name}

**Section Plan:**
{section_plan}

---

## Facts to Process ({total_count} total)

Each fact has a unique chunk_id in brackets:

{facts_list}

---

## Your Task

Process the above facts through 3 steps:

### Step 1: Relevance Filtering
Remove facts that are:
- About different entities (wrong company/product/topic)
- Relevant to research topic but NOT this specific section
- Generic/vague statements with no actionable data

### Step 2: Semantic Aggregation
Merge facts that convey the SAME or RELATED information:
- **Merge duplicates**: Same data with different wording → One concise fact
- **Merge complementary facts**: Related data points → One comprehensive fact
- **Resolve conflicts**: Contradictory data → Keep most reliable version (more specific, more context, official source)

**Aggregation Examples:**
- Input: [chunk_abc] "Revenue $42.7B" + [chunk_def] "42.7B revenue in 2023" + [chunk_ghi] "Revenue growth 8.5%"
- Output: "2023 revenue was $42.7B, up 8.5% year-over-year" (chunk_ids: ["chunk_abc", "chunk_def", "chunk_ghi"])

- Input: [chunk_123] "Founded 2015" + [chunk_456] "Founded 2018 according to SEC filing"
- Output: "Founded in 2018 (per SEC filing)" (chunk_ids: ["chunk_456"], more reliable)

### Step 3: Concise Rewriting
For each aggregated fact:
- Keep all critical data (numbers, dates, names)
- **CRITICAL: Preserve data sources, sample sizes, timeframes, and methodology** - these prevent information from being taken out of context
- Remove redundant wording ONLY, not essential details
- **No strict length limit** - prioritize completeness over brevity; use as many sentences as needed to preserve all essential details
- Use clear, professional language

---

## Output Format (CRITICAL)

Output ONLY a JSON object (no markdown, no extra text):

```json
{{
  "filtered_facts": [
    {{
      "fact": "Concise aggregated fact text with all key data",
      "chunk_id": ["chunk_abc", "chunk_def", "chunk_ghi"]
    }},
    {{
      "fact": "Another aggregated fact from single source",
      "chunk_id": ["chunk_xyz"]
    }}
  ],
  "statistics": {{
    "original": {total_count},
    "kept": 15,
    "removed_irrelevant": 10,
    "merged_groups": 8
  }}
}}
```

**Field Definitions:**
- `filtered_facts`: Array of aggregated facts
  - `fact`: The aggregated and refined fact text (keep all numbers/dates, sources, sample sizes, timeframes, methodology - use as many sentences as needed)
  - `chunk_id`: Array of chunk_ids from source facts (list all chunks that were merged)
- `statistics`: Summary of filtering/aggregation
  - `original`: Total input facts
  - `kept`: Number of output facts (after aggregation)
  - `removed_irrelevant`: Number of facts removed for irrelevance
  - `merged_groups`: Number of aggregation operations (how many times multiple facts merged into one)

**Important Guidelines:**
- **Merge duplicates and related information naturally** - compression is a result, not a goal
- Never lose critical data (numbers, dates, specific names, data sources, sample sizes, timeframes, methodology)
- Each output fact should be self-contained and complete, not just information-dense
- **Prevent out-of-context usage**: Preserve qualifying conditions, scope, limitations, and comparison baselines
- Merge facts that convey the same or related information, but only when merging preserves all essential details
- If facts are distinct or merging would lose important context, keep them separate
- Always include chunk_id as an array, even if it's just one source

---

**Now process the {total_count} facts and output the aggregated result in JSON format.**
"""
    return prompt


def build_filter_facts_messages(query: str, section_name: str, section_plan: str, facts_list: str, total_count: int) -> list:
    """
    Build complete messages for fact filtering and aggregation
    
    Args:
        query: Research topic
        section_name: Section name
        section_plan: Section detailed plan
        facts_list: Fact list text (format per line: [id] fact content)
        total_count: Total fact count
    
    Returns:
        Messages list
    """
    prompt = build_filter_facts_prompt(query, section_name, section_plan, facts_list, total_count)
    
    messages = [
        {
            "role": "system",
            "content": "You are a research assistant specialized in filtering, aggregating, and refining facts. Preserve all essential details including data sources, sample sizes, timeframes, and methodology to prevent information from being taken out of context. Output only valid JSON."
        },
        {
            "role": "user",
            "content": prompt
        }
    ]
    
    return messages


