from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_role_inference_prompt
from coggen.utils.outline import convert_outline_dict2text_wo_summary


async def infer_writing_role(query: str, outline: dict) -> str:
    """
    Infer writing role description based on query and outline.
    Used to guide parallel writing for style consistency.
    """
    outline_text = convert_outline_dict2text_wo_summary(outline)
    
    # Build role inference prompt
    role_prompt = build_role_inference_prompt(query, outline_text)
    
    # Call LLM to generate role description
    client = get_llm_client()
    role_description = await client.generate_completion_async(
        messages=[{"role": "user", "content": role_prompt}],
        model=REASONING_MODEL
    )
    
    return role_description.strip()

