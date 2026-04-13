"""
CogGen Evaluation Package — CLEF (Cognitive Load Evaluation Framework).

Provides multimodal report evaluation across five dimensions grounded in
Cognitive Load Theory and Mayer's CTML.

Components:
- Evaluator: Main orchestrator for batch JSONL evaluation with checkpoint/resume
- CompareCognitiveLoadEvaluator: Pairwise (model vs reference) evaluation
- CognitiveLoadEvaluator: Single-report atomized evaluation
- CitationAccuracyEvaluator: Citation URL accessibility and relevance evaluation
"""

from .evaluator import Evaluator
from .metrics.base import BaseEvaluator, EvaluationResult
from .metrics.cognitive_load import CognitiveLoadEvaluator
from .metrics.compare_cognitive_load import CompareCognitiveLoadEvaluator
from .metrics.citation_accuracy import CitationAccuracyEvaluator

__all__ = [
    "Evaluator",
    "BaseEvaluator",
    "EvaluationResult",
    "CognitiveLoadEvaluator",
    "CompareCognitiveLoadEvaluator",
    "CitationAccuracyEvaluator",
]

__version__ = "2.0.0"
