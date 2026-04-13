def rewrite_html_dashboard_report(report: str, topic: str):
    from datetime import datetime
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    return """
# Convert Research Report into Brief-Style Visualization Webpage

## Report Information
- **Topic**: <TOPIC>
- **Date**: <DATE>

## Report Content
<REPORT>

---

## Core Requirement: Generate a Brief, Not a Chapter Summary

### Brief-Style Presentation Principles
**Important**: This is not a section-by-section presentation of the original text, but an **Executive Brief** that extracts core points.

- **Focus on insights, not structure replication**: Don't present content in the original document's chapter order; instead, extract the most critical findings, data, and conclusions
- **Highlight core propositions**: Present 3-5 core viewpoints or key findings in a prominent way
- **Data-driven**: Use KPI cards, key numbers, and comparison charts to display the most important data insights
- **Conclusion-first**: Place the most important conclusions and recommendations first, with supporting details secondary
- **Storytelling narrative**: Organize content using brief logic, not academic report chapter structure

### Content Organization Strategy
Prioritize the following brief-style structure (not chapter-based):
- **Key Findings**: 2-4 most important insights, presented in large cards
- **Key Metrics**: Display core numbers using KPI cards
- **Trends**: Use charts to show the most important change trends
- **Comparisons**: Use comparison charts to show key differences
- **Recommendations**: Concise and clear conclusions and suggestions

### Core Design Principles
- **Minimalist aesthetics**: Reference Linear App and Stripe Dashboard, with ample whitespace, clean lines, letting content breathe
- **Visualization-first**: Replace long text with charts, cards, and icons, let data speak
- **Clear information hierarchy**: Highlight important information, downplay secondary information, establish clear visual weight
- **Mobile-first**: Responsive design, perfectly adapted to all device sizes

### Technology Stack
- **Base framework**: HTML5 + TailwindCSS 3.0+ (CDN)
- **Data visualization**: ECharts 5.5.1 (for bar charts, line charts, pie charts, etc.)
- **Relationship diagrams**: Mermaid.js (for flowcharts, sequence diagrams, Gantt charts, etc.)
- **Interactive animation**: CSS transitions + micro-interactions
- **Theme switching**: Dark/light mode

### Chart Aesthetics Guide

#### ECharts Data Charts
- **Color harmony**: Use modern gradients and soft color schemes, avoid overly bright and dazzling colors
- **Simple configuration**: Remove redundant grid lines, keep charts clean
- **Theme consistency**: Use corresponding chart themes in dark/light mode
- **Ample whitespace**: Maintain appropriate margins around charts, avoid crowding

#### Mermaid Flowcharts (Focus on beautification)
- **Modern theme**: Use `base`, `neutral` or `forest` themes, avoid default crude styles
- **Rounded design**: Prioritize rounded rectangles, ellipses and other soft shapes, avoid sharp corners
- **Unified color scheme**: Mermaid colors should be consistent with ECharts and overall page style
- **Gradients and shadows**: Add gradient backgrounds and shadow effects through custom theme variables
- **Font optimization**: Set larger font sizes (16px+), ensure clear readability
- **Node spacing**: Increase spacing between nodes and connectors, make layout more spacious
- **Line style**: Use soft curved connections, avoid rigid right-angle turns

### Mermaid Theme Configuration Recommendations
- **Main color**: Keep consistent with page theme color (e.g., blue series, purple series)
- **Background gradient**: Nodes use subtle gradient backgrounds, enhance texture
- **Border design**: 2-3px rounded borders, paired with soft colors
- **Text contrast**: Ensure text is clearly readable on any background
- **Dark mode adaptation**: Use brighter borders and text colors on dark backgrounds

### Content Processing
- **Reorganize, don't reproduce**: Extract core points from the report, reorganize using brief logic, not in chapter order
- **Simplify text**: Compress long paragraphs into bullet points and cards, keep only key information
- **Visual expression**: Display data with ECharts, display process relationships with Mermaid, reduce text narration
- **Emphasize key information**: Present the most important findings with large fonts, prominent colors, and highlighted cards
- **Visual guidance**: Use icons, dividers, and colors to establish clear information hierarchy

### Brief Layout Recommendations
Typical brief page structure:
1. **Hero area**: Topic + one-sentence core conclusion
2. **Key findings section**: 3-5 core insight cards (large and prominent)
3. **Data dashboard**: KPI numbers + core charts
4. **In-depth insights**: Supporting analysis and charts
5. **Conclusions and recommendations**: Concise action recommendations

### Branding Requirements
- Include ReCopilot logo
- Footer copyright: © 2025 ReCopilot Research

## Output Requirements
Directly output complete HTML code, ensuring:
- **Brief-style presentation**: Organize content by insight importance, not by original document chapter order
- **Core points highlighted**: Let readers grasp the most important information within 30 seconds
- Page is clean and beautiful, information hierarchy is clear
- ECharts and Mermaid chart styles are unified, both have a modern and professional feel
- Mermaid charts avoid using default themes, must configure modern styles
- Smooth interaction, good experience
- Clean code, no errors
""".replace("<TOPIC>", topic).replace("<REPORT>", report).replace("<DATE>", current_date)


def rewrite_html_messages(report_prompt):
    from datetime import datetime
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    messages = [
        {"role": "system", "content": f"You are an AI assistant proficient in web design and front-end development. You are skilled at transforming research reports and articles into visually appealing, professional HTML web pages. You are familiar with modern front-end technologies (HTML5, TailwindCSS, responsive design) and UI/UX design principles. You can maintain the integrity of the original content while enhancing readability and user experience through appropriate visual hierarchy, interactive effects, and layout design. Your design style is modern and minimalist, detail-oriented, and aligned with best practices for professional web design. Your code is efficient, standards-compliant, and compatible with various devices and browsers.\n\nCurrent date: {current_date}\nPlease display this date as the generation time in an appropriate location (such as the footer) on the generated HTML page."}, 
        {"role": "user", "content": report_prompt}
    ]
    return messages