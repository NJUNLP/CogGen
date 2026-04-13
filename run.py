#!/usr/bin/env python3
"""
CogGen - Cognitively Inspired Recursive Framework for Deep Research Report Generation

Usage:
    # Standard mode (full CogGen pipeline)
    python run.py "What are the latest advances in quantum computing?"

    # Simple mode (w/o Macro-Cognitive Loop)
    python run.py "Quantum computing advances" --mode simple

    # No-Revise mode (w/o Micro-Cognitive Cycle)
    python run.py "Quantum computing advances" --mode no_revise

    # With custom output directory and title
    python run.py "AI in healthcare" --title "AI Healthcare Report" --output ./my_reports

    # Batch mode from file
    python run.py --batch queries.jsonl --output ./batch_output
"""

import os
import sys
import asyncio
import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(override=True)

from coggen.types import ReportRequest, load_requests_from_file
from coggen.pipeline.runner import generate_report


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


async def run_single(request: ReportRequest):
    """Run a single report generation."""
    logging.info("Starting report generation: %s", request.query[:80])
    result = await generate_report(request)

    if result.success:
        logging.info("Report generated successfully!")
        logging.info("Output: %s", result.output_dir)
    else:
        logging.error("Report generation failed: %s", result.error_message)
        sys.exit(1)

    return result


async def run_batch(requests: list[ReportRequest]):
    """Run multiple report generations sequentially."""
    results = []
    for i, req in enumerate(requests, 1):
        logging.info("=== Report %d/%d ===", i, len(requests))
        result = await run_single(req)
        results.append(result)
    
    success = sum(1 for r in results if r.success)
    logging.info("Batch complete: %d/%d succeeded", success, len(results))
    return results


def main():
    parser = argparse.ArgumentParser(
        description="CogGen: Deep Research Report Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("query", nargs="?", default=None, help="Research query")
    parser.add_argument("--title", default=None, help="Report title (optional)")
    parser.add_argument("--output", default="./output/reports", help="Output root directory")
    parser.add_argument(
        "--mode",
        choices=["standard", "simple", "no_revise"],
        default="standard",
        help="Generation mode / ablation setting",
    )
    parser.add_argument("--max-llm-calls", type=int, default=1000, help="Max LLM API calls")
    parser.add_argument("--batch", default=None, help="Batch input file (.txt/.json/.jsonl)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    args = parser.parse_args()
    setup_logging(args.verbose)

    if args.batch:
        requests = load_requests_from_file(args.batch, output_root=args.output)
        for req in requests:
            req.disable_plan_modifications = (args.mode == "simple")
            req.use_no_revise_mode = (args.mode == "no_revise")
            req.max_llm_calls = args.max_llm_calls
        asyncio.run(run_batch(requests))
    elif args.query:
        req = ReportRequest(
            query=args.query,
            title=args.title,
            output_root=args.output,
            max_llm_calls=args.max_llm_calls,
            disable_plan_modifications=(args.mode == "simple"),
            use_no_revise_mode=(args.mode == "no_revise"),
        )
        asyncio.run(run_single(req))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
