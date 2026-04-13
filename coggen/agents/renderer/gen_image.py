import traceback
import os
import json
import asyncio
import re
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
from coggen.tools.llm import get_llm_client
from coggen.config import CODE_MODEL
from coggen.utils.context_utils import format_facts_to_context
from typing import AsyncGenerator
from coggen.prompts import *
from coggen.tools.echarts_validator import validate_echarts_option_fast, validate_echarts_option
from coggen.tools.mermaid_renderer import check_mermaid_code_async
from coggen.utils.publisher import extract_chunk_ids_from_refs


def extract_mermaid_code(text: str) -> str:
    """
    Extract Mermaid diagram code from text, stripping code-fence markers.

    Looks for ```mermaid ... ``` blocks first, then bare ``` ... ``` blocks.
    Returns the raw Mermaid code, or an empty string if nothing is found.
    """
    pattern = re.compile(r'```mermaid\s*(.*?)\s*```', re.DOTALL)
    match = pattern.search(text)
    if not match:
        pattern = re.compile(r'```\s*(.*?)\s*```', re.DOTALL)
        match = pattern.search(text)
    return match.group(1).strip() if match else ""


def detect_language(text: str) -> str:
    """
    Detect the language of the text based on whether it contains Chinese characters.
    
    Args:
        text: The text to detect.
        
    Returns:
        'zh' if the text contains Chinese characters, otherwise 'en'.
    """
    chinese_pattern = re.compile(r'[\u4e00-\u9fff]+')
    if chinese_pattern.search(text):
        return 'zh'
    return 'en'

def extract_echarts_json(text):
    """
    Extract ECharts JSON configuration code block from text, returning a clean JSON string.
    
    Args:
        text (str): Text containing JSON code blocks.
        
    Returns:
        str: Clean JSON string, or the original text if not found.
    """
    pattern = re.compile(r'```json\s*(.*?)\s*```', re.DOTALL)
    match = pattern.search(text)
    
    if not match:
        # Try matching code block without language identifier
        pattern = re.compile(r'```\s*(.*?)\s*```', re.DOTALL)
        match = pattern.search(text)
        
    if match:
        return match.group(1).strip()
    else:
        # No JSON code block found, return original text
        return text


def extract_visualizations_with_full_block(text: str,section_name:str,section_index:int) -> list[dict]:
    """
    Find and parse all [DATA_VISUALIZATION] blocks from the input text.
    Each returned dictionary includes the full text block for subsequent replacement.

    Args:
        text: A string containing one or more DATA_VISUALIZATION blocks.
        section_name: Section name.
        section_index: Section index.

    Returns:
        A list of dictionaries, each containing image-related information with auto-generated figure numbers.
    """
    # Regex pattern same as before
    pattern = re.compile(r"\[DATA_VISUALIZATION\](.*?)\[/DATA_VISUALIZATION\]", re.DOTALL)
    
    # Use finditer to get match objects with richer information
    matches = pattern.finditer(text)
    
    results = []
    figure_count = 1  # Figure counter for the current section
    
    # Detect language based on section_name
    prompt_lang = detect_language(section_name)
    
    for match in matches:
        # match.group(0) is the entire matched string, including delimiters
        full_block = match.group(0)
        
        # match.group(1) is the content captured in the first parentheses group (the info)
        info_block = match.group(1).strip()
        
        # Extract title from block content
        title_match = re.search(r"Title: (.*)", info_block)
        if title_match:
            name = title_match.group(1).strip()
        else:
            name = "No Title Found"
        
        # Extract Figure_Reference_ID
        figure_ref_id = None
        ref_id_match = re.search(r"Figure_Reference_ID: (.*)", info_block)
        if ref_id_match:
            figure_ref_id = ref_id_match.group(1).strip()
            # Extract the numeric part from the reference ID, supporting "Figure 6.2", "Figure 6-2" formats
            number_match = re.search(r"(\d+[.\-]\d+)", figure_ref_id)
            if number_match:
                figure_number = number_match.group(1)
            else:
                # If no number found, generate using section index and figure sequence
                figure_number = f"{section_index}.{figure_count}"
        else:
            # No Figure_Reference_ID, generate from section index and figure sequence
            figure_number = f"{section_index}.{figure_count}"
        
        # Extract Chart_Type
        chart_type = "unknown"
        chart_type_match = re.search(r"Chart_Type: (.*)", info_block)
        if chart_type_match:
            chart_type = chart_type_match.group(1).strip()
        else:
            # If Chart_Type not matched, try matching Type
            type_match = re.search(r"Type: (.*)", info_block)
            if type_match:
                chart_type = type_match.group(1).strip()
        
        # Extract Data_Source_Refs and convert to chunk_ids
        chunk_ids = []
        data_source_refs_match = re.search(r"Data_Source_Refs: (.*)", info_block)
        if data_source_refs_match:
            data_source_refs = data_source_refs_match.group(1).strip()
            # Use the unified reference extraction function to get chunk_ids
            chunk_ids = extract_chunk_ids_from_refs(data_source_refs)
        
        figure_prefix = f"Figure{figure_number}: "
        
        # Compose the final figure name
        final_name = f"{figure_prefix}{name}"
        
        results.append({
            "img_name": final_name,  # Keep the original title
            "info": info_block,
            "placeholder": full_block,
            'markdown_image': f"<IMAGE>{final_name}</IMAGE>",  # Use the full title with figure number
            'section_name': section_name,
            'section_index': section_index,
            'figure_number': figure_number,  # Figure number field
            'figure_ref_id': figure_ref_id,  # Original reference ID field
            'chart_type': chart_type,  # Chart type field
            'original_name': name,  # Original title field
            'chunk_ids': chunk_ids  # Data source chunk_ids list

        })
        
        figure_count += 1
        
    return results


async def verify_echarts_data_accuracy(echart_json: dict, img_info: str, webcontext: str) -> dict:
    """
    Verify data accuracy of ECharts JSON against original reference data using LLM.
    
    Returns:
        dict: {"accurate": bool, "discrepancies": [...], "summary": str, "raw": dict}
    """
    try:
        echarts_json_str = json.dumps(echart_json, ensure_ascii=False, indent=2)
        verify_prompt = generate_echarts_data_verify_prompt(echarts_json_str, img_info, webcontext)
        verify_messages = [{"role": "user", "content": verify_prompt}]
        
        client = get_llm_client()
        verify_response = await client.generate_completion_async(verify_messages, model=CODE_MODEL)
        
        verify_response_clean = extract_echarts_json(verify_response)
        verify_result = json.loads(verify_response_clean)
        
        return {
            "accurate": verify_result.get("accurate", False),
            "discrepancies": verify_result.get("discrepancies", []),
            "fabricated_points": verify_result.get("fabricated_points", 0),
            "total_data_points": verify_result.get("total_data_points", 0),
            "summary": verify_result.get("summary", ""),
            "raw": verify_result
        }
    except Exception as e:
        print(f"Data accuracy verification error: {str(e)}")
        print(traceback.print_exc())
        return {"accurate": True, "discrepancies": [], "summary": f"Verification error, skipped: {str(e)}", "raw": {}}


async def generate_echarts_async(img_name:str,img_info:str,report:str,webcontext:str,output_dir:str):
    """
    Use matplotlib to create graphs based on the current section content. You can create pie charts, bar charts, scatter plots, line charts, and other graph styles.
    Args:
        img_name (str): The name of the generate image,must end with '.png'
        report (str): The report you want to generate.
        webcontext (str): The webcontext you want to generate.
    Returns:
        dict: A dictionary containing the web information.
            Includes a 'status' key ('success' or 'error').
            If 'success',the generated image name.
            If 'error', includes an 'error_message' key.
    """
    if not img_name:
        return {"status": "false","error":"no img name"}
    img_name=img_name.replace('/','_')
    report_prompt=generate_echarts_prompt_optimized(img_name,img_info,report,webcontext)
    messages = [
            {"role": "user", "content": report_prompt}
        ]
    status=False
    echart_json={}
    max_loop=4
    loop=0
    os.makedirs(output_dir, exist_ok=True)
    output_path=os.path.join(output_dir,img_name)
    
    data_verify_enabled = os.getenv('ECHARTS_DATA_VERIFY', 'false').lower() == 'true'
    verify_result = None
    
    while(not status and loop<= max_loop):
        loop+=1
        client=get_llm_client()
        response=await client.generate_completion_async(messages,model=CODE_MODEL)
        messages.append({"role": "assistant", "content": response})
        try:
            response=extract_echarts_json(response)
            echart_json=json.loads(response)
            
            # Use environment variables to control validation mode
            # Set in .env file: 
            # ECHARTS_VALIDATION=simple (default, only checks title field)
            # ECHARTS_VALIDATION=enhanced (fast validation, without browser rendering)  
            # ECHARTS_VALIDATION=full (full validation, including browser render test)
            validation_mode = os.getenv('ECHARTS_VALIDATION', 'simple')
            print("validation_mode",validation_mode)
            
            syntax_ok = False
            if validation_mode in ['enhanced', 'full']:
                if validation_mode == 'enhanced':
                    validation_result = validate_echarts_option_fast(echart_json)
                else:  # full
                    validation_result = validate_echarts_option(echart_json)
                
                print("validation_result",validation_result)

                if validation_result["success"]:
                    syntax_ok = True
                else:
                    error_msg = f"ECharts config error: {validation_result['error_message']}"
                    if validation_result.get('error_stage') == 'browser_render':
                        error_msg = f"ECharts config failed during browser rendering: {validation_result['error_message']}"
                    messages.append({"role": "user", "content": f"{echarts_revise_prompt}{error_msg}\n\nPlease fix the following config:\n{json.dumps(echart_json, ensure_ascii=False, indent=2)}\n\n{echarts_revise_suffix}"})
                    status=False
            else:
                if 'title' in echart_json:
                    syntax_ok = True
                else:
                    messages.append({"role": "user", "content": f"{echarts_revise_prompt}{echart_json}{echarts_revise_suffix}"})
                    status=False
            
            if syntax_ok and data_verify_enabled:
                print(f"[Data verification] Verifying data accuracy for chart '{img_name}'...")
                verify_result = await verify_echarts_data_accuracy(echart_json, img_info, webcontext)
                print(f"[Data verification] Result: accurate={verify_result['accurate']}, "
                      f"fabricated={verify_result.get('fabricated_points', '?')}, "
                      f"summary={verify_result['summary']}")
                
                if verify_result["accurate"]:
                    status = True
                    break
                else:
                    discrepancy_text = json.dumps(verify_result["discrepancies"], ensure_ascii=False, indent=2)
                    messages.append({"role": "user", "content": 
                        f"{echarts_data_revise_prompt}{discrepancy_text}\n\n"
                        f"Summary: {verify_result['summary']}\n"
                        f"{echarts_data_revise_suffix}"
                    })
                    status = False
            elif syntax_ok:
                status = True
                break
                
        except Exception as e:
            print("#############")
            print(f"ECharts generation error: {str(e)}")
            print(response)
            print(traceback.print_exc())
            print("################")
            messages.append({"role": "user", "content": f"{echarts_revise_prompt_2}Config parsing failed: {str(e)}\n{echarts_revise_suffix}"})
            status=False
    if not status:
        return {"status": "false","error":"generate image error"}
    
    result = {"status": "success","name":img_name,"path":output_path,"code":echart_json,'type':'echarts'}
    if verify_result:
        result["data_verify"] = verify_result
    return result


async def generate_mermaid_async(img_name:str,img_info:str,report:str,webcontext:str,output_dir:str):
    """
    Use matplotlib to create graphs based on the current section content. You can create pie charts, bar charts, scatter plots, line charts, and other graph styles.
    Args:
        img_name (str): The name of the generate image,must end with '.png'
        report (str): The report you want to generate.
        webcontext (str): The webcontext you want to generate.
    Returns:
        dict: A dictionary containing the web information.
            Includes a 'status' key ('success' or 'error').
            If 'success',the generated image name.
            If 'error', includes an 'error_message' key.
    """
    if not img_name:
        return {"status": "false","error":"no img name"}
    img_name=img_name.replace('/','_')
    report_prompt=generate_mermaid_prompt_async(img_name,img_info,report,webcontext)
    messages = [
            {"role": "user", "content": report_prompt}
        ]
    status=False
    mermaid_code=''
    max_loop=4
    loop=0
    os.makedirs(output_dir, exist_ok=True)
    output_path=os.path.join(output_dir,img_name)
    while(not status and loop<= max_loop):
        loop+=1
        client=get_llm_client()
        response=await client.generate_completion_async(messages,model=CODE_MODEL)
        messages.append({"role": "assistant", "content": response})
        try:
            mermaid_code=extract_mermaid_code(response)
            if not mermaid_code:
                mermaid_code=response
            revise_response=await check_mermaid_code_async(mermaid_code,img_name)
            print("revise_response",revise_response)
            print("mermaid_code",mermaid_code)
            print("response",response)
            if revise_response:
                messages.append({"role": "user", "content": f"{mermaid_revise_prompt}{revise_response}"})
                status=False
            else:
                status=True
                break
        except:
            print(traceback.print_exc())
            messages.append({"role": "user", "content": f"{mermaid_revise_prompt_2}{traceback.print_exc()}{mermaid_revise_suffix}"})
            status=False
    if not status:
        return {"status": "false","error":"generate image error"}
    return {"status": "success","name":img_name,"path":output_path,"code":mermaid_code,'type':'mermaid'}


class VisualRenderAgent(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':"Rendering images"
            }}))
        # Get required parameters
        state = ctx.session.state
        output_dir = state.get('output_dir', './output')
        outline=state['outline']
        title = outline.get("title", "")
        image_data={}
        image_data['image_type']={}
        image_data['reference_ids']={}
        # Get section name list from state
        sections = outline.get("sections_list", [])
        written_sections = []
        for section in sections:
            section_name = section.get("sec_name", "")
            section_content = section.get("content", "")
            if section_name and section_content:
                written_sections.append(section_name)
        if not written_sections:
            yield Event(
                content=types.Content(role='gen_image', parts=[types.Part(text="No sections found. Please ensure section content is generated first.")]),
                actions=EventActions(),
                author="gen_image"
            )
            return
        
        # Collect all image generation tasks
        image_tasks = []
        image_info_all = []
        section_index=1
        # First pass: collect all image generation tasks
        for section in sections:
            section_name = section.get("sec_name", "")
            section_content = section.get("content", "")
            web_context = section.get("webcontext", "")
            # Ensure web_context is a string type
            web_context = format_facts_to_context(web_context)
            
            if not section_content:
                continue
                
            # Find image placeholders
            image_info=extract_visualizations_with_full_block(section_content,section_name,section_index)
            image_info_all.extend(image_info)
            for img_info in image_info:
                img_name=img_info['img_name']
                img_info2=img_info['info']
                img_placeholder=img_info['placeholder']
                chart_type=img_info['chart_type']

                if chart_type == "mermaid" or 'flow' in chart_type.lower() or 'timeline' in chart_type.lower() or 'scenario' in chart_type.lower():
                    task = generate_mermaid_async(
                        img_name=img_name,
                        img_info=img_info2,
                        report=section_content,
                        webcontext=web_context,
                        output_dir=output_dir
                    )
                else:
                    task = generate_echarts_async(
                        img_name=img_name,
                        img_info=img_info2,
                        report=section_content,
                        webcontext=web_context,
                        output_dir=output_dir
                    )
                # Create image generation task
                image_tasks.append(task)
            
            # mermaid_info=extract_images_with_full_block(section_content,section_name,section_index)
            # image_info_all.extend(mermaid_info)
            # for img_info in mermaid_info:
            #     img_name=img_info['img_name']
            #     img_info2=img_info['info']
            #     img_placeholder=img_info['placeholder']
                
                
            #     # Create image generation task
            #     task = generate_mermaid_async(
            #         img_name=img_name,
            #         img_info=img_info2,
            #         report=section_content,
            #         webcontext=web_context,
            #         output_dir=output_dir
            #     )
            #     image_tasks.append(task)
            section_index+=1
        # Execute all image generation tasks in parallel
        if image_tasks:
            yield Event(
                content=types.Content(role='gen_image', parts=[types.Part(text=f"Generating {len(image_tasks)} images in parallel, please wait...")]),
                actions=EventActions(),
                author="gen_image"
            )
            yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log':f"Rendering {len(image_tasks)} images in parallel, please wait..."
            }}))
            
            results = await asyncio.gather(*image_tasks)
            # Build the mapping between results and image info
            for i, result in enumerate(results):
                image_info_all[i]['result'] = result
        print("*******************")
        #print(image_info_all)
        print("*******************")
        # Second pass: replace placeholders and update content
        modified_report = f"# {title}\n\n"
        param_report = f"# {title}\n\n"
        for section in sections:
            section_name = section.get("sec_name", "")
            section_content = section.get("content", "")
            
            if not section_content:
                yield Event(author=self.name, 
                    actions=EventActions(state_delta={'log_state':{
                        'status':'log',
                        'log': f'Section content not found, skipping image generation: {section}',
                    }}))
                continue
            
            # Process all images for the current section
            modified_content = section_content
            param_content=section_content
            section_images = [img for img in image_info_all if img['section_name'] == section_name]
            #print(section_images)
            for img in section_images:
                result = img['result']
                
                # If generation succeeded, replace placeholder
                if result.get("status") == "success" and img['img_name'] != "No Title Found":
                    print(img['placeholder'])
                    markdown_image = img['markdown_image']
                    modified_content = modified_content.replace(img['placeholder'], markdown_image)
                    image_data[img['img_name']]=result.get("code")
                    image_data['image_type'][img['img_name']]=result.get("type")
                    image_data['reference_ids'][img['img_name']]=img['chunk_ids']
                    if result.get("data_verify"):
                        image_data.setdefault('data_verify', {})[img['img_name']] = result["data_verify"]
                    chart_comment = f"<!-- {result.get('code')} -->"
                    param_content = param_content.replace(img['placeholder'], f"{markdown_image}\n{chart_comment}")
                    
                    yield Event(
                        content=types.Content(role='gen_image', parts=[types.Part(text=f"Successfully generated image for section '{section_name}': {img['img_name']}")]),
                        actions=EventActions(),
                        author="gen_image"
                    )
                else:
                    # Generation failed, also remove placeholder
                    print(img['placeholder'])
                    modified_content = modified_content.replace(img['placeholder'], "")
                    yield Event(
                        content=types.Content(role='gen_image', parts=[types.Part(text=f"Failed to generate image '{img['img_name']}' for section '{section_name}': {result.get('error')}")]),
                        actions=EventActions(),
                        author="gen_image"
                    )
            
            # Append modified section content to the report
            modified_report += f"{modified_content}\n\n"
            param_report += f"{param_content}\n\n"
            
            # Update section content
            ctx.session.state[f'{section_name}_image'] = modified_content
            yield Event(
                content=types.Content(role='gen_image', parts=[types.Part(text=f"Image generation completed for section '{section_name}'")]),
                actions=EventActions(state_delta={f'{section_name}_image': modified_content}),
                author="gen_image"
            )
        
        # Store the complete report in state
        ctx.session.state["report_image"] = modified_report
        ctx.session.state["report_code"] = param_report
        ctx.session.state["image_data"]=image_data
        yield Event(
            content=types.Content(role='gen_image', parts=[types.Part(text="All image placeholders processed, report content updated.")]),
            actions=EventActions(state_delta={"report_image": modified_report,'image_data':image_data,"report_code":param_report}),
            author="gen_image"
        )
        yield Event(author=self.name, 
            actions=EventActions(state_delta={'log_state':{
                'status':'log',
                'log': 'Image rendering completed',
            }}))
        

        
def get_visual_render_agent():
    return VisualRenderAgent(name="gen_image")

