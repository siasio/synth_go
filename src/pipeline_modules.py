"""Registry of available pipeline modules.

This module maintains the mapping between string aliases and pipeline module classes.
Add new modules here to make them available for pipeline execution.
"""

from typing import Dict, Type
from abstract_pipeline_module import AbstractPipelineModule
from sandbox_pipeline_modules.initial_sandbox_module import InitialSandboxModule
from sandbox_pipeline_modules.final_sandbox_module import FinalSandboxModule

# Go pipeline modules
from go_pipeline_modules.position_fetcher import PositionFetcher
from go_pipeline_modules.position_preprocessor import PositionPreprocessor
from go_pipeline_modules.position_processor import PositionProcessor
from go_pipeline_modules.image_renderer import ImageRenderer

# Registry mapping aliases to pipeline module classes
PIPELINE_MODULES: Dict[str, Type[AbstractPipelineModule]] = {
    # Sandbox modules (examples)
    "initial": InitialSandboxModule,  # Path -> str: Extract and duplicate first character
    "final": FinalSandboxModule,      # str -> int: Convert to ASCII code

    # Go board synthesis pipeline modules
    "position_fetcher": PositionFetcher,        # Path -> GoPosition: Extract positions from SGF files
    "position_preprocessor": PositionPreprocessor,  # GoPosition -> ProcessedPosition: Fine-grained grid
    "position_processor": PositionProcessor,     # ProcessedPosition -> RenderingInput: 3D parameters
    "image_renderer": ImageRenderer,             # RenderingInput -> RenderedImage: Blender rendering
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