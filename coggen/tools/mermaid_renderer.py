"""
Mermaid diagram validation and rendering utilities.

Playwright is optional - if not available, validation is skipped gracefully.
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

try:
    PLAYWRIGHT_AVAILABLE = True
    from playwright.async_api import async_playwright
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


_MERMAID_HTML_TEMPLATE = """<!DOCTYPE html>
<html><head>
<script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad:true, securityLevel:'loose'}});</script>
</head><body>
<div class="mermaid">{code}</div>
</body></html>"""


def validate_mermaid_syntax(mermaid_code: str) -> tuple[bool, str]:
    """Basic syntax validation (regex-based, no browser needed)."""
    if not mermaid_code or not mermaid_code.strip():
        return False, "Empty mermaid code"

    code = mermaid_code.strip()
    valid_starts = (
        "graph ", "flowchart ", "sequenceDiagram", "classDiagram",
        "stateDiagram", "erDiagram", "gantt", "pie", "journey",
        "gitGraph", "mindmap", "timeline", "sankey", "xychart",
        "block-beta", "packet-beta", "architecture-beta",
    )
    first_line = code.split("\n")[0].strip()
    if not any(first_line.startswith(s) for s in valid_starts):
        return False, f"Unknown diagram type: {first_line}"

    return True, "OK"


async def check_mermaid_code_async(
    mermaid_code: str,
    diagram_name: str = "Mermaid Diagram",
    timeout: int = 5000,
) -> Optional[str]:
    """
    Validate Mermaid code via headless browser. Returns error string or None.

    If Playwright is not installed, returns empty string (skip validation).
    """
    if not PLAYWRIGHT_AVAILABLE:
        logger.debug("Playwright not available, skipping mermaid validation")
        return ""

    if not mermaid_code or not mermaid_code.strip():
        return "Mermaid code is empty"

    try:
        escaped = mermaid_code.replace("\\", "\\\\").replace("`", "\\`")
        html = _MERMAID_HTML_TEMPLATE.format(code=escaped)

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()

            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            await page.set_content(html, wait_until="networkidle", timeout=timeout)
            await page.wait_for_timeout(1000)

            svg = await page.query_selector("svg")
            has_error = await page.query_selector(".error-icon, .error-text, [id*='error']")

            await browser.close()

            if has_error or not svg:
                detail = "; ".join(errors[:3]) if errors else "Render failed"
                return f"Mermaid render error for {diagram_name}: {detail}"

            return None

    except Exception as e:
        logger.warning("Mermaid check failed: %s", e)
        return f"Mermaid validation error: {e}"
