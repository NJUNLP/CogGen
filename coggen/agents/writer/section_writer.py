from coggen.agents.reviewer.content_revise import get_revise_agent
from coggen.utils.xml_parser import extract_article_content

from datetime import datetime, timezone
from google.adk.agents import Agent, LoopAgent, BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.models import LlmResponse, LlmRequest

from coggen.utils.agent_helpers import sanitize_llm_contents, sanitize_llm_text

from coggen.config import WRITING_MODEL, TEMPERATURE
from typing import Optional
from google.adk.events import Event, EventActions
from google.adk.agents.invocation_context import InvocationContext
from typing import AsyncGenerator
from coggen.utils.adk_helpers import convert_content_list
from coggen.utils.outline import update_section_actual_summary, convert_outline_dict2text_wo_summary, get_report_with_outline
from google.adk.agents.sequential_agent import SequentialAgent
from coggen.agents.writer.content_cleanup import cleanup_section_meta_commentary
from coggen.utils.lock import outline_lock
from coggen.prompts import *

def after_write_callback(callback_context: CallbackContext) -> Optional[types.Content]:
    """
    Logs exit from an agent and checks 'add_concluding_note' in session state.
    If True, returns new Content to *replace* the agent's original output.
    If False or not present, returns None, allowing the agent's original output to be used.
    """
    agent_name = callback_context.agent_name
    invocation_id = callback_context.invocation_id
    write_section_list=callback_context.state.get('write_section_list', {})
    section_name=write_section_list[int(agent_name.split("write_next_section_agent_")[-1])]

    print(f"\n[Callback] Exiting agent: {agent_name} (Inv: {invocation_id})")
    # Use xml_parser to parse output (supports both new XML format and old #OUTPUT format)
    raw_content = callback_context.state[f'next_section_content_{section_name}']
    section_content = extract_article_content(raw_content)
    #callback_context.state[f'write_message_{section_name}'].append(types.Content(role='model', parts=[types.Part(text=section_content)]))

    #Modify context management: always overwrite model reply to avoid overly long conversation list
    message_list=callback_context.state.get(f'write_message_{section_name}', [])
    callback_context.state[f'write_message_{section_name}']=[message_list[0],types.Content(role='model', parts=[types.Part(text=sanitize_llm_text(section_content))])]

    callback_context.state[f'next_section_content_{section_name}']=section_content
    # Note: Final storage to state[section_name] is now handled by SectionCleanupAgent
    return None


def before_write_section_callback(callback_context: CallbackContext, llm_request: LlmRequest) -> Optional[LlmResponse]:
    agent_name = callback_context.agent_name
    write_section_list=callback_context.state.get('write_section_list', {})
    section_name=write_section_list[int(agent_name.split("write_next_section_agent_")[-1])]
    print(f"[Callback] Before model call for agent: {agent_name}")
    if callback_context.state.get(f'write_message_{section_name}'):
        llm_request.contents = callback_context.state[f'write_message_{section_name}']
        llm_request.contents=convert_content_list(llm_request.contents)
        print(f"Modified llm_request.contents for write_next_section_agent_{section_name} - all context embedded in prompt")
        sanitize_llm_contents(llm_request.contents)
        return None

    # Get context information
    current_main_section_number=int(agent_name.split("write_next_section_agent_")[-1])
    query=callback_context.state.get("query", "")
    outline = callback_context.state.get("outline", {})
    overall_plan = convert_outline_dict2text_wo_summary(outline)
    
    # Get current section's plan from outline to ensure using the plan after combine_plan integration
    current_section_plan_details = ""
    for section in outline.get("sections_list", []):
        if section.get("sec_name") == section_name:
            current_section_plan_details = section.get("plan", "")
            research_info_list = section.get("webcontext", [])
            break
    
    # Get fact list and convert to text format
    from coggen.utils.context_utils import format_facts_to_context
    if not research_info_list:
        research_info_list = callback_context.state.get(f'{section_name}_web_search', [])

    research_info = format_facts_to_context(research_info_list)

    
    next_section_title = section_name
    next_section_origin=callback_context.state.get(next_section_title, "")
    current_date_str = datetime.now(timezone.utc).strftime('%B %d, %Y')
    coherence_feedback = callback_context.state.get(f"coherence_feedback_{section_name}", "")
    original_report = get_report_with_outline(callback_context.state)
    # Get dynamic role description (if available)
    writing_role = callback_context.state.get('writing_role', None)
    
    prompt=build_write_section_prompt(query,overall_plan,current_date_str,next_section_origin,research_info,next_section_title,current_main_section_number,current_section_plan_details,writing_role,original_report)
    # Set request content - now only need to send one message containing all information
    llm_request.contents = [types.Content(role='user', parts=[types.Part(text=prompt)])]
    callback_context.state[f'write_message_{section_name}']=llm_request.contents
    print(f"Modified llm_request.contents for write_next_section_agent_{section_name} - all context embedded in prompt")
    sanitize_llm_contents(llm_request.contents)
    return None


current_date_str=datetime.now(timezone.utc).strftime('%B %d, %Y')


class CheckCoherenceFeedbackAndEscalate(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        write_section_list=ctx.session.state.get('write_section_list', [])
        section_name=write_section_list[int(self.name.split("check_coherence_feedback_")[-1])]
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Checking writing content for {section_name}..."
            }}))
        feedback = ctx.session.state.get(f"coherence_feedback_{section_name}", "fail")
        should_stop = ("FEEDBACK: SUCCESS" in feedback)
        if should_stop:
            ctx.session.state[f'coherence_feedback_{section_name}'] = ""
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Completed {section_name}"
            }}))
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Summarizing {section_name} content"
            }}))
        else:
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Writing content for {section_name} needs rewriting..."
            }}))
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Rewriting {section_name} content"
            }}))
        yield Event(author=self.name, actions=EventActions(escalate=should_stop))


class SectionCleanupAgent(BaseAgent):
    """
    Clean section content by removing meta-commentary and self-referential statements,
    then store the cleaned content to state
    """
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        write_section_list = ctx.session.state.get('write_section_list', {})
        section_id = int(self.name.split("section_cleanup_agent_")[-1])
        section_name = write_section_list[section_id]
        
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Cleaning section meta-commentary: {section_name}"
            }}))
        
        raw_content = ctx.session.state.get(f'next_section_content_{section_name}', '')
        section_content = extract_article_content(raw_content)
        cleaned_content = await cleanup_section_meta_commentary(section_name, section_content)
        
        ctx.session.state[f'{section_name}'] = cleaned_content
        
        with outline_lock:
            ctx.session.state['outline'] = update_section_actual_summary(
                ctx.session.state['outline'],
                section_name,
                cleaned_content
            )
        
        ctx.session.state[f'next_section_content_{section_name}'] = ""
        ctx.session.state[f'write_message_{section_name}'] = None
        
        yield Event(author=self.name, 
            actions=EventActions(state_delta={
                f'{section_name}': cleaned_content,
                'log_state': {
                    'status':'log',
                    'log':f"Section cleanup complete: {section_name}"
                }
            }))


def get_write_next_section_agent(section_id,section_name):
    write_next_section_agent = Agent(
        name=f"write_next_section_agent_{section_id}",
        model=LiteLlm(model=WRITING_MODEL),
        description=write_next_section_agent_description,
        instruction=write_next_section_agent_instruction,
        before_model_callback=before_write_section_callback,
        output_key=f"next_section_content_{section_name}",
        after_agent_callback=after_write_callback,
        generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE)
    )

    section_coherence_feedback_agent=get_revise_agent(section_id)


    write_section_loop = LoopAgent(
        name=f"write_section_loop_{section_id}",
        sub_agents=[
            write_next_section_agent,
            section_coherence_feedback_agent,
            CheckCoherenceFeedbackAndEscalate(name=f"check_coherence_feedback_{section_id}")
        ],
        #after_agent_callback=after_write_section_loop_callback,
        max_iterations=3 # Limit loops
    )
    # Cleanup agent to remove meta-commentary
    cleanup_agent = SectionCleanupAgent(
        name=f"section_cleanup_agent_{section_id}"
    )
    
    write_section_sequence = SequentialAgent(
        name=f"write_section_sequence_{section_id}",
        sub_agents=[
            write_section_loop,
            cleanup_agent,
        ]
    )
    return write_section_sequence