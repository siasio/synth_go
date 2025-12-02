"""Tests for board_geometry module.

Tests cover:
- Board dimension calculations with proper edge padding
- Grid line endpoint calculations
- Stone sizing and perspective correction
- Noise clipping for realistic stone placement
- Camera distance calculation for full board visibility
"""

import unittest
import math
import numpy as np
from pathlib import Path
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from board_geometry import BoardGeometry, create_board_geometry_from_config


class TestBoardGeometry(unittest.TestCase):
    """Test suite for BoardGeometry class."""

    def setUp(self):
        """Create test instances."""
        self.board = BoardGeometry(
            grid_size=19,
            intersection_spacing=1.0,
            edge_padding=0.6
        )

    def test_initialization_valid(self):
        """Test valid BoardGeometry initialization."""
        board = BoardGeometry(grid_size=19, intersection_spacing=1.0, edge_padding=0.6)
        self.assertEqual(board.grid_size, 19)
        self.assertEqual(board.intersection_spacing, 1.0)
        self.assertEqual(board.edge_padding, 0.6)

    def test_initialization_invalid_grid_size(self):
        """Test that non-19x19 grids raise error."""
        with self.assertRaises(ValueError):
            BoardGeometry(grid_size=13)

    def test_initialization_invalid_intersection_spacing(self):
        """Test that non-positive intersection spacing raises error."""
        with self.assertRaises(ValueError):
            BoardGeometry(intersection_spacing=-1.0)

    def test_initialization_invalid_edge_padding(self):
        """Test that negative edge padding raises error."""
        with self.assertRaises(ValueError):
            BoardGeometry(edge_padding=-0.1)

    def test_board_extent(self):
        """Test board extent calculation with padding."""
        min_x, max_x, min_y, max_y = self.board.get_board_extent()

        # Board should be symmetric
        self.assertAlmostEqual(min_x, -max_x, places=5)
        self.assertAlmostEqual(min_y, -max_y, places=5)

        # Calculate expected extent
        # 19 intersections with spacing 1.0 spans from -9 to +9 (18 units total)
        # With padding 0.6, spans from -9.6 to +9.6
        half_board = (19 - 1) * 1.0 / 2  # 9.0
        expected_extent = 9.0 + 0.6  # 9.6

        self.assertAlmostEqual(abs(min_x), expected_extent, places=5)
        self.assertAlmostEqual(abs(max_x), expected_extent, places=5)
        self.assertAlmostEqual(abs(min_y), expected_extent, places=5)
        self.assertAlmostEqual(abs(max_y), expected_extent, places=5)

    def test_intersection_coordinates_count(self):
        """Test that correct number of intersections are generated."""
        coords = self.board.get_intersection_coordinates()
        self.assertEqual(len(coords), 19 * 19)

    def test_intersection_coordinates_bounds(self):
        """Test that intersections are within expected bounds."""
        coords = self.board.get_intersection_coordinates()
        
        half_span = 9.0  # (19-1) * 1.0 / 2
        min_coord = -half_span
        max_coord = half_span

        for x, y in coords:
            self.assertGreaterEqual(x, min_coord)
            self.assertLessEqual(x, max_coord)
            self.assertGreaterEqual(y, min_coord)
            self.assertLessEqual(y, max_coord)

    def test_intersection_coordinates_spacing(self):
        """Test that intersections are properly spaced."""
        coords = self.board.get_intersection_coordinates()
        
        # For each pair of adjacent intersections in same row,
        # distance should be 1.0
        for i in range(19):
            for j in range(18):
                idx1 = i * 19 + j
                idx2 = i * 19 + j + 1
                x1, y1 = coords[idx1]
                x2, y2 = coords[idx2]
                
                distance = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
                self.assertAlmostEqual(distance, 1.0, places=5)

    def test_grid_line_coordinates_count(self):
        """Test that correct number of grid lines are generated."""
        h_lines, v_lines = self.board.get_grid_line_coordinates()
        
        self.assertEqual(len(h_lines), 19)
        self.assertEqual(len(v_lines), 19)

    def test_grid_line_endpoints(self):
        """Test that grid lines have correct start/end points."""
        h_lines, v_lines = self.board.get_grid_line_coordinates()
        
        # Grid lines should span from intersection to intersection only
        # not to the board extent
        coords = self.board.get_intersection_coordinates()
        unique_x = sorted(set(x for x, _ in coords))
        unique_y = sorted(set(y for _, y in coords))
        
        min_x_grid = min(unique_x)
        max_x_grid = max(unique_x)
        min_y_grid = min(unique_y)
        max_y_grid = max(unique_y)
        
        # Horizontal lines should span from min to max x at intersection points
        for (start_x, start_y), (end_x, end_y) in h_lines:
            self.assertAlmostEqual(start_x, min_x_grid, places=5)
            self.assertAlmostEqual(end_x, max_x_grid, places=5)
            self.assertAlmostEqual(start_y, end_y, places=5)  # y constant
            self.assertGreaterEqual(start_y, min_y_grid)
            self.assertLessEqual(start_y, max_y_grid)
        
        # Vertical lines should span from min to max y at intersection points
        for (start_x, start_y), (end_x, end_y) in v_lines:
            self.assertAlmostEqual(start_y, min_y_grid, places=5)
            self.assertAlmostEqual(end_y, max_y_grid, places=5)
            self.assertAlmostEqual(start_x, end_x, places=5)  # x constant
            self.assertGreaterEqual(start_x, min_x_grid)
            self.assertLessEqual(start_x, max_x_grid)

    def test_grid_line_y_coordinates(self):
        """Test that horizontal lines are at intersection y coordinates."""
        h_lines, _ = self.board.get_grid_line_coordinates()
        coords = self.board.get_intersection_coordinates()
        
        # Extract unique y coordinates from intersections
        unique_y = sorted(set(y for _, y in coords))
        
        # Extract y coordinates from horizontal lines
        line_y = sorted(set(h_lines[i][0][1] for i in range(len(h_lines))))
        
        self.assertEqual(len(unique_y), len(line_y))
        for y1, y2 in zip(unique_y, line_y):
            self.assertAlmostEqual(y1, y2, places=5)

    def test_grid_line_x_coordinates(self):
        """Test that vertical lines are at intersection x coordinates."""
        _, v_lines = self.board.get_grid_line_coordinates()
        coords = self.board.get_intersection_coordinates()
        
        # Extract unique x coordinates from intersections
        unique_x = sorted(set(x for x, _ in coords))
        
        # Extract x coordinates from vertical lines
        line_x = sorted(set(v_lines[i][0][0] for i in range(len(v_lines))))
        
        self.assertEqual(len(unique_x), len(line_x))
        for x1, x2 in zip(unique_x, line_x):
            self.assertAlmostEqual(x1, x2, places=5)

    def test_clip_gaussian_noise_unclipped(self):
        """Test that small noise is not clipped."""
        base = 5.0
        noise_std = 0.1
        max_dev = 1.0
        
        # With small std, noise should mostly not be clipped
        samples = [self.board.clip_gaussian_noise(base, noise_std, max_dev) 
                  for _ in range(100)]
        
        # Check that values are within bounds
        for sample in samples:
            self.assertGreaterEqual(sample, base - max_dev)
            self.assertLessEqual(sample, base + max_dev)

    def test_clip_gaussian_noise_clipped(self):
        """Test that large noise is properly clipped."""
        base = 5.0
        noise_std = 2.0
        max_dev = 0.5
        
        samples = [self.board.clip_gaussian_noise(base, noise_std, max_dev) 
                  for _ in range(1000)]
        
        # All samples must be within bounds
        for sample in samples:
            self.assertGreaterEqual(sample, base - max_dev)
            self.assertLessEqual(sample, base + max_dev)
        
        # Some samples should be near the clip boundaries
        near_lower = sum(1 for s in samples if s < base - max_dev + 0.01)
        near_upper = sum(1 for s in samples if s > base + max_dev - 0.01)
        
        # With 1000 samples and std=2.0, max_dev=0.5, we should hit boundaries
        self.assertGreater(near_lower + near_upper, 50)

    def test_clip_gaussian_noise_invalid_std(self):
        """Test that negative noise std raises error."""
        with self.assertRaises(ValueError):
            self.board.clip_gaussian_noise(5.0, -0.1, 0.5)

    def test_clip_gaussian_noise_invalid_max_dev(self):
        """Test that negative max deviation raises error."""
        with self.assertRaises(ValueError):
            self.board.clip_gaussian_noise(5.0, 0.1, -0.5)

    def test_camera_distance_basic(self):
        """Test basic camera distance calculation."""
        focal_length = 50.0  # mm
        viewing_angle = 30.0  # degrees
        
        distance = self.board.calculate_camera_distance(
            focal_length_mm=focal_length,
            viewing_angle_deg=viewing_angle,
            sensor_width_mm=36.0,
            frustum_margin=1.2
        )
        
        # Distance should be positive and reasonable
        self.assertGreater(distance, 0)
        # For 19x19 board with spacing 1.0, expect distance > 15
        self.assertGreater(distance, 15)

    def test_camera_distance_monotonicity(self):
        """Test that camera distance decreases with focal length increase."""
        angle = 30.0
        
        distance_35 = self.board.calculate_camera_distance(
            focal_length_mm=35.0,
            viewing_angle_deg=angle,
            frustum_margin=1.0
        )
        
        distance_85 = self.board.calculate_camera_distance(
            focal_length_mm=85.0,
            viewing_angle_deg=angle,
            frustum_margin=1.0
        )
        
        # Longer focal length (narrower angle) allows closer camera distance
        self.assertLess(distance_35, distance_85)

    def test_camera_distance_invalid_focal_length(self):
        """Test that invalid focal length raises error."""
        with self.assertRaises(ValueError):
            self.board.calculate_camera_distance(
                focal_length_mm=-10.0,
                viewing_angle_deg=30.0
            )

    def test_camera_distance_invalid_angle(self):
        """Test that invalid viewing angle raises error."""
        with self.assertRaises(ValueError):
            self.board.calculate_camera_distance(
                focal_length_mm=50.0,
                viewing_angle_deg=-10.0
            )
        
        with self.assertRaises(ValueError):
            self.board.calculate_camera_distance(
                focal_length_mm=50.0,
                viewing_angle_deg=90.0
            )

    def test_camera_distance_invalid_frustum_margin(self):
        """Test that invalid frustum margin raises error."""
        with self.assertRaises(ValueError):
            self.board.calculate_camera_distance(
                focal_length_mm=50.0,
                viewing_angle_deg=30.0,
                frustum_margin=0.5
            )

    def test_perspective_corrected_stone_radius(self):
        """Test perspective correction of stone radius."""
        base_radius = 0.5
        
        # Camera straight above center of board
        camera_pos = (0.0, 0.0, 5.0)
        stone_pos = (0.0, 0.0)  # Center of board
        
        radius = self.board.calculate_perspective_corrected_stone_radius(
            base_radius=base_radius,
            stone_position=stone_pos,
            camera_position=camera_pos,
            focal_length_mm=50.0
        )
        
        # Stone at center should have radius close to base
        self.assertAlmostEqual(radius, base_radius, places=3)

    def test_perspective_corrected_stone_radius_far_stone(self):
        """Test perspective correction for stone far from camera center."""
        base_radius = 0.5
        
        # Camera elevated above board at position (0, 0, 10)
        camera_pos = (0.0, 0.0, 10.0)
        
        # Stone at board center (0, 0, 0) - directly below camera
        stone_at_center = (0.0, 0.0)
        distance_center = 10.0  # Straight down
        
        # Stone at edge of board (9, 0, 0) - further horizontally from camera
        stone_at_distance = (9.0, 0.0)
        distance_edge = math.sqrt(9 ** 2 + 10 ** 2)
        
        radius_center = self.board.calculate_perspective_corrected_stone_radius(
            base_radius=base_radius,
            stone_position=stone_at_center,
            camera_position=camera_pos,
            focal_length_mm=50.0
        )
        
        radius_edge = self.board.calculate_perspective_corrected_stone_radius(
            base_radius=base_radius,
            stone_position=stone_at_distance,
            camera_position=camera_pos,
            focal_length_mm=50.0
        )
        
        # Stone at edge is further away, correction factor is smaller
        self.assertLess(radius_edge, radius_center)

    def test_perspective_invalid_radius(self):
        """Test that invalid stone radius raises error."""
        with self.assertRaises(ValueError):
            self.board.calculate_perspective_corrected_stone_radius(
                base_radius=-0.5,
                stone_position=(0.0, 0.0),
                camera_position=(0.0, 0.0, 5.0),
                focal_length_mm=50.0
            )

    def test_perspective_invalid_focal_length(self):
        """Test that invalid focal length raises error."""
        with self.assertRaises(ValueError):
            self.board.calculate_perspective_corrected_stone_radius(
                base_radius=0.5,
                stone_position=(0.0, 0.0),
                camera_position=(0.0, 0.0, 5.0),
                focal_length_mm=-10.0
            )

    def test_validate_stone_radius_valid(self):
        """Test validation of acceptable stone radius."""
        radius = 0.5  # Within 0.95 * intersection_spacing
        self.assertTrue(self.board.validate_stone_radius(radius))

    def test_validate_stone_radius_max(self):
        """Test validation of maximum stone radius."""
        radius = 0.95 * self.board.intersection_spacing
        self.assertTrue(self.board.validate_stone_radius(radius))

    def test_validate_stone_radius_invalid(self):
        """Test validation of oversized stone radius."""
        radius = 1.5  # Exceeds intersection spacing
        self.assertFalse(self.board.validate_stone_radius(radius))

    def test_validate_stone_radius_zero(self):
        """Test validation rejects zero radius."""
        self.assertFalse(self.board.validate_stone_radius(0.0))

    def test_get_stone_thickness_from_diameter(self):
        """Test stone thickness calculation."""
        diameter = 1.0
        thickness_fraction = 0.5
        
        thickness = self.board.get_stone_thickness_from_diameter(
            diameter=diameter,
            thickness_fraction=thickness_fraction
        )
        
        self.assertAlmostEqual(thickness, 0.5, places=5)

    def test_get_stone_thickness_invalid_diameter(self):
        """Test that non-positive diameter raises error."""
        with self.assertRaises(ValueError):
            self.board.get_stone_thickness_from_diameter(
                diameter=-1.0,
                thickness_fraction=0.5
            )

    def test_get_stone_thickness_invalid_fraction(self):
        """Test that invalid thickness fraction raises error."""
        with self.assertRaises(ValueError):
            self.board.get_stone_thickness_from_diameter(
                diameter=1.0,
                thickness_fraction=0.0
            )
        
        with self.assertRaises(ValueError):
            self.board.get_stone_thickness_from_diameter(
                diameter=1.0,
                thickness_fraction=1.0
            )


class TestCreateBoardGeometryFromConfig(unittest.TestCase):
    """Test factory function for creating BoardGeometry from config."""

    def test_from_config_defaults(self):
        """Test creation with default config values."""
        config = {}
        board = create_board_geometry_from_config(config)
        
        self.assertEqual(board.grid_size, 19)
        self.assertEqual(board.intersection_spacing, 1.0)
        self.assertEqual(board.edge_padding, 0.6)

    def test_from_config_custom(self):
        """Test creation with custom config values."""
        config = {
            'grid_size': 19,
            'intersection_spacing': 1.5,
            'edge_padding': 0.8
        }
        board = create_board_geometry_from_config(config)
        
        self.assertEqual(board.grid_size, 19)
        self.assertEqual(board.intersection_spacing, 1.5)
        self.assertEqual(board.edge_padding, 0.8)

    def test_from_config_partial(self):
        """Test creation with partial config (uses defaults for missing values)."""
        config = {'intersection_spacing': 2.0}
        board = create_board_geometry_from_config(config)
        
        self.assertEqual(board.grid_size, 19)
        self.assertEqual(board.intersection_spacing, 2.0)
        self.assertEqual(board.edge_padding, 0.6)


if __name__ == '__main__':
    unittest.main()
