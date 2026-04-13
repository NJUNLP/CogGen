from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_content_format_feedback_prompt, content_format_revise_feedback_system_prompt
from coggen.utils.outline import convert_outline_dict2text_wo_summary


async def format_revise(state: dict,section_name:str,section_id:int):
    # Get context information
    query=state.get("query", "")
    overall_plan = convert_outline_dict2text_wo_summary(state.get("outline", {}))
    next_section_origin=state.get(f"next_section_content_{section_name}", "")
    
    prompt=build_content_format_feedback_prompt(query,overall_plan,section_name,next_section_origin,section_id)

    message=[
        {"role": "system", "content": content_format_revise_feedback_system_prompt},
        {"role": "user", "content": prompt}
    ]
    client=get_llm_client()
    response=await client.generate_completion_async(messages=message,model=REASONING_MODEL)

    return response