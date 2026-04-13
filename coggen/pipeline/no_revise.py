"""
No-Revise ablation pipeline: w/o Micro-Cognitive Cycle.

All sections share the initial web search results.
No per-section search, no revision loops.
"""

from google.adk.agents import SequentialAgent, BaseAgent, Agent
from google.adk.agents.parallel_agent import _merge_agent_run
from coggen.utils.adk_helpers import setup_branch_for_agent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from typing import AsyncGenerator

from coggen.config import WRITING_MODEL, TEMPERATURE


def create_no_revise_report_agent():
    from coggen.agents.planner.init_research import get_init_research_agent
    from coggen.agents.renderer.gen_image import get_visual_render_agent
    from coggen.pipeline.simple import get_simple_init_outline_agent

    return SequentialAgent(
        name="no_revise_report_planner",
        sub_agents=[
            get_init_research_agent(),
            get_simple_init_outline_agent(),
            NoReviseWriteAllAgent(name="no_revise_write_all"),
            get_visual_render_agent(),
        ],
    )


class NoReviseWriteAllAgent(BaseAgent):
    """
    Parallel write with shared initial research context.
    No per-section search, no revision loops.
    """

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        from coggen.agents.writer.section_writer import (
            before_write_section_callback,
            after_write_callback,
        )
        from coggen.prompts import (
            write_next_section_agent_description,
            write_next_section_agent_instruction,
        )
        from coggen.utils.xml_parser import extract_article_content
        from coggen.utils.outline import update_section_actual_summary
        from coggen.utils.lock import outline_lock

        setup_branch_for_agent(self, ctx)

        outline = ctx.session.state.get("outline", {})
        sections = outline.get("sections_list", [])
        if not sections:
            yield Event(
                author=self.name,
                content=types.Content(role=self.name, parts=[types.Part(text="No sections to write")]),
            )
            return

        init_research = ctx.session.state.get("init_web_search", [])

        write_list = {}
        for i, sec in enumerate(sections, 1):
            name = sec.get("sec_name", f"Section {i}")
            write_list[i] = name
            ctx.session.state[f"{name}_web_search"] = init_research
        ctx.session.state["write_section_list"] = write_list

        agents = []
        for sid, name in write_list.items():
            agents.append(
                Agent(
                    name=f"write_next_section_agent_{sid}",
                    model=LiteLlm(model=WRITING_MODEL),
                    description=write_next_section_agent_description,
                    instruction=write_next_section_agent_instruction,
                    before_model_callback=before_write_section_callback,
                    output_key=f"next_section_content_{name}",
                    after_agent_callback=after_write_callback,
                    generate_content_config=types.GenerateContentConfig(temperature=TEMPERATURE),
                )
            )

        runs = [a.run_async(ctx) for a in agents]
        async for event in _merge_agent_run(runs):
            yield event

        for sid, name in write_list.items():
            raw = ctx.session.state.get(f"next_section_content_{name}", "")
            if raw:
                cleaned = extract_article_content(raw)
                ctx.session.state[name] = cleaned
                with outline_lock:
                    ctx.session.state["outline"] = update_section_actual_summary(
                        ctx.session.state["outline"], name, cleaned
                    )
                ctx.session.state[f"next_section_content_{name}"] = ""
                ctx.session.state[f"write_message_{name}"] = None

        yield Event(
            author=self.name,
            content=types.Content(
                role=self.name,
                parts=[types.Part(text=f"All {len(write_list)} sections written (no-revise mode)")],
            ),
        )
