# Pipeline Visualization App

This Streamlit app provides an interactive interface to visualize the results of data processing pipeline runs.

## Features

- **Pipeline Run Selection**: Choose from available pipeline runs in the output directory
- **Datapoint Selection**: Select specific datapoints from the chosen run
- **Side-by-Side Comparison**: View outputs from different pipeline stages simultaneously
- **Interactive Interface**: Real-time updates when selections change
- **Data Inspection**: View raw JSON data for detailed analysis

## Usage

### Prerequisites

1. Ensure the conda environment is activated:
   ```bash
   conda activate synth_go
   ```

2. Install required dependencies:
   ```bash
   pip install -r ../../requirements.txt
   ```

### Running the App

1. **From this directory**:
   ```bash
   python run_app.py
   ```

2. **Or using streamlit directly**:
   ```bash
   streamlit run app.py
   ```

3. **Access the app**: Open your browser and go to `http://localhost:8501`

### App Interface

#### Left Sidebar
- **Pipeline Run Dropdown**: Select from available runs
- **Datapoint Dropdown**: Choose a specific datapoint to visualize
- **Run Information Panel**: Displays metadata about the selected run

#### Main Area
- **Two Columns**: Each with a stage selector dropdown
- **Image Display**: Shows the output image from the selected stage
- **Image Information**: Displays dimensions and file path
- **Raw Data Viewer**: Expandable section with complete JSON data

### Example Workflow

1. Run a pipeline to generate data:
   ```bash
   cd ../../
   python src/run_pipeline.py initial final --input assets/sandbox
   ```

2. Launch the visualization app:
   ```bash
   cd src/vis_app
   python run_app.py
   ```

3. Use the interface:
   - Select a pipeline run from the dropdown
   - Choose a datapoint ID
   - Select different stages in the two columns to compare outputs
   - Explore the raw data in the expandable section

## Troubleshooting

- **No pipeline runs found**: Ensure you have run at least one pipeline
- **Images not loading**: Check that the file paths in the JSON are correct
- **Import errors**: Verify all dependencies are installed in the conda environment

## File Structure

```
src/vis_app/
├── app.py              # Main Streamlit application
├── run_app.py          # Launcher script
└── README.md           # This file
```