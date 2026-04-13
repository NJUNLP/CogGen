from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import get_format_revise_prompt, format_revise_system_prompt


async def format_revise(query:str, outline: str):

    
    # Use the new outline structure engineer review prompt
    prompt = get_format_revise_prompt(query, outline)

    message = [
        {"role": "system", "content": format_revise_system_prompt},
        {"role": "user", "content": prompt}
    ]
    client = get_llm_client()
    response = await client.generate_completion_async(messages=message, model=REASONING_MODEL)

    return response