# Quick Start Guide

## 1. Setup Environment

```bash
# Activate the conda environment
conda activate synth_go

# Verify setup
python test_pipeline.py
```

## 2. Basic Usage

### Run Individual Modules

```bash
# Extract Go positions from SGF files
python src/run_pipeline.py position_fetcher \
    --input /path/to/sgf/files

# Extract + preprocess positions
python src/run_pipeline.py position_fetcher position_preprocessor \
    --input /path/to/sgf/files

# Extract + preprocess + generate rendering parameters
python src/run_pipeline.py position_fetcher position_preprocessor position_processor \
    --input /path/to/sgf/files
```

### Full Pipeline (if Blender is set up)

```bash
# Complete synthetic image generation
python src/run_pipeline.py position_fetcher position_preprocessor position_processor image_renderer \
    --input /path/to/sgf/files
```

## 3. Example with Provided Dataset

```bash
# Using the go_datasets in the parent directory
python src/run_pipeline.py position_fetcher position_preprocessor position_processor \
    --input ../go_datasets/self-play/kata-selfplay-raw/2025-09-18sgfs/kata1-b28c512nbt-s10874802944-d5308968400

# Or with a single file
python src/run_pipeline.py position_fetcher \
    --input ../go_datasets/self-play/kata-selfplay-raw/2025-09-18sgfs/kata1-b28c512nbt-s10874802944-d5308968400/000035C45E9C27F12D9F5D4ACC2AD592.sgf
```

## 4. Check Output

```bash
# List recent pipeline runs
ls -la output/pipeline_runs/

# Check latest run
ls -la output/pipeline_runs/$(ls -t output/pipeline_runs/ | head -1)/
```

## 5. Customize Configuration

```bash
# Copy default config
cp src/configs/default_config.yaml src/configs/my_config.yaml

# Edit settings
nano src/configs/my_config.yaml

# Use custom config
python src/run_pipeline.py position_fetcher --config src/configs/my_config.yaml --input /path/to/sgf
```

## Troubleshooting

- **Import errors**: Make sure you're running from the project root directory
- **Empty positions**: Adjust `min_move_number` and `max_move_number` in config
- **Blender issues**: Install with `pip install bpy` or check GPU drivers

See `GO_PIPELINE_USAGE.md` for detailed documentation.