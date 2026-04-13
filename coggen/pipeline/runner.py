"""
Core report generation pipeline.

This is the main entry point for generating research reports.
Supports three modes:
  - Standard (full CogGen pipeline)
  - Simple  (w/o Macro-Cognitive Loop)
  - No-Revise (w/o Micro-Cognitive Cycle)
"""

import os
import re
import json
import pickle
import asyncio
import logging
from typing import Optional
from pathlib import Path

from google.adk.runners import Runner
from google.adk.agents.run_config import RunConfig
from google.genai import types

from coggen.types import ReportRequest, ReportResult
from coggen.utils.token_tracker import set_token_context, setup_litellm_callbacks
from coggen.utils.context import get_context_manager, set_current_session, cleanup_context_manager
from coggen.utils.publisher import add_sources_chunk_local
from coggen.pipeline.helpers import (
    get_unique_timestamp,
    create_report_agent,
    create_initial_state,
    prepare_output_directory,
    setup_session,
    log_event_to_file_sync,
    format_event,
    save_intermediate_report,
    append_outline_to_file,
    append_section_to_file,
    clean_state_for_pickle,
)

logger = logging.getLogger(__name__)


async def generate_report(request: ReportRequest) -> ReportResult:
    """
    Generate a research report from a query.

    This is the primary public API. It orchestrates the full pipeline:
      1. Prepare output directory
      2. Build the agent pipeline (standard / simple / no-revise)
      3. Run the multi-agent pipeline via Google ADK Runner
      4. Save all outputs (report, outline, images, token stats)
    """
    _session_id = None
    try:
        timestamp = get_unique_timestamp()
        output_dir = prepare_output_directory(request, timestamp)

        root_agent = create_report_agent(
            disable_plan_modifications=request.disable_plan_modifications,
            use_no_revise_mode=request.use_no_revise_mode,
        )

        initial_state = create_initial_state(request)
        initial_state["output_dir"] = output_dir

        session_svc, artifact_svc, app, user, session = await setup_session(
            request, timestamp, initial_state
        )
        _session_id = session

        set_current_session(session)

        try:
            setup_litellm_callbacks()
        except Exception as e:
            logger.warning("Token tracking init failed: %s", e)

        set_token_context(session_id=session, output_dir=output_dir)

        # Save config
        config_file = Path(output_dir) / "config.json"
        config_file.write_text(
            json.dumps(
                {"query": request.query, "title": request.title or ""},
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        runner = Runner(
            agent=root_agent,
            app_name=app,
            session_service=session_svc,
            artifact_service=artifact_svc,
        )
        logger.info("Runner ready: agent='%s'", runner.agent.name)

        return await _execute(
            runner, session_svc, app, user, session,
            request.query, output_dir, request.max_llm_calls,
        )

    except Exception as e:
        logger.error("Report generation failed: %s", e, exc_info=True)
        return ReportResult.failure_result(error_message=str(e))
    finally:
        if _session_id is not None:
            cleanup_context_manager(_session_id)


# ---------------------------------------------------------------------------
# Internal execution & saving
# ---------------------------------------------------------------------------

async def _execute(
    runner: Runner,
    session_svc,
    app: str,
    user: str,
    session: str,
    query: str,
    output_dir: str,
    max_llm_calls: int,
) -> ReportResult:
    content = types.Content(role="user", parts=[types.Part(text=query)])
    report_idx = 0
    events = []

    async for event in runner.run_async(
        user_id=user,
        session_id=session,
        new_message=content,
        run_config=RunConfig(max_llm_calls=max_llm_calls),
    ):
        log_event_to_file_sync(event, output_dir)
        events.append(format_event(event))

        if event.actions and event.actions.state_delta:
            if event.actions.state_delta.get("report"):
                save_intermediate_report(
                    output_dir, report_idx,
                    event.actions.state_delta["report"],
                )
                report_idx += 1

            if "outline" in event.actions.state_delta:
                try:
                    sess = await session_svc.get_session(
                        app_name=app, user_id=user, session_id=session
                    )
                    it = sess.state.get("write_loop_iteration", 0)
                except Exception:
                    it = 0
                append_outline_to_file(
                    output_dir,
                    event.author or "unknown",
                    it,
                    event.actions.state_delta["outline"],
                )

        if (
            event.author
            and event.author.startswith("write_next_section_agent_")
            and event.content
            and event.content.parts
        ):
            text = event.content.parts[0].text
            if text:
                try:
                    sid = int(event.author.split("_")[-1])
                except ValueError:
                    sid = -1
                try:
                    sess = await session_svc.get_session(
                        app_name=app, user_id=user, session_id=session
                    )
                    it = sess.state.get("write_loop_iteration", 0)
                except Exception:
                    it = 0
                append_section_to_file(output_dir, event.author, sid, it, text)

    return await _save_final(session_svc, app, user, session, output_dir)


async def _save_final(
    session_svc, app: str, user: str, session: str, output_dir: str
) -> ReportResult:
    final = await session_svc.get_session(
        app_name=app, user_id=user, session_id=session
    )
    if not final:
        return ReportResult.failure_result("Final session not found")

    report_content = final.state.get("report", "")
    report_image = final.state.get("report_image", "")
    report_code = final.state.get("report_code", "")
    image_data = final.state.get("image_data", {})

    chunk_pool = get_context_manager().index_context_pool.get("chunks", {})
    report_image_sources, used_chunks = await add_sources_chunk_local(
        report_image, chunk_pool, move_refs_to_end=True
    )

    os.makedirs(f"{output_dir}/images", exist_ok=True)

    # Try rendering charts (optional dependency)
    try:
        from coggen.tools.markdown_processor import (
            process_markdown_with_images_async,
            get_image_extension,
            safe_filename,
        )

        processed, images = await process_markdown_with_images_async(
            markdown_content=report_image_sources,
            image_data=image_data,
            used_chunks=used_chunks,
            fix_references=True,
            use_svg_for_mermaid=False,
            with_title=True,
            output_dir=output_dir,
        )
        for name, data in images.items():
            if data:
                ext = get_image_extension(data)
                fname = safe_filename(name)
                with open(f"{output_dir}/images/{fname}{ext}", "wb") as f:
                    f.write(data)
    except ImportError:
        processed = report_image_sources
        logger.warning("Markdown image processor not available; skipping chart rendering")

    # Clean XML tags
    cleaned = re.sub(
        r"<(article|think|analysis)>\s*", "", processed, flags=re.IGNORECASE
    )
    cleaned = re.sub(
        r"\s*</(article|think|analysis)>", "", cleaned, flags=re.IGNORECASE
    )

    # Save all outputs
    _write(f"{output_dir}/report_final.md", cleaned)
    _write(f"{output_dir}/report.md", str(report_content))
    _write(f"{output_dir}/report_image.md", str(report_image))
    _write(f"{output_dir}/report_image_sources.md", report_image_sources)
    _write(f"{output_dir}/report_code.md", str(report_code))

    outline = final.state.get("past_outline", final.state.get("outline", {}))
    _write_json(f"{output_dir}/outline.json", outline)
    _write_json(f"{output_dir}/gen_images_list.json", image_data)

    if used_chunks:
        _write_json(f"{output_dir}/used_chunks.json", used_chunks)

    clean_state = clean_state_for_pickle(final.state)
    with open(f"{output_dir}/final_state.pkl", "wb") as f:
        pickle.dump(clean_state, f)

    get_context_manager().save(output_dir)

    logger.info("Results saved to %s", output_dir)
    return ReportResult.success_result(
        output_dir=output_dir,
        session_id=session,
        report_content=str(report_content),
        report_image_content=str(report_image),
        report_code_content=str(report_code),
        image_data=image_data,
        used_chunks=used_chunks,
    )


def _write(path: str, text: str):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _write_json(path: str, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="CogGen Report Generator")
    parser.add_argument("query", help="Research query")
    parser.add_argument("--title", default=None, help="Report title")
    parser.add_argument("--output", default="./output/reports", help="Output directory")
    parser.add_argument(
        "--mode",
        choices=["standard", "simple", "no_revise"],
        default="standard",
        help="Generation mode (ablation setting)",
    )
    args = parser.parse_args()

    req = ReportRequest(
        query=args.query,
        title=args.title,
        output_root=args.output,
        disable_plan_modifications=(args.mode == "simple"),
        use_no_revise_mode=(args.mode == "no_revise"),
    )
    result = asyncio.run(generate_report(req))

    if result.success:
        print(f"Report generated successfully: {result.output_dir}")
    else:
        print(f"Report generation failed: {result.error_message}")


if __name__ == "__main__":
    main()
