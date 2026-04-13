"""
Plan Restructurer
Phase 2: Make final replan decisions based on detector findings
"""


from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_plan_restructurer_prompt
import json_repair


async def plan_restructurer(
    query: str,
    outline: str,
    report: str,
    feedback_list: list,
    previous_feedback: str = ""
) -> dict:
    """
    Make final replan decisions based on detector findings.
    
    Args:
        query: User query
        outline: Current outline
        report: Full report
        feedback_list: List of detector feedback, each containing {'type': str, 'content': str}
        previous_feedback: Previous validation feedback (for iterative improvement)
        
    Returns:
        dict: Contains structural_changes and sections_list
    """
    prompt = build_plan_restructurer_prompt(
        query=query,
        outline=outline,
        report=report,
        feedback_list=feedback_list,
        previous_feedback=previous_feedback
    )
    
    message = [
        {"role": "user", "content": prompt}
    ]
    
    client = get_llm_client()
    response = await client.generate_completion_async(
        messages=message,
        model=REASONING_MODEL,
        response_format={"type": "json_object"}
    )
    
    try:
        replan_decisions = json_repair.loads(response)
        
        # Ensure required fields are present
        if "sections" not in replan_decisions:
            replan_decisions["sections"] = []
        
        return replan_decisions
        
    except Exception as e:
        print(f"Error parsing plan restructurer response: {e}")
        print(f"Raw response: {response}")
        # Return empty result
        return {
            "sections": []
        }

