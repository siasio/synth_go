"""ImageRenderer module for generating photorealistic Go board images using Blender."""

import os
import sys
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Any, Dict
import json
import numpy as np
from PIL import Image

from abstract_pipeline_module import AbstractPipelineModule
from go_pipeline_data import RenderingInput, RenderedImage
from config import load_config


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

        # Try to find Blender executable
        self.blender_path = self._find_blender_executable()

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

            # Copy results to output directory
            final_paths = self._copy_results_to_output(output_info, temp_path)

            return final_paths

    def _generate_blender_script(self, rendering_input: RenderingInput,
                               script_path: Path, temp_path: Path) -> None:
        """Generate Python script for Blender rendering.

        Args:
            rendering_input: Input data for rendering
            script_path: Path to save the script
            temp_path: Temporary directory path
        """
        position = rendering_input.processed_position
        params = rendering_input.rendering_params

        script_content = f'''
import bpy
import bmesh
import mathutils
import math
import json
from pathlib import Path

# Clear existing mesh objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Set render engine and GPU preferences
scene = bpy.context.scene
scene.render.engine = 'CYCLES'

# Enable GPU rendering if available
if {self.blender_config.get('use_gpu', True)}:
    try:
        bpy.context.preferences.addons['cycles'].preferences.compute_device_type = 'CUDA'
        bpy.context.preferences.addons['cycles'].preferences.get_devices()
        for device in bpy.context.preferences.addons['cycles'].preferences.devices:
            device.use = True
        scene.cycles.device = 'GPU'
    except:
        print("GPU not available, using CPU")
        scene.cycles.device = 'CPU'

# Set sampling
scene.cycles.samples = {self.blender_config.get('samples', 128)}

# Set resolution
scene.render.resolution_x = {rendering_input.output_image_size[0]}
scene.render.resolution_y = {rendering_input.output_image_size[1]}
scene.render.resolution_percentage = 100

# Set file format
scene.render.image_settings.file_format = '{self.blender_config.get('file_format', 'PNG')}'
scene.render.filepath = str(Path("{temp_path}") / "rendered_image.png")

# Create board
board_thickness = {params.board_thickness}
board_size = 18  # 19x19 board spans from -9 to +9

bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, -board_thickness/2))
board = bpy.context.active_object
board.scale = (board_size/2, board_size/2, board_thickness/2)
board.name = "GoBoard"

# Create board material
board_material = bpy.data.materials.new(name="BoardMaterial")
board_material.use_nodes = True
bsdf = board_material.node_tree.nodes["Principled BSDF"]
bsdf.inputs[0].default_value = {list(params.board_color) + [1.0]}  # Base Color
bsdf.inputs[2].default_value = {params.board_texture.get('metallic', 0.1)}  # Metallic
bsdf.inputs[7].default_value = {params.board_texture.get('roughness', 0.5)}  # Roughness
board.data.materials.append(board_material)

# Draw grid lines
line_thickness = {params.line_thickness}
line_color = {list(params.line_color) + [1.0]}

line_material = bpy.data.materials.new(name="LineMaterial")
line_material.use_nodes = True
line_bsdf = line_material.node_tree.nodes["Principled BSDF"]
line_bsdf.inputs[0].default_value = line_color

# Create line geometry (simplified as thin rectangles)
for i in range(19):
    coord = -9 + i
    # Vertical line
    bpy.ops.mesh.primitive_cube_add(size=1, location=(coord, 0, line_thickness/2))
    v_line = bpy.context.active_object
    v_line.scale = (line_thickness, board_size/2, line_thickness/2)
    v_line.data.materials.append(line_material)

    # Horizontal line
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, coord, line_thickness/2))
    h_line = bpy.context.active_object
    h_line.scale = (board_size/2, line_thickness, line_thickness/2)
    h_line.data.materials.append(line_material)

# Create stone materials
black_material = bpy.data.materials.new(name="BlackStoneMaterial")
black_material.use_nodes = True
black_bsdf = black_material.node_tree.nodes["Principled BSDF"]
black_bsdf.inputs[0].default_value = {list(params.black_stone_color) + [1.0]}
black_bsdf.inputs[7].default_value = 0.3  # Roughness

white_material = bpy.data.materials.new(name="WhiteStoneMaterial")
white_material.use_nodes = True
white_bsdf = white_material.node_tree.nodes["Principled BSDF"]
white_bsdf.inputs[0].default_value = {list(params.white_stone_color) + [1.0]}
white_bsdf.inputs[7].default_value = 0.3  # Roughness

# Add stones
stone_coords = {position.stone_coords}
stone_colors = {position.stone_colors}
grid_size = {position.grid_size}
intersection_spacing = 1.0  # Blender units per intersection

for (x, y), color in zip(stone_coords, stone_colors):
    # Convert grid coordinates to Blender world coordinates
    world_x = (x / grid_size * 2 - 1) * board_size / 2
    world_y = (y / grid_size * 2 - 1) * board_size / 2
    world_z = 0.1  # Slightly above board

    # Add random variations
    import random
    radius_base = random.uniform({params.stone_radius_range[0]}, {params.stone_radius_range[1]})
    radius_noise = random.gauss(0, {params.stone_radius_noise})
    radius = max(0.2, radius_base + radius_noise)

    thickness_base = random.uniform({params.stone_thickness_range[0]}, {params.stone_thickness_range[1]})
    thickness_noise = random.gauss(0, {params.stone_thickness_noise})
    thickness = max(0.1, thickness_base + thickness_noise)

    pos_noise_x = random.gauss(0, {params.stone_position_noise})
    pos_noise_y = random.gauss(0, {params.stone_position_noise})

    final_x = world_x + pos_noise_x * 0.1
    final_y = world_y + pos_noise_y * 0.1

    # Create stone shape
    if "{params.stone_shape}" == "convex":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(final_x, final_y, world_z))
        stone = bpy.context.active_object
        stone.scale = (1, 1, thickness)
    else:  # semi_convex
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(final_x, final_y, world_z))
        stone = bpy.context.active_object
        stone.scale = (1, 1, thickness * 0.7)

    # Apply material
    if color == 'B':
        stone.data.materials.append(black_material)
    else:
        stone.data.materials.append(white_material)

# Set up lighting
world = bpy.context.scene.world
world.use_nodes = True
world_nodes = world.node_tree.nodes
world_nodes.clear()

bg_node = world_nodes.new(type='ShaderNodeBackground')
output_node = world_nodes.new(type='ShaderNodeOutputWorld')
world.node_tree.links.new(bg_node.outputs['Background'], output_node.inputs['Surface'])

world_color = {list(params.lighting.get('world_color', [0.1, 0.1, 0.15]))}
world_strength = {params.lighting.get('world_strength', 0.3)}
bg_node.inputs['Color'].default_value = world_color + [1.0]
bg_node.inputs['Strength'].default_value = world_strength

# Add lights
lights_data = {params.lighting.get('lights', [])}
for i, light_data in enumerate(lights_data):
    light_type = light_data.get('type', 'sun').upper()
    location = light_data.get('position', (0, 0, 5))
    power = light_data.get('power', 1000)
    rotation = light_data.get('rotation', (0, 0, 0))

    bpy.ops.object.light_add(type=light_type, location=location)
    light = bpy.context.active_object
    light.data.energy = power
    light.rotation_euler = [math.radians(r) for r in rotation]

    if light_type == 'AREA':
        light.data.size = light_data.get('size', 2.0)

# Set up camera
camera_params = {params.camera_params}
location = camera_params.get('location', (5, 5, 5))
rotation = camera_params.get('rotation', (0, 0, 0))
focal_length = camera_params.get('focal_length', 50)

bpy.ops.object.camera_add(location=location)
camera = bpy.context.active_object
camera.rotation_euler = rotation
camera.data.lens = focal_length
camera.data.sensor_width = camera_params.get('sensor_width', 36)
camera.data.clip_start = camera_params.get('clip_start', 0.1)
camera.data.clip_end = camera_params.get('clip_end', 100)

# Point camera at board center
constraint = camera.constraints.new(type='TRACK_TO')
constraint.target = board
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

scene.camera = camera

# Handle occlusion if enabled
occlusion_params = {params.occlusion_params}
if occlusion_params.get('enable', False):
    occlusion_type = occlusion_params.get('type', 'partial_shadow')
    intensity = occlusion_params.get('intensity', 0.2)

    if occlusion_type == 'object_overlay':
        # Add a semi-transparent plane for occlusion
        position = occlusion_params.get('position', (0, 0))
        size = occlusion_params.get('size', 0.3)

        bpy.ops.mesh.primitive_plane_add(
            size=size * board_size,
            location=(position[0] * board_size/2, position[1] * board_size/2, 2)
        )
        occluder = bpy.context.active_object

        # Make it semi-transparent
        occ_material = bpy.data.materials.new(name="OccluderMaterial")
        occ_material.use_nodes = True
        occ_bsdf = occ_material.node_tree.nodes["Principled BSDF"]
        occ_bsdf.inputs[21].default_value = intensity  # Alpha
        occ_material.blend_method = 'BLEND'
        occluder.data.materials.append(occ_material)

# Render the image
bpy.ops.render.render(write_still=True)

# Save scene if requested
save_blend = {self.output_config.get('save_blend_files', False)}
if save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=str(Path("{temp_path}") / "scene.blend"))

# Save metadata
metadata = {{
    "rendering_successful": True,
    "num_stones": len(stone_coords),
    "board_size": board_size,
    "resolution": [scene.render.resolution_x, scene.render.resolution_y],
    "samples": scene.cycles.samples,
    "render_time": "unknown"  # Would need timer for actual time
}}

with open(Path("{temp_path}") / "metadata.json", "w") as f:
    json.dump(metadata, f, indent=2)

print("Rendering completed successfully!")
'''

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
            # Execute the generated script content directly
            script_path = temp_path / "render_script.py"
            with open(script_path, 'r') as f:
                script_content = f.read()

            exec(script_content)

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

    def _copy_results_to_output(self, output_info: Dict[str, Any], temp_path: Path) -> Dict[str, Any]:
        """Copy rendered results to final output directory.

        Args:
            output_info: Information about rendered files
            temp_path: Temporary directory path

        Returns:
            Dictionary with final file paths
        """
        final_paths = {}

        # Copy main image
        if output_info["image_path"] and Path(output_info["image_path"]).exists():
            final_image_path = self.output_dir / "rendered_image.png"
            shutil.copy2(output_info["image_path"], final_image_path)
            final_paths["image_path"] = final_image_path
        else:
            raise RuntimeError("Rendered image not found")

        # Copy metadata
        if output_info["metadata_path"] and Path(output_info["metadata_path"]).exists():
            final_metadata_path = self.output_dir / "metadata.json"
            shutil.copy2(output_info["metadata_path"], final_metadata_path)
            final_paths["metadata_path"] = final_metadata_path

        # Copy blend file if requested
        if output_info.get("blend_path") and Path(output_info["blend_path"]).exists():
            final_blend_path = self.output_dir / "scene.blend"
            shutil.copy2(output_info["blend_path"], final_blend_path)
            final_paths["blend_path"] = final_blend_path

        return final_paths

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
        # Load metadata if available
        metadata = {}
        if "metadata_path" in processed_data and processed_data["metadata_path"]:
            try:
                with open(processed_data["metadata_path"], 'r') as f:
                    metadata = json.load(f)
            except Exception as e:
                metadata = {"error": f"Could not load metadata: {e}"}

        return RenderedImage(
            image_path=processed_data.get("image_path"),
            ground_truth_path=processed_data.get("metadata_path"),  # Using metadata as ground truth
            rendering_params=None,  # Would need to pass through from input
            metadata=metadata
        )