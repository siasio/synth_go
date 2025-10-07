#!/usr/bin/env python3
"""
Demo script to show how to run the pipeline and then visualize results with Streamlit.
"""

import subprocess
import sys
import time
from pathlib import Path

def run_command(cmd, description):
    """Run a command and show its output."""
    print(f"\n{'='*60}")
    print(f"🔄 {description}")
    print(f"Command: {' '.join(cmd)}")
    print(f"{'='*60}")

    result = subprocess.run(cmd, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    return result.returncode == 0

def main():
    """Demo the complete pipeline workflow."""
    print("🚀 Data Processing Pipeline + Streamlit Visualization Demo")
    print("This script will:")
    print("1. Activate conda environment")
    print("2. Run the pipeline on sample data")
    print("3. Launch the Streamlit visualization app")

    input("\nPress Enter to continue...")

    # Activate conda and run pipeline
    cmd = [
        "bash", "-c",
        "source /home/stas/miniconda3/etc/profile.d/conda.sh && "
        "conda activate synth_go && "
        "python src/run_pipeline.py initial final --input assets/sandbox"
    ]

    if not run_command(cmd, "Running data processing pipeline"):
        print("❌ Pipeline failed to run")
        return

    print("\n✅ Pipeline completed successfully!")
    print("📊 Results saved to output/pipeline_runs/")

    # Show available runs
    output_dir = Path("output/pipeline_runs")
    if output_dir.exists():
        runs = [d.name for d in output_dir.iterdir() if d.is_dir()]
        print(f"📁 Available runs: {len(runs)}")
        for run in runs[-3:]:  # Show last 3 runs
            print(f"  - {run}")

    print("\n" + "="*60)
    print("🎨 Now launching Streamlit visualization app...")
    print("🌐 The app will open at: http://localhost:8501")
    print("⚠️  Press Ctrl+C in this terminal to stop the app")
    print("="*60)

    time.sleep(2)

    # Launch Streamlit app
    cmd = [
        "bash", "-c",
        "source /home/stas/miniconda3/etc/profile.d/conda.sh && "
        "conda activate synth_go && "
        "cd src/vis_app && "
        "python run_app.py"
    ]

    subprocess.run(cmd)

if __name__ == "__main__":
    main()