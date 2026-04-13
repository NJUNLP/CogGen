from typing import AsyncGenerator
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
from coggen.utils.web_research import (
    generate_research_queries_unified,
    simplify_results_for_frontend,
    judge_relevant_web_context_section_batch,
)
from coggen.utils.outline import (
    convert_outline_dict2text_wo_summary,
    get_section_plan,
)
from coggen.tools.search import fetch_urls, extract_raw_content
from coggen.utils.context import get_context_manager
from coggen.utils.context_utils import *

class SearchForSectionAgent(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Verify whether the content in each section of the outline matches the plan, and mark sections that need rewriting.
        
        Args:
            ctx: Invocation context
            
        Yields:
            Event: Event stream during agent execution
        """
        state = ctx.session.state
        # Get current outline
        outline = state.get('outline', {})
        title=state.get('title', "")
        write_section_list=state.get('write_section_list', [])
        section_name=write_section_list[int(self.name.split("search_for_")[-1])]
        query=state.get('query', "")
        use_full_search=state.get('use_full_search', False)
        
        # Get current section's webcontext from outline (now it's a fact_list)
        accumulated_facts = []
        sections_list = outline.get('sections_list', [])
        for section in sections_list:
            if section.get('sec_name') == section_name:
                webcontext = section.get('webcontext', [])
                # Compatible with old format (string) and new format (list)
                if isinstance(webcontext, list):
                    accumulated_facts = webcontext.copy()
                break
        
        # If not in outline, fall back to init_web_search
        if not accumulated_facts:
            init_web_search = state.get('init_web_search', [])
            if isinstance(init_web_search, list):
                accumulated_facts = init_web_search.copy()
        outline_text=convert_outline_dict2text_wo_summary(outline)
        
        # Extract current section's detailed plan (for focused summarization)
        current_section_plan = ""
        for section in sections_list:
            if section.get('sec_name') == section_name:
                plan = section.get('plan', "")
                current_section_plan = f"## Section: {section_name}\n{plan}"
                break
        
        history_queries=state.get(f'{section_name}_history_queries', [])
        # Initial notification
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Searching for {section_name} section of {title}...")]))
        max_loop=3
        loop_index=0
        while loop_index<max_loop:
            loop_index+=1
            # Convert fact_list to text to determine if it's sufficient
            facts_context_text = format_facts_to_context(accumulated_facts)
            
            # Build search_context string, specifying that only section_plan content needs to be searched
            section_plan = get_section_plan(outline, section_name)
            search_context = f"""Section to Write: {section_name}

Section Plan (what needs to be covered):
{section_plan}

Please focus on assessing whether the existing content covers the specific requirements outlined in the section plan above."""
            
            # Call the unified query generation function
            status, queries = await generate_research_queries_unified(
                query,
                facts_context_text,
                history_queries,
                search_context
            )
            if status:
                # Save to state
                ctx.session.state[f'{section_name}_web_search']=accumulated_facts
                yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Web content summary saved...")]),
                    actions=EventActions(state_delta={f'{section_name}_web_search':accumulated_facts}))
                yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Web content is sufficient, no need to generate search queries")]))
                break
            if not queries:
                queries=[f"{title}'s {section_name}"]
            
            queries=queries[:4]
            history_queries.extend(queries)
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Generated search queries: {queries}")]))
            yield Event(author=self.name, 
                actions=EventActions(state_delta={'log_state':{
                    'status':'query',
                    'query':queries
                }}))
            urls,sorted_results=await fetch_urls(queries)
            urls,sorted_results=await judge_relevant_web_context_section_batch(sorted_results,query,section_name)
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Found {len(urls)} relevant web pages")]))
            #extract content
            yield Event(author=self.name, 
                actions=EventActions(state_delta={'log_state':{
                    'status':'url',
                    'url':simplify_results_for_frontend(sorted_results)
                }}))
            yield Event(author=self.name, 
                actions=EventActions(state_delta={'log_state':{
                    'status':'log',
                    'log':"Extracting web content..."
                }}))
            # Decide whether to extract raw_content based on use_full_search
            if use_full_search:
                sorted_results=await extract_raw_content(urls,sorted_results)
            
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Summarizing web content...")]))
            yield Event(author=self.name, 
                actions=EventActions(state_delta={'log_state':{
                    'status':'log',
                    'log':"Summarizing web content..."
                }}))
            #web_context_orign=await summarize_web_context_for_section(query,outline_text,section_name,web_context_orign,sorted_results)
            chunks=get_context_manager().process_search_results_url(sorted_results, add_to_pool=False, use_full_search=use_full_search)
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"{section_name}chunks：{len(chunks)}")]))
            
            # Decide how to process chunks based on use_full_search
            if use_full_search:
                all_facts = await summarize_web_context_for_page_section(chunks)
            else:
                from coggen.utils.agent_helpers import chunks_to_facts
                all_facts = chunks_to_facts(chunks)
            
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"all_facts：{all_facts}")]))

            # Add all facts directly to the accumulated list (relevance judgment is deferred to filter_facts_for_section)
            accumulated_facts.extend(all_facts)
            
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"{section_name} web content extraction: extracted {len(all_facts)} facts")])
)
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Web content summarization completed")]))
        
        # Final filtering: deduplication + relevance filtering
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Performing fact deduplication and relevance filtering...")]))
        
        # Step 1: Local fast deduplication (exact match)
        from coggen.utils.context_utils import quick_deduplicate_facts, filter_facts_for_section
        accumulated_facts = quick_deduplicate_facts(accumulated_facts)
        
        # Step 2: AI semantic deduplication + relevance judgment (only when fact count is large enough)
        if len(accumulated_facts) > 5:  # Not worth AI filtering for fewer than 5 items
            accumulated_facts = await filter_facts_for_section(
                accumulated_facts,
                section_name,
                current_section_plan,
                query
            )
        
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Filtering completed: {len(accumulated_facts)} high-quality facts retained")]))
        
        # Save fact list to state (for inheritance during replan)
        ctx.session.state[f'{section_name}_history_queries']=history_queries
        ctx.session.state[f'{section_name}_web_search']=accumulated_facts
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Saved {len(accumulated_facts)} facts...")]),
                    actions=EventActions(state_delta={f'{section_name}_web_search':accumulated_facts,f'{section_name}_history_queries':history_queries}))
        

def get_search_for_section_agent(section_name):
    return SearchForSectionAgent(name=f"search_for_{section_name}")
