#!/usr/bin/env python3
"""
Direct LLM generation baseline.

Generates a report using a single LLM call without any multi-agent
pipeline. This serves as the most basic baseline for comparison.

Usage:
    python -m ablation.gen_report_once "What are the latest advances in quantum computing?"
"""

import os
import sys
import asyncio
import argparse
import logging
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv(override=True)

from coggen.tools.llm import AIClient
from coggen.config import WRITING_MODEL

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are a professional research report writer. 
Write a comprehensive, well-structured research report on the given topic.
The report should include:
1. A clear title
2. An executive summary
3. Well-organized sections with detailed content
4. Data and evidence where applicable
5. A conclusion section
6. References (if any sources are mentioned)

Format the report in Markdown."""


async def generate_direct(query: str, output_dir: str):
    """Generate a report with a single LLM call."""
    os.makedirs(output_dir, exist_ok=True)
    
    client = AIClient()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Write a comprehensive research report on: {query}"},
    ]

    logger.info("Generating report with direct LLM call...")
    response = await client.generate_completion_async(
        model=WRITING_MODEL,
        messages=messages,
    )

    output_path = os.path.join(output_dir, "report_final.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(response)

    logger.info("Report saved to: %s", output_path)
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Direct LLM Report Generation Baseline")
    parser.add_argument("query", help="Research query")
    parser.add_argument("--output", default="./output/baseline", help="Output directory")
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s]: %(message)s",
        datefmt="%H:%M:%S",
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(args.output, timestamp)
    asyncio.run(generate_direct(args.query, output_dir))


if __name__ == "__main__":
    main()
