from typing import AsyncGenerator
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
import asyncio
import json
from .plan_cog_revise import cog_revise
from .plan_format_revise import format_revise
from .plan_combine_revise import combine_revise

class PlanReviseAgent(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Professionally review the report outline based on a dual-dimension review model.
        
        Args:
            ctx: Invocation context
            
        Yields:
            Event: Event stream during agent execution
        """
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Reviewing outline...")]))
        yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Reviewing outline..."
                    }}))
        
        state = ctx.session.state
        query = state['query']
        outline_dict = state.get("outline", {})
        if outline_dict:
            sanitized_sections = []
            for section in outline_dict.get("sections_list", []):
                sanitized_sections.append({
                    "sec_name": section.get("sec_name", ""),
                    "plan": section.get("plan", "")
                })
            sanitized_outline = {
                "title": outline_dict.get("title", ""),
                "sections_list": sanitized_sections
            }
            outline = json.dumps(sanitized_outline, ensure_ascii=False, indent=2)
        else:
            outline = "{}"
        
        # Execute dual-dimension review in parallel
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Starting content quality review (including completeness)...")]))
        yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Starting content quality review..."
                    }}))
        
        cog_revise_feedback = await cog_revise(query, outline)
        
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Starting structural engineering review...")]))
        yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Starting structural engineering review..."
                    }}))
        
        format_revise_feedback = await format_revise(query, outline)

        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"cog_revise_feedback:{cog_revise_feedback}")]))
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"format_revise_feedback:{format_revise_feedback}")]))

        # Integrate dual-dimension feedback
        revise_list = [
            {
                'type': 'Content quality review (intent/depth/completeness)',
                'content': cog_revise_feedback
            },
            {
                'type': 'Structural engineering review',
                'content': format_revise_feedback
            }
        ]
        
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Integrating dual-dimension review results...")]))
        yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Integrating dual-dimension review results..."
                    }}))
        
        final_feedback = await combine_revise(query, outline, revise_list)

        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Outline review completed"
            }}))

        # Save review results to state
        ctx.session.state['outline_feedback'] = final_feedback
        yield Event(author=self.name, actions=EventActions(state_delta={'outline_feedback': final_feedback}))      
        
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Outline review process completed"
            }}))

def get_plan_revise_agent():
    return PlanReviseAgent(name="plan_revise_agent")
