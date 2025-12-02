"""ImageRenderer module for generating photorealistic Go board images using Blender."""

import os
import sys
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Any, Dict, Tuple
import json
import numpy as np
from PIL import Image

from abstract_pipeline_module import AbstractPipelineModule
from go_pipeline_data import RenderingInput, RenderedImage
from config import load_config
from board_geometry import create_board_geometry_from_config
from blender_script_generator import generate_blender_script


class ImageRenderer(AbstractPipelineModule[RenderingInput, RenderedImage]):
    """Renders photorealistic Go board images using Blender.

    This module takes rendering parameters and creates 3D scenes in Blender,
    rendering them to high-quality images. It handles:
    - 3D board and stone geometry generation
    - Material and texture application
    - Lighting setup
    - Camera positioning
    - GPU-accelerated rendering

    Input: RenderingInput with complete parameter set
    Output: RenderedImage with paths to generated files
    """

    def __init__(self, height: int, width: int, output_dir: Path) -> None:
        """Initialize the ImageRenderer module.

        Args:
            height: Height of generated output images in pixels
            width: Width of generated output images in pixels
            output_dir: Directory path for saving generated files
        """
        super().__init__(height, width, output_dir)
        self.config = load_config().image_renderer
        self.blender_config = self.config.get('blender', {})
        self.output_config = self.config.get('output', {})

        # Initialize board geometry for rendering calculations
        position_processor_config = load_config().position_processor
        self.board_geometry = create_board_geometry_from_config(
            position_processor_config.get('board', {})
        )

        # Try to find Blender executable
        self.blender_path = self._find_blender_executable()
        
        # Storage for current filename
        self._current_filename = None

    def run(self, input_data: RenderingInput, filename: str) -> RenderedImage:
        """Execute the complete pipeline for given input data.

        Args:
            input_data: Input data of RenderingInput type
            filename: Name for the output visualization file

        Returns:
            Processed RenderedImage output
        """
        # Store filename for use in process_data
        self._current_filename = filename
        return super().run(input_data, filename)

    def _find_blender_executable(self) -> str:
        """Find Blender executable path.

        Returns:
            Path to Blender executable

        Raises:
            RuntimeError: If Blender is not found
        """
        # Common Blender installation paths
        common_paths = [
            'blender',  # In PATH
            '/usr/bin/blender',
            '/usr/local/bin/blender',
            '/Applications/Blender.app/Contents/MacOS/Blender',
            'C:\\Program Files\\Blender Foundation\\Blender\\blender.exe',
            'C:\\Program Files (x86)\\Blender Foundation\\Blender\\blender.exe'
        ]

        for path in common_paths:
            if shutil.which(path):
                return path

        # Try to install bpy in current environment
        try:
            import bpy
            return 'bpy'  # Use Python API directly
        except ImportError:
            pass

        raise RuntimeError(
            "Blender not found. Please install Blender or run 'pip install bpy' "
            "in your conda environment for GPU support."
        )

    def parse_input_data(self, input_data: RenderingInput) -> RenderingInput:
        """Parse and validate input rendering data.

        Args:
            input_data: RenderingInput object

        Returns:
            Validated RenderingInput object

        Raises:
            ValueError: If input is invalid
        """
        if not isinstance(input_data, RenderingInput):
            raise ValueError("Input must be a RenderingInput object")

        if not input_data.processed_position:
            raise ValueError("RenderingInput must contain a processed position")

        if not input_data.rendering_params:
            raise ValueError("RenderingInput must contain rendering parameters")

        return input_data

    def process_data(self, parsed_data: RenderingInput) -> Dict[str, Any]:
        """Generate 3D scene and render image using Blender.

        Args:
            parsed_data: Validated RenderingInput

        Returns:
            Dictionary with rendered image information
        """
        # Store the current filename for use in _copy_results_to_output
        # This is set by the run() method before calling process_data
        current_filename = getattr(self, '_current_filename', 'default_image_renderer.png')
        
        # Create temporary directory for Blender files
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Generate Blender script
            script_path = temp_path / "render_script.py"
            self._generate_blender_script(parsed_data, script_path, temp_path)

            # Execute Blender rendering
            if self.blender_path == 'bpy':
                # Use Python bpy API directly
                output_info = self._render_with_bpy(parsed_data, temp_path)
            else:
                # Use Blender executable
                output_info = self._render_with_blender_executable(script_path, temp_path)

            # Copy results to output directory with unique filenames
            final_paths = self._copy_results_to_output(output_info, temp_path, current_filename)
            datapoint_id = final_paths["datapoint_id"]

            # Get metadata from memory (no longer saved as file)
            metadata = final_paths["metadata_dict"]

            # Create annotated visualization with corner markers
            annotated_path = self._create_annotated_visualization(
                final_paths["image_path"],
                metadata,
                f"{datapoint_id}_annotated.png"
            )
            final_paths["annotated_image_path"] = annotated_path

            # Save ground truth data (position array and corners)
            numpy_path, ground_truth_dict = self._save_ground_truth_data(
                parsed_data,
                metadata,
                datapoint_id
            )
            final_paths["ground_truth_numpy_path"] = numpy_path
            final_paths["ground_truth_dict"] = ground_truth_dict

            # Store rendering input for later use
            final_paths["rendering_input"] = parsed_data

            return final_paths

    def _generate_blender_script(self, rendering_input: RenderingInput,
                               script_path: Path, temp_path: Path) -> None:
        """Generate Python script for Blender rendering.

        Uses the blender_script_generator module to create a proper rendering script
        with correct board geometry, line endpoints, stone sizing, and camera distance.

        Args:
            rendering_input: Input data for rendering
            script_path: Path to save the script
            temp_path: Temporary directory path
        """
        script_content = generate_blender_script(
            rendering_input=rendering_input,
            board_geometry=self.board_geometry,
            blender_config=self.blender_config,
            output_config=self.output_config,
            temp_path=temp_path
        )

        # Write script to file
        with open(script_path, 'w') as f:
            f.write(script_content)

    def _render_with_bpy(self, rendering_input: RenderingInput, temp_path: Path) -> Dict[str, Any]:
        """Render using bpy Python API directly.

        Args:
            rendering_input: Input data for rendering
            temp_path: Temporary directory path

        Returns:
            Dictionary with output information
        """
        try:
            import bpy
            # Read and execute the generated script in proper Blender context
            script_path = temp_path / "render_script.py"
            
            # Execute the script with proper namespace
            script_namespace = {
                'bpy': bpy,
                '__name__': '__main__',
                '__file__': str(script_path),
                'Path': Path,  # Make Path available in script
            }
            
            with open(script_path, 'r') as f:
                script_content = f.read()

            # Execute script in proper context with error handling
            try:
                exec(script_content, script_namespace)
            except Exception as e:
                # Print script for debugging if execution fails
                print(f"ERROR executing Blender script: {e}")
                print("Script content (first 100 lines):")
                for i, line in enumerate(script_content.split('\n')[:100]):
                    print(f"{i+1:3d}: {line}")
                raise

            return {
                "image_path": temp_path / "rendered_image.png",
                "metadata_path": temp_path / "metadata.json",
                "blend_path": temp_path / "scene.blend" if self.output_config.get('save_blend_files', False) else None
            }
        except ImportError:
            raise RuntimeError("bpy module not available. Please install Blender Python API.")
        except Exception as e:
            raise RuntimeError(f"Rendering failed with bpy: {e}")

    def _render_with_blender_executable(self, script_path: Path, temp_path: Path) -> Dict[str, Any]:
        """Render using Blender executable.

        Args:
            script_path: Path to the Blender script
            temp_path: Temporary directory path

        Returns:
            Dictionary with output information

        Raises:
            RuntimeError: If rendering fails
        """
        try:
            # Run Blender in background mode
            cmd = [
                self.blender_path,
                "--background",
                "--python", str(script_path)
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )

            if result.returncode != 0:
                raise RuntimeError(f"Blender rendering failed: {result.stderr}")

            return {
                "image_path": temp_path / "rendered_image.png",
                "metadata_path": temp_path / "metadata.json",
                "blend_path": temp_path / "scene.blend" if self.output_config.get('save_blend_files', False) else None
            }

        except subprocess.TimeoutExpired:
            raise RuntimeError("Blender rendering timed out")
        except Exception as e:
            raise RuntimeError(f"Failed to execute Blender: {e}")

    def _copy_results_to_output(
        self,
        output_info: Dict[str, Any],
        temp_path: Path,
        base_filename: str
    ) -> Dict[str, Any]:
        """Copy rendered results to final output directory.

        Args:
            output_info: Information about rendered files
            temp_path: Temporary directory path
            base_filename: Base filename (includes datapoint_id)

        Returns:
            Dictionary with final file paths and metadata
        """
        final_paths = {}

        # Extract datapoint_id from filename (format: datapoint_id_image_renderer.png)
        datapoint_id = base_filename.replace("_image_renderer.png", "")

        # Copy main image (only _image_renderer.png, no _rendered.png)
        image_path = Path(output_info["image_path"])
        if image_path.exists():
            final_image_path = self.output_dir / f"{datapoint_id}_image_renderer.png"
            shutil.copy2(image_path, final_image_path)
            final_paths["image_path"] = final_image_path
        else:
            raise RuntimeError(f"Rendered image not found at {image_path}")

        # Load metadata into memory instead of saving file
        metadata_path = Path(output_info["metadata_path"])
        if metadata_path.exists():
            with open(metadata_path, 'r') as f:
                metadata_dict = json.load(f)
            final_paths["metadata_dict"] = metadata_dict
        else:
            raise RuntimeError(f"Metadata file not found at {metadata_path}")

        # Copy blend file if requested
        if output_info.get("blend_path") and Path(output_info["blend_path"]).exists():
            final_blend_path = self.output_dir / f"{datapoint_id}_scene.blend"
            shutil.copy2(output_info["blend_path"], final_blend_path)
            final_paths["blend_path"] = final_blend_path

        final_paths["datapoint_id"] = datapoint_id
        return final_paths

    def _create_annotated_visualization(
        self,
        image_path: Path,
        metadata: Dict[str, Any],
        output_filename: str
    ) -> Path:
        """Create annotated image with board corners marked.

        Args:
            image_path: Path to the rendered image
            metadata: Metadata containing board corner coordinates
            output_filename: Name for the output file

        Returns:
            Path to the annotated image
        """
        from PIL import ImageDraw, ImageFont

        # Load the rendered image
        img = Image.open(image_path)
        draw = ImageDraw.Draw(img)

        # Get corner coordinates from metadata
        corners = metadata.get('board_corners_pixel', {})

        # Grid corners (green with labels)
        grid_corners = {
            'grid_top_left': 'Top-Left',
            'grid_top_right': 'Top-Right',
            'grid_bottom_left': 'Bottom-Left',
            'grid_bottom_right': 'Bottom-Right'
        }
        
        # Wooden board corners (red, no labels)
        wood_corners = [
            'wood_top_left',
            'wood_top_right',
            'wood_bottom_left',
            'wood_bottom_right'
        ]

        # Marker size (half of original)
        marker_radius = 4

        # Try to use a smaller font (half of original size)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 10)
        except:
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 10)
            except:
                font = ImageFont.load_default()

        # Draw wooden board corners first (red, smaller, no labels)
        for corner_name in wood_corners:
            if corner_name in corners:
                x, y = corners[corner_name]
                draw.ellipse(
                    [x - marker_radius, y - marker_radius,
                     x + marker_radius, y + marker_radius],
                    fill='red',
                    outline='white',
                    width=1
                )

        # Draw grid corners with labels (green)
        for corner_name, label in grid_corners.items():
            if corner_name in corners:
                x, y = corners[corner_name]

                # Draw circle marker
                draw.ellipse(
                    [x - marker_radius, y - marker_radius,
                     x + marker_radius, y + marker_radius],
                    fill='green',
                    outline='white',
                    width=1
                )

                # Position text based on corner location
                text_offset_x, text_offset_y = 0, 0
                if 'left' in corner_name:
                    text_offset_x = marker_radius + 3
                else:  # right
                    text_offset_x = -(marker_radius + 3)
                    # Measure text width to align right
                    try:
                        bbox = draw.textbbox((0, 0), label, font=font)
                        text_width = bbox[2] - bbox[0]
                        text_offset_x -= text_width
                    except:
                        text_offset_x -= len(label) * 5  # Rough estimate

                if 'top' in corner_name:
                    text_offset_y = -(marker_radius + 12)
                else:  # bottom
                    text_offset_y = marker_radius + 3

                # Draw text with black outline for visibility
                text_x = x + text_offset_x
                text_y = y + text_offset_y

                # Draw outline
                for dx in [-1, 0, 1]:
                    for dy in [-1, 0, 1]:
                        if dx != 0 or dy != 0:
                            draw.text((text_x + dx, text_y + dy), label, fill='black', font=font)

                # Draw main text
                draw.text((text_x, text_y), label, fill='green', font=font)

        # Save annotated image
        output_path = self.output_dir / output_filename
        img.save(output_path)
        return output_path

    def _save_ground_truth_data(
        self,
        rendering_input: RenderingInput,
        metadata: Dict[str, Any],
        datapoint_id: str
    ) -> Tuple[Path, Dict[str, Any]]:
        """Save ground truth data including position array and corner coordinates.

        Args:
            rendering_input: Input data containing the position
            metadata: Metadata with corner coordinates
            datapoint_id: Unique identifier for this datapoint

        Returns:
            Tuple of (numpy_array_path, ground_truth_dict)
        """
        # Convert position to binary channel format
        position_array = rendering_input.processed_position.original_position.to_binary_channels()

        # Save numpy array with unique filename
        numpy_path = self.output_dir / f"{datapoint_id}_ground_truth.npy"
        np.save(numpy_path, position_array)

        # Extract corner coordinates
        corners = metadata.get('board_corners_pixel', {})

        # Create ground truth dictionary for manifest
        ground_truth_dict = {
            'position_array_path': str(numpy_path),
            'position_array_shape': list(position_array.shape),
            'board_corners_pixel': corners,
            'board_corners_world': metadata.get('board_corners_world', {})
        }

        return numpy_path, ground_truth_dict

    def visualize_output_data(self, processed_data: Dict[str, Any], filename: str) -> None:
        """Generate visualization showing the rendered result.

        Args:
            processed_data: Processed rendering data
            filename: Name for the output image file
        """
        # If we have the rendered image, create a thumbnail
        if "image_path" in processed_data and processed_data["image_path"]:
            try:
                rendered_img = Image.open(processed_data["image_path"])

                # Create thumbnail that fits in our output size
                thumbnail_size = (self.width, self.height)
                rendered_img.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)

                # Create new image with white background
                viz_img = Image.new('RGB', (self.width, self.height), 'white')

                # Center the thumbnail
                x_offset = (self.width - rendered_img.width) // 2
                y_offset = (self.height - rendered_img.height) // 2
                viz_img.paste(rendered_img, (x_offset, y_offset))

                # Save visualization
                output_path = self.output_dir / filename
                viz_img.save(output_path)

            except Exception as e:
                # Fallback: create error message image
                self._create_error_visualization(f"Could not load rendered image: {e}", filename)
        else:
            self._create_error_visualization("No rendered image found", filename)

    def _create_error_visualization(self, error_message: str, filename: str) -> None:
        """Create an error visualization image.

        Args:
            error_message: Error message to display
            filename: Output filename
        """
        img = Image.new('RGB', (self.width, self.height), 'white')
        # For simplicity, just save a white image with error in filename
        output_path = self.output_dir / filename
        img.save(output_path)

    def construct_output_data(self, processed_data: Dict[str, Any]) -> RenderedImage:
        """Construct final output data.

        Args:
            processed_data: Processed rendering data

        Returns:
            RenderedImage with file paths and metadata
        """
        from go_pipeline_data import GroundTruthData, BoardCorners

        # Load metadata from memory (no longer from file)
        metadata = processed_data.get("metadata_dict", {})

        # Extract ground truth information
        ground_truth_dict = processed_data.get("ground_truth_dict", {})
        corners_pixel = ground_truth_dict.get("board_corners_pixel", {})

        # Create BoardCorners object using grid_* keys
        board_corners = BoardCorners(
            top_left=tuple(corners_pixel.get("grid_top_left", [0.0, 0.0])),
            top_right=tuple(corners_pixel.get("grid_top_right", [0.0, 0.0])),
            bottom_left=tuple(corners_pixel.get("grid_bottom_left", [0.0, 0.0])),
            bottom_right=tuple(corners_pixel.get("grid_bottom_right", [0.0, 0.0]))
        )

        # Load position array
        position_array = None
        if "ground_truth_numpy_path" in processed_data:
            try:
                position_array = np.load(processed_data["ground_truth_numpy_path"])
            except Exception as e:
                print(f"Warning: Could not load ground truth array: {e}")
                position_array = np.zeros((2, 19, 19), dtype=np.float32)

        # Create GroundTruthData object
        ground_truth = GroundTruthData(
            position_array=position_array,
            board_corners=board_corners,
            position_array_path=processed_data.get("ground_truth_numpy_path")
        )

        # Get rendering params from stored input
        rendering_params = None
        if "rendering_input" in processed_data:
            rendering_params = processed_data["rendering_input"].rendering_params

        return RenderedImage(
            image_path=processed_data.get("image_path"),
            ground_truth=ground_truth,
            rendering_params=rendering_params,
            metadata=metadata,
            annotated_image_path=processed_data.get("annotated_image_path")
        )