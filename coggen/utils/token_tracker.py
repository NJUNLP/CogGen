"""
Token consumption tracking.

Simplified version that only supports JSON file storage (no database).
Integrates with LiteLLM callbacks to automatically track all LLM calls.
"""

import json
import time
import asyncio
import threading
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global context for tracking
# ---------------------------------------------------------------------------
_global_context = {
    "session_id": None,
    "output_dir": None,
}
_context_lock = threading.Lock()


def set_token_context(
    session_id: str = None,
    output_dir: str = None,
    **_kwargs,
):
    """Set the global token-tracking context."""
    with _context_lock:
        if session_id is not None:
            _global_context["session_id"] = session_id
        if output_dir is not None:
            _global_context["output_dir"] = output_dir


def get_global_token_context() -> Dict[str, Any]:
    with _context_lock:
        return _global_context.copy()


def clear_token_context():
    with _context_lock:
        _global_context["session_id"] = None
        _global_context["output_dir"] = None


# ---------------------------------------------------------------------------
# JSON file persistence
# ---------------------------------------------------------------------------

def _json_path() -> Path:
    ctx = get_global_token_context()
    output_dir = ctx.get("output_dir")
    if output_dir:
        return Path(output_dir).resolve() / "token_consumption.json"
    return Path("token_consumption.json").resolve()


def _ensure_json(path: Path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "session_stats": {},
                    "created_at": datetime.now().isoformat(),
                    "last_updated": datetime.now().isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )


def save_to_json(
    model_name: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cost: float = 0.0,
    duration: float = None,
):
    ctx = get_global_token_context()
    session_id = ctx.get("session_id")
    if not session_id:
        return

    path = _json_path()
    try:
        _ensure_json(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        stats = data.setdefault("session_stats", {}).setdefault(session_id, {})
        model_stats = stats.setdefault(
            model_name,
            {
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "requests": 0,
                "total_cost": 0.0,
                "avg_duration": 0.0,
            },
        )
        model_stats["input_tokens"] += input_tokens
        model_stats["output_tokens"] += output_tokens
        model_stats["total_tokens"] += input_tokens + output_tokens
        model_stats["requests"] += 1
        model_stats["total_cost"] += cost
        if duration is not None:
            n = model_stats["requests"]
            old_avg = model_stats["avg_duration"]
            model_stats["avg_duration"] = (old_avg * (n - 1) + duration) / n

        data["last_updated"] = datetime.now().isoformat()
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        logger.error("Failed to save token stats: %s", e)


def get_session_stats() -> Dict[str, Any]:
    ctx = get_global_token_context()
    session_id = ctx.get("session_id")
    path = _json_path()
    try:
        _ensure_json(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        if session_id:
            return data.get("session_stats", {}).get(session_id, {})
        return data.get("session_stats", {})
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# LiteLLM callback integration
# ---------------------------------------------------------------------------

from litellm.integrations.custom_logger import CustomLogger


class TokenLogger(CustomLogger):
    """Automatically logs token usage for every LiteLLM call."""

    def log_success_event(self, kwargs, response_obj, start_time, end_time):
        self._record(kwargs, response_obj, start_time, end_time)

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        self._record(kwargs, response_obj, start_time, end_time)

    def _record(self, kwargs, response_obj, start_time, end_time):
        try:
            if hasattr(start_time, "timestamp") and hasattr(end_time, "timestamp"):
                duration = abs(end_time.timestamp() - start_time.timestamp())
            else:
                duration = abs(float(end_time) - float(start_time))

            model = kwargs.get("model", "unknown")
            input_tokens = output_tokens = 0
            if hasattr(response_obj, "usage") and response_obj.usage:
                input_tokens = getattr(response_obj.usage, "prompt_tokens", 0)
                output_tokens = getattr(response_obj.usage, "completion_tokens", 0)

            save_to_json(model, input_tokens, output_tokens, duration=duration)
        except Exception as e:
            logger.error("Token logging failed: %s", e)


_callback_instance: Optional[TokenLogger] = None


def setup_litellm_callbacks():
    """Register the token logger with LiteLLM (call once at startup)."""
    global _callback_instance
    import litellm

    _callback_instance = TokenLogger()
    litellm.callbacks = [_callback_instance]
    logger.info("LiteLLM token-tracking callback registered")
