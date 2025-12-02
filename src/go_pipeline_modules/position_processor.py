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
from board_geometry import create_board_geometry_from_config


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
        
        # Initialize board geometry with configured parameters
        self.board_geometry = create_board_geometry_from_config(self.config.get('board', {}))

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
        star_points_config = self.config.get('star_points', {})
        stones_config = self.config.get('stones', {})
        lighting_config = self.config.get('lighting', {})
        camera_config = self.config.get('camera', {})
        occlusion_config = self.config.get('occlusion', {})

        # Generate camera parameters first
        camera_params = self._generate_camera_parameters(camera_config)
        
        # Generate line thickness with Gaussian sampling
        line_thickness = self._sample_gaussian_clipped(
            lines_config.get('thickness_mean', 0.043),
            lines_config.get('thickness_std', 0.008),
            lines_config.get('thickness_range', [0.030, 0.060])
        )
        
        # Generate star points parameters
        star_points_enabled = random.random() < star_points_config.get('enabled_probability', 0.7)
        star_point_diameter = self._sample_gaussian_clipped(
            star_points_config.get('diameter_mean', 0.17),
            star_points_config.get('diameter_std', 0.03),
            star_points_config.get('diameter_range', [0.13, 0.22])
        )
        
        # Generate stone shape and its parameters
        stone_shape, stone_shape_params = self._generate_stone_shape_parameters(stones_config)
        
        # Generate stone radius ranges (white and black different)
        white_radius_range = self._generate_white_stone_radius(stones_config)
        black_radius_range = self._generate_black_stone_radius(stones_config)
        
        # Generate stone thickness with Gaussian sampling
        stone_thickness_mean = stones_config.get('thickness_mean', 0.35)
        stone_thickness_std = stones_config.get('thickness_std', 0.05)

        return RenderingParameters(
            board_thickness=self._random_float_range(
                board_config.get('board_thickness_range', [4.0, 14.0])
            ),
            board_color=self._random_color_range(
                board_config.get('color_range', {
                    'r': [0.6, 0.9], 'g': [0.4, 0.7], 'b': [0.2, 0.5]
                })
            ),
            board_texture=self._generate_board_texture(board_config),
            line_thickness=line_thickness,
            line_color=tuple(lines_config.get('color', [0.1, 0.1, 0.1])),
            star_points_enabled=star_points_enabled,
            star_point_diameter=star_point_diameter,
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
            stone_shape=stone_shape,
            stone_shape_params=stone_shape_params,
            white_stone_radius_range=white_radius_range,
            black_stone_radius_range=black_radius_range,
            stone_thickness_mean=stone_thickness_mean,
            stone_thickness_std=stone_thickness_std,
            stone_radius_noise=stones_config.get('radius_noise_std', 0.01),
            stone_position_noise=stones_config.get('position_noise_std', 0.07),
            stone_position_noise_max_clip=stones_config.get('position_noise_max_clip', 0.15),
            lighting=self._generate_lighting_parameters(lighting_config),
            camera_params=camera_params,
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

    def _sample_gaussian_clipped(
        self, mean: float, std: float, clip_range: Tuple[float, float]
    ) -> float:
        """Sample from Gaussian distribution with clipping.

        Args:
            mean: Mean of the Gaussian distribution
            std: Standard deviation
            clip_range: (min, max) for clipping

        Returns:
            Sampled and clipped value
        """
        value = random.gauss(mean, std)
        return max(clip_range[0], min(clip_range[1], value))

    def _generate_stone_shape_parameters(
        self, stones_config: Dict[str, Any]
    ) -> Tuple[str, Dict[str, float]]:
        """Generate stone shape type and shape-specific parameters.

        Args:
            stones_config: Stone configuration dictionary

        Returns:
            Tuple of (shape_type, shape_params)
        """
        shape_types = stones_config.get('shape_types', ['double_convex', 'semi_convex'])
        shape_probs = stones_config.get('shape_probability', [0.5, 0.5])
        
        # Choose shape based on probabilities
        shape = random.choices(shape_types, weights=shape_probs)[0]
        
        # Generate shape-specific parameters
        shape_params = {}
        if shape == 'semi_convex':
            # Semi-convex: flat bottom, curved top
            top_scale_range = stones_config.get('semi_convex_top_scale', [0.3, 0.5])
            shape_params['top_scale'] = self._random_float_range(top_scale_range)
        elif shape == 'double_convex':
            # Double-convex: lens-shaped, curved both sides
            scale_range = stones_config.get('double_convex_scale', [0.4, 0.6])
            shape_params['scale'] = self._random_float_range(scale_range)
        
        return shape, shape_params

    def _generate_white_stone_radius(
        self, stones_config: Dict[str, Any]
    ) -> Tuple[float, float]:
        """Generate radius range for white stones.

        Args:
            stones_config: Stone configuration dictionary

        Returns:
            (min_radius, max_radius) tuple
        """
        radius_range = stones_config.get('white_radius_range', [0.44, 0.49])
        # Pick a specific range for this sample (allows per-image variation)
        min_r = self._random_float_range([radius_range[0], radius_range[0] + 0.02])
        max_r = self._random_float_range([radius_range[1] - 0.02, radius_range[1]])
        return (min_r, max_r)

    def _generate_black_stone_radius(
        self, stones_config: Dict[str, Any]
    ) -> Tuple[float, float]:
        """Generate radius range for black stones (slightly larger than white).

        Args:
            stones_config: Stone configuration dictionary

        Returns:
            (min_radius, max_radius) tuple
        """
        radius_range = stones_config.get('black_radius_range', [0.45, 0.50])
        # Pick a specific range for this sample (allows per-image variation)
        min_r = self._random_float_range([radius_range[0], radius_range[0] + 0.02])
        max_r = self._random_float_range([radius_range[1] - 0.02, radius_range[1]])
        return (min_r, max_r)

    def _generate_stone_parameters(
        self,
        stones_config: Dict[str, Any],
        camera_params: Dict[str, Any]
    ) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """Generate stone sizing parameters with perspective awareness.

        Stone sizes are constrained to never exceed the distance between 
        intersections, accounting for perspective projection effects.
        Stones further from camera appear smaller, so base radius is chosen
        conservatively to ensure safety margin even at edge of board.

        Args:
            stones_config: Stone configuration dictionary
            camera_params: Camera parameters (position, focal length, etc.)

        Returns:
            Tuple of (stone_radius_range, stone_thickness_range)

        Raises:
            ValueError: If configuration is invalid
        """
        # Get base radius range from config
        base_radius_min, base_radius_max = stones_config.get('radius_range', [0.4, 0.85])
        
        # Validate that max radius doesn't exceed intersection spacing
        # Intersection spacing is 1.0, so max safe radius is < 0.95
        if base_radius_max > 0.95:
            base_radius_max = 0.95
        if base_radius_min > base_radius_max:
            base_radius_min = base_radius_max * 0.8
        
        # For this implementation, we pick fixed radius range for each sample
        # Perspective correction will happen per-stone in the renderer
        # based on actual stone position relative to camera
        stone_radius_min = self._random_float_range([base_radius_min - 0.05, base_radius_min])
        stone_radius_max = self._random_float_range([base_radius_max - 0.05, base_radius_max])
        
        # Ensure min < max
        if stone_radius_min > stone_radius_max:
            stone_radius_min, stone_radius_max = stone_radius_max, stone_radius_min
        
        # Clamp to valid range
        stone_radius_min = max(0.3, min(0.85, stone_radius_min))
        stone_radius_max = max(0.3, min(0.95, stone_radius_max))
        
        # Ensure proper ordering
        if stone_radius_min > stone_radius_max:
            stone_radius_min = stone_radius_max * 0.9
        
        stone_radius_range = (stone_radius_min, stone_radius_max)
        
        # Thickness fraction of diameter (lenticular shape like real stones)
        thickness_fraction_min, thickness_fraction_max = stones_config.get(
            'thickness_fraction_range', [0.4, 0.6]
        )
        
        # Convert to actual thickness by multiplying diameter (2 * radius)
        # Use mean radius for calculation
        mean_radius = (stone_radius_range[0] + stone_radius_range[1]) / 2
        mean_diameter = 2 * mean_radius
        
        stone_thickness_min = mean_diameter * thickness_fraction_min
        stone_thickness_max = mean_diameter * thickness_fraction_max
        
        stone_thickness_range = (stone_thickness_min, stone_thickness_max)
        
        return stone_radius_range, stone_thickness_range

    def _generate_board_texture(self, board_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate board texture parameters for realistic wood appearance.

        Real Go boards are made of wood (typically kaya), which is:
        - Non-metallic (metallic = 0.0)
        - Fairly rough/matte (roughness 0.7-0.9)
        - Low specular reflectance
        
        Args:
            board_config: Board configuration

        Returns:
            Texture parameter dictionary
        """
        if board_config.get('texture_variation', True):
            return {
                'type': 'wood',  # Go boards are always wood
                'roughness': random.uniform(0.65, 0.85),  # Matte wood finish
                'metallic': 0.0,  # Wood is non-metallic
                'specular': random.uniform(0.15, 0.35),  # Low specular for wood
                'normal_strength': random.uniform(0.3, 0.8)  # Subtle wood grain
            }
        else:
            return {
                'type': 'wood',
                'roughness': 0.75,
                'metallic': 0.0,
                'specular': 0.25,
                'normal_strength': 0.5
            }

    def _generate_lighting_parameters(self, lighting_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate lighting setup parameters.

        Lighting is carefully configured to:
        - Avoid washing out dark stone colors
        - Provide sufficient illumination for all board areas
        - Create realistic shadows and depth

        Args:
            lighting_config: Lighting configuration

        Returns:
            Lighting parameter dictionary
        """
        num_lights_range = lighting_config.get('num_lights_range', [1, 2])
        num_lights = random.randint(num_lights_range[0], num_lights_range[1])

        # Power ranges differ significantly by light type in Blender:
        # - SUN: 0.5-3.0 (watts/m²) - simulates distant sun
        # - POINT: 15-40 (watts) - omnidirectional point light with smooth falloff
        sun_power_range = lighting_config.get('sun_power_range', [0.8, 2.5])
        area_power_range = lighting_config.get('area_power_range', [100, 300])
        
        pos_range = lighting_config.get('light_position_range', {
            'x': [-4, 4], 'y': [-4, 4], 'z': [3, 6]
        })

        lights = []
        for _ in range(num_lights):
            light_type = random.choice(['sun', 'point'])
            
            # Use appropriate power range based on light type
            if light_type == 'sun':
                power = random.uniform(sun_power_range[0], sun_power_range[1])
            else:  # point
                power = random.uniform(area_power_range[0], area_power_range[1])
            
            light_dict = {
                'type': light_type,
                'power': power,
                'position': (
                    self._random_float_range(pos_range['x']),
                    self._random_float_range(pos_range['y']),
                    self._random_float_range(pos_range['z'])
                )
            }
            
            # For point lights, add smooth falloff radius for gradual transitions
            if light_type == 'point':
                # Falloff radius determines how gradually light fades with distance
                # Larger radius = smoother, more gradual falloff
                light_dict['shadow_soft_size'] = random.uniform(0.5, 1.5)  # Soft shadow radius
            
            lights.append(light_dict)

        # World strength controls ambient lighting
        # Lower values prevent washing out colors
        world_strength_range = lighting_config.get('world_strength_range', [0.15, 0.35])
        world_strength = random.uniform(world_strength_range[0], world_strength_range[1])

        return {
            'lights': lights,
            'world_color': (
                random.uniform(0.05, 0.12),
                random.uniform(0.05, 0.12),
                random.uniform(0.08, 0.18)
            ),
            'world_strength': world_strength
        }

    def _generate_camera_parameters(self, camera_config: Dict[str, Any]) -> Dict[str, Any]:
        """Generate camera positioning and settings.

        Uses board geometry to ensure calculated distance provides full board visibility.

        Args:
            camera_config: Camera configuration

        Returns:
            Camera parameter dictionary
        """
        height_range = camera_config.get('height_range', [3, 10])
        angle_range = camera_config.get('angle_range', [0, 45])
        rotation_range = camera_config.get('rotation_range', [0, 360])
        focal_range = camera_config.get('focal_length_range', [35, 85])
        frustum_margin = camera_config.get('frustum_margin', 1.2)

        height = self._random_float_range(height_range)
        angle = np.radians(self._random_float_range(angle_range))
        rotation = np.radians(self._random_float_range(rotation_range))
        focal_length = self._random_float_range(focal_range)

        # Calculate distance to ensure full board visibility
        # Using board geometry for robust calculation
        auto_distance = camera_config.get('auto_distance_calculation', True)
        
        if auto_distance:
            angle_deg = np.degrees(angle)
            distance = self.board_geometry.calculate_camera_distance(
                focal_length_mm=focal_length,
                viewing_angle_deg=angle_deg,
                sensor_width_mm=36.0,
                frustum_margin=frustum_margin
            )
        else:
            # Fallback to old calculation if auto distance is disabled
            distance = height / np.sin(angle) if angle > 0 else height

        # Calculate camera position based on height, angle, and distance
        # The distance is the total distance from camera to board center
        # We need to decompose this into x, y, z coordinates
        
        # At angle above horizontal, we have:
        # z = distance * sin(angle)
        # horizontal_distance = distance * cos(angle)
        
        z_component = distance * np.sin(angle)
        horiz_distance = distance * np.cos(angle)
        
        # Now distribute horizontal distance by rotation angle
        x = horiz_distance * np.cos(rotation)
        y = horiz_distance * np.sin(rotation)
        z = max(height, z_component)  # Ensure z is at least the requested height

        return {
            'location': (x, y, z),
            'rotation': (angle, 0, rotation),
            'focal_length': focal_length,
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
        draw.text((10, y_offset), f"White R: {params.white_stone_radius_range}", fill='black')
        y_offset += line_height
        draw.text((10, y_offset), f"Black R: {params.black_stone_radius_range}", fill='black')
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
            'white_stone_radius_range': params.white_stone_radius_range,
            'black_stone_radius_range': params.black_stone_radius_range,
            'stone_thickness_mean': params.stone_thickness_mean,
            'stone_thickness_std': params.stone_thickness_std,
            'stone_radius_noise': params.stone_radius_noise,
            'stone_position_noise': params.stone_position_noise,
            'star_points_enabled': params.star_points_enabled,
            'star_point_diameter': params.star_point_diameter,
            'stone_shape_params': params.stone_shape_params,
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