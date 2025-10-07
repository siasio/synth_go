#!/usr/bin/env python3
"""
Script to run the Streamlit visualization app.
"""

import subprocess
import sys
from pathlib import Path

def main():
    """Run the Streamlit app."""
    app_path = Path(__file__).parent / "app.py"

    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_path),
        "--server.port=8501",
        "--server.address=localhost"
    ]

    print("Starting Streamlit app...")
    print(f"Command: {' '.join(cmd)}")
    print("Access the app at: http://localhost:8501")
    print("Press Ctrl+C to stop the app")
    print("-" * 50)

    subprocess.run(cmd)

if __name__ == "__main__":
    main()