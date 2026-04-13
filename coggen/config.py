"""
Unified configuration for CogGen.

Model names, temperature, and other settings are centralized here.
Override any setting via environment variables.
"""

import os
from dotenv import load_dotenv

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# Model assignments – override via env vars
#   REASONING:    planning, revision, cognitive detection, relevance judgment
#   WRITING:      long-form section content generation
#   HIGH_CONTEXT: ADK default LLM, query generation from gaps
#   MINI:         fact extraction, information aggregation (lightweight)
#   CODE:         ECharts / visualization code generation
#   MEDIUM/HTML:  reserved for future use
# ---------------------------------------------------------------------------
HIGH_CONTEXT_MODEL = os.getenv("COGGEN_HIGH_CONTEXT_MODEL", "gpt-4.1")
WRITING_MODEL = os.getenv("COGGEN_WRITING_MODEL", "gpt-4.1")
MINI_MODEL = os.getenv("COGGEN_MINI_MODEL", "gpt-4.1")
REASONING_MODEL = os.getenv("COGGEN_REASONING_MODEL", "gpt-4.1")
CODE_MODEL = os.getenv("COGGEN_CODE_MODEL", "gpt-4.1")

TEMPERATURE = float(os.getenv("COGGEN_TEMPERATURE", "0.5"))

# ---------------------------------------------------------------------------
# Prompt language: "en" (with charts) | "en_no_image" (text-only ablation)
# ---------------------------------------------------------------------------
PROMPT_LANG = os.getenv("PROMPT_LANG", "en")

# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# "full" = extract raw page content via Tavily Extract (slower, more thorough)
# "snippet" = use search result snippets only (faster, lower cost)
SEARCH_MODE = os.getenv("COGGEN_SEARCH_MODE", "snippet")

# ---------------------------------------------------------------------------
# Chart rendering
# ---------------------------------------------------------------------------
ECHARTS_VALIDATION = os.getenv("ECHARTS_VALIDATION", "simple")
ECHARTS_DATA_VERIFY = os.getenv("ECHARTS_DATA_VERIFY", "false").lower() == "true"

# ---------------------------------------------------------------------------
# LiteLLM global settings – retry & timeout
# ---------------------------------------------------------------------------
import litellm

litellm.num_retries = 3
litellm.request_timeout = 300  # 5 minutes
litellm.retry_policy = litellm.RetryPolicy(
    BadRequestErrorRetries=2,
    TimeoutErrorRetries=3,
    RateLimitErrorRetries=3,
    ContentPolicyViolationErrorRetries=0,
    InternalServerErrorRetries=3,
)
