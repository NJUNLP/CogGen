"""
Replan Loop Agent
Self-contained two-phase parallelized Replan loop Agent

Integrates:
- Phase 1: Parallel detection (content_detector + structure_detector)
- Phase 2: Decision generation (plan_restructurer, with feedback support)
- Validate: Format and quality validation
- Loop: Up to 3 iterations, with incremental improvement support
"""

import copy

import asyncio
import json
from typing import AsyncGenerator
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

# Reuse existing functions
from coggen.agents.planner.replan import parse_replan_json, normalize_section_name
from coggen.utils.outline import (
    convert_outline_dict2text_wo_summary,
    keep_outline_title,
    get_report_with_outline
)
from coggen.prompts import build_check_replan_json_prompt

# Import detectors and restructurer
from coggen.agents.reviewer.content_detector import content_detector
from coggen.agents.reviewer.structure_detector import structure_detector
from coggen.agents.reviewer.plan_restructurer import plan_restructurer


class ReplanLoopAgent(BaseAgent):
    """
    Self-contained Replan loop Agent
    
    Execution flow:
    1. Prepare full report
    2. Loop (up to max_iterations times):
       a. Phase 1: Parallel detection (content + structure)
       b. Phase 2: Decision generation (restructurer, with feedback support)
       c. Validate: Format + quality validation
       d. Determine whether to continue the loop
    3. Post-processing: Parse and update outline
    """
    
    max_iterations: int = 3
    
    # Pydantic configuration
    model_config = {"arbitrary_types_allowed": True}
    
    def __init__(self, name: str = "replan_loop", max_iterations: int = 3):
        super().__init__(name=name, max_iterations=max_iterations)
    
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """Execute the full Replan loop process"""
        
        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text="Starting two-phase parallelized Replan process...")]
            )
        )
        
        # ================================================================
        # Preparation phase: Generate full report
        # ================================================================
        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text="Preparing full report...")]
            )
        )
        
        await self._prepare_report(ctx)
        
        # Yield state modifications from _prepare_report
        yield Event(
            author=self.name,
            actions=EventActions(state_delta={
                'past_outline': ctx.session.state['past_outline'],
                'report': ctx.session.state['report']
            })
        )
        
        # ================================================================
        # Phase 1: Parallel detection (runs once, outside the loop)
        # ================================================================
        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text="\nPhase 1: Detecting content and structure issues in parallel...")]
            )
        )
        
        try:
            # Run detectors and get feedback_list
            feedback_list = await self._run_detectors(ctx)
            
            # Save to state for subsequent use
            ctx.session.state['detector_feedback_list'] = feedback_list
            
            # Display model responses as progress updates
            for feedback in feedback_list:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text=f"{feedback['type'].upper()} Detector result:\n{feedback['content']}")]
                    )
                )
            
        except Exception as e:
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text=f"Phase 1 failed: {str(e)}")]
                )
            )
            # Use empty feedback_list to continue
            feedback_list = []
            ctx.session.state['detector_feedback_list'] = feedback_list
        
        # ================================================================
        # Phase 2 loop: Based on findings, use feedback to improve decisions
        # ================================================================
        iteration = 0
        has_meaningful_replan = False  # Flag for whether a meaningful modification plan was found
        
        while iteration < self.max_iterations:
            iteration += 1
            
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text=f"\n{'='*80}\nPhase 2 iteration {iteration}/{self.max_iterations}\n{'='*80}")]
                )
            )
            
            yield Event(
                author=self.name,
                actions=EventActions(state_delta={'log_state': {
                    'status': 'log',
                    'log': f"Phase 2 iteration {iteration}/{self.max_iterations}"
                }})
            )
            
            # ============================================================
            # Decision generation (with feedback support)
            # ============================================================
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text="Generating Replan decisions based on detection results...")]
                )
            )
            
            previous_feedback = ctx.session.state.get('outline_feedback', '')
            if previous_feedback and '[OUTLINE_REVISION_COMPLETE]' not in previous_feedback:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text=f"Using previous feedback for improvement:\n{previous_feedback[:200]}...")]
                    )
                )
            
            try:
                replan_json = await self._run_restructurer(
                    ctx,
                    feedback_list,
                    previous_feedback
                )
                
                # Save to state
                ctx.session.state['outline_txt'] = replan_json
                yield Event(
                    author=self.name,
                    actions=EventActions(state_delta={'outline_txt': replan_json})
                )
                
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text="Decision generation completed")]
                    )
                )
            except Exception as e:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text=f"Decision generation failed: {str(e)}")]
                    )
                )
                break
            
            # ============================================================
            # Validate: Format + quality validation
            # ============================================================
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text="Validating Replan decisions...")]
                )
            )
            
            is_valid, feedback = await self._validate_replan(ctx, replan_json)
            
            # Save feedback to state
            ctx.session.state['outline_feedback'] = feedback
            yield Event(
                author=self.name,
                actions=EventActions(state_delta={'outline_feedback': feedback})
            )
            
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text=f"Validation result:\n{feedback[:300]}...")]
                )
            )
            
            # ============================================================
            # Determine whether to continue the loop
            # ============================================================
            if '[OUTLINE_REVISION_COMPLETE]' in feedback:
                has_meaningful_replan = True  # Found a meaningful modification plan
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text="Found meaningful improvement plan, quality assessment passed!")]
                    )
                )
                yield Event(
                    author=self.name,
                    actions=EventActions(state_delta={'log_state': {
                        'status': 'log',
                        'log': "Replan validation passed"
                    }})
                )
                break
            
            if iteration >= self.max_iterations:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text=f"Reached maximum iterations ({self.max_iterations}), using current result")]
                    )
                )
                break
            
            # Continue to next iteration
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text=f"Validation failed, entering iteration {iteration+1}...")]
                )
            )
        
        # ================================================================
        # Determine if there is a meaningful modification plan
        # ================================================================
        if not has_meaningful_replan:
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text=f"No meaningful improvement plan produced after {self.max_iterations} iterations")]
                )
            )
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text="Current report quality is satisfactory, no rewriting needed, keeping existing content!")]
                )
            )
            
            # Set skip_write flag
            ctx.session.state['skip_write'] = True
            ctx.session.state['write_section_list'] = {}
            
            yield Event(
                author=self.name,
                actions=EventActions(state_delta={
                    'skip_write': True,
                    'write_section_list': {},
                    'log_state': {
                        'status': 'log',
                        'log': "Report quality is satisfactory, skipping write phase"
                    }
                })
            )
            
            yield Event(
                author=self.name,
                content=types.Content(
                    role=self.name,
                    parts=[types.Part(text="Replan process completed, keeping existing report!")]
                )
            )
            return  # Return directly, skip post-processing
        
        # ================================================================
        # Post-processing: Parse and update outline (only when meaningful modifications exist)
        # ================================================================
        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text="Parsing Replan results and updating outline...")]
            )
        )
        
        await self._process_replan_result(ctx)
        
        # Yield state modifications from _process_replan_result
        state_delta = {
            'outline': ctx.session.state['outline'],
            'write_section_list': ctx.session.state['write_section_list'],
            'replan_message': ctx.session.state.get('replan_message'),
            'outline_txt': ctx.session.state.get('outline_txt')
        }
        # Only include outline_feedback if it was set
        if 'outline_feedback' in ctx.session.state:
            state_delta['outline_feedback'] = ctx.session.state['outline_feedback']
        
        yield Event(
            author=self.name,
            actions=EventActions(state_delta=state_delta)
        )
        
        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text="Two-phase parallelized Replan process completed!")]
            )
        )
        
        yield Event(
            author=self.name,
            actions=EventActions(state_delta={'log_state': {
                'status': 'log',
                'log': "Replan process completed"
            }})
        )
    
    async def _prepare_report(self, ctx: InvocationContext):
        """Prepare full report (reuses original before_replan_loop_callback logic)"""
        state = ctx.session.state
        
        # Save historical outline
        if "past_outline" not in state:
            state['past_outline'] = []
        state['past_outline'].append(copy.deepcopy(state['outline']))
        
        # Generate full report
        report = get_report_with_outline(state)
        state['report'] = report
    
    async def _run_detectors(self, ctx: InvocationContext):
        """Phase 1: Run content and structure detectors in parallel, return feedback_list"""
        state = ctx.session.state
        query = state['query']
        outline_text = convert_outline_dict2text_wo_summary(state['outline'])
        report = state['report']
        
        # Execute two detectors in parallel (return raw JSON strings)
        content_response, structure_response = await asyncio.gather(
            content_detector(query, outline_text, report),
            structure_detector(query, outline_text, report)
        )
        
        # Build feedback_list (extensible pattern)
        feedback_list = [
            {
                'type': 'content',
                'content': content_response
            },
            {
                'type': 'structure',
                'content': structure_response
            }
        ]
        
        return feedback_list
    
    async def _run_restructurer(
        self,
        ctx: InvocationContext,
        feedback_list: list,
        previous_feedback: str
    ) -> str:
        """Phase 2: Decision generation (with feedback support)"""
        state = ctx.session.state
        query = state['query']
        outline_text = convert_outline_dict2text_wo_summary(state['outline'])
        report = state['report']
        
        # Call restructurer (pass feedback_list and previous_feedback)
        replan_decisions = await plan_restructurer(
            query=query,
            outline=outline_text,
            report=report,
            feedback_list=feedback_list,
            previous_feedback=previous_feedback
        )
        
        # Convert to JSON string
        return json.dumps(replan_decisions, ensure_ascii=False)
    
    async def _validate_replan(self, ctx: InvocationContext, replan_json: str) -> tuple[bool, str]:
        """Validate format and quality"""
        
        # Step 1: Format validation (fast)
        is_format_valid, format_error = self._validate_format(ctx, replan_json)
        if not is_format_valid:
            return False, format_error
        
        # Step 2: Quality validation (LLM)
        feedback = await self._quality_check(ctx, replan_json)
        
        return True, feedback
    
    def _validate_format(self, ctx: InvocationContext, replan_json: str) -> tuple[bool, str]:
        """Format validation (reuses ValidateAndCheckReplanAgent logic)"""
        
        if not replan_json:
            return False, 'Format validation failed: no output found, please regenerate'
        
        try:
            # Extract JSON
            json_start = replan_json.find('{')
            json_end = replan_json.rfind('}') + 1
            
            if json_start == -1 or json_end == 0:
                return False, 'Format validation failed: no JSON format found, please ensure the output is a JSON object'
            
            json_str = replan_json[json_start:json_end]
            replan_data = json.loads(json_str)
            
            # Validate required fields
            if "sections" not in replan_data:
                return False, 'Format validation failed: JSON is missing the sections field'
            
            sections = replan_data["sections"]
            
            # Build list of inheritable section names (normalized)
            available_sections = set()
            current_outline = ctx.session.state.get('outline', {})
            old_sections = current_outline.get("sections_list", [])
            for old_section in old_sections:
                sec_name = old_section.get("sec_name", "")
                if sec_name:
                    # Normalize section name for matching
                    available_sections.add(normalize_section_name(sec_name))
            
            # Validate each section
            for i, section in enumerate(sections):
                if "sec_name" not in section:
                    return False, f'Format validation failed: section {i+1} is missing the sec_name field'
                
                if "action" not in section:
                    return False, f'Format validation failed: section "{section.get("sec_name")}" is missing the action field'
                
                action = section["action"]
                if action not in ["keep", "refine", "rewrite"]:
                    return False, f'Format validation failed: section "{section.get("sec_name")}" has an invalid action value'
                
                # Validate required fields for refine and rewrite
                if action in ["refine", "rewrite"]:
                    if "plan" not in section or not section["plan"]:
                        return False, f'Format validation failed: section "{section.get("sec_name")}" is missing the plan field'
                    
                    # Validate inherit_from (supports list form, compared after normalization)
                    inherit_from_raw = section.get("inherit_from")
                    if inherit_from_raw and inherit_from_raw not in [None, "null"]:
                        inherit_from_list = []
                        
                        # Support list or string form
                        if isinstance(inherit_from_raw, list):
                            inherit_from_list = [item for item in inherit_from_raw if item]
                        elif isinstance(inherit_from_raw, str):
                            inherit_from_list = [inherit_from_raw]
                        
                        # Validate each inheritance source
                        for inherit_from in inherit_from_list:
                            normalized_inherit_from = normalize_section_name(inherit_from)
                            if normalized_inherit_from not in available_sections:
                                return False, f'Format validation failed: section "{section.get("sec_name")}" inherit_from refers to non-existent section "{inherit_from}"'
            
            return True, "Format validation passed"
            
        except json.JSONDecodeError as e:
            return False, f'Format validation failed: JSON parse error - {str(e)}'
        except Exception as e:
            return False, f'Format validation failed: {str(e)}'
    
    async def _quality_check(self, ctx: InvocationContext, replan_json: str) -> str:
        """Quality assessment (reuses original logic, calls LLM) - Enhanced: passes detector feedback_list"""
        from coggen.tools.llm import get_llm_client
        from coggen.config import REASONING_MODEL
        
        state = ctx.session.state
        query = state['query']
        original_outline = convert_outline_dict2text_wo_summary(state['outline'])
        report = state.get('report', '')
        
        # Get feedback_list (if it exists)
        feedback_list = state.get('detector_feedback_list', [])
        
        # Build quality assessment prompt (pass feedback_list for two-phase architecture validation)
        prompt = build_check_replan_json_prompt(
            query, 
            original_outline, 
            replan_json, 
            report,
            feedback_list=feedback_list
        )
        
        try:
            # Use get_llm_client for async call
            messages = [{"role": "user", "content": prompt}]
            client = get_llm_client()
            feedback = await client.generate_completion_async(messages, model=REASONING_MODEL)
            
            if feedback and feedback.strip():
                return feedback
            else:
                return "Quality assessment failed: LLM did not return a valid response"
        except Exception as e:
            return f"Quality assessment failed: {str(e)}"
    
    async def _process_replan_result(self, ctx: InvocationContext):
        """Parse and update outline (reuses original after_replan_loop_callback logic)"""
        state = ctx.session.state
        outline_txt = state.get('outline_txt', '')
        
        if not outline_txt:
            return
        
        outline = state['outline']
        
        # Use parse_replan_json to parse
        print("=" * 50)
        print("Starting to parse replan JSON output...")
        new_outline = parse_replan_json(outline_txt, state, outline)
        print("=" * 50)
        
        ctx.session.state['outline'] = new_outline
        
        # Generate write_section_list
        write_section_list = {}
        sections = new_outline.get("sections_list", [])
        
        print("\nAnalyzing writing requirements for each section:")
        for section_index, section in enumerate(sections, start=1):
            section_name = section.get("sec_name", "")
            need_write = section.get("need_write", False)
            content = section.get("content", "")
            
            if need_write:
                write_section_list[section_index] = section_name
                if content:
                    print(f"  [{section_index}] {section_name} - needs rewriting (inherited content)")
                else:
                    print(f"  [{section_index}] {section_name} - needs writing (new section)")
            else:
                print(f"  [{section_index}] {section_name} - unchanged")
        
        state['write_section_list'] = write_section_list
        print(f"\nFinal writing list: {write_section_list}")
        
        # Check if all sections are keep
        if not write_section_list:
            all_sections_have_content = all(section.get("content") for section in sections)
            if all_sections_have_content:
                print("\nDetected all sections are kept and quality is good")
                state['outline_feedback'] = '[OUTLINE_REVISION_COMPLETE]\n\nAll sections meet quality standards, no rewriting needed.'
        
        # Clean up temporary state
        state['replan_message'] = None
        state['outline_txt'] = None


def get_replan_loop_agent(max_iterations: int = 3):
    """Get a ReplanLoopAgent instance"""
    return ReplanLoopAgent(name="replan_loop", max_iterations=max_iterations)

