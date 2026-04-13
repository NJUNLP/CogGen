from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.models import LlmResponse, LlmRequest
from coggen.config import REASONING_MODEL, TEMPERATURE
from typing import Optional
from coggen.prompts import build_plan_integration_prompt
from coggen.utils.agent_helpers import sanitize_llm_contents


def combine_plan_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """
    Callback for the Plan integration module, coordinating section plans and eliminating redundancy
    """
    agent_name = callback_context.agent_name
    print(f"[Callback] Plan Integration - {agent_name}")
    
    # Get input
    query = callback_context.state['query']
    outline = callback_context.state.get('outline', {})
    
    # Update webcontext field for all sections
    sections_list = outline.get('sections_list', [])
    for section in sections_list:
        section_name = section.get('sec_name', '')
        if section_name:
            # Get web_search content for this section from state
            web_search_key = f'{section_name}_web_search'
            web_search_content = callback_context.state.get(web_search_key, '')
            if web_search_content:
                section['webcontext'] = web_search_content
                print(f"[Plan Integration] Updated webcontext for section: {section_name}")
    
    # Save updated outline
    callback_context.state['outline'] = outline
    
    # Build an outline copy that masks content and webcontext
    import json
    outline_for_integration = {
        "title": outline.get('title', ''),
        "sections_list": []
    }
    
    sections_list = outline.get('sections_list', [])
    for section in sections_list:
        # Exclude content and webcontext, keep all other fields
        section_copy = {k: v for k, v in section.items() 
                       if k not in ['content', 'webcontext']}
        outline_for_integration['sections_list'].append(section_copy)
    
    # Convert to JSON string
    outline_json = json.dumps(outline_for_integration, indent=2, ensure_ascii=False)
    
    # Build prompt
    prompt = build_plan_integration_prompt(
        query=query,
        outline_json=outline_json
    )
    
    llm_request.contents = [
        types.Content(role='user', parts=[types.Part(text=prompt)])
    ]
    
    sanitize_llm_contents(llm_request.contents)
    return None


def after_combine_plan_callback(
    callback_context: CallbackContext
) -> Optional[dict]:
    """
    Process the Plan integration output and update outline
    """
    import json
    import re
    
    agent_name = callback_context.agent_name
    print(f"[Callback] After Plan Integration - {agent_name}")
    
    # Get LLM output
    integration_result = callback_context.state.get('plan_integration_result', '')
    
    try:
        # Clean output (remove possible markdown code block markers)
        cleaned_result = integration_result.strip()
        if cleaned_result.startswith('```'):
            # Remove leading ```json or ```
            cleaned_result = re.sub(r'^```(?:json)?\s*\n', '', cleaned_result)
            # Remove trailing ```
            cleaned_result = re.sub(r'\n```\s*$', '', cleaned_result)
        
        # Parse JSON
        result_json = json.loads(cleaned_result)
        updated_sections = result_json.get('sections_list', [])
        
        if not updated_sections:
            print(f"[Plan Integration ERROR] No sections_list found in output")
            return None
        
        # Update outline
        outline = callback_context.state.get('outline', {})
        original_sections = outline.get('sections_list', [])
        
        # Create sec_name to updated section mapping
        updated_sections_map = {s['sec_name']: s for s in updated_sections}
        
        # Update fields in original sections_list (preserving content and webcontext)
        updated_count = 0
        for section in original_sections:
            sec_name = section.get('sec_name', '')
            if sec_name in updated_sections_map:
                updated_section = updated_sections_map[sec_name]
                # Update all fields except content and webcontext
                for key, value in updated_section.items():
                    if key not in ['content', 'webcontext']:
                        section[key] = value
                updated_count += 1
        
        # Update outline title (if changed)
        if 'title' in result_json:
            outline['title'] = result_json['title']
        
        # Save updated outline
        callback_context.state['outline'] = outline
        
        print(f"[Plan Integration] Successfully updated {updated_count}/{len(original_sections)} sections")
        print(f"[Plan Integration] Redundancy elimination completed")
        
    except json.JSONDecodeError as e:
        print(f"[Plan Integration ERROR] Failed to parse JSON: {e}")
        print(f"[Plan Integration ERROR] Raw output: {integration_result[:500]}...")
        # Save raw output for debugging
        callback_context.state['plan_integration_error'] = str(e)
        callback_context.state['plan_integration_raw_output'] = integration_result
    except Exception as e:
        print(f"[Plan Integration ERROR] Unexpected error: {e}")
        callback_context.state['plan_integration_error'] = str(e)
    
    return None


def get_combine_plan_agent():
    """
    Create the Plan integration Agent
    """
    combine_plan_agent = Agent(
        name="combine_plan_agent",
        model=LiteLlm(model=REASONING_MODEL),
        description="Coordinates all section plans to eliminate cross-section redundancy and establish reference relationships",
        instruction="Analyze all section plans, detect redundant content (data points, case studies, technical explanations), assign primary ownership, and establish reference relationships",
        before_model_callback=combine_plan_callback,
        after_agent_callback=after_combine_plan_callback,
        output_key="plan_integration_result",
        generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE)
    )
    return combine_plan_agent

