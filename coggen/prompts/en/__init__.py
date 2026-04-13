"""
English prompt module
Recursively import all prompt functions and variables from subdirectories
"""

import os
import importlib
import inspect
from pathlib import Path

def _discover_and_import_modules():
    """Recursively discover and import all public functions and variables from Python modules"""
    current_dir = Path(__file__).parent
    all_attrs = {}
    
    def _import_from_module(module_path, module_name):
        """Import all public attributes from specified module"""
        try:
            # Dynamically import module
            module = importlib.import_module(f".{module_path}", package=__name__)
            
            # Get all public attributes from module
            for name in dir(module):
                if not name.startswith('_'):
                    attr = getattr(module, name)
                    # Only import functions and variables, skip modules and types
                    if (inspect.isfunction(attr) or 
                        isinstance(attr, (str, int, float, bool, list, dict, tuple))):
                        all_attrs[name] = attr
        except ImportError as e:
            print(f"Warning: Unable to import module {module_path}: {e}")
    
    def _scan_directory(dir_path, relative_path=""):
        """Recursively scan Python files in directory"""
        for item in dir_path.iterdir():
            if item.is_file() and item.suffix == '.py' and item.name != '__init__.py':
                # Construct module path
                if relative_path:
                    module_path = f"{relative_path}.{item.stem}"
                else:
                    module_path = item.stem
                
                _import_from_module(module_path, item.stem)
            
            elif item.is_dir() and not item.name.startswith('_') and not item.name == '__pycache__':
                # Recursively scan subdirectories
                if relative_path:
                    new_relative_path = f"{relative_path}.{item.name}"
                else:
                    new_relative_path = item.name
                
                _scan_directory(item, new_relative_path)
    
    # Start scanning current directory
    _scan_directory(current_dir)
    
    return all_attrs

# Execute automatic discovery and import
_all_attrs = _discover_and_import_modules()

# Add all discovered attributes to current module's namespace
for attr_name, attr_value in _all_attrs.items():
    globals()[attr_name] = attr_value

# Set __all__ list
__all__ = list(_all_attrs.keys())
