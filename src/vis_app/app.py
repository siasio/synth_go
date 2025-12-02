import streamlit as st
import json
from pathlib import Path
from PIL import Image
import os
import sys

# Add parent directory to path to import pipeline modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_project_root():
    """Get the project root directory."""
    current_dir = Path(__file__).parent
    return current_dir.parent.parent

def get_pipeline_runs():
    """Get all available pipeline run IDs."""
    output_dir = get_project_root() / "output" / "pipeline_runs"
    if not output_dir.exists():
        return []

    return [run_dir.name for run_dir in output_dir.iterdir() if run_dir.is_dir()]

def load_run_data(run_id):
    """Load run_data.json for a given run ID."""
    if not run_id:
        return None

    run_data_path = get_project_root() / "output" / "pipeline_runs" / run_id / "run_data.json"
    if not run_data_path.exists():
        return None

    with open(run_data_path, 'r') as f:
        return json.load(f)

def get_datapoint_ids(run_data):
    """Extract datapoint IDs from run data."""
    if not run_data:
        return []
    return list(run_data.get("datapoints", {}).keys())

def get_pipeline_stages(run_data):
    """Extract pipeline stages from run data."""
    if not run_data:
        return []
    return run_data.get("pipeline_stages", [])

def get_image_path(run_data, datapoint_id, stage):
    """Get the absolute image path for a specific datapoint and stage.

    Args:
        run_data: Pipeline run data dictionary
        datapoint_id: ID of the datapoint
        stage: Stage name

    Returns:
        Absolute path to the image file, or None if not found
    """
    if not run_data or not datapoint_id or not stage:
        return None

    datapoint_data = run_data.get("datapoints", {}).get(datapoint_id, {})
    relative_path = datapoint_data.get(stage)

    if relative_path:
        # Convert relative path to absolute path from project root
        project_root = get_project_root()
        absolute_path = project_root / relative_path
        return str(absolute_path)

    return None

def main():
    st.set_page_config(
        page_title="Pipeline Visualization App",
        page_icon="🔬",
        layout="wide"
    )

    st.title("🔬 Data Processing Pipeline Visualizer")
    st.markdown("---")

    # Sidebar for run and datapoint selection
    with st.sidebar:
        st.header("📋 Selection Panel")

        # Pipeline Run Selection
        st.subheader("Pipeline Run")
        pipeline_runs = get_pipeline_runs()

        if not pipeline_runs:
            st.error("No pipeline runs found. Please run a pipeline first.")
            st.stop()

        selected_run = st.selectbox(
            "Choose a pipeline run:",
            options=pipeline_runs,
            index=0
        )

        # Load run data
        run_data = load_run_data(selected_run)

        if not run_data:
            st.error(f"Could not load data for run: {selected_run}")
            st.stop()

        # Datapoint Selection
        st.subheader("Datapoint")
        datapoint_ids = get_datapoint_ids(run_data)

        if not datapoint_ids:
            st.error("No datapoints found in selected run.")
            st.stop()

        # selected_datapoint = st.selectbox(
        #     "Choose a datapoint:",
        #     options=datapoint_ids,
        #     index=0
        # )
        # For copilot: Replace the selectbox for selecting a datapoint with a "Next" button that cycles through the datapoints.
        selected_datapoint = st.session_state.get("selected_datapoint", datapoint_ids[0])
        if st.button("Next Datapoint"):
            current_index = datapoint_ids.index(selected_datapoint)
            next_index = (current_index + 1) % len(datapoint_ids)
            selected_datapoint = datapoint_ids[next_index]
            st.session_state["selected_datapoint"] = selected_datapoint

        # Display run info
        st.markdown("---")
        st.subheader("📊 Run Information")
        st.write(f"**Run ID:** `{selected_run}`")
        st.write(f"**Datapoint ID:** `{selected_datapoint}`")
        st.write(f"**Total Datapoints:** {len(datapoint_ids)}")

        pipeline_stages = get_pipeline_stages(run_data)
        st.write(f"**Pipeline Stages:** {', '.join(pipeline_stages)}")

    # Main content area
    st.header("🖼️ Pipeline Output Visualization")

    # Get available stages
    pipeline_stages = get_pipeline_stages(run_data)

    if not pipeline_stages:
        st.error("No pipeline stages found.")
        st.stop()

    # Create two columns for image comparison
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📷 Stage 1")
        stage1_choice = st.selectbox(
            "Select stage for column 1:",
            options=pipeline_stages,
            index=0,
            key="stage1"
        )

        # Display image for stage 1
        image_path1 = get_image_path(run_data, selected_datapoint, stage1_choice)

        if image_path1 and Path(image_path1).exists():
            try:
                image1 = Image.open(image_path1)
                st.image(image1, caption=f"Stage: {stage1_choice}", width='stretch')

                # Display image info
                st.info(f"**Dimensions:** {image1.size[0]} × {image1.size[1]} pixels")
                st.code(f"Path: {image_path1}")

            except Exception as e:
                st.error(f"Error loading image: {e}")
        else:
            st.warning(f"Image not found for stage '{stage1_choice}'")

    with col2:
        st.subheader("📷 Stage 2")
        stage2_choice = st.selectbox(
            "Select stage for column 2:",
            options=pipeline_stages,
            index=min(1, len(pipeline_stages) - 1),
            key="stage2"
        )

        # Display image for stage 2
        image_path2 = get_image_path(run_data, selected_datapoint, stage2_choice)

        if image_path2 and Path(image_path2).exists():
            try:
                image2 = Image.open(image_path2)
                st.image(image2, caption=f"Stage: {stage2_choice}", width='stretch')

                # Display image info
                st.info(f"**Dimensions:** {image2.size[0]} × {image2.size[1]} pixels")
                st.code(f"Path: {image_path2}")

            except Exception as e:
                st.error(f"Error loading image: {e}")
        else:
            st.warning(f"Image not found for stage '{stage2_choice}'")

    # Additional information section
    st.markdown("---")
    with st.expander("🔍 Raw Data Inspection"):
        st.subheader("Run Data JSON")
        st.json(run_data)

if __name__ == "__main__":
    main()