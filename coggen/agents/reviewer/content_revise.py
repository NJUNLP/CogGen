from typing import AsyncGenerator
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
from coggen.prompts import sec_coherence_feedback_prompt
from .content_cog_revise import cog_revise
from .content_format_revise import format_revise
from .content_combine_revise import combine_revise
from .content_factual_revise import factual_revise

class ReviseAgent(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Verify whether the content of each section in the outline matches the plan, and mark sections that need rewriting.
        
        Args:
            ctx: Invocation context
            
        Yields:
            Event: Event stream during agent execution
        """
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Performing content review...")]))
        yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Performing content review..."
                    }}))
        state = ctx.session.state
        query=state['query']
        write_section_list=state.get('write_section_list', [])
        section_name=write_section_list[int(self.name.split("revise_agent_")[-1])]
        web_context=state.get(f'{section_name}_web_search', "")
        current_section_content=state.get(f"next_section_content_{section_name}", "")
        section_id=int(self.name.split("revise_agent_")[-1])
        # section_name=self.name.split("revise_agent_")[-1]
        # urls,first_query_context=await fetch_urls([query])
        # yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"search for {query} done")]))
        # yield Event(author=self.name, 
        #     actions=EventActions(state_delta={'log_state':{
        #         'status':'query',
        #         'query':[query]
        #     }}))
        cog_revise_feedback=await cog_revise(state,section_name)
        format_revise_feedback=await format_revise(state,section_name,section_id)

        factual_revise_feedback=await factual_revise(web_context,current_section_content)

        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"cog_revise_feedback:{cog_revise_feedback}")]))
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"format_revise_feedback:{format_revise_feedback}")]))
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"factual_revise_feedback:{factual_revise_feedback}")]))

        revise_list=[
            {
                'type': 'content',
                'content': cog_revise_feedback
            },
            {
                'type': 'format',
                'content': format_revise_feedback
            },
            {
                'type': 'factual',
                'content': factual_revise_feedback
            }
        ]
        revise_feedback=await combine_revise(state,section_name,revise_list)

        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Review results obtained"
            }}))

        ctx.session.state[f'coherence_feedback_{section_name}']=revise_feedback
        yield Event(author=self.name,actions=EventActions(state_delta={f'coherence_feedback_{section_name}':revise_feedback}))
        feedback_text = f"{sec_coherence_feedback_prompt}\n\n{revise_feedback}"

        # Then add to the message list
        ctx.session.state[f'write_message_{section_name}'].append(
            types.Content(
                role='user', 
                parts=[types.Part(text=feedback_text)]
            )
        )
        yield Event(author=self.name,actions=EventActions(state_delta={f'write_message_{section_name}':ctx.session.state[f'write_message_{section_name}']}))
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Content review completed..."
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

def get_revise_agent(section_id):
    return ReviseAgent(name=f"revise_agent_{section_id}")
