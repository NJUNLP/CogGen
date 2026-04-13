#!/usr/bin/env python3
"""
CLEF Evaluation CLI — Cognitive Load Evaluation Framework.

Supports three evaluation modes:

1. **pairwise**: Compare model reports against reference reports on 5 CLEF
   dimensions using LLM-as-a-Judge (default).
2. **single**: Evaluate individual reports on 5 CLEF dimensions.
3. **citation**: Evaluate citation accuracy (URL accessibility + relevance).
4. **statistics**: Collect report statistics (char/word/image counts).

Usage examples:

    # Pairwise CLEF evaluation (JSONL inputs)
    python -m evaluation.evaluate pairwise \\
        --model-output model_reports.jsonl \\
        --ground-truth reference_reports.jsonl \\
        --output results.json

    # Single-report evaluation (one markdown file)
    python -m evaluation.evaluate single --report output/xxx/report_final.md

    # Citation accuracy evaluation
    python -m evaluation.evaluate citation \\
        --model-output model_reports.jsonl \\
        --output citation_results.json

    # Report statistics
    python -m evaluation.evaluate statistics --input reports.jsonl
"""

import os
import sys
import json
import asyncio
import argparse
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv(override=True)

logger = logging.getLogger(__name__)


def cmd_pairwise(args):
    """Run pairwise (comparative) CLEF evaluation."""
    from evaluation.evaluator import Evaluator
    from evaluation.metrics.compare_cognitive_load import CompareCognitiveLoadEvaluator

    evaluators = [
        CompareCognitiveLoadEvaluator(
            model_name=args.eval_model or "gpt-4o",
            temperature=args.temperature,
        ),
    ]

    orchestrator = Evaluator(
        evaluators=evaluators,
        force_reeval=args.force,
    )

    result = asyncio.run(orchestrator.evaluate(
        ground_truth_path=args.ground_truth,
        model_output_path=args.model_output,
        output_path=args.output,
        verbose=True,
    ))

    if not args.output:
        print(json.dumps(result.get('overall_scores', {}), indent=2, ensure_ascii=False))


def cmd_single(args):
    """Run single-report CLEF evaluation."""
    from coggen.tools.llm import AIClient
    from evaluation.metrics.cognitive_load import CognitiveLoadEvaluator

    report_path = args.report
    # Auto-detect: if --model-output points to a .md file, treat it as --report
    if not report_path and args.model_output and args.model_output.endswith(".md"):
        report_path = args.model_output

    if report_path:
        content = Path(report_path).read_text(encoding="utf-8")
        evaluator = CognitiveLoadEvaluator(
            model_name=args.eval_model or "gpt-4o",
            temperature=args.temperature,
            report_path=report_path,
        )
        model_output = {"markdown": content}
        if args.query:
            model_output["query"] = args.query
        result = asyncio.run(evaluator.evaluate({}, model_output))
        out = result.model_dump()
        output_path = args.output or str(Path(report_path).parent / "eval_result.json")
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        print(f"Saved to {output_path}")
    elif args.model_output:
        from evaluation.evaluator import Evaluator

        evaluators = [
            CognitiveLoadEvaluator(
                model_name=args.eval_model or "gpt-4o",
                temperature=args.temperature,
            ),
        ]
        orchestrator = Evaluator(evaluators=evaluators, force_reeval=args.force)
        result = asyncio.run(orchestrator.evaluate(
            ground_truth_path=args.ground_truth or "",
            model_output_path=args.model_output,
            output_path=args.output,
            verbose=True,
        ))
        if not args.output:
            print(json.dumps(result.get('overall_scores', {}), indent=2, ensure_ascii=False))
    else:
        print("Error: --report or --model-output is required for single mode", file=sys.stderr)
        sys.exit(1)


def cmd_citation(args):
    """Run citation accuracy evaluation."""
    from evaluation.evaluator import Evaluator
    from evaluation.metrics.citation_accuracy import CitationAccuracyEvaluator
    from evaluation.metrics.citation_extractors import get_citation_extractor

    extractor = get_citation_extractor(args.citation_format)
    evaluators = [
        CitationAccuracyEvaluator(
            extractor=extractor,
            model_name=args.eval_model or "gpt-4o",
            temperature=args.temperature,
            retry_failed_urls=args.retry_failed,
            cache_dir=args.cache_dir,
        ),
    ]

    orchestrator = Evaluator(evaluators=evaluators, force_reeval=args.force)
    result = asyncio.run(orchestrator.evaluate(
        ground_truth_path=args.ground_truth or "",
        model_output_path=args.model_output,
        output_path=args.output,
        verbose=True,
    ))

    if not args.output:
        print(json.dumps(result.get('overall_scores', {}), indent=2, ensure_ascii=False))


def cmd_statistics(args):
    """Collect report statistics."""
    from evaluation.scripts.report_statistics import load_jsonl_reports, compute_statistics

    reports = load_jsonl_reports(args.input)
    print(f"Loaded {len(reports)} reports")

    stats = compute_statistics(reports)
    print(f"\nStatistics ({stats['num_reports']} reports):")
    for key in ['chars', 'words', 'images']:
        s = stats[key]
        print(f"  {key}: mean={s['mean']:.0f}, min={s['min']}, max={s['max']}, total={s['total']}")

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, 'w') as f:
            json.dump(stats, f, indent=2)
        print(f"\nSaved to {args.output}")


def main():
    parser = argparse.ArgumentParser(
        description="CLEF Evaluation CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    subparsers = parser.add_subparsers(dest="command", help="Evaluation mode")

    # --- pairwise ---
    p_pw = subparsers.add_parser("pairwise", help="Pairwise CLEF evaluation (model vs reference)")
    p_pw.add_argument("--model-output", required=True, help="Model output JSONL")
    p_pw.add_argument("--ground-truth", required=True, help="Reference reports JSONL")
    p_pw.add_argument("--output", "-o", help="Output JSON path")
    p_pw.add_argument("--eval-model", default=None, help="LLM model for evaluation")
    p_pw.add_argument("--temperature", type=float, default=0.1)
    p_pw.add_argument("--force", action="store_true", help="Force re-evaluation (ignore checkpoints)")
    p_pw.set_defaults(func=cmd_pairwise)

    # --- single ---
    p_sg = subparsers.add_parser("single", help="Single-report CLEF evaluation")
    p_sg.add_argument("--report", help="Path to a single .md report file")
    p_sg.add_argument("--query", help="User query for the report")
    p_sg.add_argument("--model-output", help="Model output JSONL (batch mode)")
    p_sg.add_argument("--ground-truth", default="", help="Ground truth JSONL (optional)")
    p_sg.add_argument("--output", "-o", help="Output JSON path")
    p_sg.add_argument("--eval-model", default=None, help="LLM model for evaluation")
    p_sg.add_argument("--temperature", type=float, default=0.1)
    p_sg.add_argument("--force", action="store_true")
    p_sg.set_defaults(func=cmd_single)

    # --- citation ---
    p_ci = subparsers.add_parser("citation", help="Citation accuracy evaluation")
    p_ci.add_argument("--model-output", required=True, help="Model output JSONL")
    p_ci.add_argument("--ground-truth", default="", help="Ground truth JSONL (optional)")
    p_ci.add_argument("--output", "-o", help="Output JSON path")
    p_ci.add_argument("--eval-model", default=None, help="LLM model for evaluation")
    p_ci.add_argument("--temperature", type=float, default=0.1)
    p_ci.add_argument("--citation-format", default="coggen",
                       choices=["coggen", "mmdr", "gemini"],
                       help="Citation format in reports")
    p_ci.add_argument("--retry-failed", action="store_true", help="Retry previously failed URLs")
    p_ci.add_argument("--cache-dir", default=".cache/citations", help="URL content cache directory")
    p_ci.add_argument("--force", action="store_true")
    p_ci.set_defaults(func=cmd_citation)

    # --- statistics ---
    p_st = subparsers.add_parser("statistics", help="Collect report statistics")
    p_st.add_argument("--input", required=True, help="Input JSONL report file")
    p_st.add_argument("--output", "-o", help="Output JSON file")
    p_st.set_defaults(func=cmd_statistics)

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s]: %(message)s",
        datefmt="%H:%M:%S",
    )

    if not args.command:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()
