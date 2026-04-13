"""
English Writing Revision Prompt Module
Auto-export all public functions and variables
"""

from . import cog_revise
from . import factual_revise
from . import format_revise
from . import revise_agent

# Get all public attributes from all modules
_all_modules = [cog_revise, factual_revise, format_revise, revise_agent]
_public_attrs = []

for module in _all_modules:
    _public_attrs.extend([name for name in dir(module) if not name.startswith('_')])

# Dynamically add to current module's namespace
for module in _all_modules:
    for attr_name in dir(module):
        if not attr_name.startswith('_'):
            globals()[attr_name] = getattr(module, attr_name)

# Set __all__ list
__all__ = list(set(_public_attrs))

