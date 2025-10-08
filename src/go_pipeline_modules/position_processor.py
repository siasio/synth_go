"""PositionProcessor module for generating 3D rendering parameters."""

import random
import numpy as np
from pathlib import Path
from typing import Any, Dict, Tuple
from PIL import Image, ImageDraw
import json

from abstract_pipeline_module import AbstractPipelineModule
from go_pipeline_data import ProcessedPosition, RenderingParameters, RenderingInput
from config import load_config


class PositionProcessor(AbstractPipelineModule[ProcessedPosition, RenderingInput]):
    """Generates random 3D rendering parameters for Go board visualization.

    This module takes a processed position and generates randomized parameters for:
    - Board appearance (thickness, color, texture)
    - Stone characteristics (shape, size, material)
    - Lighting setup (number, position, intensity)
    - Camera settings (position, angle, focal length)
    - Occlusion effects

    Input: ProcessedPosition with fine-grained coordinates
    Output: RenderingInput with complete parameter set for 3D rendering
    """

    def __init__(self, height: int, width: int, output_dir: Path) -> None:
        """Initialize the PositionProcessor module.

        Args:
            height: Height of generated output images in pixels
            width: Width of generated output images in pixels
            output_dir: Directory path for saving generated files
        """
        super().__init__(height, width, output_dir)
        self.config = load_config().position_processor
        random.seed(self.config.get('random_seed', 42))
        np.random.seed(self.config.get('random_seed', 42))

    def parse_input_data(self, input_data: ProcessedPosition) -> ProcessedPosition:
        """Parse and validate input processed position.

        Args:
            input_data: ProcessedPosition object

        Returns:
            Validated ProcessedPosition object

        Raises:
            ValueError: If input is invalid
        """
        if not isinstance(input_data, ProcessedPosition):
            raise ValueError("Input must be a ProcessedPosition object")

        if input_data.grid_size <= 0:
            raise ValueError("Grid size must be positive")

        if len(input_data.stone_coords) != len(input_data.stone_colors):
            raise ValueError("Stone coordinates and colors must have same length")

        return input_data

    def process_data(self, parsed_data: ProcessedPosition) -> RenderingInput:
        """Generate random rendering parameters for the position.

        Args:
            parsed_data: Validated ProcessedPosition

        Returns:
            RenderingInput with complete parameter set
        """
        rendering_params = self._generate_rendering_parameters()
        output_size = self._get_output_image_size()

        return RenderingInput(
            processed_position=parsed_data,
            rendering_params=rendering_params,
            output_image_size=output_size
        )

    def _generate_rendering_parameters(self) -> RenderingParameters:
        """Generate complete set of random rendering parameters.

        Returns:
            RenderingParameters with all randomized settings
        """
        board_config = self.config.get('board', {})
        lines_config = self.config.get('lines', {})
        stones_config = self.config.get('stones', {})
        lighting_config = self.config.get('lighting', {})
        camera_config = self.config.get('camera', {})
        occlusion_config = self.config.get('occlusion', {})

        return RenderingParameters(
            board_thickness=self._random_float_range(
                board_config.get('thickness_range', [0.5, 1.5])
            ),
            board_color=self._random_color_range(
                board_config.get('color_range', {
                    'r': [0.6, 0.9], 'g': [0.4, 0.7], 'b': [0.2, 0.5]
                })
            ),
            board_texture=self._generate_board_texture(board_config),
            line_thickness=self._random_float_range(
                lines_config.get('thickness_range', [0.1, 0.3])
            ),
            line_color=tuple(lines_config.get('color', [0.1, 0.1, 0.1])),
            black_stone_color=self._random_color_range(
                stones_config.get('black_color_range', {
                    'r': [0.05, 0.2], 'g': [0.05, 0.2], 'b': [0.05, 0.2]
                })
            ),
            white_stone_color=self._random_color_range(
                stones_config.get('white_color_range', {
                    'r': [0.8, 1.0], 'g': [0.8, 1.0], 'b': [0.8, 1.0]
                })
            ),
            stone_shape=random.choice(
                stones_config.get('shape_types', ['convex', 'semi_convex'])
            ),
            stone_radius_range=tuple(
                stones_config.get('radius_range', [0.4, 0.9])
            ),
            stone_thickness_range=tuple(
                stones_config.get('thickness_range', [0.2, 0.6])
            ),
            stone_radius_noise=stones_config.get('radius_noise_std', 0.05),
            stone_thickness_noise=stones_config.get('thickness_noise_std', 0.03),
            stone_position_noise=stones_config.get('position_noise_std', 0.3),
            lighting=self._generate_lighting_parameters(lighting_config),
            camera_params=self._generate_camera_parameters(camera_config),
            occlusion_params=self._generate_occlusion_parameters(occlusion_config)
        )

    def _random_float_range(self, range_tuple: Tuple[float, float]) -> float:
        """Generate random float within range.

        Args:
            range_tuple: (min_val, max_val)

        Returns:
            Random float in range
        """
        return random.uniform(range_tuple[0], range_tuple[1])

    def _random_color_range(self, color_range: Dict[str, Tuple[float, float]]) -> Tuple[float, float, float]:
        """Generate random RGB color within specified ranges.

        Args:
            color_range: Dict with 'r', 'g', 'b' keys mapping to (min, max) tuples

        Returns:
            RGB tuple with values in [0, 1]
        """
        r = self._random_float_range(color_range.get('r', [0.0, 1.0]))
        g = self._random_float_range(color_range.get('g', [0.0, 1.0]))
        b = self._random_float_range(color_range.get('b', [0.0, 1.0]))
        return (r, g, b)

    def _generate_board_texture(self, board_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate board texture parameters.

        Args:
            board_config: Board configuration

        Returns:
            Texture parameter dictionary
        """
        if board_config.get('texture_variation', True):
            return {
                'type': random.choice(['wood', 'marble', 'plastic']),
                'roughness': random.uniform(0.2, 0.8),
                'metallic': random.uniform(0.0, 0.3),
                'specular': random.uniform(0.2, 0.7),
                'normal_strength': random.uniform(0.5, 1.5)
            }
        else:
            return {
                'type': 'wood',
                'roughness': 0.5,
                'metallic': 0.1,
                'specular': 0.4,
                'normal_strength': 1.0
            }

    def _generate_lighting_parameters(self, lighting_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate lighting setup parameters.

        Args:
            lighting_config: Lighting configuration

        Returns:
            Lighting parameter dictionary
        """
        num_lights_range = lighting_config.get('num_lights_range', [1, 3])
        num_lights = random.randint(num_lights_range[0], num_lights_range[1])

        power_range = lighting_config.get('light_power_range', [500, 2000])
        pos_range = lighting_config.get('light_position_range', {
            'x': [-5, 5], 'y': [-5, 5], 'z': [2, 8]
        })

        lights = []
        for _ in range(num_lights):
            lights.append({
                'type': random.choice(['sun', 'area', 'point']),
                'power': random.uniform(power_range[0], power_range[1]),
                'position': (
                    self._random_float_range(pos_range['x']),
                    self._random_float_range(pos_range['y']),
                    self._random_float_range(pos_range['z'])
                ),
                'rotation': (
                    random.uniform(0, 360),
                    random.uniform(0, 360),
                    random.uniform(0, 360)
                ),
                'size': random.uniform(0.5, 3.0) if random.choice(['sun', 'area', 'point']) == 'area' else 1.0
            })

        return {
            'lights': lights,
            'world_color': (
                random.uniform(0.05, 0.15),
                random.uniform(0.05, 0.15),
                random.uniform(0.1, 0.2)
            ),
            'world_strength': random.uniform(0.1, 0.5)
        }

    def _generate_camera_parameters(self, camera_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate camera positioning and settings.

        Args:
            camera_config: Camera configuration

        Returns:
            Camera parameter dictionary
        """
        height_range = camera_config.get('height_range', [3, 10])
        angle_range = camera_config.get('angle_range', [0, 45])
        rotation_range = camera_config.get('rotation_range', [0, 360])
        focal_range = camera_config.get('focal_length_range', [35, 85])

        height = self._random_float_range(height_range)
        angle = np.radians(self._random_float_range(angle_range))
        rotation = np.radians(self._random_float_range(rotation_range))

        # Calculate camera position based on height and angle
        distance = height / np.sin(angle) if angle > 0 else height
        x = distance * np.cos(angle) * np.cos(rotation)
        y = distance * np.cos(angle) * np.sin(rotation)
        z = height

        return {
            'location': (x, y, z),
            'rotation': (angle, 0, rotation),
            'focal_length': self._random_float_range(focal_range),
            'sensor_width': 36.0,  # Standard full-frame sensor
            'clip_start': 0.1,
            'clip_end': 100.0
        }

    def _generate_occlusion_parameters(self, occlusion_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate occlusion effect parameters.

        Args:
            occlusion_config: Occlusion configuration

        Returns:
            Occlusion parameter dictionary
        """
        if not occlusion_config.get('enable', True):
            return {'enable': False}

        probability = occlusion_config.get('probability', 0.3)
        enable_occlusion = random.random() < probability

        if not enable_occlusion:
            return {'enable': False}

        max_fraction = occlusion_config.get('max_occluded_fraction', 0.2)

        return {
            'enable': True,
            'type': random.choice(['partial_shadow', 'object_overlay', 'perspective_cut']),
            'intensity': random.uniform(0.1, max_fraction),
            'position': (random.uniform(-1, 1), random.uniform(-1, 1)),
            'size': random.uniform(0.1, 0.5)
        }

    def _get_output_image_size(self) -> Tuple[int, int]:
        """Get output image size from configuration.

        Returns:
            (width, height) tuple for output image
        """
        config = load_config().image_renderer
        resolution = config.get('blender', {}).get('resolution', [512, 512])
        return tuple(resolution)

    def visualize_output_data(self, processed_data: RenderingInput, filename: str) -> None:
        """Generate visual representation of the rendering parameters.

        Args:
            processed_data: RenderingInput to visualize
            filename: Name for the output image file
        """
        # Create visualization showing parameter summary
        img = Image.new('RGB', (self.width, self.height), 'white')
        draw = ImageDraw.Draw(img)

        # Draw parameter summary
        y_offset = 10
        line_height = 15

        params = processed_data.rendering_params

        # Board parameters
        draw.text((10, y_offset), "BOARD PARAMETERS:", fill='black')
        y_offset += line_height
        draw.text((10, y_offset), f"Thickness: {params.board_thickness:.2f}", fill='black')
        y_offset += line_height

        # Draw board color sample
        color_rgb = tuple(int(c * 255) for c in params.board_color)
        draw.rectangle([200, y_offset-10, 230, y_offset+5], fill=color_rgb, outline='black')
        draw.text((240, y_offset-5), f"Color: RGB{params.board_color}", fill='black')
        y_offset += line_height * 2

        # Stone parameters
        draw.text((10, y_offset), "STONE PARAMETERS:", fill='black')
        y_offset += line_height
        draw.text((10, y_offset), f"Shape: {params.stone_shape}", fill='black')
        y_offset += line_height
        draw.text((10, y_offset), f"Radius: {params.stone_radius_range}", fill='black')
        y_offset += line_height

        # Draw stone color samples
        black_rgb = tuple(int(c * 255) for c in params.black_stone_color)
        white_rgb = tuple(int(c * 255) for c in params.white_stone_color)
        draw.rectangle([200, y_offset-10, 220, y_offset+5], fill=black_rgb, outline='gray')
        draw.rectangle([230, y_offset-10, 250, y_offset+5], fill=white_rgb, outline='gray')
        draw.text((260, y_offset-5), "Black / White", fill='black')
        y_offset += line_height * 2

        # Lighting parameters
        draw.text((10, y_offset), "LIGHTING:", fill='black')
        y_offset += line_height
        num_lights = len(params.lighting['lights'])
        draw.text((10, y_offset), f"Lights: {num_lights}", fill='black')
        y_offset += line_height * 2

        # Camera parameters
        draw.text((10, y_offset), "CAMERA:", fill='black')
        y_offset += line_height
        cam_loc = params.camera_params['location']
        draw.text((10, y_offset), f"Position: ({cam_loc[0]:.1f}, {cam_loc[1]:.1f}, {cam_loc[2]:.1f})", fill='black')
        y_offset += line_height
        draw.text((10, y_offset), f"Focal: {params.camera_params['focal_length']:.1f}mm", fill='black')
        y_offset += line_height * 2

        # Occlusion parameters
        draw.text((10, y_offset), "OCCLUSION:", fill='black')
        y_offset += line_height
        occ_enabled = params.occlusion_params.get('enable', False)
        draw.text((10, y_offset), f"Enabled: {occ_enabled}", fill='black')
        if occ_enabled:
            y_offset += line_height
            occ_type = params.occlusion_params.get('type', 'none')
            draw.text((10, y_offset), f"Type: {occ_type}", fill='black')

        # Add position info
        y_offset += line_height * 2
        stones_count = len(processed_data.processed_position.stone_coords)
        draw.text((10, y_offset), f"Stones to render: {stones_count}", fill='black')

        # Save visualization
        output_path = self.output_dir / filename
        img.save(output_path)

        # Also save parameters as JSON for debugging
        json_filename = filename.replace('.png', '_params.json')
        self._save_parameters_json(processed_data.rendering_params, json_filename)

    def _save_parameters_json(self, params: RenderingParameters, filename: str) -> None:
        """Save rendering parameters as JSON file.

        Args:
            params: RenderingParameters to save
            filename: Output filename
        """
        # Convert to serializable format
        params_dict = {
            'board_thickness': params.board_thickness,
            'board_color': params.board_color,
            'board_texture': params.board_texture,
            'line_thickness': params.line_thickness,
            'line_color': params.line_color,
            'black_stone_color': params.black_stone_color,
            'white_stone_color': params.white_stone_color,
            'stone_shape': params.stone_shape,
            'stone_radius_range': params.stone_radius_range,
            'stone_thickness_range': params.stone_thickness_range,
            'stone_radius_noise': params.stone_radius_noise,
            'stone_thickness_noise': params.stone_thickness_noise,
            'stone_position_noise': params.stone_position_noise,
            'lighting': params.lighting,
            'camera_params': params.camera_params,
            'occlusion_params': params.occlusion_params
        }

        output_path = self.output_dir / filename
        with open(output_path, 'w') as f:
            json.dump(params_dict, f, indent=2)

    def construct_output_data(self, processed_data: RenderingInput) -> RenderingInput:
        """Construct final output data.

        Args:
            processed_data: Processed rendering input

        Returns:
            The same RenderingInput object
        """
        return processed_data