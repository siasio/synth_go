# Environment Setup

Before installing any Python libraries or running any scripts in this project, you must activate the conda environment.

## Prerequisites
- Conda must be installed on your system

## Setup Instructions

1. Create the conda environment (if not already created):
   ```bash
   conda create -n synth_go python=3.11 -y
   ```

2. Activate the environment:
   ```bash
   conda activate synth_go
   ```

3. Install required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Important Notes
- This project requires Python 3.11 specifically due to library compatibility requirements
- Always activate the `synth_go` environment before working with this project
- To deactivate the environment when done: `conda deactivate`

## Verification
To verify the environment is set up correctly:
```bash
python --version  # Should show Python 3.11.x
```