"""Data classes for Go board synthesis pipeline modules."""

from dataclasses import dataclass
from typing import List, Tuple, Dict, Any, Optional
import numpy as np
from pathlib import Path


@dataclass
class GoPosition:
    """Represents a Go position with board state and metadata.

    Attributes:
        board_string: 19x19 string representation with 'X', 'O', '-'
        move_number: Move number in the game
        next_to_play: 'B' or 'W' for next player to move
        game_info: Optional metadata about the game
    """
    board_string: str
    move_number: int
    next_to_play: str
    game_info: Optional[Dict[str, Any]] = None

    def to_2d_array(self) -> np.ndarray:
        """Convert board string to 2D numpy array.

        Returns:
            19x19 numpy array where 1=black, -1=white, 0=empty
        """
        lines = self.board_string.strip().split('\n')
        board = np.zeros((19, 19), dtype=int)

        for i, line in enumerate(lines[:19]):
            for j, char in enumerate(line[:19]):
                if char == 'X':
                    board[i, j] = 1  # Black
                elif char == 'O':
                    board[i, j] = -1  # White
                # 'char == '-' remains 0 (empty)

        return board


@dataclass
class ProcessedPosition:
    """Position processed into fine-grained grid with intersection and stone coordinates.

    Attributes:
        original_position: Original Go position
        grid_size: Size of the fine-grained grid (e.g., 190x190)
        intersection_coords: Coordinates of board intersections in the grid
        stone_coords: Coordinates where stones should be placed
        stone_colors: Colors corresponding to each stone ('B' or 'W')
        ground_truth: Grid representation for neural network training
    """
    original_position: GoPosition
    grid_size: int
    intersection_coords: List[Tuple[float, float]]
    stone_coords: List[Tuple[float, float]]
    stone_colors: List[str]
    ground_truth: np.ndarray


@dataclass
class RenderingParameters:
    """Parameters for 3D rendering of Go board and stones.

    Attributes:
        board_thickness: Thickness of the Go board
        board_color: RGB color of the board
        board_texture: Texture parameters for the board
        line_thickness: Thickness of grid lines
        line_color: RGB color of grid lines
        black_stone_color: RGB color of black stones
        white_stone_color: RGB color of white stones
        stone_shape: Shape parameters ('convex', 'semi_convex')
        stone_radius_range: Min/max radius relative to intersection size
        stone_thickness_range: Min/max thickness of stones
        stone_radius_noise: Gaussian noise std for stone radius
        stone_thickness_noise: Gaussian noise std for stone thickness
        stone_position_noise: Gaussian noise std for stone position
        lighting: Lighting configuration
        camera_params: Camera position and orientation
        occlusion_params: Occlusion effects configuration
    """
    board_thickness: float
    board_color: Tuple[float, float, float]
    board_texture: Dict[str, Any]
    line_thickness: float
    line_color: Tuple[float, float, float]
    black_stone_color: Tuple[float, float, float]
    white_stone_color: Tuple[float, float, float]
    stone_shape: str
    stone_radius_range: Tuple[float, float]
    stone_thickness_range: Tuple[float, float]
    stone_radius_noise: float
    stone_thickness_noise: float
    stone_position_noise: float
    lighting: Dict[str, Any]
    camera_params: Dict[str, Any]
    occlusion_params: Dict[str, Any]


@dataclass
class RenderingInput:
    """Input data for the image rendering module.

    Attributes:
        processed_position: Position with fine-grained coordinates
        rendering_params: 3D rendering parameters
        output_image_size: Target size for rendered image (width, height)
    """
    processed_position: ProcessedPosition
    rendering_params: RenderingParameters
    output_image_size: Tuple[int, int]


@dataclass
class RenderedImage:
    """Final rendered image with metadata.

    Attributes:
        image_path: Path to the saved rendered image
        ground_truth_path: Path to the ground truth data
        rendering_params: Parameters used for rendering
        metadata: Additional metadata about the rendering process
    """
    image_path: Path
    ground_truth_path: Path
    rendering_params: RenderingParameters
    metadata: Dict[str, Any]