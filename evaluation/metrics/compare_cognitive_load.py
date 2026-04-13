"""
Pairwise Cognitive Load Evaluator (Relative Advantage).

Compares two reports (Model vs Reference) within the same multimodal message
using positive scoring (1-5) per dimension, then computes relative advantage
score = model_score / (model_score + reference_score).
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

logger = logging.getLogger(__name__)


class CompareCognitiveLoadEvaluator(BaseEvaluator):
    """
    Pairwise cognitive load evaluator.

    Compares model report vs reference report on each CLEF dimension,
    computing a relative advantage score: a / (a + b), where
      a = model score (1-5), b = reference score (1-5).
    Final score is the mean relative advantage across all dimensions (0-1).
    """

    def __init__(
        self,
        model_name: str = "gpt-4o",
        temperature: float = 0.1,
        enabled_dimensions: Optional[List[str]] = None,
        model_report_path: Optional[str] = None,
        reference_report_path: Optional[str] = None,
        prompt_version: str = "pairwise_en",
        re_evaluate_dimensions: Optional[List[str]] = None,
    ):
        """
        Args:
            model_name: LLM model for evaluation (recommend gpt-4o or higher).
            temperature: Generation temperature (0.1 recommended for consistency).
            enabled_dimensions: Subset of dimension IDs to evaluate; None = all.
            model_report_path: File path for model report (resolves relative image paths).
            reference_report_path: File path for reference report.
            prompt_version: Prompt variant — currently only "pairwise_en" is supported.
            re_evaluate_dimensions: Dimensions to forcefully re-evaluate during resume.
        """
        self.model_name = model_name
        self.prompt_version = prompt_version
        self.re_evaluate_dimensions = re_evaluate_dimensions or []

        from ..prompts.clef_pairwise_en import (
            COGNITIVE_LOAD_DIMENSIONS,
            PAIRWISE_MULTIMODAL_EVALUATION_PROMPT_TEMPLATE,
            PAIRWISE_EVALUATION_TASK_SUFFIX,
        )

        self._prompt_template = PAIRWISE_MULTIMODAL_EVALUATION_PROMPT_TEMPLATE
        self._task_suffix = PAIRWISE_EVALUATION_TASK_SUFFIX
        self._all_dimensions = COGNITIVE_LOAD_DIMENSIONS

        if self._skip_temperature(model_name):
            self.temperature = None
        else:
            self.temperature = temperature

        self.model_report_path = model_report_path
        self.reference_report_path = reference_report_path

        if enabled_dimensions is None:
            self.dimensions = self._all_dimensions
        else:
            self.dimensions = [
                d for d in self._all_dimensions if d['id'] in enabled_dimensions
            ]
            if enabled_dimensions:
                logger.info("Only evaluating dimensions: %s", enabled_dimensions)

        if self.re_evaluate_dimensions:
            logger.info("Forcing re-evaluation for dimensions: %s", self.re_evaluate_dimensions)

        if not self.dimensions:
            raise ValueError("At least one evaluation dimension must be enabled")

    @staticmethod
    def _skip_temperature(model: str) -> bool:
        return "gpt-5" in model.lower()

    @property
    def name(self) -> str:
        return "compare_cognitive_load"

    async def evaluate(
        self,
        ground_truth: Dict,
        model_output: Dict,
    ) -> EvaluationResult:
        """
        Run pairwise cognitive load evaluation.

        Args:
            ground_truth: Reference report (e.g. human or baseline).
            model_output: Model-generated report to evaluate.

        Returns:
            EvaluationResult with score in [0, 1] (relative advantage mean).
        """
        if not ground_truth or (isinstance(ground_truth, dict) and not ground_truth):
            return EvaluationResult(
                metric_name=self.name, score=0.0,
                details={'error': 'Missing reference — pairwise eval requires both reports'},
            )

        model_report = self._extract_report_content(model_output)
        ref_report = self._extract_report_content(ground_truth)

        if not ref_report or len(ref_report) < 100:
            return EvaluationResult(
                metric_name=self.name, score=0.0,
                details={'error': 'Reference report empty or < 100 chars'},
            )

        if not model_report or len(model_report) < 100:
            return EvaluationResult(
                metric_name=self.name, score=0.0,
                details={'error': 'Model report empty or < 100 chars'},
            )

        query = model_output.get('query') or ground_truth.get('query')
        if not query:
            query = model_output.get('topic') or ground_truth.get('topic')

        logger.info(
            "Pairwise eval — model report: %d chars, reference: %d chars",
            len(model_report), len(ref_report),
        )
        model_images = self._extract_images_from_markdown(model_report)
        ref_images = self._extract_images_from_markdown(ref_report)
        logger.info(
            "Pairwise eval — model images: %d, reference images: %d",
            len(model_images), len(ref_images),
        )
        if query:
            logger.info("Query/Topic: %s", query[:100])

        existing_result = getattr(self, '_existing_result', None)
        re_eval_dims = self.re_evaluate_dimensions

        if re_eval_dims and existing_result:
            dimensions_to_eval = [d for d in self.dimensions if d['id'] in re_eval_dims]
        else:
            dimensions_to_eval = self.dimensions

        logger.info("Evaluating %d dimensions concurrently…", len(dimensions_to_eval))

        tasks = [
            self._evaluate_pairwise_dimension(
                model_report=model_report,
                ref_report=ref_report,
                dimension=dimension,
                query=query,
            )
            for dimension in dimensions_to_eval
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        per_dimension: Dict[str, Dict] = {}
        if re_eval_dims and existing_result:
            existing_per_dim = existing_result.get('details', {}).get('per_dimension', {})
            for dim_id, dim_data in existing_per_dim.items():
                if dim_id not in re_eval_dims:
                    per_dimension[dim_id] = dim_data

        for dimension, result in zip(dimensions_to_eval, results):
            dim_id = dimension['id']
            dim_name = dimension['name']

            if isinstance(result, Exception):
                logger.error("Dimension %s failed: %s", dim_name, result)
                per_dimension[dim_id] = {
                    'dimension_name': dim_name,
                    'model_score': 0, 'reference_score': 0,
                    'relative_score': None, 'error': str(result),
                }
                continue

            model_score = result.get('model_score', 0)
            ref_score = result.get('reference_score', 0)
            relative = None
            if isinstance(model_score, (int, float)) and isinstance(ref_score, (int, float)) and (model_score + ref_score) > 0:
                relative = model_score / (model_score + ref_score)

            per_dimension[dim_id] = {
                'dimension_name': dim_name,
                'model_score': model_score,
                'reference_score': ref_score,
                'relative_score': round(relative, 4) if relative is not None else None,
                'reasoning': result.get('reasoning', ''),
                'evidence_model': result.get('evidence_model', []),
                'evidence_reference': result.get('evidence_reference', []),
                'suggestions_model': result.get('suggestions_model', []),
                'suggestions_reference': result.get('suggestions_reference', []),
            }

        relative_scores: List[float] = []
        model_scores: List[float] = []
        ref_scores: List[float] = []

        for dim_data in per_dimension.values():
            if dim_data.get('relative_score') is not None:
                relative_scores.append(dim_data['relative_score'])
            if isinstance(dim_data.get('model_score'), (int, float)) and dim_data['model_score'] > 0:
                model_scores.append(dim_data['model_score'])
            if isinstance(dim_data.get('reference_score'), (int, float)) and dim_data['reference_score'] > 0:
                ref_scores.append(dim_data['reference_score'])

        overall_relative = sum(relative_scores) / len(relative_scores) if relative_scores else 0.0
        model_avg = sum(model_scores) / len(model_scores) if model_scores else 0.0
        ref_avg = sum(ref_scores) / len(ref_scores) if ref_scores else 0.0

        if hasattr(self, '_existing_result'):
            delattr(self, '_existing_result')

        return EvaluationResult(
            metric_name=self.name,
            score=round(overall_relative, 4),
            details={
                'per_dimension': per_dimension,
                'model_average_score': round(model_avg, 2),
                'reference_average_score': round(ref_avg, 2),
                'relative_scores': {
                    'average': round(overall_relative, 4),
                    'dimension_count': len(relative_scores),
                },
            },
        )

    # ------------------------------------------------------------------
    # Report content extraction
    # ------------------------------------------------------------------

    def _extract_report_content(self, report: Dict) -> str:
        content = ""
        if 'content' in report and isinstance(report['content'], dict) and 'markdown' in report['content']:
            content = report['content']['markdown']
        elif 'markdown' in report:
            content = report['markdown']
        elif 'text' in report:
            content = report['text']
        elif 'content' in report and isinstance(report['content'], str):
            content = report['content']
        elif 'result' in report and isinstance(report['result'], str):
            content = report['result']
        return content

    # ------------------------------------------------------------------
    # Multimodal content construction
    # ------------------------------------------------------------------

    def _extract_images_from_markdown(self, markdown: str) -> List[Tuple[int, str, str]]:
        """Extract image references and their positions from markdown."""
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

    def _build_multimodal_content_for_pairwise(
        self, model_markdown: str, ref_markdown: str
    ) -> List[Dict]:
        """Build interleaved multimodal content for both reports."""
        content_parts = []

        content_parts.append({"type": "text", "text": "[Report A (Model Report)]\n"})
        content_parts.extend(
            self._build_multimodal_content_single(model_markdown, self.model_report_path)
        )

        content_parts.append({"type": "text", "text": "\n\n[Report B (Reference Report)]\n"})
        content_parts.extend(
            self._build_multimodal_content_single(ref_markdown, self.reference_report_path)
        )

        return content_parts

    def _build_multimodal_content_single(
        self, markdown: str, report_path: Optional[str] = None
    ) -> List[Dict]:
        """Build multimodal content list (text + base64 images) for one report."""
        images = self._extract_images_from_markdown(markdown)
        if not images:
            return [{"type": "text", "text": markdown}]

        content_parts = []
        last_position = 0
        sorted_images = sorted(images, key=lambda x: x[0])

        for position, alt_text, image_url in sorted_images:
            img_start = position
            img_end = markdown.find(')', img_start) + 1

            if img_start > last_position:
                text_before = markdown[last_position:img_start]
                if text_before.strip():
                    content_parts.append({"type": "text", "text": text_before})

            try:
                if image_url.startswith(('http://', 'https://')):
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    })
                else:
                    base_dir = Path(os.getcwd())
                    possible_paths = [Path(image_url), base_dir / image_url]
                    if report_path:
                        possible_paths.append(Path(report_path).parent / image_url)

                    image_found = False
                    for img_path in possible_paths:
                        if img_path.exists():
                            with open(img_path, "rb") as img_file:
                                b64 = base64.b64encode(img_file.read()).decode('utf-8')

                            mime_map = {'.png': 'image/png', '.gif': 'image/gif', '.webp': 'image/webp'}
                            mime_type = mime_map.get(img_path.suffix.lower(), 'image/jpeg')

                            content_parts.append({
                                "type": "image_url",
                                "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                            })
                            image_found = True
                            break

                    if not image_found:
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
    # LLM interaction (uses coggen AIClient)
    # ------------------------------------------------------------------

    async def _call_llm(
        self,
        prompt: str,
        model_markdown: str,
        ref_markdown: str,
        dimension_name: str,
    ) -> str:
        """Call LLM with multimodal pairwise message."""
        from coggen.tools.llm import AIClient

        multimodal_content = self._build_multimodal_content_for_pairwise(
            model_markdown, ref_markdown
        )
        task_suffix = self._task_suffix.format(dimension_name=dimension_name)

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

        client = AIClient(model=self.model_name)
        kwargs: Dict = {}
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature

        response = await client.generate_completion_async(
            messages=messages, model=self.model_name, **kwargs,
        )
        return response

    # ------------------------------------------------------------------
    # JSON parsing & validation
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

    async def _evaluate_pairwise_dimension(
        self,
        model_report: str,
        ref_report: str,
        dimension: Dict,
        query: Optional[str] = None,
    ) -> Dict:
        """Evaluate a single dimension via one LLM call."""
        dim_name = dimension['name']
        logger.info("  Evaluating dimension: %s", dim_name)

        query_section = ""
        if query:
            query_section = f"[User Query]\n{query}\n\n"

        prompt = self._prompt_template.format(
            query_section=query_section,
            rubric=dimension['rubric'],
        )

        max_retries = 2
        last_response = ""
        for attempt in range(max_retries):
            try:
                response = await self._call_llm(
                    prompt=prompt,
                    model_markdown=model_report,
                    ref_markdown=ref_report,
                    dimension_name=dim_name,
                )
                last_response = response
                result = self._parse_json_response(response)
                self._validate_pairwise_result(result, dim_name)
                logger.info(
                    "  Done: %s (model=%d, ref=%d)",
                    dim_name, result['model_score'], result['reference_score'],
                )
                return result
            except json.JSONDecodeError:
                if attempt == max_retries - 1:
                    raise ValueError(f"{dim_name}: LLM did not return valid JSON: {last_response[:200]}")
            except Exception:
                if attempt == max_retries - 1:
                    raise

        raise ValueError(f"{dim_name}: Pairwise evaluation failed after {max_retries} retries")

    @staticmethod
    def _validate_pairwise_result(result: Dict, dimension_name: str):
        required_fields = [
            'model_score', 'reference_score', 'reasoning',
            'evidence_model', 'evidence_reference',
            'suggestions_model', 'suggestions_reference',
        ]
        for field in required_fields:
            if field not in result:
                raise ValueError(f"{dimension_name}: Missing field '{field}'")

        if not isinstance(result['model_score'], (int, float)) or not (1 <= result['model_score'] <= 5):
            raise ValueError(f"{dimension_name}: model_score must be a number in [1,5], got {result['model_score']}")
        if not isinstance(result['reference_score'], (int, float)) or not (1 <= result['reference_score'] <= 5):
            raise ValueError(f"{dimension_name}: reference_score must be a number in [1,5], got {result['reference_score']}")
        if not isinstance(result['reasoning'], str) or len(result['reasoning']) < 80:
            raise ValueError(f"{dimension_name}: reasoning too short (min 80 chars)")
        for lf in ['evidence_model', 'evidence_reference', 'suggestions_model', 'suggestions_reference']:
            if not isinstance(result[lf], list):
                raise ValueError(f"{dimension_name}: {lf} must be a list")
