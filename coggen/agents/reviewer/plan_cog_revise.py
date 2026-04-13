from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import get_cog_revise_prompt, cog_revise_system_prompt


async def cog_revise(query:str, outline: str):
    # Get context information
    
    # Use the new outline cognitive science review prompt
    prompt = get_cog_revise_prompt(query, outline)

    message = [
        {"role": "system", "content": cog_revise_system_prompt},
        {"role": "user", "content": prompt}
    ]
    client = get_llm_client()
    response = await client.generate_completion_async(messages=message, model=REASONING_MODEL)

    return response