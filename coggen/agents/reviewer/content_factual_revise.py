from coggen.tools.llm import get_llm_client
from coggen.config import REASONING_MODEL
from coggen.prompts.en.write_revise_prompt.factual_revise import build_factual_feedback_prompt, factual_revise_feedback_system_prompt


async def factual_revise(web_context, current_section_content):
    """
    Factual review function.
    Checks whether citations and writing contain fabricated or forged references/data.
    
    Args:
        web_context: Source material context
        current_section_content: Current section content
    
    Returns:
        LLM review feedback result
    """
    # Get context information
    # query = state.get("query", "")
    # web_context = state.get("web_context", "")  # Get source material context
    # current_section_content = state.get(section_name, "")  # Get current section content
    
    # Build factual review prompt
    prompt = build_factual_feedback_prompt(web_context, current_section_content)

    # Build message
    message = [
        {"role": "system", "content": factual_revise_feedback_system_prompt},
        {"role": "user", "content": prompt}
    ]
    
    # Get LLM client and generate response
    client = get_llm_client()
    response = await client.generate_completion_async(messages=message, model=REASONING_MODEL)

    return response
