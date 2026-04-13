from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_outline_revise_feedback_prompt, outline_revise_aggregation_system_prompt


async def combine_revise(query: str, outline: str, revise_list: list):
    # Get context information
    
    # Use the new outline integrated review prompt
    prompt = build_outline_revise_feedback_prompt(query, outline, revise_list)

    message = [
        {"role": "system", "content": outline_revise_aggregation_system_prompt},
        {"role": "user", "content": prompt}
    ]
    client = get_llm_client()
    response = await client.generate_completion_async(messages=message, model=REASONING_MODEL)

    return response