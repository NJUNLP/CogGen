"""
Structure Detector
Detects cross-section structural issues: logic flow, coherence, reading experience
"""


from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_structure_detector_prompt


async def structure_detector(query: str, outline: str, report: str) -> str:
    """
    Detect cross-section issues in the structural dimension.
    
    Args:
        query: User query
        outline: Report outline
        report: Full report
        
    Returns:
        str: Raw JSON string returned by the LLM (parsed and error-handled by the caller)
    """
    # Use the full report (to ensure coherence detection doesn't miss contradictions within sections)
    prompt = build_structure_detector_prompt(query, outline, report)
    
    message = [
        {"role": "user", "content": prompt}
    ]
    
    client = get_llm_client()
    response = await client.generate_completion_async(
        messages=message,
        model=REASONING_MODEL,
        response_format={"type": "json_object"}
    )
    
    return response

