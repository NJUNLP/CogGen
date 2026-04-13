"""
Markdown image processor for CogGen reports.

Finds <IMAGE>chart_name</IMAGE> tags in markdown, matches them against
the image_data dict produced by VisualRenderAgent, and renders each
chart to a standalone HTML file (always) and optionally to a PNG bitmap
(when Playwright is installed).

Public API
----------
process_markdown_with_images_async(...)  – main entry point
get_image_extension(data)               – detect PNG / SVG from raw bytes
"""

import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional heavy deps – degrade gracefully
# ---------------------------------------------------------------------------
try:
    from playwright.async_api import async_playwright

    _PLAYWRIGHT_OK = True
except ImportError:
    _PLAYWRIGHT_OK = False

# ---------------------------------------------------------------------------
# HTML templates
# ---------------------------------------------------------------------------
_ECHARTS_HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
  body {{ margin:0; background:#fff; }}
  #chart {{ width:{width}px; height:{height}px; }}
</style>
</head>
<body>
<div id="chart"></div>
<script>
  var chart = echarts.init(document.getElementById('chart'));
  var option = {option_json};
  chart.setOption(option);
</script>
</body>
</html>
"""

_MERMAID_HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad:true, securityLevel:'loose', theme:'default'}});</script>
<style>
  body {{ margin:0; padding:20px; background:#fff; display:flex; justify-content:center; }}
</style>
</head>
<body>
<pre class="mermaid">
{code}
</pre>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def safe_filename(name: str) -> str:
    """Sanitise a chart name into a filesystem-safe string."""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', '_', name)
    return name[:200]


def get_image_extension(data: bytes) -> str:
    """Return file extension (with dot) based on magic bytes."""
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if data[:4] == b'<svg' or data[:5] == b'<?xml':
        return '.svg'
    if data[:3] == b'GIF':
        return '.gif'
    if data[:2] in (b'\xff\xd8',):
        return '.jpg'
    return '.png'


def _build_echarts_html(
    title: str,
    option: dict,
    width: int = 900,
    height: int = 560,
) -> str:
    option_json = json.dumps(option, ensure_ascii=False, indent=2)
    return _ECHARTS_HTML.format(
        title=title,
        option_json=option_json,
        width=width,
        height=height,
    )


def _build_mermaid_html(title: str, code: str) -> str:
    escaped = code.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return _MERMAID_HTML.format(title=title, code=escaped)


# ---------------------------------------------------------------------------
# PNG rendering (Playwright)
# ---------------------------------------------------------------------------

async def _render_html_to_png(
    html: str,
    width: int = 900,
    height: int = 560,
    selector: str = "#chart",
    wait_ms: int = 2000,
) -> Optional[bytes]:
    """Render an HTML string to PNG using Playwright.  Returns None on failure."""
    if not _PLAYWRIGHT_OK:
        return None
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": width, "height": height})
            await page.set_content(html, wait_until="networkidle")
            await page.wait_for_timeout(wait_ms)
            elem = await page.query_selector(selector)
            if elem:
                png_bytes = await elem.screenshot(type="png")
            else:
                png_bytes = await page.screenshot(type="png", full_page=True)
            await browser.close()
            return png_bytes
    except Exception as exc:
        logger.warning("Playwright render failed: %s", exc)
        return None


async def _render_echarts_png(title: str, option: dict) -> Optional[bytes]:
    html = _build_echarts_html(title, option)
    return await _render_html_to_png(html, selector="#chart")


async def _render_mermaid_png(title: str, code: str) -> Optional[bytes]:
    html = _build_mermaid_html(title, code)
    return await _render_html_to_png(html, width=1200, height=800, selector=".mermaid svg, .mermaid", wait_ms=3000)


# ---------------------------------------------------------------------------
# Fallback: generate standalone HTML files only (no bitmap)
# ---------------------------------------------------------------------------

def _write_html_fallback(
    name: str,
    html: str,
    output_dir: str,
) -> None:
    """Write a self-contained HTML file into *output_dir*/images/."""
    images_dir = os.path.join(output_dir, "images")
    os.makedirs(images_dir, exist_ok=True)
    safe = safe_filename(name)
    path = os.path.join(images_dir, f"{safe}.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    logger.info("Wrote interactive chart: %s", path)


# ---------------------------------------------------------------------------
# Core: process one <IMAGE>…</IMAGE> tag
# ---------------------------------------------------------------------------

async def _process_one_image(
    chart_name: str,
    image_data: dict,
    output_dir: str,
) -> Optional[bytes]:
    """Try to render *chart_name* and return PNG bytes, or ``None``."""
    chart_code = image_data.get(chart_name)
    chart_type = image_data.get("image_type", {}).get(chart_name, "echarts")

    if chart_code is None:
        logger.warning("No chart data for '%s', skipping render", chart_name)
        return None

    images_dir = os.path.join(output_dir, "images")
    os.makedirs(images_dir, exist_ok=True)

    # Always write the interactive HTML as a fallback
    if chart_type == "mermaid":
        html = _build_mermaid_html(chart_name, chart_code)
    else:
        if isinstance(chart_code, str):
            try:
                chart_code = json.loads(chart_code)
            except json.JSONDecodeError:
                logger.warning("Cannot parse ECharts JSON for '%s'", chart_name)
                return None
        html = _build_echarts_html(chart_name, chart_code)

    _write_html_fallback(chart_name, html, output_dir)

    # Try PNG rendering
    if chart_type == "mermaid":
        png = await _render_mermaid_png(chart_name, chart_code)
    else:
        png = await _render_echarts_png(chart_name, chart_code)

    return png


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_IMAGE_TAG_RE = re.compile(r"<IMAGE>(.*?)</IMAGE>")


async def process_markdown_with_images_async(
    markdown_content: str,
    image_data: Dict[str, Any],
    used_chunks: Any = None,
    fix_references: bool = True,
    use_svg_for_mermaid: bool = False,
    with_title: bool = True,
    output_dir: str = "./output",
) -> Tuple[str, Dict[str, bytes]]:
    """
    Replace ``<IMAGE>chart_name</IMAGE>`` tags with rendered images.

    Parameters
    ----------
    markdown_content : str
        Markdown text containing ``<IMAGE>…</IMAGE>`` placeholders.
    image_data : dict
        Mapping produced by ``VisualRenderAgent``.  Keys are chart names,
        values are ECharts option dicts or Mermaid code strings.  Also
        contains ``image_type`` and ``reference_ids`` sub-dicts.
    used_chunks : ignored (kept for call-site compatibility).
    fix_references : ignored.
    use_svg_for_mermaid : ignored (PNG is always attempted first).
    with_title : ignored.

    Returns
    -------
    processed_md : str
        Markdown with ``<IMAGE>`` tags replaced by ``![…](images/…)`` links.
    images : dict[str, bytes]
        Mapping from chart name → PNG bytes for every successfully rendered
        chart.  Empty values are omitted.
    """
    tags: List[str] = _IMAGE_TAG_RE.findall(markdown_content)
    if not tags:
        return markdown_content, {}

    # Render all charts concurrently
    tasks = {name: _process_one_image(name, image_data, output_dir) for name in tags}
    results: Dict[str, Optional[bytes]] = {}
    for name, coro in tasks.items():
        results[name] = await coro

    images: Dict[str, bytes] = {}
    processed = markdown_content

    for name in tags:
        png = results.get(name)
        safe = safe_filename(name)

        if png:
            images[name] = png
            replacement = f"![{name}](images/{safe}.png)"
        else:
            replacement = f"![{name}](images/{safe}.html)"

        processed = processed.replace(f"<IMAGE>{name}</IMAGE>", replacement)

    return processed, images
