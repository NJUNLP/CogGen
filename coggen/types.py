"""
Standardized data types for report generation requests and results.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any
from enum import Enum
import json


class SaveMode(str, Enum):
    FILE_ONLY = "file_only"


@dataclass
class ReportRequest:
    """Standardized report generation request."""
    query: str
    title: Optional[str] = None
    output_root: str = "./output/reports"
    max_llm_calls: int = 1000
    # Ablation flags
    disable_plan_modifications: bool = False   # w/o Macro-Cognitive Loop
    use_no_revise_mode: bool = False           # w/o Micro-Cognitive Cycle
    use_full_search: bool = False              # deep search vs quick search
    # Optional identifiers
    session_id: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReportRequest":
        if isinstance(data, str):
            return cls(query=data.strip())

        query = (
            data.get("query")
            or data.get("prompt")
            or data.get("question")
            or data.get("topic")
            or data.get("intent")
        )
        if not query:
            raise ValueError(
                "Cannot extract query from input (tried query/prompt/question/topic/intent)"
            )

        return cls(
            query=query,
            title=data.get("title") or data.get("topic"),
            session_id=data.get("session_id") or data.get("id"),
            output_root=data.get("output_root", "./output/reports"),
            max_llm_calls=data.get("max_llm_calls", 1000),
            disable_plan_modifications=data.get("disable_plan_modifications", False),
            use_no_revise_mode=data.get("use_no_revise_mode", False),
            use_full_search=data.get("use_full_search", False),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ReportResult:
    """Standardized report generation result."""
    success: bool
    output_dir: Optional[str] = None
    session_id: Optional[str] = None
    error_message: Optional[str] = None
    report_content: Optional[str] = None
    report_image_content: Optional[str] = None
    report_code_content: Optional[str] = None
    image_data: Optional[Dict] = None
    used_chunks: Optional[list] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def success_result(cls, output_dir: str = None, **kwargs) -> "ReportResult":
        return cls(success=True, output_dir=output_dir, **kwargs)

    @classmethod
    def failure_result(cls, error_message: str, **kwargs) -> "ReportResult":
        return cls(success=False, error_message=error_message, **kwargs)


def load_requests_from_file(
    file_path: str,
    output_root: str = "./output/reports",
) -> list[ReportRequest]:
    """
    Load report requests from a file.

    Supported formats:
    - .txt: one query per line
    - .json: array of request dicts
    - .jsonl: one JSON object per line
    """
    from pathlib import Path

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    requests: list[ReportRequest] = []

    if path.suffix == ".txt":
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    requests.append(ReportRequest(query=line, output_root=output_root))

    elif path.suffix == ".json":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict) and "splits" in data:
                splits = data["splits"]
                if "eval_sample" in splits:
                    items = splits["eval_sample"].get("queries", [])
                else:
                    first_split = next(iter(splits.values()), {})
                    items = first_split.get("queries", [])
            else:
                raise ValueError(
                    "JSON file must contain an array or a dict with 'splits'"
                )
            for item in items:
                req = ReportRequest.from_dict(item)
                req.output_root = output_root
                requests.append(req)

    elif path.suffix == ".jsonl":
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    req = ReportRequest.from_dict(json.loads(line))
                    req.output_root = output_root
                    requests.append(req)
    else:
        raise ValueError(f"Unsupported file format: {path.suffix}")

    return requests
