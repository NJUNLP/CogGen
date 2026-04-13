"""
Simple ablation pipeline: w/o Macro-Cognitive Loop.

Removes sec_plan, combine_plan, replan, and refine stages.
Keeps per-section search + direct writing.
"""

from google.adk.agents import SequentialAgent, BaseAgent, LoopAgent
from google.adk.agents.parallel_agent import _merge_agent_run
from coggen.utils.adk_helpers import setup_branch_for_agent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
from typing import AsyncGenerator


def create_simple_report_agent():
    from coggen.agents.planner.init_research import get_init_research_agent
    from coggen.agents.renderer.gen_image import get_visual_render_agent

    return SequentialAgent(
        name="simple_report_planner",
        sub_agents=[
            get_init_research_agent(),
            get_simple_init_outline_agent(),
            SimpleWriteAllAgent(name="simple_write_all"),
            get_visual_render_agent(),
        ],
    )


def get_simple_init_outline_agent():
    from coggen.agents.planner.outline import (
        get_init_plan_agent,
        after_init_outline_loop_callback,
    )

    class SimpleParseCheckAgent(BaseAgent):
        async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
            outline = ctx.session.state.get("outline")
            if outline and outline.get("sections_list"):
                ctx.session.state["outline_feedback"] = "simple_mode_success"
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text=f"Outline parsed: {len(outline['sections_list'])} sections")],
                    ),
                )
                yield Event(author=self.name, actions=EventActions(escalate=True))
            else:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        role=self.name,
                        parts=[types.Part(text="Outline parse failed, retrying...")],
                    ),
                )
                yield Event(author=self.name, actions=EventActions(escalate=False))

    return LoopAgent(
        name="simple_init_outline_agent",
        sub_agents=[get_init_plan_agent(), SimpleParseCheckAgent(name="simple_parse_check")],
        after_agent_callback=after_init_outline_loop_callback,
        max_iterations=3,
    )


class SimpleWriteAllAgent(BaseAgent):
    """Per-section search + write in parallel (no sec_plan / combine_plan)."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        from coggen.agents.planner.section_search import get_search_for_section_agent
        from coggen.agents.writer.section_writer import get_write_next_section_agent

        setup_branch_for_agent(self, ctx)

        outline = ctx.session.state.get("outline", {})
        sections = outline.get("sections_list", [])
        if not sections:
            yield Event(
                author=self.name,
                content=types.Content(role=self.name, parts=[types.Part(text="No sections to write")]),
            )
            return

        write_list = {}
        for i, sec in enumerate(sections, 1):
            write_list[i] = sec.get("sec_name", f"Section {i}")
        ctx.session.state["write_section_list"] = write_list

        agents = [
            SequentialAgent(
                name=f"search_write_{sid}",
                sub_agents=[
                    get_search_for_section_agent(sid),
                    get_write_next_section_agent(sid, name),
                ],
            )
            for sid, name in write_list.items()
        ]

        runs = [a.run_async(ctx) for a in agents]
        async for event in _merge_agent_run(runs):
            yield event

        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"All {len(write_list)} sections written (simple mode)")],
            ),
        )
