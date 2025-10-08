# Go Board Synthesis Pipeline - Usage Guide

This guide explains how to use the Go board synthesis pipeline to generate synthetic images of Go board positions for neural network training.

## Overview

The pipeline consists of four modules that work together to generate photorealistic Go board images:

1. **PositionFetcher**: Extracts random positions from SGF game files
2. **PositionPreprocessor**: Converts positions to fine-grained grids with noise
3. **PositionProcessor**: Generates random 3D rendering parameters
4. **ImageRenderer**: Creates photorealistic images using Blender

## Quick Start

### 1. Environment Setup

Ensure you have the conda environment set up:

```bash
# Activate environment
conda activate synth_go

# Verify installation
python -c "import gokit, yaml, numpy, bpy; print('All dependencies available')"
```

### 2. Basic Usage

Run the complete pipeline:

```bash
cd src
python run_pipeline.py position_fetcher position_preprocessor position_processor image_renderer \
    --input /path/to/sgf/files
```

Or run individual modules for testing:

```bash
# Test position extraction only
python run_pipeline.py position_fetcher --input /path/to/sgf/files

# Test first three modules
python run_pipeline.py position_fetcher position_preprocessor position_processor \
    --input /path/to/sgf/files
```

### 3. Input Data

The pipeline accepts:
- **Single SGF file**: `/path/to/game.sgf`
- **Directory containing SGF files**: `/path/to/sgf/directory/`

Example with provided dataset:
```bash
python run_pipeline.py position_fetcher position_preprocessor position_processor \
    --input /home/stas/Programming/go_datasets/self-play/kata-selfplay-raw/2025-09-18sgfs/kata1-b28c512nbt-s10874802944-d5308968400
```

## Configuration

### Main Configuration File

Edit `src/configs/default_config.yaml` to customize pipeline behavior:

```yaml
position_fetcher:
  min_move_number: 100    # Extract positions after move 100
  max_move_number: 150    # Extract positions before move 150
  positions_per_game: 3   # Number of positions per game
  random_seed: 42

position_preprocessor:
  grid_size: 190          # Fine-grained grid resolution
  intersection_spacing: 10 # Spacing between intersections
  stone_position_noise_std: 0.5  # Realistic stone placement noise

position_processor:
  board:
    thickness_range: [0.5, 1.5]  # Board thickness variation
    color_range:
      r: [0.6, 0.9]  # Wood color ranges
      g: [0.4, 0.7]
      b: [0.2, 0.5]

  stones:
    shape_types: ['convex', 'semi_convex']
    radius_range: [0.4, 0.9]
    thickness_range: [0.2, 0.6]

  lighting:
    num_lights_range: [1, 3]
    light_power_range: [500, 2000]

  camera:
    height_range: [3, 10]
    angle_range: [0, 45]
    focal_length_range: [35, 85]

image_renderer:
  blender:
    use_gpu: true
    samples: 128
    resolution: [512, 512]
```

### Custom Configuration

Create a custom config file:

```bash
cp src/configs/default_config.yaml src/configs/my_config.yaml
# Edit my_config.yaml
```

Use custom config:
```bash
python run_pipeline.py position_fetcher --input /path/to/sgf --config src/configs/my_config.yaml
```

## Output Structure

Each pipeline run generates organized output:

```
output/pipeline_runs/<run_id>/
├── position_fetcher/
│   └── <datapoint_id>_position_fetcher.png     # Go board visualization
├── position_preprocessor/
│   ├── <datapoint_id>_position_preprocessor.png # Fine-grained grid
│   └── <datapoint_id>_groundtruth.png         # Ground truth visualization
├── position_processor/
│   ├── <datapoint_id>_position_processor.png   # Parameter summary
│   └── <datapoint_id>_params.json             # Detailed parameters
├── image_renderer/
│   ├── rendered_image.png                      # Final 3D render
│   ├── metadata.json                          # Render metadata
│   └── scene.blend                            # Blender scene (optional)
└── run_data.json                              # Complete run metadata
```

## Module Details

### PositionFetcher

**Input**: Path to SGF file(s)
**Output**: GoPosition object with 19x19 string representation

Extracts random positions from Go games, filtering by move number to avoid opening and endgame positions.

Key features:
- Supports large SGF datasets
- Configurable move range selection
- Automatic game validation
- Metadata preservation

### PositionPreprocessor

**Input**: GoPosition
**Output**: ProcessedPosition with fine-grained coordinates

Converts board positions to high-resolution grids suitable for 3D rendering.

Key features:
- 190x190 grid resolution (configurable)
- Realistic stone position noise
- Ground truth generation for training
- Intersection coordinate mapping

### PositionProcessor

**Input**: ProcessedPosition
**Output**: RenderingInput with 3D parameters

Generates randomized parameters for photorealistic rendering.

Key features:
- Board appearance variation (color, texture, thickness)
- Stone characteristics (shape, size, material)
- Lighting setup (multiple lights, shadows)
- Camera positioning (viewpoint, focal length)
- Occlusion effects

### ImageRenderer

**Input**: RenderingInput
**Output**: RenderedImage

Creates photorealistic Go board images using Blender.

Key features:
- GPU-accelerated rendering
- Physically-based materials
- Advanced lighting simulation
- Multiple output formats
- Optional scene file saving

## Performance Optimization

### GPU Rendering

For fastest rendering, ensure GPU support:

```bash
# Check GPU availability
python -c "import bpy; bpy.context.preferences.addons['cycles'].preferences.get_devices(); print([d.name for d in bpy.context.preferences.addons['cycles'].preferences.devices if d.type == 'CUDA'])"
```

### Batch Processing

Process multiple files efficiently:

```bash
# Process entire dataset
python run_pipeline.py position_fetcher position_preprocessor position_processor \
    --input /path/to/large/sgf/dataset
```

### Memory Management

For large datasets:
- Reduce `grid_size` in preprocessor config
- Lower `samples` in Blender config
- Process in smaller batches

## Troubleshooting

### Common Issues

1. **Empty board positions**: Increase `min_move_number` in config
2. **Blender not found**: Install with `pip install bpy` or check PATH
3. **Memory errors**: Reduce batch size or grid resolution
4. **GPU not detected**: Install CUDA drivers and check Blender GPU settings

### Debug Mode

Run individual modules to isolate issues:

```bash
# Debug position extraction
python run_pipeline.py position_fetcher --input /path/to/single/file.sgf

# Check extracted position
cat output/pipeline_runs/<run_id>/run_data.json
```

### Validation

Verify pipeline output:

```bash
# Check output structure
ls -la output/pipeline_runs/<run_id>/

# Examine generated images
# View PNG files in output directories
```

## Advanced Usage

### Custom Data Classes

Extend the pipeline by modifying data classes in `src/go_pipeline_data.py`:

```python
@dataclass
class CustomPosition(GoPosition):
    custom_metadata: Dict[str, Any] = None
```

### Custom Modules

Create new pipeline modules by inheriting from `AbstractPipelineModule`:

```python
class CustomProcessor(AbstractPipelineModule[ProcessedPosition, RenderingInput]):
    def parse_input_data(self, input_data):
        # Custom parsing logic
        pass

    def process_data(self, parsed_data):
        # Custom processing logic
        pass

    def visualize_output_data(self, processed_data, filename):
        # Custom visualization
        pass

    def construct_output_data(self, processed_data):
        # Custom output construction
        pass
```

### Integration with Training

Use pipeline output for neural network training:

```python
import json
import numpy as np
from pathlib import Path

def load_training_data(run_id):
    run_dir = Path(f"output/pipeline_runs/{run_id}")

    # Load ground truth
    with open(run_dir / "run_data.json") as f:
        metadata = json.load(f)

    # Load rendered image
    image_path = run_dir / "image_renderer" / "rendered_image.png"

    # Load ground truth data
    # ... implement loading logic

    return image_data, ground_truth_data
```

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Verify your environment setup
3. Review configuration files
4. Test with minimal examples
5. Check individual module outputs

The pipeline is designed to be robust and configurable for various Go position synthesis needs.