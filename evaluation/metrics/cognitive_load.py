"""
Single-report Cognitive Load Evaluator.

Evaluates one report at a time using atomized per-dimension LLM calls.
Each dimension is scored independently (1-5) and the final score is
the equal-weight average across all dimensions.
"""

import asyncio
import json
import re
import base64
import os
import logging
from typing import Dict, List, Optional, Tuple
from pathlib import Path

from .base import BaseEvaluator, EvaluationResult
from ..prompts.clef_single_en import (
    COGNITIVE_LOAD_DIMENSIONS,
    MULTIMODAL_EVALUATION_PROMPT_TEMPLATE,
    EVALUATION_TASK_SUFFIX,
)

logger = logging.getLogger(__name__)


class CognitiveLoadEvaluator(BaseEvaluator):
    """
    Single-report cognitive load evaluator (atomized design).

    Each dimension is evaluated independently via a separate LLM call.
    Supports multimodal input (text + base64-encoded images).
    """

    def __init__(
        self,
        model_name: str = "gpt-4o",
        temperature: float = 0.1,
        max_content_length: int = 3000,
        enabled_dimensions: Optional[List[str]] = None,
        report_path: Optional[str] = None,
    ):
        self.model_name = model_name

        if "gpt-5" in model_name.lower():
            self.temperature = None
        else:
            self.temperature = temperature

        self.max_content_length = max_content_length
        self.report_path = report_path

        if enabled_dimensions is None:
            self.dimensions = COGNITIVE_LOAD_DIMENSIONS
        else:
            self.dimensions = [
                d for d in COGNITIVE_LOAD_DIMENSIONS if d['id'] in enabled_dimensions
            ]

        if not self.dimensions:
            raise ValueError("At least one evaluation dimension must be enabled")

    @property
    def name(self) -> str:
        return "cognitive_load"

    async def evaluate(self, ground_truth: Dict, model_output: Dict) -> EvaluationResult:
        report_content = self._extract_report_content(model_output)
        if not report_content:
            return EvaluationResult(
                metric_name=self.name, score=0.0,
                details={'error': 'Report content is empty'},
            )

        query = model_output.get('query') or model_output.get('topic')

        logger.info("Report length: %d chars, evaluating %d dimensions concurrently",
                     len(report_content), len(self.dimensions))

        tasks = [
            self._evaluate_single_dimension(report_content, dim, query)
            for dim in self.dimensions
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        dimension_scores = {}
        for dimension, result in zip(self.dimensions, results):
            if isinstance(result, Exception):
                logger.error("%s evaluation failed: %s", dimension['name'], result)
                dimension_scores[dimension['id']] = {
                    'score': 0, 'reasoning': f"Failed: {result}",
                    'evidence': [], 'suggestions': [], 'error': str(result),
                }
            else:
                dimension_scores[dimension['id']] = result

        final_score = self._calculate_cognitive_efficiency(dimension_scores)
        category_scores = self._aggregate_by_category(dimension_scores)

        return EvaluationResult(
            metric_name=self.name,
            score=final_score,
            details={
                'dimensions': dimension_scores,
                'category_scores': category_scores,
                'cognitive_efficiency': final_score,
                'summary': self._generate_summary(dimension_scores, category_scores),
            },
        )

    # ------------------------------------------------------------------
    # Per-dimension evaluation
    # ------------------------------------------------------------------

    async def _evaluate_single_dimension(
        self, report_content: str, dimension: Dict, query: Optional[str] = None,
    ) -> Dict:
        logger.info("  Evaluating: %s", dimension['name'])

        query_section = f"[User Query]\n{query}\n\n" if query else ""
        prompt = MULTIMODAL_EVALUATION_PROMPT_TEMPLATE.format(
            query_section=query_section, rubric=dimension['rubric'],
        )

        max_retries = 2
        for attempt in range(max_retries):
            try:
                response = await self._call_llm(
                    prompt, markdown_content=report_content,
                    dimension_name=dimension['name'],
                )
                result = self._parse_json_response(response)
                self._validate_result(result, dimension['name'])
                logger.info("  Done: %s (score=%d)", dimension['name'], result['score'])
                return result
            except json.JSONDecodeError:
                if attempt == max_retries - 1:
                    raise ValueError(f"LLM did not return valid JSON: {response[:200]}")
            except Exception:
                if attempt == max_retries - 1:
                    raise

        raise ValueError("Evaluation failed after max retries")

    # ------------------------------------------------------------------
    # Multimodal content construction
    # ------------------------------------------------------------------

    def _extract_images_from_markdown(self, markdown: str) -> List[Tuple[int, str, str]]:
        pattern_with_ext = r'!\[([^\]]*)\]\((.+?\.(?:png|jpg|jpeg|gif|webp|svg))\)'
        pattern_without_ext = r'!\[([^\]]*)\]\((https?://[^\)]+)\)'

        matches = []
        for match in re.finditer(pattern_with_ext, markdown):
            matches.append((match.start(), match.group(1), match.group(2)))

        matched_positions = {m[0] for m in matches}
        for match in re.finditer(pattern_without_ext, markdown):
            if match.start() not in matched_positions:
                matches.append((match.start(), match.group(1), match.group(2)))
        return matches

    def _build_multimodal_content(self, markdown: str) -> List[Dict]:
        images = self._extract_images_from_markdown(markdown)
        if not images:
            return [{"type": "text", "text": markdown}]

        content_parts = []
        last_position = 0

        for position, alt_text, image_url in sorted(images, key=lambda x: x[0]):
            img_start = position
            img_end = markdown.find(')', img_start) + 1

            if img_start > last_position:
                text_before = markdown[last_position:img_start]
                if text_before.strip():
                    content_parts.append({"type": "text", "text": text_before})

            try:
                if image_url.startswith(('http://', 'https://')):
                    content_parts.append({
                        "type": "image_url", "image_url": {"url": image_url},
                    })
                else:
                    base_dir = Path(os.getcwd())
                    possible_paths = [Path(image_url), base_dir / image_url]
                    if self.report_path:
                        possible_paths.append(Path(self.report_path).parent / image_url)

                    found = False
                    for img_path in possible_paths:
                        if img_path.exists():
                            with open(img_path, "rb") as f:
                                b64 = base64.b64encode(f.read()).decode('utf-8')
                            mime_map = {'.png': 'image/png', '.gif': 'image/gif', '.webp': 'image/webp'}
                            mime = mime_map.get(img_path.suffix.lower(), 'image/jpeg')
                            content_parts.append({
                                "type": "image_url",
                                "image_url": {"url": f"data:{mime};base64,{b64}"},
                            })
                            found = True
                            break

                    if not found:
                        desc = f"[Figure: {alt_text}]" if alt_text else "[Figure]"
                        content_parts.append({"type": "text", "text": desc})
            except Exception:
                desc = f"[Figure: {alt_text}]" if alt_text else "[Figure]"
                content_parts.append({"type": "text", "text": desc})

            last_position = img_end

        if last_position < len(markdown):
            text_after = markdown[last_position:]
            if text_after.strip():
                content_parts.append({"type": "text", "text": text_after})

        return content_parts

    # ------------------------------------------------------------------
    # LLM call (coggen AIClient)
    # ------------------------------------------------------------------

    async def _call_llm(
        self, prompt: str, markdown_content: str = None, dimension_name: str = None,
    ) -> str:
        from coggen.tools.llm import AIClient

        if markdown_content:
            multimodal_content = self._build_multimodal_content(markdown_content)
            task_suffix = ""
            if dimension_name:
                task_suffix = EVALUATION_TASK_SUFFIX.format(dimension_name=dimension_name)

            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt}
                    ] + multimodal_content + [
                        {"type": "text", "text": task_suffix}
                    ],
                }
            ]
        else:
            messages = [{"role": "user", "content": prompt}]

        client = AIClient(model=self.model_name)
        kwargs: Dict = {}
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature

        return await client.generate_completion_async(
            messages=messages, model=self.model_name, **kwargs,
        )

    # ------------------------------------------------------------------
    # Parsing & validation
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_json_response(response: str) -> Dict:
        response = response.strip()
        if response.startswith('```json'):
            response = response[7:]
        elif response.startswith('```'):
            response = response[3:]
        if response.endswith('```'):
            response = response[:-3]
        return json.loads(response.strip())

    @staticmethod
    def _validate_result(result: Dict, dimension_name: str):
        for field in ['score', 'reasoning', 'evidence', 'suggestions']:
            if field not in result:
                raise ValueError(f"{dimension_name}: Missing field '{field}'")
        if not isinstance(result['score'], (int, float)) or not (1 <= result['score'] <= 5):
            raise ValueError(f"{dimension_name}: score must be a number in [1,5], got {result['score']}")
        if not isinstance(result['reasoning'], str) or len(result['reasoning']) < 50:
            raise ValueError(f"{dimension_name}: reasoning too short (min 50 chars)")
        if not isinstance(result['evidence'], list):
            raise ValueError(f"{dimension_name}: evidence must be a list")

    # ------------------------------------------------------------------
    # Content extraction & aggregation
    # ------------------------------------------------------------------

    def _extract_report_content(self, report: Dict) -> str:
        if 'content' in report and isinstance(report['content'], dict) and 'markdown' in report['content']:
            return report['content']['markdown']
        elif 'markdown' in report:
            return report['markdown']
        elif 'text' in report:
            return report['text']
        elif 'content' in report and isinstance(report['content'], str):
            return report['content']
        return ""

    def _calculate_cognitive_efficiency(self, dimension_scores: Dict) -> float:
        valid = [
            dimension_scores[d['id']].get('score', 0)
            for d in self.dimensions
            if d['id'] in dimension_scores and dimension_scores[d['id']].get('score', 0) > 0
        ]
        if not valid:
            return 0.0
        return round(max(1.0, min(5.0, sum(valid) / len(valid))), 2)

    def _aggregate_by_category(self, dimension_scores: Dict) -> Dict:
        category_names = {
            'intrinsic_load': 'Intrinsic Cognitive Load',
            'extraneous_load': 'Extraneous Cognitive Load',
            'germane_load': 'Germane Cognitive Load',
        }

        all_cats = set()
        for d in self.dimensions:
            all_cats.update(c.strip() for c in d['category'].split('+'))

        categories = {cat: {'scores': [], 'name': category_names.get(cat, cat)} for cat in all_cats}

        for d in self.dimensions:
            if d['id'] in dimension_scores:
                score = dimension_scores[d['id']].get('score', 0)
                for cat in (c.strip() for c in d['category'].split('+')):
                    if cat in categories:
                        categories[cat]['scores'].append(score)

        result = {}
        for cat, data in categories.items():
            avg = round(sum(data['scores']) / len(data['scores']), 2) if data['scores'] else 0
            result[cat] = {'name': data['name'], 'average': avg, 'scores': data['scores']}
        return result

    def _generate_summary(self, dimension_scores: Dict, category_scores: Dict) -> Dict:
        scored = [
            (did, data['score'])
            for did, data in dimension_scores.items() if 'error' not in data
        ]
        if not scored:
            return {'error': 'All dimensions failed'}

        scored.sort(key=lambda x: x[1])
        lowest_id = scored[0][0]
        highest_id = scored[-1][0]

        def dim_name(did):
            return next((d['name'] for d in self.dimensions if d['id'] == did), did)

        return {
            'total_dimensions': len(self.dimensions),
            'evaluated_dimensions': len(scored),
            'strengths': [{'dimension': dim_name(highest_id), 'dimension_id': highest_id, 'score': scored[-1][1]}],
            'weaknesses': [{'dimension': dim_name(lowest_id), 'dimension_id': lowest_id, 'score': scored[0][1]}],
            'category_ranking': [(cid, data['average']) for cid, data in category_scores.items()],
        }
