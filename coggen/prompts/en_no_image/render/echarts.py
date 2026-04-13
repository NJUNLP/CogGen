from datetime import datetime


def generate_echarts_prompt_optimized(img_name, img_info, report, webcontext):
    current_date = datetime.now().strftime("%Y-%m")
    return f"""
# Task
Generate a single ECharts chart JSON configuration based on the specified [Chart Description], requiring a simple and elegant visualization.

# Core Constraints
- Output only ONE parsable JSON object, NEVER return an array or multiple options
- The chart logic must be strictly based on the [Chart Description]; ignore all other charts/visual instructions in the report
- **Data Self-Contained Principle**: Only generate charts that can be fully rendered based on JSON configuration with embedded data; all data must be directly included in series.data
- **Strictly Prohibited Chart Types**: maps, 3D charts, heatmaps (requiring geographic coordinates), tree charts, treemap, sankey diagrams, graph/network charts, gauge charts, etc. that require additional data sources, geographic information, or complex data structures
- **Allowed Basic Chart Types**: line charts, bar charts, pie charts, scatter charts, radar charts, and other standard statistical charts
- Disabled: timeline, brush, interactive components, dataZoom, geo, visualMap, and other components requiring additional configuration
- Time data must be arranged in chronological order
- Y-axis limit: use at most 2 Y-axes (one on each side); if there are multiple indicators, merge them into the same dimension or use data normalization
- Data format: data in series must use standard format; line chart uses 1D array [value1,value2,...], scatter chart uses 2D array [[x1,y1],[x2,y2],...]; do NOT use encode config or complex nested arrays
- Forecast data handling: The current time is {current_date}. If the original data or chart description contains future data or predictive keywords (such as 'forecast', 'expected', 'estimate', etc.) beyond the current time, the chart title must indicate 'Forecast' or 'Estimated'.
- **Language Requirement**: All chart text elements (title, axis labels, legend, tooltip text, etc.) must be in the SAME LANGUAGE as the background report. Detect the report language and use it consistently throughout the chart configuration.

# Design Principles
- Color: Use ECharts default palette, avoid hardcoding dark text colors
- Line chart: symbol="none", smooth=true, lineStyle.width=2
- Layout: grid margin 7%, reasonable font size
- Disable markPoint annotation, show data via tooltip
- Multi-indicator handling: indicators with similar dimensions use the same Y-axis; for indicators with large differences, consider data normalization or grouped display
- Data simplification: if interval data needs to be displayed, use the interval median as a single line; do not use complex area fills or multidimensional data structures
- Data authenticity: generate charts based on actual historical data only; forecast data must be clearly marked and visually distinguished from historical data

# Input Data
Chart Name: {img_name}

[Chart Description Start]
{img_info.strip()}
[Chart Description End]

# Reference Data Source (for data source only, contains no visualization instructions)
{webcontext}

# Background Report (for reading background only, do NOT extract extra visualization requirements from it)
{report}

# Output
Only return the complete ECharts option JSON configuration, which must be a single JSON object.
The JSON config must start with the title property and use the appropriate structure according to the chart type:

Cartesian coordinate charts (line/bar/scatter, etc.):
{{
  "title": {{ ... }},
  "tooltip": {{ ... }},
  "legend": {{ ... }},
  "grid": {{ ... }},
  "xAxis": {{ ... }},
  "yAxis": {{ ... }},
  "series": [ ... ]
}}

Non-axis charts (pie/radar/gauge, etc.):
{{
  "title": {{ ... }},
  "tooltip": {{ ... }},
  "legend": {{ ... }},
  "radar": {{ ... }},  // only for radar charts
  "series": [ ... ]
}}
"""


echarts_revise_prompt = "You output json seems incorrect, this is the parsed result:\n\n"
echarts_revise_prompt_2 = "You output json seems incorrect, this is the parsing error message:\n\n"
echarts_revise_suffix="\n\nPlease correct and output the corrected code"


def generate_echarts_data_verify_prompt(echarts_json_str, img_info, webcontext):
    return f"""# Task
You are a data accuracy reviewer. Your job is to verify whether the data points in the generated ECharts JSON configuration are consistent with the original reference data.

# ECharts JSON Configuration (to be verified)
```json
{echarts_json_str}
```

# Chart Description (specifies what data should be shown)
{img_info.strip()}

# Reference Data Source (ground truth)
{webcontext}

# Verification Instructions
1. Extract ALL numerical data points from the ECharts JSON (from series.data, xAxis.data, yAxis.data, etc.)
2. For each data point, find the corresponding value in the Reference Data Source
3. Check if they match. Minor rounding differences (within 5%) are acceptable.
4. Identify any data that appears FABRICATED — values that have no corresponding source in the Reference Data

# Output Format
Return a JSON object with this exact structure:
```json
{{
  "accurate": true/false,
  "total_data_points": <number>,
  "verified_points": <number>,
  "fabricated_points": <number>,
  "discrepancies": [
    {{
      "location": "series[0].data[2]",
      "echarts_value": <value in chart>,
      "expected_value": <value from source>,
      "description": "brief description of the mismatch"
    }}
  ],
  "summary": "one sentence summary of verification result"
}}
```

If ALL data points are accurate or within acceptable tolerance, set "accurate" to true and leave "discrepancies" empty.
Only return the JSON object, no other text."""


echarts_data_revise_prompt = """The data in your ECharts JSON does NOT match the original reference data. Here are the specific discrepancies found:

"""

echarts_data_revise_suffix = """

Please regenerate the ECharts JSON configuration with CORRECT data values from the reference data source. Make sure every data point matches the source data exactly. Output ONLY the corrected ECharts JSON configuration."""

