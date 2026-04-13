"""
Main evaluation orchestrator.

Loads JSONL report pairs, matches them by query/topic,
runs multiple evaluators concurrently per report, and aggregates results
with checkpoint/resume support.
"""

import asyncio
import json
import statistics
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

from .metrics.base import BaseEvaluator, EvaluationResult
from .metrics.citation_accuracy import CitationAccuracyEvaluator

logger = logging.getLogger(__name__)


class Evaluator:
    """
    Orchestrator that runs one or more evaluators across report pairs.

    Supports:
    - Checkpoint / resume via temporary JSON files
    - Per-report concurrent evaluation across all evaluators
    - Automatic aggregation of per-report scores
    """

    def __init__(
        self,
        evaluators: Optional[List[BaseEvaluator]] = None,
        max_concurrent_tasks: int = 10,
        force_reeval: bool = False,
    ):
        if evaluators is None:
            evaluators = [CitationAccuracyEvaluator()]
        self.evaluators = evaluators
        self.max_concurrent_tasks = max_concurrent_tasks
        self.force_reeval = force_reeval

        logger.info("Initialized evaluator with %d metrics:", len(self.evaluators))
        for e in self.evaluators:
            logger.info("  - %s", e.name)

    async def evaluate(
        self,
        ground_truth_path: str,
        model_output_path: str,
        output_path: Optional[str] = None,
        verbose: bool = True,
    ) -> Dict[str, Any]:
        """Run evaluation on paired JSONL files."""
        if verbose:
            print(f"\n{'='*60}\nStarting Evaluation\n{'='*60}")
            print(f"Ground truth: {ground_truth_path}")
            print(f"Model output: {model_output_path}")

        self.ground_truth_path = ground_truth_path
        self.model_output_path = model_output_path

        temp_path = self._get_temp_path(output_path)
        existing_results = None
        resumed_count = 0

        if not self.force_reeval:
            for candidate in [temp_path, output_path]:
                if candidate and Path(candidate).exists():
                    existing_results = self._load_json(candidate)
                    if existing_results:
                        resumed_count = len(existing_results.get('per_report_results', {}))
                        break

            if existing_results and verbose:
                print(f"\nResuming — loaded {resumed_count} previously evaluated reports")

        ground_truths = self._load_jsonl(ground_truth_path)
        model_outputs = self._load_jsonl(model_output_path)

        if verbose:
            print(f"\nGround-truth reports: {len(ground_truths)}")
            print(f"Model output reports: {len(model_outputs)}")

        gt_dict, mo_dict = {}, {}
        for item in ground_truths:
            ident = item.get('query', '') or item.get('topic', '')
            if ident and ident not in gt_dict:
                gt_dict[ident] = item
        for item in model_outputs:
            ident = item.get('query', '') or item.get('topic', '')
            if ident and ident not in mo_dict:
                mo_dict[ident] = item

        common_topics = sorted(set(gt_dict) & set(mo_dict))
        mo_only_topics = sorted(set(mo_dict) - set(gt_dict))

        if not common_topics and not mo_only_topics:
            if mo_dict:
                mo_only_topics = sorted(mo_dict)
            else:
                raise ValueError("No matching identifiers (query/topic) between ground truth and model output")

        all_topics = common_topics + mo_only_topics
        if verbose:
            print(f"Matched topics: {len(common_topics)}, model-only: {len(mo_only_topics)}")

        results_per_report = existing_results.get('per_report_results', {}) if existing_results else {}

        completed_topics = set()
        if existing_results:
            for topic in all_topics:
                if topic in results_per_report:
                    report_results = results_per_report[topic]
                    if all(
                        e.name in report_results
                        and not self._has_error_in_details(report_results[e.name].get('details', {}))
                        for e in self.evaluators
                    ):
                        completed_topics.add(topic)

        topics_to_eval = [t for t in all_topics if t not in completed_topics]

        if verbose:
            if completed_topics:
                print(f"\nSkipping {len(completed_topics)} already-completed reports")
            print(f"Reports to evaluate: {len(topics_to_eval)}")
            if topics_to_eval:
                total_tasks = len(topics_to_eval) * len(self.evaluators)
                print(f"Total tasks: {total_tasks} = {len(topics_to_eval)} reports x {len(self.evaluators)} evaluators\n")

        total = len(all_topics)
        done = len(completed_topics)

        for idx, topic in enumerate(topics_to_eval, 1):
            gt = gt_dict.get(topic, {})
            mo = mo_dict[topic]

            if verbose:
                print(f"  [{done + idx}/{total}] Evaluating: {topic[:100]}…")

            # Set report paths for evaluators that need them
            for ev in self.evaluators:
                if ev.name == "cognitive_load" and hasattr(ev, "report_path") and not ev.report_path:
                    ev.report_path = model_output_path
                if ev.name == "compare_cognitive_load":
                    if hasattr(ev, "model_report_path") and not ev.model_report_path:
                        ev.model_report_path = model_output_path
                    if hasattr(ev, "reference_report_path") and not ev.reference_report_path:
                        ev.reference_report_path = ground_truth_path
                    existing_eval = results_per_report.get(topic, {}).get(ev.name)
                    if existing_eval and getattr(ev, 're_evaluate_dimensions', []):
                        ev._existing_result = existing_eval

            report_results = await asyncio.gather(
                *[ev.evaluate(gt, mo) for ev in self.evaluators],
                return_exceptions=True,
            )

            if topic not in results_per_report:
                results_per_report[topic] = {}

            for ev, result in zip(self.evaluators, report_results):
                if isinstance(result, Exception):
                    results_per_report[topic][ev.name] = {
                        'metric_name': ev.name, 'score': 0.0, 'details': {'error': str(result)},
                    }
                    if verbose:
                        print(f"    x {ev.name} failed: {result}")
                else:
                    results_per_report[topic][ev.name] = result.model_dump()
                    if verbose:
                        print(f"    + {ev.name} done (score: {result.score:.4f})")

            if temp_path:
                self._save_json({
                    'metadata': {
                        'ground_truth_path': ground_truth_path,
                        'model_output_path': model_output_path,
                        'evaluation_time': datetime.now().isoformat(),
                        'num_reports': total, 'num_completed': done + idx,
                        'evaluators': [e.name for e in self.evaluators],
                    },
                    'per_report_results': results_per_report,
                }, temp_path)

        overall_scores = self._aggregate_scores(results_per_report)

        if verbose:
            print(f"\n{'='*60}\nOverall Scores\n{'='*60}")
            for name, stats in overall_scores.items():
                print(f"\n{name}: mean={stats['mean']:.4f}, median={stats['median']:.4f}, "
                      f"std={stats['std']:.4f}, n={stats['count']}")
                if 'dimensions' in stats:
                    for dim_id, ds in stats['dimensions'].items():
                        print(f"  {dim_id}: mean={ds['mean']:.4f}, std={ds['std']:.4f}")

        final_result = {
            'metadata': {
                'ground_truth_path': ground_truth_path,
                'model_output_path': model_output_path,
                'evaluation_time': datetime.now().isoformat(),
                'num_reports': len(all_topics),
                'num_reports_with_gt': len(common_topics),
                'num_reports_without_gt': len(mo_only_topics),
                'evaluators': [e.name for e in self.evaluators],
            },
            'overall_scores': overall_scores,
            'per_report_results': results_per_report,
        }

        if output_path:
            self._save_json(final_result, output_path)
            if verbose:
                print(f"\nResults saved to: {output_path}")
            if temp_path and Path(temp_path).exists():
                try:
                    Path(temp_path).unlink()
                except OSError:
                    pass

        return final_result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _has_error_in_details(self, details: Dict) -> bool:
        if not isinstance(details, dict):
            return False
        if 'error' in details:
            return True
        for v in details.values():
            if isinstance(v, dict) and self._has_error_in_details(v):
                return True
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, dict) and self._has_error_in_details(item):
                        return True
        return False

    @staticmethod
    def _load_jsonl(path: str) -> List[Dict]:
        if not path or not Path(path).exists():
            logger.warning("File does not exist: %s", path)
            return []
        data = []
        with open(path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError as e:
                    logger.warning("Line %d JSON parse error: %s", line_num, e)
        return data

    @staticmethod
    def _save_json(data: Dict, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    @staticmethod
    def _load_json(path: str) -> Optional[Dict]:
        if not path or not Path(path).exists():
            return None
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return None

    @staticmethod
    def _get_temp_path(output_path: str) -> Optional[str]:
        return str(Path(output_path).with_suffix('.tmp.json')) if output_path else None

    def _aggregate_scores(self, results_per_report: Dict) -> Dict:
        if not results_per_report:
            return {}

        evaluator_names = set()
        for report_results in results_per_report.values():
            evaluator_names.update(report_results.keys())

        aggregated = {}
        for eval_name in evaluator_names:
            scores = []
            dimension_scores_dict: Dict[str, List[float]] = {}

            for report_results in results_per_report.values():
                if eval_name not in report_results:
                    continue
                result = report_results[eval_name]
                score = result.get('score', 0)
                details = result.get('details', {})

                if score == 0.0 and 'error' in details:
                    continue
                if eval_name == 'citation_accuracy' and details.get('citation_count', 0) == 0:
                    continue

                scores.append(score)

                if eval_name in ('compare_cognitive_load', 'cognitive_load'):
                    per_dim_key = 'per_dimension' if eval_name == 'compare_cognitive_load' else 'dimensions'
                    per_dim = details.get(per_dim_key, {})
                    score_key = 'relative_score' if eval_name == 'compare_cognitive_load' else 'score'
                    for dim_id, dim_data in per_dim.items():
                        val = dim_data.get(score_key)
                        if val is not None and (isinstance(val, (int, float)) and val > 0):
                            dimension_scores_dict.setdefault(dim_id, []).append(val)

            if not scores:
                aggregated[eval_name] = {
                    'mean': 0.0, 'median': 0.0, 'std': 0.0,
                    'min': 0.0, 'max': 0.0, 'count': 0,
                }
                continue

            n = len(scores)
            agg = {
                'mean': round(sum(scores) / n, 4),
                'median': round(statistics.median(scores), 4),
                'std': round(statistics.stdev(scores), 4) if n > 1 else 0.0,
                'min': round(min(scores), 4),
                'max': round(max(scores), 4),
                'count': n,
            }

            if dimension_scores_dict:
                dim_stats = {}
                for dim_id, dim_scores in dimension_scores_dict.items():
                    nd = len(dim_scores)
                    dim_stats[dim_id] = {
                        'mean': round(sum(dim_scores) / nd, 4),
                        'median': round(statistics.median(dim_scores), 4),
                        'std': round(statistics.stdev(dim_scores), 4) if nd > 1 else 0.0,
                        'min': round(min(dim_scores), 4),
                        'max': round(max(dim_scores), 4),
                        'count': nd,
                    }
                agg['dimensions'] = dim_stats

            aggregated[eval_name] = agg

        return aggregated
