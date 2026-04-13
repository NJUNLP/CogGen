"""
Pipeline helper functions.

Agent creation, session setup, event logging, and file I/O utilities
extracted from the original report_utils.py and server_utils.py,
with all database dependencies removed.
"""

import os
import json
import pickle
import random
import logging
from typing import Dict, Any, Optional, Tuple
from pathlib import Path
from datetime import datetime

from google.adk.agents.sequential_agent import SequentialAgent
from google.adk.sessions import InMemorySessionService
from google.adk.artifacts.in_memory_artifact_service import InMemoryArtifactService
from google.adk.events import Event

from coggen.types import ReportRequest, SaveMode

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Timestamp
# ---------------------------------------------------------------------------

def get_unique_timestamp() -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{ts}_{random.randint(1000, 9999)}"


# ---------------------------------------------------------------------------
# Agent creation (standard / simple / no-revise)
# ---------------------------------------------------------------------------

def create_report_agent(
    disable_plan_modifications: bool = False,
    use_no_revise_mode: bool = False,
):
    """
    Create the report-generation agent pipeline.

    Priority: no_revise > simple > standard  (matches paper ablation setup).
    """
    if use_no_revise_mode:
        from coggen.pipeline.no_revise import create_no_revise_report_agent
        return create_no_revise_report_agent()
    elif disable_plan_modifications:
        from coggen.pipeline.simple import create_simple_report_agent
        return create_simple_report_agent()
    else:
        from coggen.agents.planner.planner import get_planner
        from coggen.agents.writer.write_loop import get_write_loop
        from coggen.agents.renderer.gen_image import get_visual_render_agent

        return SequentialAgent(
            name="report_planner",
            sub_agents=[get_planner(), get_write_loop(), get_visual_render_agent()],
        )


# ---------------------------------------------------------------------------
# Initial state
# ---------------------------------------------------------------------------

def create_initial_state(request: ReportRequest) -> Dict[str, Any]:
    from coggen.config import SEARCH_MODE
    use_full = request.use_full_search or (SEARCH_MODE == "full")
    state: Dict[str, Any] = {
        "is_human_feedback": False,
        "query": request.query,
        "report": "",
        "task": request.query,
        "use_full_search": use_full,
    }
    if request.title:
        state["title"] = request.title
    if request.session_id:
        state["session_id"] = request.session_id
    return state


# ---------------------------------------------------------------------------
# Output directory
# ---------------------------------------------------------------------------

def prepare_output_directory(request: ReportRequest, timestamp: str) -> str:
    out = (
        f"{request.output_root}/{request.session_id}"
        if request.session_id
        else f"{request.output_root}/{timestamp}"
    )
    os.makedirs(out, exist_ok=True)
    return out


# ---------------------------------------------------------------------------
# Session setup
# ---------------------------------------------------------------------------

async def setup_session(
    request: ReportRequest,
    timestamp: str,
    initial_state: Dict[str, Any],
) -> Tuple[InMemorySessionService, InMemoryArtifactService, str, str, str]:
    session_service = InMemorySessionService()
    artifact_service = InMemoryArtifactService()

    APP_NAME = "coggen_app"
    USER_ID = f"user_{timestamp}"
    SESSION_ID = request.session_id or f"session_{timestamp}"

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
        state=initial_state,
    )
    logger.info("Session created: app=%s user=%s session=%s", APP_NAME, USER_ID, SESSION_ID)
    return session_service, artifact_service, APP_NAME, USER_ID, SESSION_ID


# ---------------------------------------------------------------------------
# Event logging (file only)
# ---------------------------------------------------------------------------

def log_event_to_file_sync(event, output_dir: str):
    try:
        log_file = Path(output_dir) / "report.log"
        entry = (
            f"\n{'=' * 80}\n"
            f"[{datetime.now().isoformat()}]\n"
            f"{event}\n"
            f"{'=' * 80}\n"
        )
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(entry)
    except Exception as e:
        logger.error("Error logging event: %s", e)


def format_event(event: Event) -> Dict[str, Any]:
    """Minimal event formatter (no frontend dependency)."""
    state = {
        "status": "log",
        "log": "",
        "url": [],
        "query": [],
        "report": "",
        "image_data": {},
    }
    if event.actions and event.actions.state_delta:
        if event.actions.state_delta.get("log_state"):
            return event.actions.state_delta["log_state"]
    return state


# ---------------------------------------------------------------------------
# Intermediate report saving
# ---------------------------------------------------------------------------

def save_intermediate_report(output_dir: str, report_index: int, content: str):
    if output_dir:
        p = Path(output_dir) / f"report_{report_index}.md"
        p.write_text(content, encoding="utf-8")


def append_outline_to_file(output_dir: str, stage: str, iteration: int, outline: dict):
    if not output_dir:
        return
    path = os.path.join(output_dir, "outline_list.json")
    lst = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            lst = json.load(f)
    lst.append({
        "timestamp": datetime.now().isoformat(),
        "stage": stage,
        "iteration": iteration,
        "outline": outline,
    })
    with open(path, "w", encoding="utf-8") as f:
        json.dump(lst, f, ensure_ascii=False, indent=2)


def append_section_to_file(
    output_dir: str, agent_name: str, section_id: int, iteration: int, text: str
):
    if not output_dir:
        return
    path = os.path.join(output_dir, "section_list.json")
    lst = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            lst = json.load(f)
    lst.append({
        "timestamp": datetime.now().isoformat(),
        "agent_name": agent_name,
        "section_id": section_id,
        "iteration": iteration,
        "text": text,
    })
    with open(path, "w", encoding="utf-8") as f:
        json.dump(lst, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# State cleanup for pickle
# ---------------------------------------------------------------------------

def clean_state_for_pickle(state: dict) -> dict:
    clean = {}
    for k, v in state.items():
        try:
            pickle.dumps(v)
            clean[k] = v
        except (TypeError, pickle.PickleError):
            clean[k] = f"[Unpicklable: {type(v).__name__}]"
    return clean
