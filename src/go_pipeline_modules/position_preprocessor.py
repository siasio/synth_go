"""PositionPreprocessor module for converting Go positions to fine-grained grids."""

import numpy as np
from pathlib import Path
from typing import Any, List, Tuple
from PIL import Image, ImageDraw

from abstract_pipeline_module import AbstractPipelineModule
from go_pipeline_data import GoPosition, ProcessedPosition
from config import load_config
from board_geometry import create_board_geometry_from_config


class PositionPreprocessor(AbstractPipelineModule[GoPosition, ProcessedPosition]):
    """Preprocesses Go positions into fine-grained grids with intersection and stone coordinates.

    This module takes a Go position and converts it to a higher resolution grid where:
    - Intersections are marked at regular intervals
    - Stone positions include realistic noise
    - Ground truth data is generated for neural network training

    Input: GoPosition with 19x19 string representation
    Output: ProcessedPosition with fine-grained coordinates and ground truth
    """

    def __init__(self, height: int, width: int, output_dir: Path) -> None:
        """Initialize the PositionPreprocessor module.

        Args:
            height: Height of generated output images in pixels
            width: Width of generated output images in pixels
            output_dir: Directory path for saving generated files
        """
        super().__init__(height, width, output_dir)
        self.config = load_config().position_preprocessor
        self.grid_size = self.config.get('grid_size', 190)
        self.intersection_spacing = self.config.get('intersection_spacing', 10)
        self.intersection_offset = self.config.get('intersection_offset', 5)
        self.stone_noise_std = self.config.get('stone_position_noise_std', 0.5)
        
        # Initialize board geometry for spatial calculations
        # Note: preprocessor uses a fine-grained grid (190x190) not the blender geometry
        # but we keep board_geometry for consistency with other modules
        self.board_geometry = create_board_geometry_from_config(
            self.config.get('board_geometry', {})
        )

    def parse_input_data(self, input_data: GoPosition) -> GoPosition:
        """Parse and validate input Go position.

        Args:
            input_data: GoPosition object

        Returns:
            Validated GoPosition object

        Raises:
            ValueError: If position is invalid
        """
        if not isinstance(input_data, GoPosition):
            raise ValueError("Input must be a GoPosition object")

        lines = input_data.board_string.strip().split('\n')
        if len(lines) != 19:
            raise ValueError(f"Expected 19 lines in board string, got {len(lines)}")

        for i, line in enumerate(lines):
            if len(line) != 19:
                raise ValueError(f"Line {i} has {len(line)} characters, expected 19")
            for char in line:
                if char not in ['X', 'O', '-']:
                    raise ValueError(f"Invalid character '{char}' in board string")

        return input_data

    def process_data(self, parsed_data: GoPosition) -> ProcessedPosition:
        """Process Go position into fine-grained grid with coordinates.

        Args:
            parsed_data: Validated GoPosition

        Returns:
            ProcessedPosition with coordinates and ground truth
        """
        # Generate intersection coordinates
        intersection_coords = self._generate_intersection_coordinates()

        # Extract stone positions and add noise
        stone_coords, stone_colors = self._extract_stone_coordinates(
            parsed_data, intersection_coords
        )

        # Generate ground truth representation
        ground_truth = self._generate_ground_truth(
            intersection_coords, stone_coords, stone_colors
        )

        return ProcessedPosition(
            original_position=parsed_data,
            grid_size=self.grid_size,
            intersection_coords=intersection_coords,
            stone_coords=stone_coords,
            stone_colors=stone_colors,
            ground_truth=ground_truth
        )

    def _generate_intersection_coordinates(self) -> List[Tuple[float, float]]:
        """Generate coordinates for all 19x19 board intersections.

        Returns:
            List of (x, y) coordinates for intersections
        """
        coords = []
        for i in range(19):
            for j in range(19):
                x = self.intersection_offset + j * self.intersection_spacing
                y = self.intersection_offset + i * self.intersection_spacing
                coords.append((float(x), float(y)))
        return coords

    def _extract_stone_coordinates(
        self, position: GoPosition, intersection_coords: List[Tuple[float, float]]
    ) -> Tuple[List[Tuple[float, float]], List[str]]:
        """Extract stone positions with realistic clipped Gaussian noise.

        Stone positions are randomly perturbed from exact intersection centers
        using clipped Gaussian noise to simulate realistic manual placement.
        Stones are kept within a reasonable distance from their target intersections.

        Args:
            position: GoPosition with board state
            intersection_coords: List of intersection coordinates

        Returns:
            Tuple of (stone_coordinates, stone_colors)
        """
        stone_coords = []
        stone_colors = []
        lines = position.board_string.split('\n')
        
        # Maximum deviation from intersection center (in grid units)
        # This prevents stones from overlapping with neighboring intersections
        max_deviation = self.intersection_spacing * 0.4

        for i, line in enumerate(lines):
            for j, char in enumerate(line):
                if char in ['X', 'O']:
                    # Get base intersection coordinate
                    base_x, base_y = intersection_coords[i * 19 + j]

                    # Add clipped Gaussian noise using board geometry method
                    noisy_x = self.board_geometry.clip_gaussian_noise(
                        base_value=base_x,
                        noise_std=self.stone_noise_std,
                        max_deviation=max_deviation
                    )
                    noisy_y = self.board_geometry.clip_gaussian_noise(
                        base_value=base_y,
                        noise_std=self.stone_noise_std,
                        max_deviation=max_deviation
                    )

                    stone_coords.append((noisy_x, noisy_y))
                    stone_colors.append('B' if char == 'X' else 'W')

        return stone_coords, stone_colors

    def _generate_ground_truth(
        self,
        intersection_coords: List[Tuple[float, float]],
        stone_coords: List[Tuple[float, float]],
        stone_colors: List[str]
    ) -> np.ndarray:
        """Generate ground truth representation for neural network training.

        Args:
            intersection_coords: Intersection coordinates
            stone_coords: Stone coordinates
            stone_colors: Stone colors

        Returns:
            Ground truth array with channels for intersections, black stones, white stones
        """
        # Create 3-channel ground truth: [intersections, black_stones, white_stones]
        ground_truth = np.zeros((self.grid_size, self.grid_size, 3), dtype=np.float32)

        # Channel 0: Intersection locations
        for x, y in intersection_coords:
            grid_x = int(round(x))
            grid_y = int(round(y))
            if 0 <= grid_x < self.grid_size and 0 <= grid_y < self.grid_size:
                ground_truth[grid_y, grid_x, 0] = 1.0

        # Channels 1 & 2: Stone locations
        for (x, y), color in zip(stone_coords, stone_colors):
            grid_x = int(round(x))
            grid_y = int(round(y))
            if 0 <= grid_x < self.grid_size and 0 <= grid_y < self.grid_size:
                if color == 'B':
                    ground_truth[grid_y, grid_x, 1] = 1.0  # Black stones
                else:
                    ground_truth[grid_y, grid_x, 2] = 1.0  # White stones

        return ground_truth

    def visualize_output_data(self, processed_data: ProcessedPosition, filename: str) -> None:
        """Generate visual representation of the processed position.

        Args:
            processed_data: ProcessedPosition to visualize
            filename: Name for the output image file
        """
        # Create high resolution image to show fine details
        img_size = min(self.width, self.height)
        img = Image.new('RGB', (img_size, img_size), 'white')
        draw = ImageDraw.Draw(img)

        # Scale factor to fit grid into image
        scale = img_size / self.grid_size

        # Draw intersection points
        for x, y in processed_data.intersection_coords:
            img_x = int(x * scale)
            img_y = int(y * scale)
            if 0 <= img_x < img_size and 0 <= img_y < img_size:
                draw.ellipse([img_x-1, img_y-1, img_x+1, img_y+1], fill='gray')

        # Draw grid lines connecting intersections
        spacing = self.intersection_spacing * scale
        offset = self.intersection_offset * scale
        for i in range(19):
            # Vertical lines
            x = offset + i * spacing
            draw.line([x, offset, x, offset + 18 * spacing], fill='lightgray', width=1)
            # Horizontal lines
            y = offset + i * spacing
            draw.line([offset, y, offset + 18 * spacing, y], fill='lightgray', width=1)

        # Draw stones
        stone_radius = max(2, int(spacing * 0.4))
        for (x, y), color in zip(processed_data.stone_coords, processed_data.stone_colors):
            img_x = int(x * scale)
            img_y = int(y * scale)
            if 0 <= img_x < img_size and 0 <= img_y < img_size:
                fill_color = 'black' if color == 'B' else 'white'
                outline_color = 'gray' if color == 'W' else 'black'
                draw.ellipse([img_x-stone_radius, img_y-stone_radius,
                            img_x+stone_radius, img_y+stone_radius],
                           fill=fill_color, outline=outline_color, width=2)

        # Add metadata
        info_text = f"Grid: {self.grid_size}x{self.grid_size}, Stones: {len(processed_data.stone_coords)}"
        draw.text((10, 10), info_text, fill='black')

        # Save main visualization
        output_path = self.output_dir / filename
        img.save(output_path)

        # Also save ground truth visualization
        gt_filename = filename.replace('.png', '_groundtruth.png')
        self._save_ground_truth_visualization(processed_data.ground_truth, gt_filename)

    def _save_ground_truth_visualization(self, ground_truth: np.ndarray, filename: str) -> None:
        """Save visualization of ground truth data.

        Args:
            ground_truth: Ground truth array
            filename: Output filename
        """
        # Create RGB visualization of ground truth channels
        height, width, channels = ground_truth.shape
        vis_img = np.zeros((height, width, 3), dtype=np.uint8)

        # Red channel: intersections
        vis_img[:, :, 0] = (ground_truth[:, :, 0] * 255).astype(np.uint8)
        # Green channel: black stones
        vis_img[:, :, 1] = (ground_truth[:, :, 1] * 255).astype(np.uint8)
        # Blue channel: white stones
        vis_img[:, :, 2] = (ground_truth[:, :, 2] * 255).astype(np.uint8)

        # Scale up for visibility
        scale_factor = max(1, self.width // width)
        if scale_factor > 1:
            vis_img = np.repeat(np.repeat(vis_img, scale_factor, axis=0), scale_factor, axis=1)

        img = Image.fromarray(vis_img)
        output_path = self.output_dir / filename
        img.save(output_path)

    def construct_output_data(self, processed_data: ProcessedPosition) -> ProcessedPosition:
        """Construct final output data.

        Args:
            processed_data: Processed position data

        Returns:
            The same ProcessedPosition object
        """
        return processed_data