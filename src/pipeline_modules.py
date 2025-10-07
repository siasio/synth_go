"""Registry of available pipeline modules.

This module maintains the mapping between string aliases and pipeline module classes.
Add new modules here to make them available for pipeline execution.
"""

from typing import Dict, Type
from abstract_pipeline_module import AbstractPipelineModule
from sandbox_pipeline_modules.initial_sandbox_module import InitialSandboxModule
from sandbox_pipeline_modules.final_sandbox_module import FinalSandboxModule

# Registry mapping aliases to pipeline module classes
PIPELINE_MODULES: Dict[str, Type[AbstractPipelineModule]] = {
    "initial": InitialSandboxModule,  # Path -> str: Extract and duplicate first character
    "final": FinalSandboxModule,      # str -> int: Convert to ASCII code
}


def get_available_modules() -> Dict[str, str]:
    """Get a description of all available pipeline modules.

    Returns:
        Dictionary mapping module aliases to their descriptions
    """
    descriptions = {}
    for alias, module_class in PIPELINE_MODULES.items():
        doc = module_class.__doc__ or "No description available"
        # Extract first line of docstring as summary
        summary = doc.split('\n')[0].strip()
        descriptions[alias] = summary
    return descriptions


def validate_module_alias(alias: str) -> bool:
    """Check if a module alias is registered.

    Args:
        alias: Module alias to validate

    Returns:
        True if alias exists, False otherwise
    """
    return alias in PIPELINE_MODULES