import json
from google.adk.agents import Agent, LoopAgent, BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.models import LlmResponse, LlmRequest
from coggen.config import REASONING_MODEL, TEMPERATURE
from typing import Optional
from google.adk.events import Event, EventActions
from google.adk.agents.invocation_context import InvocationContext
from typing import AsyncGenerator
from coggen.utils.adk_helpers import convert_content_list
from coggen.utils.outline import update_section_plan, get_section_plan, split_sec_plan, convert_outline_dict2text_wo_summary
from coggen.utils.lock import outline_lock
from coggen.utils.agent_helpers import sanitize_llm_contents, sanitize_llm_text
from coggen.prompts import build_secplan_prompt, build_secplan_revise_prompt, sec_plan_revise_prompt, next_secplan_agent_description, next_secplan_agent_instruction, revise_secplan_agent_description, revise_secplan_agent_instruction


def secplan_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """Processes section plan requests and saves conversation messages to state"""
    agent_name = callback_context.agent_name
    print(f"[Callback] Before call for {agent_name}")
    write_section_list=callback_context.state.get('write_section_list', {})
    next_section_name=write_section_list[int(agent_name.split("next_secplan_agent_")[-1])]
    
    # Check if conversation history already exists, use it if available
    if callback_context.state.get(f'secplan_message_{next_section_name}'):
        llm_request.contents = callback_context.state[f'secplan_message_{next_section_name}']
        # If feedback exists, add it as a user message to the conversation
        feedback = callback_context.state.get(f'feedback_{next_section_name}', '')
        llm_request.contents.append(types.Content(role='user', parts=[types.Part(text=f"{sec_plan_revise_prompt}\n\n{feedback}")]))
        print("Using existing conversation context and adding feedback")
        llm_request.contents = convert_content_list(llm_request.contents)
        callback_context.state[f'secplan_message_{next_section_name}'] = llm_request.contents
        print("***************************")
        print(llm_request.contents)
        print("***************************")
        sanitize_llm_contents(llm_request.contents)
        return None
    
    # Get state information
    query = callback_context.state['query']
    outline = callback_context.state['outline']
    
    # Get fact list and convert to text format
    from coggen.utils.context_utils import format_facts_to_context
    web_search_list = callback_context.state.get(f'{next_section_name}_web_search', [])
    web_search_for_section_plan = format_facts_to_context(web_search_list)
    
    next_sec_plan_orign=get_section_plan(outline,next_section_name)
    outline_txt=convert_outline_dict2text_wo_summary(outline)
    # Construct prompt
    prompt = build_secplan_prompt(query,outline_txt,next_section_name,web_search_for_section_plan,next_sec_plan_orign)
    
    # Set request content and save to state
    llm_request.contents = [types.Content(role='user', parts=[types.Part(text=prompt)])]
    callback_context.state['secplan_message'] = [types.Content(role='user', parts=[types.Part(text=prompt)])]
    
    print(f"Section plan prompt prepared for section: {next_section_name}")
    print("######################")
    sanitize_llm_contents(llm_request.contents)
    return None


def after_secplan_callback(callback_context: CallbackContext) -> Optional[types.Content]:
    """Handles callback after section plan generation, recording model output to conversation history"""
    agent_name = callback_context.agent_name
    invocation_id = callback_context.invocation_id

    print(f"\n[Callback] Exiting agent: {agent_name} (Inv: {invocation_id})")
    write_section_list=callback_context.state.get('write_section_list', {})
    section_name=write_section_list[int(callback_context.agent_name.split("next_secplan_agent_")[-1])]
    # Get model output
    section_plan = callback_context.state.get(f'{section_name}_plan', '')
    
    # Add model output to conversation history
    if callback_context.state.get(f'secplan_message_{section_name}'):
        #callback_context.state[f'secplan_message_{section_name}'].append(types.Content(role='model', parts=[types.Part(text=section_plan)]))
        message_list=callback_context.state.get(f'secplan_message_{section_name}', [])
        callback_context.state[f'secplan_message_{section_name}']=[message_list[0],types.Content(role='model', parts=[types.Part(text=sanitize_llm_text(section_plan))])]
        print("Model output added to conversation history")
    
    section_plan=split_sec_plan(section_plan)
    callback_context.state[f'{section_name}_plan']=section_plan
    # Save current plan to state['plan_need_revise'] for possible debugging
    #callback_context.state[f'plan_need_revise_{section_name}'] = f"plan for section {section_name}\n{section_plan}"
    
    return None


def init_revise_section_plan_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """Constructs prompts for evaluating and modifying section plans"""
    agent_name = callback_context.agent_name
    print(f"[Callback] Before model call for agent: {agent_name}")
    
    # Get state information
    query = callback_context.state.get('query', "")
    #report = callback_context.state.get('report', "")
    outline = callback_context.state.get('outline', "")
    #written_sections = callback_context.state.get('written_sections',[])
    
    write_section_list=callback_context.state.get('write_section_list', {})
    section_name=write_section_list[int(callback_context.agent_name.split("revise_section_plan_agent_")[-1])]
    section_plan = callback_context.state.get(f'{section_name}_plan', "")

    # Construct complete prompt
    prompt = build_secplan_revise_prompt(query,outline,section_name,section_plan)
    
    # Set request content
    llm_request.contents = [types.Content(role='user', parts=[types.Part(text=prompt)])]
    
    print(f"Section plan evaluation prompt prepared")
    print("######################")
    sanitize_llm_contents(llm_request.contents)
    return None


def after_secplan_loop_callback(callback_context: CallbackContext) -> Optional[types.Content]:
    """
    Logs exit from an agent and checks 'add_concluding_note' in session state.
    If True, returns new Content to *replace* the agent's original output.
    If False or not present, returns None, allowing the agent's original output to be used.
    """
    agent_name = callback_context.agent_name
    invocation_id = callback_context.invocation_id
    write_section_list=callback_context.state.get('write_section_list', {})
    section_name=write_section_list[int(callback_context.agent_name.split("get_next_section_plan_loop_")[-1])]
    print(f"\n[Callback] Exiting agent: {agent_name} (Inv: {invocation_id})")
    callback_context.state[f'secplan_message_{section_name}']=None
    title=callback_context.state['title']
    with outline_lock:
        callback_context.state['outline']=update_section_plan(callback_context.state['outline'],section_name,callback_context.state[f'{section_name}_plan'])
    return None


class CheckFeedbackAndEscalate(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        write_section_list=ctx.session.state.get('write_section_list', [])
        section_name=write_section_list[int(self.name.split("check_next_section_plan_feedback_")[-1])]
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Checking the plan for {section_name}..."
            }}))
        feedback = ctx.session.state.get(f"feedback_{section_name}", "fail")
        
        # Parse JSON feedback
        should_stop = False
        findings_summary = ""
        try:
            feedback_json = json.loads(feedback)
            should_stop = feedback_json.get("overall_pass", False)
            findings = feedback_json.get("findings", [])
            summary = feedback_json.get("summary", "")
            
            # Build findings summary for logging
            if findings:
                findings_summary = f" Found {len(findings)} issues: "
                critical_count = sum(1 for f in findings if f.get("severity") == "critical")
                major_count = sum(1 for f in findings if f.get("severity") == "major")
                minor_count = sum(1 for f in findings if f.get("severity") == "minor")
                
                severity_parts = []
                if critical_count > 0:
                    severity_parts.append(f"{critical_count} critical")
                if major_count > 0:
                    severity_parts.append(f"{major_count} major")
                if minor_count > 0:
                    severity_parts.append(f"{minor_count} minor")
                findings_summary += ", ".join(severity_parts)
            else:
                findings_summary = " No issues"
                
        except (json.JSONDecodeError, AttributeError, KeyError) as e:
            # Fallback to old string matching if JSON parsing fails
            should_stop = ("FEEDBACK: SUCCESS" in feedback)
            findings_summary = f" (using legacy format check: {str(e)})"
        
        if should_stop:
            ctx.session.state[f'feedback_{section_name}']=""
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Plan for {section_name} passed{findings_summary}"
            }}))
        else:
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Plan for {section_name} did not pass{findings_summary}"
            }}))
        yield Event(author=self.name, actions=EventActions(escalate=should_stop))


def get_next_secplan_loop(section_id,section_name):

    next_secplan_agent = Agent(
        name=f"next_secplan_agent_{section_id}",
        model=LiteLlm(model=REASONING_MODEL),
        description=next_secplan_agent_description,
        instruction=next_secplan_agent_instruction,
        before_model_callback=secplan_callback,
        after_agent_callback=after_secplan_callback,
        output_key=f"{section_name}_plan",
        generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE)
    )

    revise_section_plan_agent = Agent(
        name=f"revise_section_plan_agent_{section_id}",
        model=LiteLlm(model=REASONING_MODEL),
        description=revise_secplan_agent_description,
        instruction=revise_secplan_agent_instruction,
        before_model_callback=init_revise_section_plan_callback,
        output_key=f"feedback_{section_name}",
        generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE)
    )

    get_next_section_plan_loop=LoopAgent(
        name=f"get_next_section_plan_loop_{section_id}",
        sub_agents=[
            next_secplan_agent,
            revise_section_plan_agent,
            CheckFeedbackAndEscalate(name=f"check_next_section_plan_feedback_{section_id}")
        ],
        after_agent_callback=after_secplan_loop_callback,
        max_iterations=3 # Limit loops
    )
    return get_next_section_plan_loop

