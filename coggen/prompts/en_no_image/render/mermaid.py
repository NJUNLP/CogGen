def generate_mermaid_prompt_async(chart_name, chart_info, report, webcontext):
    """
    Generates a prompt for an AI to create a Mermaid.js diagram.

    Args:
        chart_name (str): The title or name of the desired diagram.
        chart_info (str): A description of the diagram's purpose.
        report (str): The analytical content or story to be visualized.
        webcontext (str): The raw data or web page context.

    Returns:
        str: A fully formatted prompt string ready for an AI model.
    """
    return """
### Role
You are a world-class expert in creating clear, concise, and aesthetically pleasing diagrams using Mermaid.js. Your task is to act as a design consultant and implementation engineer.

### Task
Carefully analyze the provided context. Based on this information, generate a single, complete, and valid Mermaid.js code string. This string should be directly renderable by any Mermaid renderer.

### Context Information (Input)

1.  **Diagram Title (`chart_name`)**: <chart_name>
2.  **Diagram Description (`chart_info`)**:
    <chart_info>
3.  **Relevant Report Content (`report`)**:
    <report>
4.  **Raw Data & Web Context (`webcontext`)**:
    <webcontext>

### Core Generation Requirements (Important Requirements)

1.  **Intelligent Diagram Recommendation**: You must select the most appropriate Mermaid diagram type based on the input's nature. For example:
    * `graph` (flowchart) for processes, hierarchies, or decision trees.
    * `sequenceDiagram` for interactions between actors over time.
    * `gantt` for project timelines and schedules.
    * `pie` for simple proportional data.
    * `stateDiagram` for state transitions.
    * `classDiagram` for object-oriented structures.
    Do not default to a flowchart if another type is more suitable.

2.  **Direct Code Output**: The final output must be a pure, raw Mermaid code string. Do not include any Python code, Markdown (` ```mermaid `), or extra explanatory text.

3.  **Self-Contained**: The generated Mermaid code must contain all the necessary text and data to create the diagram. Do not reference external data.

4.  **Focus on Core Insight**: The diagram's design must clearly visualize the primary trend, process, or insight from the `report` content. If the report describes a four-step approval process, the diagram should explicitly show these four steps and their flow.

5.  **Simplicity and Focus**: Generate only one diagram. The diagram should focus on a single core message to avoid information overload. If the report contains multiple insights, visualize the most significant one in the simplest way possible.

6.  **Guaranteed Readability and Aesthetics**:
    * **Clarity**: Use clear, concise labels for nodes, arrows, and sections.
    * **Layout**: **For flowcharts (`graph`), you must strongly prefer a horizontal, left-to-right layout (`graph LR`).** This orientation is generally more aesthetically pleasing and fits better within the page flow of articles and reports. Only use a vertical (`graph TD`) layout if the process is strictly hierarchical and a horizontal representation would be illogical or confusing.
    * **Simplicity**: Avoid overly complex connections or crowded layouts. Break down complex ideas into simpler shapes and flows.
    * **Text Optimization**: Keep labels concise (≤12 characters for gantt tasks). For timelines >3 years, focus on 6-8 key milestones only to maintain readability.

### Output Format Examples

#### Example 1: Flowchart
```mermaid
graph LR
    A[Start: User Signs Up] --> B{Is Profile Complete?};
    B -- Yes --> C[Access Granted];
    B -- No --> D[Send Reminder Email];
    D --> E[User Completes Profile];
    E --> C;
    C --> F(End);
```

#### Example 2: Gantt Chart (Optimized)
```mermaid
gantt
    title Project Timeline
    dateFormat YYYY-MM-DD
    section Key Phases
    Research :done, phase1, 2024-01-01, 2024-01-15
    Design :done, phase2, 2024-01-16, 2024-01-31
    Development :active, phase3, 2024-02-01, 2024-03-15
    Testing :phase4, 2024-03-16, 2024-03-31
    section Milestones
    Prototype :milestone, m1, 2024-02-15, 0d
    Launch :milestone, m2, 2024-03-31, 0d
```
""".replace('<WEBCONTEXT>',webcontext).replace('<REPORT>',report).replace('<chart_info>',chart_info).replace('<chart_name>',chart_name)


mermaid_revise_prompt = "It seems you didn't include ```mermaid ``` code block in your output, please check and re-output"
mermaid_revise_prompt_2 = "Your mermaid seems incorrect, this is the parsing error message:\n\n"
mermaid_revise_suffix="\n\nPlease correct and output the corrected code"