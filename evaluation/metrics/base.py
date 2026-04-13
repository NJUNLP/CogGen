"""
Base evaluator interface.
Defines the abstract evaluator contract and standardized result format.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any
from pydantic import BaseModel, Field


class EvaluationResult(BaseModel):
    """Standardized evaluation result format."""
    metric_name: str = Field(..., description="Name of the evaluation metric")
    score: float = Field(..., description="Primary score (typically 0-1)")
    details: Dict[str, Any] = Field(default_factory=dict, description="Detailed breakdown")

    class Config:
        json_schema_extra = {
            "example": {
                "metric_name": "compare_cognitive_load",
                "score": 0.52,
                "details": {
                    "per_dimension": {},
                    "model_average_score": 3.8,
                    "reference_average_score": 3.6,
                }
            }
        }


class BaseEvaluator(ABC):
    """Abstract base class for all evaluators."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this evaluator."""
        pass

    @abstractmethod
    async def evaluate(self, ground_truth: Dict, model_output: Dict) -> EvaluationResult:
        """
        Evaluate model output against ground truth.

        Args:
            ground_truth: Reference data (parsed from JSONL).
            model_output: Model output data (parsed from JSONL).

        Returns:
            Evaluation result object.
        """
        pass
