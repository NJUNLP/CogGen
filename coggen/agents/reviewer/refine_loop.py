"""
Refine Loop Agent - Refines report with quality validation and retry mechanism
Modeled after replan_loop_agent, includes check_refine_agent for quality validation
"""

import copy
import re
from google.adk.agents import Agent, LoopAgent, BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.invocation_context import InvocationContext
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.models import LlmResponse, LlmRequest
from google.adk.events import Event, EventActions
from typing import Optional, AsyncGenerator
from coggen.config import REASONING_MODEL, TEMPERATURE
from coggen.utils.adk_helpers import convert_content_list
from coggen.utils.outline import get_report_with_outline
from coggen.prompts import build_refine_prompt, refine_description, build_check_refine_prompt
from coggen.agents.planner.replan import normalize_section_name
from coggen.utils.xml_parser import extract_article_content
from coggen.utils.agent_helpers import match_and_update_sections, sanitize_llm_contents, sanitize_llm_text


def format_outline_for_refine(outline_dict):
    """Build a concise outline text highlighting refinement_focus and plan."""
    lines = [f"# {outline_dict['title']}", ""]

    for section in outline_dict['sections_list']:
        sec_name = section.get('sec_name', 'Untitled')
        refinement_focus = section.get('refinement_focus', '')
        plan = section.get('plan', None)

        lines.append(f"## {sec_name}")
        if refinement_focus:
            lines.append(f"**Refinement Focus:** {refinement_focus}")
        else:
            lines.append("**Refinement Focus:** None (keep as is)")

        if plan:
            lines.append("")
            lines.append("**Required Content Structure:**")
            if isinstance(plan, list):
                for item in plan:
                    lines.append(f"{item}")
            else:
                lines.append(f"{plan}")

        lines.append("")

    return "\n".join(lines)


def refine_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """
    Prepare the LLM request for report refinement.
    If refine_feedback exists, add it to the prompt.
    """
    agent_name = callback_context.agent_name
    print(f"[Callback] Before model call for agent: {agent_name}")
    
    # Check if feedback exists (loop iteration 2+)
    if callback_context.state.get('refine_message'):
        llm_request.contents = callback_context.state['refine_message']
        
        # If feedback exists, add as a new user message
        feedback = callback_context.state.get('refine_feedback', '')
        if feedback:
            llm_request.contents.append(
                types.Content(
                    role='user', 
                    parts=[types.Part(text=f"Please revise your refinement based on the following feedback:\n\n{feedback}")]
                )
            )
            print("✅ Using existing conversation context and adding feedback")
        
        llm_request.contents = convert_content_list(llm_request.contents)
        callback_context.state['refine_message'] = llm_request.contents
        sanitize_llm_contents(llm_request.contents)
        return None
    
    # First execution: build initial prompt
    query = callback_context.state.get('query', '')
    outline = callback_context.state.get('outline', {})
    
    outline_txt = format_outline_for_refine(outline)
    original_report = get_report_with_outline(callback_context.state)
    
    # Count sections that need refinement
    sections_list = outline.get('sections_list', [])
    sections_with_focus = [s for s in sections_list if s.get('refinement_focus', '')]
    
    print(f"[Refine Agent] Processing report with {len(sections_list)} sections")
    print(f"[Refine Agent] Sections with refinement_focus: {len(sections_with_focus)}")
    for section in sections_with_focus:
        sec_name = section.get('sec_name', '')
        focus = section.get('refinement_focus', '')[:100]
        print(f"  - {sec_name}: {focus}{'...' if len(section.get('refinement_focus', '')) > 100 else ''}")
    
    # Build the prompt
    prompt = build_refine_prompt(query, outline_txt, original_report)
    
    llm_request.contents = [
        types.Content(role='user', parts=[types.Part(text=prompt)])
    ]
    
    llm_request.contents = convert_content_list(llm_request.contents)
    callback_context.state['refine_message'] = llm_request.contents
    
    print(f"[Refine Agent] Original report length: {len(original_report)} characters")
    
    sanitize_llm_contents(llm_request.contents)
    return None


def after_refine_callback(
    callback_context: CallbackContext
) -> Optional[dict]:
    """
    Parse the LLM response and update the outline with refined content.
    Save conversation context for potential retries.
    """
    agent_name = callback_context.agent_name
    print(f"[Callback] After model call for agent: {agent_name}")
    
    raw_output = callback_context.state.get('refined_report_txt', '')
    
    if not raw_output:
        print("⚠️ Warning: No refined report content received")
        return None
    
    # Extract clean content from <article> tags and remove meta-comments
    refined_report = extract_article_content(raw_output)
    
    # Save LLM response to conversation history (save raw output)
    message_list = callback_context.state.get('refine_message', [])
    callback_context.state['refine_message'] = [
        message_list[0],
        types.Content(role='model', parts=[types.Part(text=sanitize_llm_text(raw_output))])
    ]
    
    # Parse sections (using cleaned content)
    parts = refined_report.split('\n## ')
    refined_sections = {}
    
    for i, part in enumerate(parts):
        if i == 0:
            if part.strip().startswith('##'):
                part = part.strip()[2:].strip()
            else:
                continue
        
        lines = part.split('\n', 1)
        if len(lines) < 1:
            continue
        
        full_header = lines[0].strip()
        content = lines[1].strip() if len(lines) > 1 else ""
        
        section_name_match = re.match(r'^[\d\.]+\s+(.+)$', full_header)
        if section_name_match:
            section_name = section_name_match.group(1).strip()
        else:
            section_name = full_header
        
        full_content = f"## {full_header}\n\n{content}"
        refined_sections[section_name] = full_content
        print(f"  📝 Parsed section: '{full_header}' -> key: '{section_name}' ({len(full_content)} chars)")
    
    if not refined_sections:
        print("⚠️ Warning: Could not parse any sections from refined report")
        print(f"Response preview: {refined_report[:500]}...")
        return None
    
    print(f"✅ Successfully parsed {len(refined_sections)} refined sections")
    callback_context.state['refined_sections'] = refined_sections
    
    return None


class CheckRefineAgent(BaseAgent):
    """
    Agent for validating refinement quality - uses LLM for deep quality assessment.
    Checks:
    1. Whether improvements were made according to refinement_focus
    2. Whether length meets reduction targets
    3. Whether data/phrase repetition issues are resolved
    4. Comparison of original and new reports to evaluate improvement
    5. Content quality and coherence
    """
    
    def __init__(self, name: str, **kwargs):
        super().__init__(name=name, **kwargs)
    
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        import json
        
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text="Starting LLM quality check: deep assessment of improvement")]
        ))
        
        # Get original report
        original_report = get_report_with_outline(ctx.session.state)
        
        # Get new report (rebuild from refined_sections)
        refined_sections = ctx.session.state.get('refined_sections', {})
        outline = ctx.session.state.get('outline', {})
        sections_list = outline.get('sections_list', [])
        
        if not refined_sections:
            error_msg = "Validation failed: refined_sections not found"
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"❌ {error_msg}")]
            ))
            ctx.session.state['refine_feedback'] = error_msg
            yield Event(author=self.name, actions=EventActions(
                state_delta={'refine_feedback': error_msg}
            ))
            return
        
        # Rebuild new report text
        new_report_parts = []
        for section in sections_list:
            sec_name = section.get('sec_name', '')
            normalized = normalize_section_name(sec_name)
            
            if normalized in refined_sections:
                new_report_parts.append(refined_sections[normalized])
            elif sec_name in refined_sections:
                new_report_parts.append(refined_sections[sec_name])
        
        new_report = '\n\n'.join(new_report_parts)
        
        # Quick rule-based check first
        original_len = len(original_report)
        new_len = len(new_report)
        reduction_pct = (original_len - new_len) / original_len * 100 if original_len > 0 else 0
        
        print(f"Length comparison: original {original_len} chars -> new {new_len} chars (reduced {reduction_pct:.1f}%)")
        
        # Build outline_with_focus
        outline_with_focus = format_outline_for_refine(outline)
        query = ctx.session.state.get('query', '')
        
        # Call LLM for deep quality assessment
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text="Calling LLM for deep quality assessment...")]
        ))
        
        try:
            from coggen.tools.llm import get_llm_client
            from coggen.config import REASONING_MODEL
            
            prompt = build_check_refine_prompt(
                query, 
                original_report, 
                new_report, 
                outline_with_focus
            )
            
            messages = [{"role": "user", "content": prompt}]
            client = get_llm_client()
            llm_response = await client.generate_completion_async(messages, model=REASONING_MODEL)
            
            if not llm_response or not llm_response.strip():
                raise Exception("LLM did not return a valid response")
            
            # Parse JSON response
            json_start = llm_response.find('{')
            json_end = llm_response.rfind('}') + 1
            
            if json_start == -1 or json_end == 0:
                raise Exception("No JSON format found in LLM response")
            
            json_str = llm_response[json_start:json_end]
            evaluation = json.loads(json_str)
            
            # Extract evaluation results (new simplified format)
            what_improved = evaluation.get('what_improved', '')
            what_stayed_same = evaluation.get('what_stayed_same', '')
            what_got_worse = evaluation.get('what_got_worse', '')
            overall_pass = evaluation.get('overall_pass', False)
            summary = evaluation.get('summary', '')
            feedback = evaluation.get('feedback', '')
            
            print(f"\nLLM Quality Assessment Results:")
            print(f"  - Improved: {what_improved[:50] if what_improved else 'None'}...")
            print(f"  - Unchanged: {what_stayed_same[:50] if what_stayed_same else 'None'}...")
            print(f"  - Degraded: {what_got_worse[:50] if what_got_worse else 'None'}...")
            print(f"  - Passed: {'Yes' if overall_pass else 'No'}")
            
            # Build display text
            display_parts = []
            
            if what_improved:
                display_parts.append(f"Improved: {what_improved}")
            
            if what_stayed_same:
                display_parts.append(f"Unchanged: {what_stayed_same}")
            
            if what_got_worse:
                display_parts.append(f"Degraded: {what_got_worse}")
            
            # Display comparison assessment results
            result_text = f"Quality Assessment Results:\n\n"
            result_text += f"{'PASSED' if overall_pass else 'FAILED'}\n\n"
            result_text += f"{summary}\n\n"
            if display_parts:
                result_text += "\n".join(display_parts)
            
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text=result_text)]
            ))
            
            if overall_pass:
                # Build success message
                success_msg = f"[REFINE_COMPLETE]\n\nQuality check passed!\n\n"
                success_msg += f"{summary}\n\n"
                
                # Add change details
                if what_improved:
                    success_msg += f"Improved: {what_improved}\n\n"
                if what_stayed_same:
                    success_msg += f"Unchanged: {what_stayed_same}\n\n"
                
                # Set quality check passed flag
                ctx.session.state['refine_feedback'] = success_msg
                ctx.session.state['refine_quality_pass'] = True  # key flag
                yield Event(author=self.name, actions=EventActions(
                    state_delta={
                        'refine_feedback': success_msg,
                        'refine_quality_pass': True
                    }
                ))
            else:
                # Build detailed feedback
                feedback_parts = [
                    f"Quality check failed\n",
                    f"Summary: {summary}\n"
                ]
                
                # Show degraded content (this is the focus)
                if what_got_worse:
                    feedback_parts.append(f"\n[Warning: Quality Degradation]")
                    feedback_parts.append(f"{what_got_worse}")
                
                # Show improved and unchanged content (positive feedback)
                if what_improved:
                    feedback_parts.append(f"\n[Improved Content]")
                    feedback_parts.append(f"{what_improved}")
                
                if what_stayed_same:
                    feedback_parts.append(f"\n[Unchanged Content]")
                    feedback_parts.append(f"{what_stayed_same}")
                
                # Add revision suggestions
                if feedback:
                    feedback_parts.append(f"\n\n[Revision Suggestions]\n{feedback}")
                
                feedback_text = "\n".join(feedback_parts)
                
                yield Event(author=self.name, content=types.Content(
                    role=self.name,
                    parts=[types.Part(text=feedback_text[:500] + "..." if len(feedback_text) > 500 else feedback_text)]
                ))
                
                # Set quality check failed flag
                ctx.session.state['refine_feedback'] = feedback_text
                ctx.session.state['refine_quality_pass'] = False  # failed flag
                yield Event(author=self.name, actions=EventActions(
                    state_delta={
                        'refine_feedback': feedback_text,
                        'refine_quality_pass': False
                    }
                ))
        
        except Exception as e:
            error_msg = f"Quality assessment failed: {str(e)}"
            print(f"❌ {error_msg}")
            
            # Fall back to rule-based check
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"LLM assessment failed, falling back to rule-based check\nError: {str(e)}")]
            ))
            
            # Simple rule-based check
            if reduction_pct >= 5 or not any('reduc' in s.get('refinement_focus', '').lower() for s in sections_list):
                success_msg = f"[REFINE_COMPLETE]\n\nBasic rule check passed\n- Length reduced by {reduction_pct:.1f}%"
                ctx.session.state['refine_feedback'] = success_msg
                ctx.session.state['refine_quality_pass'] = True  # fallback passed
                yield Event(author=self.name, actions=EventActions(
                    state_delta={
                        'refine_feedback': success_msg,
                        'refine_quality_pass': True
                    }
                ))
            else:
                feedback = f"Insufficient length reduction: only reduced by {reduction_pct:.1f}%"
                ctx.session.state['refine_feedback'] = feedback
                ctx.session.state['refine_quality_pass'] = False  # fallback failed
                yield Event(author=self.name, actions=EventActions(
                    state_delta={
                        'refine_feedback': feedback,
                        'refine_quality_pass': False
                    }
                ))


class CheckRefineResultAndEscalate(BaseAgent):
    """
    Check refine results and decide whether to continue the loop or exit.
    """
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        feedback = ctx.session.state.get("refine_feedback", "")
        quality_pass = ctx.session.state.get("refine_quality_pass", False)
        
        # Prefer checking the quality flag, fall back to checking feedback
        should_stop = quality_pass or "[REFINE_COMPLETE]" in feedback
        
        if should_stop:
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text="Refinement complete, quality check passed!")]
            ))
        else:
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"Quality not up to standard, preparing to retry...\n{feedback[:200]}")]
            ))
        
        yield Event(author=self.name, actions=EventActions(escalate=should_stop))


def after_refine_loop_callback(callback_context: CallbackContext) -> Optional[dict]:
    """
    Callback after refine loop ends: only update outline when quality check passes.
    """
    agent_name = callback_context.agent_name
    print(f"[Callback] After refine loop for agent: {agent_name}")
    
    # Check if quality passed
    quality_pass = callback_context.state.get('refine_quality_pass', False)
    
    if not quality_pass:
        print("⚠️ Refine quality check failed, outline will NOT be updated")
        print("🛑 Setting flag to exit write_loop and return current report")
        
        # Set exit flag to tell write_loop to exit
        callback_context.state['refine_failed_should_exit'] = True
        
        # Clean up temporary state
        callback_context.state['refine_message'] = None
        callback_context.state['refine_feedback'] = None
        callback_context.state['refined_report_txt'] = None
        callback_context.state['refine_quality_pass'] = None
        
        print("📄 Current report will be returned without applying failed refinements")
        return None
    
    print("✅ Refine quality check passed, updating outline")
    
    refined_sections = callback_context.state.get('refined_sections', {})
    
    if not refined_sections:
        print("No refined sections to update")
        return None
    
    outline = callback_context.state.get('outline', {})
    sections_list = outline.get('sections_list', [])
    
    updated_count = match_and_update_sections(sections_list, refined_sections, normalize_section_name)
    
    callback_context.state['outline'] = outline
    
    print(f"\nRefinement Summary: updated {updated_count}/{len(sections_list)} sections")
    
    # Save to history
    if "past_outline" not in callback_context.state:
        callback_context.state['past_outline'] = []
    callback_context.state['past_outline'].append(copy.deepcopy(outline))
    
    # Clean up temporary state
    callback_context.state['refine_message'] = None
    callback_context.state['refine_feedback'] = None
    callback_context.state['refined_report_txt'] = None
    callback_context.state['refine_quality_pass'] = None
    
    return None


def get_refine_loop_agent():
    """
    Create and return the refine loop agent with quality validation.
    
    Returns:
        LoopAgent: Configured refine loop agent with check mechanism
    """
    
    # Refine agent
    refine_agent = Agent(
        name="refine_agent",
        model=LiteLlm(model=REASONING_MODEL),
        description=refine_description(),
        before_model_callback=refine_callback,
        after_agent_callback=after_refine_callback,
        output_key="refined_report_txt",
        generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE)
    )
    
    # Check agent
    check_refine_agent = CheckRefineAgent(
        name="check_refine",
        description="Validate refinement quality and generate feedback"
    )
    
    # Escalate agent
    check_result_agent = CheckRefineResultAndEscalate(
        name="check_refine_result"
    )
    
    # Loop agent
    refine_loop = LoopAgent(
        name="refine_loop",
        sub_agents=[
            refine_agent,
            check_refine_agent,
            check_result_agent
        ],
        after_agent_callback=after_refine_loop_callback,
        max_iterations=3  # max 3 retries
    )
    
    return refine_loop


# Backward compatibility: provide the old function name
def get_refine_agent():
    """
    Backward compatibility function: returns refine_loop_agent.
    """
    return get_refine_loop_agent()

