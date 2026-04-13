#!/usr/bin/env python3
"""
Run ablation experiments for CogGen.

This script runs the same query set under different ablation settings
to compare the contribution of each architectural component:

  - Standard:   Full CogGen pipeline (Macro + Micro cognitive loops)
  - Simple:     w/o Macro-Cognitive Loop (disable_plan_modifications)
  - No-Revise:  w/o Micro-Cognitive Cycle (use_no_revise_mode)

Usage:
    python -m ablation.run_ablation --queries queries.jsonl
    python -m ablation.run_ablation --queries queries.jsonl --modes standard simple
"""

import os
import sys
import asyncio
import argparse
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv(override=True)

from coggen.types import ReportRequest, load_requests_from_file
from coggen.pipeline.runner import generate_report

MODES = {
    "standard": {"disable_plan_modifications": False, "use_no_revise_mode": False},
    "simple": {"disable_plan_modifications": True, "use_no_revise_mode": False},
    "no_revise": {"disable_plan_modifications": False, "use_no_revise_mode": True},
}

logger = logging.getLogger(__name__)


async def run_ablation(
    requests: list[ReportRequest],
    modes: list[str],
    output_root: str,
    max_llm_calls: int,
):
    results_summary = []

    for mode_name in modes:
        mode_flags = MODES[mode_name]
        mode_output = os.path.join(output_root, mode_name)
        os.makedirs(mode_output, exist_ok=True)

        logger.info("=" * 60)
        logger.info("Running ablation mode: %s", mode_name)
        logger.info("=" * 60)

        for i, base_req in enumerate(requests, 1):
            logger.info("[%s] Query %d/%d: %s", mode_name, i, len(requests), base_req.query[:80])

            req = ReportRequest(
                query=base_req.query,
                title=base_req.title,
                output_root=mode_output,
                max_llm_calls=max_llm_calls,
                disable_plan_modifications=mode_flags["disable_plan_modifications"],
                use_no_revise_mode=mode_flags["use_no_revise_mode"],
                use_full_search=base_req.use_full_search,
                session_id=base_req.session_id,
                file_path=base_req.file_path,
            )

            result = await generate_report(req)
            results_summary.append({
                "mode": mode_name,
                "query": req.query[:100],
                "success": result.success,
                "output_dir": result.output_dir,
                "error": result.error_message,
            })

            status = "OK" if result.success else f"FAILED: {result.error_message}"
            logger.info("[%s] Query %d result: %s", mode_name, i, status)

    # Print summary
    logger.info("\n" + "=" * 60)
    logger.info("ABLATION SUMMARY")
    logger.info("=" * 60)
    for r in results_summary:
        mark = "PASS" if r["success"] else "FAIL"
        logger.info("[%s] %s - %s", mark, r["mode"], r["query"])

    return results_summary


def main():
    parser = argparse.ArgumentParser(description="CogGen Ablation Experiments")
    parser.add_argument("--queries", required=True, help="Query file (.txt/.json/.jsonl)")
    parser.add_argument(
        "--modes",
        nargs="+",
        choices=list(MODES.keys()),
        default=list(MODES.keys()),
        help="Ablation modes to run",
    )
    parser.add_argument("--output", default="./output/ablation", help="Output root")
    parser.add_argument("--max-llm-calls", type=int, default=1000)
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    requests = load_requests_from_file(args.queries, output_root=args.output)
    asyncio.run(run_ablation(requests, args.modes, args.output, args.max_llm_calls))


if __name__ == "__main__":
    main()
