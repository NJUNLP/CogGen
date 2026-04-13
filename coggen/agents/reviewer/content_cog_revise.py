from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts import build_content_feedback_prompt, content_revise_feedback_system_prompt
from coggen.utils.outline import convert_outline_dict2text_wo_summary


async def cog_revise(state: dict,section_name:str):
    # Get context information
    query=state.get("query", "")
    outline = state.get("outline", {})
    overall_plan = convert_outline_dict2text_wo_summary(outline)
    next_section_origin=state.get(f"next_section_content_{section_name}", "")
    
    # Get section_plan and writing_role
    section_plan = ""
    for section in outline.get("sections_list", []):
        if section.get("sec_name") == section_name:
            section_plan = section.get("plan", "")
            break
    
    writing_role = state.get('writing_role', None)
    
    prompt=build_content_feedback_prompt(query,overall_plan,section_name,next_section_origin,section_plan,writing_role)

    message=[
        {"role": "system", "content": content_revise_feedback_system_prompt},
        {"role": "user", "content": prompt}
    ]
    client=get_llm_client()
    response=await client.generate_completion_async(messages=message,model=REASONING_MODEL)

    return response