"""Pipeline orchestrator for executing multi-stage data processing workflows."""

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import List, Any, Union

from tqdm import tqdm

# Ensure we can import from the same directory as this script
script_dir = Path(__file__).parent
if str(script_dir) not in sys.path:
    sys.path.insert(0, str(script_dir))

from abstract_pipeline_module import AbstractPipelineModule

try:
    from pipeline_modules import PIPELINE_MODULES
except ImportError:
    raise ImportError("pipeline_modules.py not found or invalid")


def load_module_class(alias: str) -> type:
    """Load a pipeline module class by its alias.

    Args:
        alias: String identifier for the module

    Returns:
        The pipeline module class

    Raises:
        ValueError: If alias is not registered
        ImportError: If pipeline_modules.py cannot be imported
    """
    if alias not in PIPELINE_MODULES:
        available = ", ".join(PIPELINE_MODULES.keys())
        raise ValueError(f"Unknown pipeline module alias: '{alias}'. Available: {available}")
    return PIPELINE_MODULES[alias]


def validate_pipeline_types(module_classes: List[type]) -> None:
    """Validate type compatibility between consecutive pipeline modules.

    Args:
        module_classes: List of pipeline module classes

    Raises:
        TypeError: If output type of module i doesn't match input type of module i+1
    """
    for i in range(len(module_classes) - 1):
        current_module = module_classes[i]
        next_module = module_classes[i + 1]

        current_output_type = getattr(current_module, '__orig_bases__', [None])[0]
        next_input_type = getattr(next_module, '__orig_bases__', [None])[0]

        if current_output_type and next_input_type:
            try:
                current_output = current_output_type.__args__[1] if hasattr(current_output_type, '__args__') else None
                next_input = next_input_type.__args__[0] if hasattr(next_input_type, '__args__') else None

                if current_output != next_input:
                    raise TypeError(
                        f"Type mismatch between module {i} output ({current_output}) "
                        f"and module {i+1} input ({next_input})"
                    )
            except (AttributeError, IndexError):
                print(f"Warning: Could not validate types between modules {i} and {i+1}")


def create_datapoint_id() -> str:
    """Generate a unique identifier for a data processing instance.

    Returns:
        UUID string for tracking individual data points through the pipeline
    """
    return str(uuid.uuid4())


def _create_manifest_for_datapoint(
    datapoint_id: str,
    rendered_image_data: Any,
    run_output_dir: Path,
    project_root: Path
) -> dict:
    """Create a manifest file for a datapoint in the Go pipeline.

    The manifest contains all necessary information for neural network training:
    - Path to the rendered image
    - Path to the ground truth position array
    - Pixel coordinates of board corners
    - World coordinates of board corners
    - Metadata about the rendering

    Args:
        datapoint_id: Unique identifier for this datapoint
        rendered_image_data: RenderedImage object from image_renderer
        run_output_dir: Directory containing all pipeline outputs
        project_root: Project root directory for relative paths

    Returns:
        Dictionary with manifest data

    Raises:
        ValueError: If rendered_image_data is not a RenderedImage instance
    """
    from go_pipeline_data import RenderedImage

    if not isinstance(rendered_image_data, RenderedImage):
        raise ValueError(f"Expected RenderedImage, got {type(rendered_image_data)}")

    # Extract board corner information from metadata
    board_corners_pixel = rendered_image_data.metadata.get("board_corners_pixel", {})
    
    # Separate grid corners and wooden board corners
    grid_corners = {
        "top_left": board_corners_pixel.get("grid_top_left", [0.0, 0.0]),
        "top_right": board_corners_pixel.get("grid_top_right", [0.0, 0.0]),
        "bottom_left": board_corners_pixel.get("grid_bottom_left", [0.0, 0.0]),
        "bottom_right": board_corners_pixel.get("grid_bottom_right", [0.0, 0.0])
    }
    
    wooden_corners = {
        "top_left": board_corners_pixel.get("wood_top_left", [0.0, 0.0]),
        "top_right": board_corners_pixel.get("wood_top_right", [0.0, 0.0]),
        "bottom_left": board_corners_pixel.get("wood_bottom_left", [0.0, 0.0]),
        "bottom_right": board_corners_pixel.get("wood_bottom_right", [0.0, 0.0])
    }
    
    # Create manifest with all relevant information
    manifest = {
        "datapoint_id": datapoint_id,
        "rendered_image": {
            "path": str(rendered_image_data.image_path.relative_to(project_root)),
            "absolute_path": str(rendered_image_data.image_path)
        },
        "annotated_image": {
            "path": str(rendered_image_data.annotated_image_path.relative_to(project_root)),
            "absolute_path": str(rendered_image_data.annotated_image_path)
        } if rendered_image_data.annotated_image_path else None,
        "ground_truth": {
            "position_array": {
                "path": str(rendered_image_data.ground_truth.position_array_path.relative_to(project_root)),
                "absolute_path": str(rendered_image_data.ground_truth.position_array_path),
                "shape": list(rendered_image_data.ground_truth.position_array.shape),
                "description": "Binary array of shape (2, 19, 19): channel 0 = black stones, channel 1 = white stones"
            },
            "grid_corners": {
                "pixel_coordinates": grid_corners,
                "description": "Corner intersections of the 19x19 Go grid. Pixel coordinates are (x, y) in image space with origin at top-left"
            },
            "wooden_board_corners": {
                "pixel_coordinates": wooden_corners,
                "description": "Physical corners of the wooden board surface (extends beyond grid). Pixel coordinates are (x, y) in image space with origin at top-left"
            },
            "world_coordinates": rendered_image_data.metadata.get("board_corners_world", {}),
        },
        "metadata": {
            "rendering_successful": rendered_image_data.metadata.get("rendering_successful", False),
            "num_stones": rendered_image_data.metadata.get("num_stones", 0),
            "board_size": rendered_image_data.metadata.get("board_size", 19),
            "resolution": rendered_image_data.metadata.get("resolution", []),
            "samples": rendered_image_data.metadata.get("samples", 0)
        }
    }

    return manifest


def run_pipeline(module_aliases: List[str], input_source: Union[str, Path], height: int = 256, width: int = 256, numpos: int = 25) -> None:
    """Execute a data processing pipeline on input files or directories.

    Args:
        module_aliases: List of module aliases defining the pipeline stages
        input_source: Path to input file or directory containing .txt files
        height: Height of generated output images in pixels
        width: Width of generated output images in pixels
        numpos: Number of positions to process

    Raises:
        ValueError: If input source doesn't exist or contains no .txt files
        TypeError: If pipeline stages have incompatible types
    """
    project_root = Path(__file__).parent.parent
    run_id = str(uuid.uuid4())
    run_output_dir = project_root / "output" / "pipeline_runs" / run_id
    run_output_dir.mkdir(parents=True, exist_ok=True)

    module_classes = [load_module_class(alias) for alias in module_aliases]
    validate_pipeline_types(module_classes)

    modules = []
    for i, (alias, module_class) in enumerate(zip(module_aliases, module_classes)):
        module_output_dir = run_output_dir / alias
        module = module_class(height=height, width=width, output_dir=module_output_dir)
        modules.append(module)

    # Determine if input is a folder or a file
    input_path = Path(input_source)
    input_files = []

    # Check if this is a Go pipeline
    is_go_pipeline = any(alias in ['position_fetcher', 'position_preprocessor', 'position_processor', 'image_renderer']
                          for alias in module_aliases)

    if input_path.is_dir():
        # For Go pipeline, look for SGF files; for sandbox, look for txt files
        if is_go_pipeline:
            # Go pipeline - look for SGF files or directories containing them
            sgf_files = list(input_path.glob("**/*.sgf"))
            if sgf_files:
                input_files = sgf_files[:numpos]  # [input_path]  # Pass directory as single input for PositionFetcher
            else:
                # No SGF files found, pass the directory anyway - PositionFetcher will handle the error
                input_files = [input_path]
        else:
            # Sandbox pipeline - look for txt files
            input_files = list(input_path.glob("*.txt"))
            if not input_files:
                raise ValueError(f"No .txt files found in directory: {input_path}")
    elif input_path.is_file():
        input_files = [input_path]
    else:
        raise ValueError(f"Input source does not exist: {input_path}")

    run_data = {
        "pipeline_stages": module_aliases,
        "datapoints": {}
    }

    # Create manifests directory for Go pipeline
    manifests_dir = None
    if is_go_pipeline and 'image_renderer' in module_aliases:
        manifests_dir = run_output_dir / "manifests"
        manifests_dir.mkdir(exist_ok=True)

    pbar = tqdm(input_files, desc="Processing input files")
    # Process each input file
    for input_file in pbar:
        datapoint_id = create_datapoint_id()
        current_data = input_file

        run_data["datapoints"][datapoint_id] = {}

        # Run through the pipeline for this file
        for i, (alias, module) in enumerate(zip(module_aliases, modules)):
            filename = f"{datapoint_id}_{alias}.png"
            try:
                current_data = module.run(current_data, filename)
            except Exception as e:
                print(f"Error processing file {input_file.name} at module '{alias}': {e}")
                import traceback
                traceback.print_exc()
                continue

            # Store path in run_data
            if alias == 'image_renderer':
                # For image_renderer, store the annotated image path if available
                if hasattr(current_data, 'annotated_image_path') and current_data.annotated_image_path:
                    relative_path = current_data.annotated_image_path.relative_to(project_root)
                    run_data["datapoints"][datapoint_id][alias] = str(relative_path)
                else:
                    output_picture_path = module.output_dir / filename
                    relative_path = output_picture_path.relative_to(project_root)
                    run_data["datapoints"][datapoint_id][alias] = str(relative_path)
            else:
                # For other modules, use the standard output path
                output_picture_path = module.output_dir / filename
                relative_path = output_picture_path.relative_to(project_root)
                run_data["datapoints"][datapoint_id][alias] = str(relative_path)

        # Generate manifest file for Go pipeline after image_renderer completes
        if is_go_pipeline and 'image_renderer' in module_aliases and manifests_dir:
            try:
                manifest = _create_manifest_for_datapoint(
                    datapoint_id,
                    current_data,
                    run_output_dir,
                    project_root
                )
                manifest_path = manifests_dir / f"{datapoint_id}_manifest.json"
                with open(manifest_path, 'w') as f:
                    json.dump(manifest, f, indent=2)
                run_data["datapoints"][datapoint_id]["manifest"] = str(
                    manifest_path.relative_to(project_root)
                )
            except Exception as e:
                print(f"Warning: Could not create manifest for {datapoint_id}: {e}")

        print(f"Processed file: {input_file.name} -> Datapoint ID: {datapoint_id}")

    run_data_path = run_output_dir / "run_data.json"
    with open(run_data_path, 'w') as f:
        json.dump(run_data, f, indent=2)

    print(f"\nPipeline completed successfully!")
    print(f"Processed {len(input_files)} file(s)")
    print(f"Run ID: {run_id}")
    print(f"Run data saved to: {run_data_path}")
    if manifests_dir:
        print(f"Manifests saved to: {manifests_dir}")


def main():
    parser = argparse.ArgumentParser(description="Run data processing pipeline")
    parser.add_argument("modules", nargs="+", help="Pipeline module aliases")
    parser.add_argument("--input", required=True, help="Input data source")
    parser.add_argument("--height", type=int, default=256, help="Output image height")
    parser.add_argument("--width", type=int, default=256, help="Output image width")
    parser.add_argument("--numpos", type=int, default=25, help="Number of positions")

    args = parser.parse_args()

    input_source = args.input

    try:
        run_pipeline(args.modules, input_source, args.height, args.width, args.numpos)
    except Exception as e:
        print(f"Pipeline failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()