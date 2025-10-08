"""Configuration management for the Go board synthesis pipeline."""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class PipelineConfig:
    """Main configuration class for the Go synthesis pipeline.

    Attributes:
        position_fetcher: Configuration for SGF position fetching
        position_preprocessor: Configuration for position preprocessing
        position_processor: Configuration for rendering parameter generation
        image_renderer: Configuration for Blender rendering
        general: General pipeline settings
    """
    position_fetcher: Dict[str, Any]
    position_preprocessor: Dict[str, Any]
    position_processor: Dict[str, Any]
    image_renderer: Dict[str, Any]
    general: Dict[str, Any]


def load_config(config_path: Optional[str] = None) -> PipelineConfig:
    """Load configuration from YAML file.

    Args:
        config_path: Path to config file. If None, uses default config.

    Returns:
        PipelineConfig object with loaded settings

    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If config file is invalid
    """
    if config_path is None:
        config_path = Path(__file__).parent / "configs" / "default_config.yaml"
    else:
        config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, 'r') as f:
        config_dict = yaml.safe_load(f)

    return PipelineConfig(
        position_fetcher=config_dict.get('position_fetcher', {}),
        position_preprocessor=config_dict.get('position_preprocessor', {}),
        position_processor=config_dict.get('position_processor', {}),
        image_renderer=config_dict.get('image_renderer', {}),
        general=config_dict.get('general', {})
    )


def save_config(config: PipelineConfig, config_path: str) -> None:
    """Save configuration to YAML file.

    Args:
        config: PipelineConfig object to save
        config_path: Path where to save the config file
    """
    config_dict = {
        'position_fetcher': config.position_fetcher,
        'position_preprocessor': config.position_preprocessor,
        'position_processor': config.position_processor,
        'image_renderer': config.image_renderer,
        'general': config.general
    }

    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    with open(config_path, 'w') as f:
        yaml.dump(config_dict, f, default_flow_style=False, indent=2)


def get_default_config() -> PipelineConfig:
    """Get default configuration for the pipeline.

    Returns:
        PipelineConfig with default settings
    """
    return PipelineConfig(
        position_fetcher={
            'sgf_directory': '../go_datasets',
            'positions_per_game': 3,
            'min_move_number': 50,
            'max_move_number': 200,
            'exclude_endgame_moves': 20,
            'random_seed': 42
        },
        position_preprocessor={
            'grid_size': 190,
            'intersection_spacing': 10,
            'intersection_offset': 5,
            'stone_position_noise_std': 0.5,
            'ground_truth_format': 'dense'
        },
        position_processor={
            'board': {
                'thickness_range': [0.5, 1.5],
                'color_range': {
                    'r': [0.6, 0.9],
                    'g': [0.4, 0.7],
                    'b': [0.2, 0.5]
                },
                'texture_variation': True
            },
            'lines': {
                'thickness_range': [0.1, 0.3],
                'color': [0.1, 0.1, 0.1]
            },
            'stones': {
                'black_color_range': {
                    'r': [0.05, 0.2],
                    'g': [0.05, 0.2],
                    'b': [0.05, 0.2]
                },
                'white_color_range': {
                    'r': [0.8, 1.0],
                    'g': [0.8, 1.0],
                    'b': [0.8, 1.0]
                },
                'shape_types': ['convex', 'semi_convex'],
                'radius_range': [0.4, 0.9],
                'thickness_range': [0.2, 0.6],
                'radius_noise_std': 0.05,
                'thickness_noise_std': 0.03,
                'position_noise_std': 0.3
            },
            'lighting': {
                'num_lights_range': [1, 3],
                'light_power_range': [500, 2000],
                'light_position_range': {
                    'x': [-5, 5],
                    'y': [-5, 5],
                    'z': [2, 8]
                }
            },
            'camera': {
                'height_range': [3, 10],
                'angle_range': [0, 45],
                'rotation_range': [0, 360],
                'focal_length_range': [35, 85]
            },
            'occlusion': {
                'enable': True,
                'probability': 0.3,
                'max_occluded_fraction': 0.2
            }
        },
        image_renderer={
            'blender': {
                'use_gpu': True,
                'samples': 128,
                'resolution': [512, 512],
                'file_format': 'PNG'
            },
            'output': {
                'save_blend_files': False,
                'save_ground_truth': True,
                'compression': True
            }
        },
        general={
            'random_seed': 42,
            'parallel_processing': True,
            'max_workers': 4,
            'log_level': 'INFO'
        }
    )