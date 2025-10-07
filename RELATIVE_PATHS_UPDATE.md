# Relative Paths Improvement

## Overview

Updated the pipeline to save relative paths in JSON files instead of absolute paths, making the output more portable and readable.

## Changes Made

### 1. Pipeline Runner (`src/run_pipeline.py`)
- Modified to save paths relative to project root
- Used `Path.relative_to(project_root)` to convert absolute paths to relative ones

### 2. Streamlit App (`src/vis_app/app.py`)
- Enhanced `get_image_path()` function to convert relative paths back to absolute paths
- Added proper documentation for the path resolution process

## Before vs After

### Before (Absolute Paths)
```json
{
  "datapoints": {
    "abc-123": {
      "initial": "/home/user/Programming/synth_go/output/pipeline_runs/run_id/initial/abc-123_initial.png",
      "final": "/home/user/Programming/synth_go/output/pipeline_runs/run_id/final/abc-123_final.png"
    }
  }
}
```

### After (Relative Paths)
```json
{
  "datapoints": {
    "abc-123": {
      "initial": "output/pipeline_runs/run_id/initial/abc-123_initial.png",
      "final": "output/pipeline_runs/run_id/final/abc-123_final.png"
    }
  }
}
```

## Benefits

1. **Portability**: JSON files are now portable across different machines and installations
2. **Readability**: Shorter, cleaner paths in the JSON files
3. **Version Control**: Relative paths are better for sharing in git repositories
4. **Consistency**: All paths are now relative to the project root

## Verification

✅ **Functionality Preserved**: All tests pass (22/22)
✅ **Streamlit Compatibility**: Visualization app correctly resolves relative paths to absolute paths
✅ **Backward Compatibility**: Existing functionality unchanged
✅ **Path Resolution**: Relative paths correctly converted to absolute paths for file loading

## Technical Details

The Streamlit app automatically converts relative paths to absolute paths using:
```python
project_root = get_project_root()
absolute_path = project_root / relative_path
```

This ensures seamless functionality while maintaining the benefits of relative paths in the stored JSON data.