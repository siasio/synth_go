"""Board geometry utilities for realistic Go board rendering.

This module provides functions to calculate and manage the geometric properties
of a Go board for 3D rendering, including:
- Board dimensions with proper edge padding
- Grid line coordinates with correct endpoints
- Stone sizing with perspective compensation
- Camera distance calculation for full board visibility
- Realistic noise clipping for stone placement
"""

from typing import Tuple, List, Dict, Any
import numpy as np
import math


class BoardGeometry:
    """Manages geometric properties of a 19x19 Go board for 3D rendering.

    Attributes:
        grid_size: Number of intersections per side (always 19 for Go)
        intersection_spacing: Distance between adjacent intersections (Blender units)
        edge_padding: Padding beyond outermost intersections (Blender units)
    """

    def __init__(
        self,
        grid_size: int = 19,
        intersection_spacing: float = 1.0,
        edge_padding: float = 0.6
    ) -> None:
        """Initialize board geometry calculator.

        Args:
            grid_size: Number of intersections per side (default 19)
            intersection_spacing: Distance between intersections in Blender units
            edge_padding: Padding beyond outermost intersections

        Raises:
            ValueError: If parameters are invalid
        """
        if grid_size != 19:
            raise ValueError("Only 19x19 boards are supported for Go")
        if intersection_spacing <= 0:
            raise ValueError("Intersection spacing must be positive")
        if edge_padding < 0:
            raise ValueError("Edge padding cannot be negative")

        self.grid_size = grid_size
        self.intersection_spacing = intersection_spacing
        self.edge_padding = edge_padding

    def get_board_extent(self) -> Tuple[float, float, float, float]:
        """Get the board bounding box in world coordinates.

        Returns:
            Tuple of (min_x, max_x, min_y, max_y) including padding
        """
        half_span = (self.grid_size - 1) * self.intersection_spacing / 2
        return (
            -half_span - self.edge_padding,
            half_span + self.edge_padding,
            -half_span - self.edge_padding,
            half_span + self.edge_padding
        )

    def get_intersection_coordinates(self) -> List[Tuple[float, float]]:
        """Get coordinates of all 19x19 board intersections.

        Returns:
            List of (x, y) coordinates for each intersection
        """
        half_span = (self.grid_size - 1) * self.intersection_spacing / 2
        coords = []

        for i in range(self.grid_size):
            for j in range(self.grid_size):
                x = -half_span + j * self.intersection_spacing
                y = -half_span + i * self.intersection_spacing
                coords.append((x, y))

        return coords

    def get_grid_line_coordinates(self) -> Tuple[List[Tuple[Tuple[float, float], Tuple[float, float]]], 
                                                  List[Tuple[Tuple[float, float], Tuple[float, float]]]]:
        """Get start and end coordinates for all grid lines.

        Grid lines are rendered as 2D line segments (not 3D boxes).
        - Horizontal lines run parallel to x-axis (constant y)
        - Vertical lines run parallel to y-axis (constant x)
        - Lines extend from first to last intersection (NOT into padding area)
        - A horizontal line starts exactly at the first vertical line and ends at the last
        - A vertical line starts exactly at the first horizontal line and ends at the last

        Returns:
            Tuple of (horizontal_lines, vertical_lines) where each line is
            ((start_x, start_y), (end_x, end_y))
        """
        half_span = (self.grid_size - 1) * self.intersection_spacing / 2
        # Lines span from first to last intersection
        line_min = -half_span
        line_max = half_span

        horizontal_lines = []
        vertical_lines = []

        for i in range(self.grid_size):
            # Intersection coordinate
            coord = -half_span + i * self.intersection_spacing

            # Horizontal line at this y coordinate
            # Spans from leftmost intersection to rightmost intersection
            horizontal_lines.append(((line_min, coord), (line_max, coord)))

            # Vertical line at this x coordinate
            # Spans from topmost intersection to bottommost intersection
            vertical_lines.append(((coord, line_min), (coord, line_max)))

        return horizontal_lines, vertical_lines

    def calculate_camera_distance(
        self,
        focal_length_mm: float,
        viewing_angle_deg: float,
        sensor_width_mm: float = 36.0,
        frustum_margin: float = 1.3
    ) -> float:
        """Calculate camera distance to show entire board in frame.

        This function ensures the entire board (including edge padding) is visible
        in the camera's field of view, accounting for perspective projection.
        
        The calculation ensures that:
        1. The full board extent (including padding) is visible horizontally
        2. The board depth is visible considering the viewing angle
        3. A safety margin prevents edge clipping

        Args:
            focal_length_mm: Camera focal length in millimeters
            viewing_angle_deg: Viewing angle from horizontal plane (0-85 degrees)
            sensor_width_mm: Camera sensor width in millimeters (default 36.0 for full-frame)
            frustum_margin: Safety margin multiplier (default 1.3 for 30% extra clearance)

        Returns:
            Distance from camera to board center in Blender units

        Raises:
            ValueError: If parameters are invalid
        """
        if focal_length_mm <= 0:
            raise ValueError("Focal length must be positive")
        if not 0 <= viewing_angle_deg <= 90:
            raise ValueError("Viewing angle must be in [0, 90] degrees")
        if frustum_margin < 1.0:
            raise ValueError("Frustum margin must be >= 1.0")

        viewing_angle_rad = np.radians(viewing_angle_deg)

        # Get board extent in world coordinates (includes padding)
        min_x, max_x, min_y, max_y = self.get_board_extent()
        board_width = max_x - min_x
        board_depth = max_y - min_y

        # Calculate horizontal field of view (full width of sensor)
        hfov_rad = 2 * np.arctan(sensor_width_mm / (2 * focal_length_mm))
        
        # Also calculate vertical field of view (assuming square sensor for simplicity)
        # For proper calculation, we should use sensor_height, but sensor_width works
        # as an approximation since we have square outputs
        vfov_rad = hfov_rad  # Assuming square aspect ratio

        # When camera is at angle theta from horizontal looking at board center:
        # The board appears foreshortened in depth direction
        # The near edge is closer to camera than far edge
        
        # Calculate required distance to fit board width in horizontal FOV
        distance_for_width = (board_width / 2) / np.tan(hfov_rad / 2)
        
        # Calculate required distance to fit board depth in vertical FOV
        # At angle theta, the board depth projects to an apparent height
        # apparent_height ≈ board_depth * sin(theta) for small angles
        # For larger angles, we need more careful geometry
        
        if viewing_angle_deg > 5:  # Non-trivial viewing angle
            # The board spans from y_min to y_max
            # At viewing angle, the far edge is further from camera than near edge
            # This creates a larger apparent span in the vertical direction
            
            # Conservative approach: ensure diagonal fits
            board_diagonal = np.sqrt(board_width**2 + board_depth**2)
            
            # Distance to fit the diagonal in the field of view
            # Use the smaller of horizontal and vertical FOV for safety
            min_fov = min(hfov_rad, vfov_rad)
            distance_for_diagonal = (board_diagonal / 2) / np.tan(min_fov / 2)
            
            # Choose the larger distance to ensure everything fits
            required_distance = max(distance_for_width, distance_for_diagonal)
        else:
            # Nearly top-down view
            required_distance = distance_for_width

        # Apply frustum margin for safety
        final_distance = required_distance * frustum_margin

        return final_distance

    def clip_gaussian_noise(
        self,
        base_value: float,
        noise_std: float,
        max_deviation: float
    ) -> float:
        """Generate Gaussian noise clipped to maximum deviation range.

        This creates realistic but bounded variations in stone positions,
        ensuring stones don't stray too close to neighboring intersections.

        Args:
            base_value: Center value around which noise is applied
            noise_std: Standard deviation of Gaussian distribution
            max_deviation: Maximum absolute deviation from base value

        Returns:
            Clipped value: base_value + clipped_noise

        Raises:
            ValueError: If noise_std or max_deviation are negative
        """
        if noise_std < 0:
            raise ValueError("Noise standard deviation cannot be negative")
        if max_deviation < 0:
            raise ValueError("Max deviation cannot be negative")

        noise = np.random.normal(0, noise_std)
        clipped_noise = np.clip(noise, -max_deviation, max_deviation)
        return base_value + clipped_noise

    def calculate_perspective_corrected_stone_radius(
        self,
        base_radius: float,
        stone_position: Tuple[float, float],
        camera_position: Tuple[float, float, float],
        focal_length_mm: float,
        sensor_width_mm: float = 36.0
    ) -> float:
        """Calculate stone radius accounting for perspective projection.

        Stones further from the camera appear smaller due to perspective.
        This function calculates what radius to use in 3D space so that
        the stone appears correctly sized relative to nearby intersections.

        Args:
            base_radius: Stone radius in Blender units (if on camera center plane)
            stone_position: (x, y) position of stone on board
            camera_position: (x, y, z) position of camera in world space
            focal_length_mm: Camera focal length in millimeters
            sensor_width_mm: Camera sensor width in millimeters

        Returns:
            Adjusted stone radius accounting for perspective foreshortening

        Raises:
            ValueError: If parameters are invalid
        """
        if base_radius <= 0:
            raise ValueError("Stone radius must be positive")
        if focal_length_mm <= 0:
            raise ValueError("Focal length must be positive")

        # Calculate distance from camera to stone
        stone_x, stone_y = stone_position
        cam_x, cam_y, cam_z = camera_position

        # Distance in horizontal plane
        horiz_dist = np.sqrt((stone_x - cam_x) ** 2 + (stone_y - cam_y) ** 2)

        # Total distance from camera to stone
        total_dist = np.sqrt(horiz_dist ** 2 + cam_z ** 2)

        # Calculate a reference distance (e.g., center of board)
        ref_dist = cam_z  # Distance straight down to board

        if ref_dist <= 0:
            raise ValueError("Camera z-coordinate must be positive")

        # Perspective correction factor
        # Stones further away appear smaller, so we scale them up
        correction_factor = ref_dist / total_dist

        return base_radius * correction_factor

    def validate_stone_radius(
        self,
        radius: float,
        max_radius_fraction: float = 0.95
    ) -> bool:
        """Validate that stone radius doesn't exceed intersection spacing.

        Args:
            radius: Stone radius in Blender units
            max_radius_fraction: Maximum radius as fraction of intersection spacing

        Returns:
            True if radius is valid, False otherwise
        """
        max_radius = self.intersection_spacing * max_radius_fraction
        return 0 < radius <= max_radius

    def get_stone_thickness_from_diameter(
        self,
        diameter: float,
        thickness_fraction: float
    ) -> float:
        """Calculate stone thickness from diameter and thickness fraction.

        Real Go stones are lenticular (lens-shaped), with thickness as a
        fraction of their diameter.

        Args:
            diameter: Stone diameter in Blender units (2 * radius)
            thickness_fraction: Thickness as fraction of diameter (0.4-0.6 typical)

        Returns:
            Stone thickness in Blender units

        Raises:
            ValueError: If parameters are invalid
        """
        if diameter <= 0:
            raise ValueError("Diameter must be positive")
        if not 0 < thickness_fraction < 1:
            raise ValueError("Thickness fraction must be in (0, 1)")

        return diameter * thickness_fraction


def create_board_geometry_from_config(config: Dict[str, Any]) -> BoardGeometry:
    """Factory function to create BoardGeometry from configuration dictionary.

    Args:
        config: Configuration dictionary with keys:
            - 'grid_size': Number of intersections per side
            - 'intersection_spacing': Distance between intersections
            - 'edge_padding': Padding beyond outermost intersections

    Returns:
        Initialized BoardGeometry instance

    Raises:
        KeyError: If required configuration keys are missing
        ValueError: If configuration values are invalid
    """
    return BoardGeometry(
        grid_size=config.get('grid_size', 19),
        intersection_spacing=config.get('intersection_spacing', 1.0),
        edge_padding=config.get('edge_padding', 0.6)
    )
