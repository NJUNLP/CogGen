"""
Prompt language dispatcher.

Dispatches attribute lookups to the appropriate language module
(``en`` or ``en_no_image``) based on the ``PROMPT_LANG`` config setting.

Usage::

    from coggen.prompts import build_write_section_prompt
"""

import importlib
import logging

from coggen.config import PROMPT_LANG

logger = logging.getLogger(__name__)

_LANG_TO_MODULE = {
    "en": "coggen.prompts.en",
    "en_no_image": "coggen.prompts.en_no_image",
}


def _load_module():
    module_path = _LANG_TO_MODULE.get(PROMPT_LANG, _LANG_TO_MODULE["en"])
    logger.info("Loading prompts from %s", module_path)
    return importlib.import_module(module_path)


_current_module = _load_module()


def __getattr__(name):
    """Proxy attribute access to the selected language module."""
    if hasattr(_current_module, name):
        return getattr(_current_module, name)
    raise AttributeError(f"Prompt module has no attribute '{name}'")


if hasattr(_current_module, "__all__"):
    __all__ = list(_current_module.__all__)
else:
    __all__ = [n for n in dir(_current_module) if not n.startswith("_")]
