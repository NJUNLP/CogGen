from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_content_revise_feedback_prompt, content_revise_aggregation_system_prompt
from coggen.utils.outline import convert_outline_dict2text_wo_summary


async def combine_revise(state: dict,section_name:str,revise_list:list):
    # Get context information
    query=state.get("query", "")
    overall_plan = convert_outline_dict2text_wo_summary(state.get("outline", {}))
    next_section_origin=state.get(f"next_section_content_{section_name}", "")
    
    prompt=build_content_revise_feedback_prompt(query,overall_plan,section_name,next_section_origin,revise_list)

    message=[
        {"role": "system", "content": content_revise_aggregation_system_prompt},
        {"role": "user", "content": prompt}
    ]
    client=get_llm_client()
    response=await client.generate_completion_async(messages=message,model=REASONING_MODEL)

    return response