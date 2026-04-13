"""
CogGen Pipeline module.

Provides three report generation modes:
  - Standard: Full CogGen pipeline (Macro + Micro cognitive loops)
  - Simple:   w/o Macro-Cognitive Loop (disable_plan_modifications=True)
  - No-Revise: w/o Micro-Cognitive Cycle (use_no_revise_mode=True)
"""

from coggen.pipeline.runner import generate_report

__all__ = ["generate_report"]
