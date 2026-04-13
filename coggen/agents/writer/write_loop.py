from google.adk.agents import BaseAgent, SequentialAgent
from google.adk.agents.parallel_agent import _merge_agent_run
from coggen.utils.adk_helpers import setup_branch_for_agent
from google.genai import types
from google.adk.events import Event, EventActions
from google.adk.agents.invocation_context import InvocationContext
from typing import AsyncGenerator
from coggen.agents.planner.replan_loop import get_replan_loop_agent
from coggen.agents.planner.section_plan import get_next_secplan_loop
from coggen.agents.writer.section_writer import get_write_next_section_agent
from typing_extensions import override
from coggen.agents.planner.section_search import get_search_for_section_agent
from coggen.agents.planner.combine_plan import get_combine_plan_agent
from coggen.agents.reviewer.refine_loop import get_refine_agent


class WriteIterationLoop(BaseAgent):
    """
    Custom loop agent that implements multi-iteration execution of sub-agents.
    
    This agent runs sub-agents sequentially and checks after each iteration
    whether to continue looping or exit.
    Similar to the standard LoopAgent but allows custom behavior.
    """

    # --- Pydantic field declarations ---
    sub_agents: list[BaseAgent]
    max_iterations: int

    # Pydantic config to allow arbitrary types
    model_config = {"arbitrary_types_allowed": True}

    def __init__(
        self,
        name: str,
        sub_agents: list[BaseAgent],
        max_iterations: int = 10,
    ):
        """
        Initialize WriteIterationLoop.

        Args:
            name: Name of the agent.
            sub_agents: List of sub-agents to execute in the loop.
            max_iterations: Maximum number of iterations, defaults to 10.
        """
        # Call parent constructor with all necessary parameters
        super().__init__(
            name=name,
            sub_agents=sub_agents,
            max_iterations=max_iterations,
        )

    @override
    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        """
        Implement custom loop logic.
        
        Runs sub-agents sequentially and checks after each iteration whether to continue.
        Exits the loop if an escalate=True event is detected or max iterations are reached.
        """
        iteration = 0
        
        while iteration < self.max_iterations:
            iteration += 1
            
            # Store current iteration count in state for sub-agents to use
            ctx.session.state[f'{self.name}_iteration'] = iteration
            
            print(f"[{self.name}] Starting iteration {iteration}...")
            
            # Run each sub-agent sequentially
            for agent in self.sub_agents:
                print(f"[{self.name}] Running sub-agent: {agent.name}")
                
                should_exit_loop = False
                
                # Run current sub-agent and pass through events
                async for event in agent.run_async(ctx):
                    # Check if the event indicates loop exit
                    # Only this agent can exit the loop
                    if agent.name=="check_end_agent" or agent.name=="outline_verification_agent" or event.author=="parallel_agent":
                        if event.actions and event.actions.escalate:
                            print(f"[{self.name}] Loop exit signal detected from: {event.author}")
                            yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Loop exit signal detected from: {agent.name}")]))
                            should_exit_loop = True
                            return
                    
                    # elif event.actions and event.actions.escalate:
                    #     print(f"[{self.name}] Loop exit signal detected from: {agent.name}")
                    #     break
                    # Pass event to the caller
                    yield event
                
                # If sub-agent requested loop exit, exit immediately
                if should_exit_loop:
                    print(f"[{self.name}] Exiting loop based on sub-agent {agent.name}'s request")
                    return
            
            print(f"[{self.name}] Iteration {iteration} complete")
            
            # If max iterations reached, log and exit
            if iteration >= self.max_iterations:
                print(f"[{self.name}] Max iterations reached ({self.max_iterations}), exiting loop")
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Max revision count reached, report generation complete"
            }}))
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"Report generation complete")]))
        print(f"[{self.name}] Loop complete")

# ========== Deprecated: PrepareRefineContextAgent ==========
# Previously used to prepare refine context for each section individually,
# now replaced by a unified refine_agent that handles all sections
# Code removed, no longer in use
# ========== End of deprecated code ==========


class SearchPlanWriteBatchAgent(BaseAgent):
  """
  Encapsulates the batch processing pipeline: Search -> SecPlan -> CombinePlan -> Write
  
  Used for:
  - First iteration: process all sections
  - Subsequent iterations: process sections with needs_new_research=True
  
  Pipeline:
  1. Execute search + secplan in parallel (for all sections in section_list)
  2. Execute combine_plan for deduplication
  3. (First iteration) Infer writing_role
  4. Execute write in parallel (for all sections in section_list)
  """
  
  @override
  async def _run_async_impl(
      self, ctx: InvocationContext
  ) -> AsyncGenerator[Event, None]:
    setup_branch_for_agent(self, ctx)
    
    # Get the list of sections to process
    section_write_list = ctx.session.state.get('batch_write_list', {})
    if not section_write_list:
        yield Event(author=self.name, content=types.Content(
            role=self.name, 
            parts=[types.Part(text="⚠️ SearchPlanWriteBatchAgent: No sections to process")]
        ))
        return
    
    current_iteration = ctx.session.state.get('write_loop_iteration', 0)
    is_first_iteration = (current_iteration == 1)
    
    yield Event(author=self.name, content=types.Content(
        role=self.name,
        parts=[types.Part(text=f"🔄 Batch processing {len(section_write_list)} sections: Search -> SecPlan -> CombinePlan -> Write")]
    ))
    
    # Step 1: Generate all sec_plans in parallel
    yield Event(author=self.name, content=types.Content(
        role=self.name,
        parts=[types.Part(text=f"📝 Step 1/4: Generating sec_plan for {len(section_write_list)} sections in parallel")]
    ))
    
    secplan_agents = []
    for section_id, section_name in section_write_list.items():
        secplan_agents.append(get_secplan_only_seq(section_id, section_name))
    
    secplan_runs = [agent.run_async(ctx) for agent in secplan_agents]
    async for event in _merge_agent_run(secplan_runs):
        yield event
    
    # Step 2: Execute combine_plan for deduplication
    yield Event(author=self.name, content=types.Content(
        role=self.name,
        parts=[types.Part(text="🔗 Step 2/4: Executing combine_plan for deduplication")]
    ))
    
    combine_agent = get_combine_plan_agent()
    async for event in combine_agent.run_async(ctx):
        yield event
    
    # Step 3: Infer writing role (first iteration only)
    if is_first_iteration:
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text="🎭 Step 3/4: Inferring writing role for style consistency")]
        ))
        
        from coggen.agents.writer.role_inference import infer_writing_role
        
        query = ctx.session.state.get("query", "")
        outline = ctx.session.state.get("outline", {})
        
        # Call role inference function
        role_description = await infer_writing_role(query, outline)
        
        # Store in state for subsequent write steps
        ctx.session.state['writing_role'] = role_description
        
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text=f"✅ Role set: {role_description[:100]}...")]
        ))
        
        yield Event(author=self.name, actions=EventActions(
            state_delta={'writing_role': role_description}
        ))
    else:
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text="⏭️  Step 3/4: Skipped (writing role already set in first iteration)")]
        ))
    
    # Step 4: Write all sections in parallel
    yield Event(author=self.name, content=types.Content(
        role=self.name,
        parts=[types.Part(text=f"✍️  Step 4/4: Writing {len(section_write_list)} sections in parallel")]
    ))
    
    write_agents = []
    for section_id, section_name in section_write_list.items():
        write_agents.append(get_write_next_section_agent(section_id, section_name))
    
    write_runs = [agent.run_async(ctx) for agent in write_agents]
    async for event in _merge_agent_run(write_runs):
        yield event
    
    yield Event(author=self.name, content=types.Content(
        role=self.name,
        parts=[types.Part(text=f"✅ Batch processing complete: {len(section_write_list)} sections written")]
    ))


class MacroCycleAgent(BaseAgent):
  """A shell agent that run its sub-agents in parallel in isolated manner.

  This approach is beneficial for scenarios requiring multiple perspectives or
  attempts on a single task, such as:

  - Running different algorithms simultaneously.
  - Generating multiple responses for review by a subsequent evaluation agent.
  
  Special handling:
  - First iteration: calls SearchPlanWriteBatchAgent to process all sections
  - Subsequent iterations: decides flow based on needs_new_research
    * needs_new_research=True: calls SearchPlanWriteBatchAgent for batch processing
    * needs_new_research=False: calls refine_agent for unified optimization
  """

  @override
  async def _run_async_impl(
      self, ctx: InvocationContext
  ) -> AsyncGenerator[Event, None]:
    setup_branch_for_agent(self, ctx)
    section_write_list = ctx.session.state['write_section_list']
    if not section_write_list:
        yield Event(author=self.name, content=types.Content(role=self.name, parts=[types.Part(text=f"No sections to write")]))
        yield Event(author=self.name, actions=EventActions(escalate=True))
        return
    
    # Get current iteration count (set by write_loop)
    current_iteration = ctx.session.state.get('write_loop_iteration', 0)
    
    if current_iteration == 1:
        # First iteration: process all sections
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text=f"🔄 First iteration: using SearchPlanWriteBatchAgent to process all {len(section_write_list)} sections")]
        ))
        
        # Set batch list and call SearchPlanWriteBatchAgent
        ctx.session.state['batch_write_list'] = section_write_list
        
        batch_agent = SearchPlanWriteBatchAgent(name="search_plan_write_batch_1st")
        async for event in batch_agent.run_async(ctx):
            yield event
        
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text="✅ First iteration complete")]
        ))
        
    else:
        # Subsequent iterations: group by needs_new_research
        yield Event(author=self.name, content=types.Content(
            role=self.name,
            parts=[types.Part(text=f"🔄 Iteration {current_iteration}: deciding flow based on needs_new_research")]
        ))
        
        outline = ctx.session.state.get('outline', {})
        sections_list = outline.get('sections_list', [])
        
        # Group: sections needing search vs sections needing refine only
        sections_need_search = {}  # {section_id: section_name}
        sections_need_refine = []  # [(section_id, section_name)]
        
        for section_id, section_name in section_write_list.items():
            # Find the needs_new_research flag for this section
            needs_new_research = True  # Default to needing search
            for section in sections_list:
                if section.get('sec_name') == section_name:
                    needs_new_research = section.get('needs_new_research', True)
                    break
            
            if needs_new_research:
                sections_need_search[section_id] = section_name
            else:
                sections_need_refine.append((section_id, section_name))
        
        # Step 1: Batch process sections needing search (using SearchPlanWriteBatchAgent)
        if sections_need_search:
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"📝 Using SearchPlanWriteBatchAgent to process {len(sections_need_search)} sections needing re-search")]
            ))
            
            # Set batch list and call SearchPlanWriteBatchAgent
            ctx.session.state['batch_write_list'] = sections_need_search
            
            batch_agent = SearchPlanWriteBatchAgent(name=f"search_plan_write_batch_iter{current_iteration}")
            async for event in batch_agent.run_async(ctx):
                yield event
        
        # Step 2: Use refine_agent to handle sections needing refine only
        if sections_need_refine:
            yield Event(author=self.name, content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"✨ Using refine_agent to optimize {len(sections_need_refine)} sections")]
            ))
            
            # Call refine_agent to handle all sections needing refine
            refine_agent = get_refine_agent()
            async for event in refine_agent.run_async(ctx):
                yield event
            
            # Check if refine failed and needs to exit
            refine_failed = ctx.session.state.get('refine_failed_should_exit', False)
            if refine_failed:
                yield Event(author=self.name, content=types.Content(
                    role=self.name,
                    parts=[types.Part(text="🛑 Refine quality check failed, exiting write_loop and returning current report")]
                ))
                # Clear exit flag
                ctx.session.state['refine_failed_should_exit'] = False
                # Trigger escalate to exit write_loop
                yield Event(author=self.name, actions=EventActions(escalate=True))
                return

def write_next_section_seq(section_id,section_name):
    """Complete section writing sequence: search -> plan -> write"""
    return SequentialAgent(
        name=f"write_next_section_seq_{section_id}",
        sub_agents=[
            get_search_for_section_agent(section_id),
            get_next_secplan_loop(section_id,section_name),
            get_write_next_section_agent(section_id,section_name),
            # plan_feedback_agent removed - now evaluated during replan
        ]
    )

# ========== Deprecated: write_next_section_seq_wo_search ==========
# Previously used for per-section refine flow, now replaced by unified refine_agent
# Code removed, no longer in use
# ========== End of deprecated code ==========

def get_secplan_only_seq(section_id, section_name):
    """Generate sec_plan only sequence: search -> plan
    
    Used in the first iteration to generate all sec_plans in parallel,
    then execute combine_plan for deduplication, and finally write in parallel.
    """
    return SequentialAgent(
        name=f"secplan_only_seq_{section_id}",
        sub_agents=[
            get_search_for_section_agent(section_id),
            get_next_secplan_loop(section_id, section_name),
        ]
    )

def get_parallel_agent():
    return MacroCycleAgent(
        name="parallel_agent",
    )

def get_write_loop():
    """
    Write loop agent
    
    Architecture notes:
    - write_section_list is generated in init_planner.after_init_outline_loop_callback
    
    First iteration:
    - Calls SearchPlanWriteBatchAgent to batch process all sections
    - Pipeline: parallel search+secplan -> combine_plan -> infer_role -> parallel write
    
    Subsequent iterations:
    - MacroCycleAgent groups by needs_new_research:
      * needs_new_research=True: calls SearchPlanWriteBatchAgent for batch processing
        Pipeline: parallel search+secplan -> combine_plan -> parallel write
      * needs_new_research=False: calls refine_agent for unified optimization
    
    - Replan evaluation after each iteration
    
    Advantages:
    - Code reuse: first and subsequent iterations share the same SearchPlanWriteBatchAgent for search sections
    - Deduplication: all sections needing search go through combine_plan
    - Performance: parallel processing + batch integration
    """
    write_loop=WriteIterationLoop(
        name="write_loop",
        sub_agents=[
            get_parallel_agent(),
            get_replan_loop_agent()
        ],
        max_iterations=3 # Limit loops
    )
    return write_loop