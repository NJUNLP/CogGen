"""
ADK Content helpers.

Utilities for converting between dict and google.genai Content objects,
and for creating ADK state-update events.
"""

import time
from typing import Dict, List, Any, Union

from google.adk.events import Event, EventActions
from google.genai.types import Part, Content


def dict_to_content(content_dict: Dict[str, Any]) -> Content:
    """
    Convert a dictionary to a Content object.
    """
    if not isinstance(content_dict, dict):
        raise TypeError("Input must be a dictionary")
    
    if "role" not in content_dict or "parts" not in content_dict:
        raise ValueError("Dictionary must contain 'role' and 'parts' fields")
    
    parts = []
    for part_dict in content_dict["parts"]:
        part_args = {}
        for field in ["text", "video_metadata", "thought", "code_execution_result", 
                     "executable_code", "file_data", "function_call", 
                     "function_response", "inline_data"]:
            if field in part_dict:
                part_args[field] = part_dict[field]
        
        parts.append(Part(**part_args))
    
    return Content(parts=parts, role=content_dict["role"])


def convert_content_list(content_list: List[Union[Dict[str, Any], Content]]) -> List[Content]:
    """
    Iterate over a content list, converting dictionaries to Content objects while keeping existing Content objects unchanged.
    """
    result = []
    
    for item in content_list:
        if isinstance(item, dict):
            try:
                converted_item = dict_to_content(item)
                result.append(converted_item)
            except (TypeError, ValueError) as e:
                print(f"Error converting content: {e}")
                continue
        elif isinstance(item, Content):
            result.append(item)
        else:
            print(f"Skipping unsupported type: {type(item)}")
            continue
            
    return result


def get_update_event(state_changes, invocation_id='update', author='system'):
    """Create an ADK Event that carries state_delta changes."""
    current_time = time.time()

    actions_with_update = EventActions(state_delta=state_changes)
    system_event = Event(
        invocation_id=invocation_id,
        author=author,
        actions=actions_with_update,
        timestamp=current_time
    )
    return system_event


def setup_branch_for_agent(agent, invocation_context):
    """Set the branch prefix on *invocation_context* in-place.

    Previous versions of google-adk's ``_create_branch_ctx_for_sub_agent``
    accepted ``(agent, ctx)`` and mutated ctx.  Newer versions require a
    ``sub_agent`` argument and return a **copy** instead.  This helper
    restores the old in-place behaviour so that custom agents that manually
    orchestrate sub-agent execution keep working.
    """
    branch_suffix = agent.name
    invocation_context.branch = (
        f"{invocation_context.branch}.{branch_suffix}"
        if invocation_context.branch
        else branch_suffix
    )


__all__ = [
    "dict_to_content",
    "convert_content_list",
    "get_update_event",
    "setup_branch_for_agent",
]
