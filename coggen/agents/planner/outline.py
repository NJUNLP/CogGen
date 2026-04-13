import copy
from google.adk.agents import Agent, LoopAgent, BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.models import LlmResponse, LlmRequest
from coggen.config import REASONING_MODEL, TEMPERATURE
from coggen.utils.adk_helpers import convert_content_list
from coggen.utils.outline import parse_outline_txt, keep_outline_title, split_sec_plan
from typing import Optional
from google.adk.events import Event, EventActions
from google.adk.agents.invocation_context import InvocationContext
from typing import AsyncGenerator
from coggen.prompts import build_init_plan_prompt, init_plan_description, build_plan_revision_instruction
from coggen.agents.reviewer.plan_revise import get_plan_revise_agent
from coggen.utils.agent_helpers import sanitize_llm_contents, sanitize_llm_text


def init_plan_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """Check/modify LLM request or skip the call."""
    agent_name = callback_context.agent_name
    print(f"[Callback] Before model call for agent: {agent_name}")
    if callback_context.state.get('init_plan_message'):
        llm_request.contents = callback_context.state['init_plan_message']
        # If feedback exists, add it as a user message to the conversation
        feedback = callback_context.state.get('outline_feedback', '')
        revision_instruction = build_plan_revision_instruction(feedback)
        llm_request.contents.append(types.Content(role='user', parts=[types.Part(text=revision_instruction)]))
        print("Using existing conversation context and adding feedback")
        llm_request.contents = convert_content_list(llm_request.contents)
        callback_context.state['init_plan_message'] = llm_request.contents
        sanitize_llm_contents(llm_request.contents)
        return None
    query = callback_context.state['query']
    web_context = callback_context.state.get(f'init_web_search', '') # Assuming this is where web search results are stored
    title = callback_context.state.get('title', query) # Use query as fallback for title if not set

    # Construct the detailed prompt as a user message
    prompt = build_init_plan_prompt(query, web_context, title)

    # Use the detailed prompt as user message
    llm_request.contents = [
        types.Content(role='user', parts=[types.Part(text=prompt)])
    ]

    callback_context.state['init_plan_message'] = llm_request.contents

    sanitize_llm_contents(llm_request.contents)
    return None

def after_init_plan_callback(
    callback_context: CallbackContext
) -> Optional[dict]:
    """Convert LLM response (JSON format) to a dictionary."""
    import json_repair
    
    agent_name = callback_context.agent_name
    print(f"[Callback] After model call for agent: {agent_name}")
    
    outline_json_str = callback_context.state['outline_txt']
    
    try:
        # Use json_repair to auto-clean and parse JSON (supports markdown wrapping, incomplete JSON, etc.)
        outline_data = json_repair.loads(outline_json_str)
        
        # Convert to standard format
        title = outline_data.get("title", str(callback_context.state['query']))
        sections = outline_data.get("sections_list", [])
        
        # Build sections_list format
        sections_list = []
        for section in sections:
            sections_list.append({
                "sec_name": section.get("sec_name", ""),
                "plan": section.get("plan", ""),
                "content": "",
                "webcontext": ""
            })
        
        outline = {
            "title": title,
            "sections_list": sections_list
        }
        
        print(f"JSON parsing succeeded: {len(sections_list)} sections")
        print(f"Title: {title}")
        
    except Exception as e:
        print(f"JSON parsing failed: {e}")
        print(f"Raw output: {outline_json_str[:500]}...")
        # Fallback: try the old TEXT parsing
        print("Falling back to TEXT parsing...")
        outline_txt = split_sec_plan(outline_json_str)
        outline = parse_outline_txt(outline_txt)
        title = outline.get("title", str(callback_context.state['query']))
    
    print(outline)
    callback_context.state['outline'] = keep_outline_title(outline, title)
    callback_context.state['title'] = title
    
    if "past_outline" not in callback_context.state:
        callback_context.state['past_outline'] = []
    callback_context.state['past_outline'].append(copy.deepcopy(callback_context.state['outline']))
    
    # Save original JSON string for message history
    message_list = callback_context.state.get('init_plan_message', [])
    callback_context.state['init_plan_message'] = [
        message_list[0],
        types.Content(role='model', parts=[types.Part(text=sanitize_llm_text(outline_json_str))])
    ]
    
    return None

def after_init_outline_loop_callback(
    callback_context: CallbackContext
) -> Optional[dict]:
    """
    Callback after initial planning is complete.
    1. Clean up temporary state
    2. Generate write_section_list (during initial planning, all sections need writing)
    """
    agent_name = callback_context.agent_name
    print(f"[Callback] After model call for agent: {callback_context.state['outline_feedback']}")
    
    # Key: Generate write_section_list
    # During initial planning, all sections with a plan need writing
    outline = callback_context.state.get('outline', {})
    sections_list = outline.get("sections_list", [])
    
    write_section_list = {}
    print("\nInitializing writing list:")
    for section_index, section in enumerate(sections_list, start=1):
        section_name = section.get("sec_name", "")
        plan = section.get("plan", "")
        
        if plan:  # Sections with a plan need writing
            write_section_list[section_index] = section_name
            print(f"  [{section_index}] {section_name} - needs writing")
        else:
            print(f"  [{section_index}] {section_name} - no plan content")
    
    callback_context.state['write_section_list'] = write_section_list
    print(f"\nInitial writing list: {write_section_list}")
    
    # Clean up temporary state
    callback_context.state['init_plan_message'] = None
    callback_context.state['outline_feedback'] = None
    
    return None


class InitOutlineCheckResultAndEscalate(BaseAgent):
        async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Checking outline quality..."
            }}))
            if ctx.session.state.get("outline_feedback", "fail")=="fail":
                yield Event(author=self.name, actions=EventActions(escalate=True))
            else:
                feedback = ctx.session.state.get("outline_feedback", "fail")
                should_stop = ("[OUTLINE_REVISION_COMPLETE]" in feedback)
                if should_stop:
                    ctx.session.state['outline_feedback']=""
                else:
                    yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log':"Rewriting outline..."
                    }}))
                
            yield Event(author=self.name, actions=EventActions(escalate=should_stop))


def get_init_plan_agent():
    init_plan_agent = Agent(
        name="init_plan_agent",
        model=LiteLlm(model=REASONING_MODEL),
        description=init_plan_description(),
        before_model_callback=init_plan_callback,
        after_agent_callback=after_init_plan_callback,
        output_key="outline_txt",
        generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE)
    )
    return init_plan_agent

def get_init_outline_loop_agent():
    init_outline_loop_agent = LoopAgent(
        name="init_outline_loop_agent",
        sub_agents=[get_init_plan_agent(),get_plan_revise_agent(), InitOutlineCheckResultAndEscalate(name="check_outline_feedback")],
        after_agent_callback=after_init_outline_loop_callback,
        max_iterations=3
    )
    return init_outline_loop_agent