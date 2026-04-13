from typing import AsyncGenerator
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
from coggen.utils.web_research import (
    combine_same_result,
    judge_relevant_web_context_query_batch,
    simplify_results_for_frontend,
    generate_research_queries_unified
)
from coggen.tools.search import fetch_urls
from coggen.utils.context import get_context_manager
from coggen.utils.context_utils import summarize_web_context_for_page_section

class InitResearchAgent(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Verify whether the content in each section of the outline matches the plan, and mark sections that need rewriting.
        
        Args:
            ctx: Invocation context
            
        Yields:
            Event: Event stream during agent execution
        """
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Performing initial research...")]))
        yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Performing initial research..."
                    }}))
        state = ctx.session.state
        query=state['query']
        use_full_search=state.get('use_full_search', False)
        # urls,first_query_context=await fetch_urls([query])
        # yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"search for {query} done")]))
        # yield Event(author=self.name, 
        #     actions=EventActions(state_delta={'log_state':{
        #         'status':'query',
        #         'query':[query]
        #     }}))
        max_loop=3
        loop_index=0
        web_context=[]  # Changed to list to store facts
        history_queries = []  # Save historical queries
        # Provide a clear search_context for init search, to prevent the model from being easily satisfied due to "not knowing what to look for"
        search_context = f"""
Initial Research Phase for: {query}
Goal: Gather comprehensive background information, key facts, definitions, and major perspectives.
Requirement: Ensure we have a solid foundation to build a detailed report structure.
"""
        
        while loop_index<max_loop:
            loop_index+=1
            # Convert fact_list to text to determine if information is sufficient
            from coggen.utils.context_utils import format_facts_to_context
            # Only use relevant facts for judgment
            #relevant_facts_for_check = [f for f in web_context if f.get('relevance') == 'relevant']
            context_text = format_facts_to_context(web_context)
            
            # Call the unified query generation function
            status, sub_queries = await generate_research_queries_unified(
                query,
                context_text,
                history_queries,
                search_context
            )
            
            if status:
                yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Existing information is sufficient, no need to generate sub-queries")]))
                break
            
            if not sub_queries:
                yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Failed to generate queries")]))
                break
            
            # Limit query count
            sub_queries = sub_queries[:3]
            # Update historical queries
            history_queries.extend(sub_queries)
            
            yield Event(author=self.name, 
                actions=EventActions(state_delta={'log_state':{
                    'status':'query',
                    'query':sub_queries
                }}))
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Generated {len(sub_queries)} sub-queries")]))
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"query: {sub_queries}")]))
            urls,sorted_results=await fetch_urls(sub_queries[:5])
            sorted_results=combine_same_result(sorted_results)

            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Checking if web content is relevant to the query...")]))
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"sorted_results: {sorted_results}")]))

            input_query='\t'.join(sub_queries)

            urls,sorted_results=await judge_relevant_web_context_query_batch(sorted_results,query)
            #sorted_results=await extract_raw_content(urls,sorted_results)
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Found {len(urls)} relevant web pages")]))
            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"urls: {urls}")]))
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
            
            #Add context to shared pool
            all_chunks=get_context_manager().process_search_results_url(sorted_results,add_to_pool=True,use_full_search=use_full_search)
            
            # Decide how to process chunks based on use_full_search
            if use_full_search:
                page_facts = await summarize_web_context_for_page_section(all_chunks)
            else:
                from coggen.utils.agent_helpers import chunks_to_facts
                page_facts = chunks_to_facts(all_chunks)
            
            web_context.extend(page_facts)
        
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Extracted {len(web_context)} facts")]))
        
        # Final filtering: deduplication + relevance judgment + conflict resolution
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Performing fact deduplication and relevance filtering...")]))
        
        from coggen.utils.context_utils import quick_deduplicate_facts, filter_facts_for_section
        # Step 1: Local fast deduplication
        web_context = quick_deduplicate_facts(web_context)
        
        # Step 2: AI semantic deduplication + relevance judgment (unified processing)
        if len(web_context) > 5:
            # Use a generic section_plan for init phase (for relevance judgment, deduplication, and conflict detection)
            init_plan = f"Initial research for: {query}\n\nKeep facts relevant to this research topic. Remove duplicates and resolve conflicts by keeping the most reliable version."
            web_context = await filter_facts_for_section(
                web_context,
                "Initial Research",
                init_plan,
                query
            )
        
        relevant_facts = web_context
        
        # Save fact list to state
        ctx.session.state[f'init_web_search'] = relevant_facts
        yield Event(author=self.name, actions=EventActions(state_delta={'init_web_search': relevant_facts}))
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Deduplication and conflict resolution completed, {len(relevant_facts)} high-quality facts retained")]))
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Search completed...")]))
        # if state.get("title"):
        #     title=state.get("title")
        # else:
        #     title_dict=await get_report_name(ToolContext(ctx))
        #     title=title_dict['title']
        # ctx.session.state['report']="#"+title+"\n\n"
        # yield Event(author=self.name, 
        #     actions=EventActions(state_delta={'log_state':{
        #         'status':'log',
        #         'log':f"Report title set to: {title}"
        #     }}))
        #generate report
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Generating outline..."
            }}))
        
        # report=await generate_report(tool_context=ToolContext(ctx))
        # init_report=report['report']
        # ctx.session.state['init_report'] = init_report
        # yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Initial report generated...")]),
        #             actions=EventActions(state_delta={f'init_report': init_report}))
        # yield Event(author=self.name, 
        #     actions=EventActions(state_delta={'log_state':{
        #         'status':'log',
        #         'log':"Outline generation completed..."
        #     }}))

def get_init_research_agent():
    return InitResearchAgent(name="init_research_agent")
