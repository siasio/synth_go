#!/usr/bin/env python3
"""
Test script for Go board synthesis pipeline.
Runs a basic test to verify all modules are working correctly.
"""

import sys
import subprocess
from pathlib import Path


def test_dependencies():
    """Test that all required dependencies are available."""
    print("Testing dependencies...")
    try:
        import gokit
        print("  ✓ gokit library available")
    except ImportError:
        print("  ✗ gokit library not found. Install with: pip install -e ../gokit")
        return False

    try:
        import yaml
        print("  ✓ PyYAML available")
    except ImportError:
        print("  ✗ PyYAML not found. Install with: pip install PyYAML")
        return False

    try:
        import numpy
        print("  ✓ NumPy available")
    except ImportError:
        print("  ✗ NumPy not found. Install with: pip install numpy")
        return False

    try:
        import bpy
        print("  ✓ Blender Python API available")
    except ImportError:
        print("  ⚠ Blender Python API not found. 3D rendering will not work.")
        print("    Install with: pip install bpy")

    return True


def find_test_sgf():
    """Find a test SGF file for the pipeline."""
    print("Looking for test SGF files...")

    # Check common locations
    test_paths = [
        "../go_datasets/self-play/kata-selfplay-raw/2025-09-18sgfs/",
        "../go_datasets/professional/",
        "assets/test_data/"
    ]

    for base_path in test_paths:
        path = Path(base_path).absolute()
        if path.exists():
            sgf_files = list(path.glob("**/*.sgf"))
            if sgf_files:
                print(f"  ✓ Found SGF files in {path}")
                # Find a specific file that we know works well
                # Try to find the file we tested with
                for sgf_file in sgf_files:
                    if "000035C45E9C27F12D9F5D4ACC2AD592.sgf" in str(sgf_file):
                        return sgf_file.absolute()
                # If not found, return the first one
                return sgf_files[0].absolute()

    print("  ✗ No SGF files found. Please ensure go_datasets is available.")
    return None


def test_pipeline_modules(sgf_file):
    """Test the pipeline modules individually."""
    print(f"Testing pipeline with SGF file: {sgf_file}")

    modules_to_test = [
        ["position_fetcher"],
        ["position_fetcher", "position_preprocessor"],
        ["position_fetcher", "position_preprocessor", "position_processor"]
    ]

    for i, modules in enumerate(modules_to_test, 1):
        print(f"\nTest {i}: Running modules {' -> '.join(modules)}")

        # Ensure we run from the project root directory
        project_root = Path(__file__).parent
        script_path = project_root / "src" / "run_pipeline.py"

        cmd = [
            sys.executable, str(script_path)
        ] + modules + ["--input", str(sgf_file)]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
                cwd=project_root  # Run from project root
            )

            if result.returncode == 0:
                print(f"  ✓ Test {i} passed")
                # Extract run ID from output
                for line in result.stdout.split('\n'):
                    if "Run ID:" in line:
                        run_id = line.split("Run ID: ")[1].strip()
                        print(f"    Output saved to: output/pipeline_runs/{run_id}/")
                        break
            else:
                print(f"  ✗ Test {i} failed")
                print(f"    Return code: {result.returncode}")
                print(f"    Error: {result.stderr}")
                if result.stdout:
                    print(f"    Output: {result.stdout}")
                return False

        except subprocess.TimeoutExpired:
            print(f"  ✗ Test {i} timed out")
            return False
        except Exception as e:
            print(f"  ✗ Test {i} error: {e}")
            return False

    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("Go Board Synthesis Pipeline Test")
    print("=" * 60)

    # Test 1: Dependencies
    if not test_dependencies():
        print("\n❌ Dependency test failed. Please install missing packages.")
        return 1

    print("\n" + "=" * 60)

    # Test 2: Find test data
    sgf_file = find_test_sgf()
    if not sgf_file:
        print("\n❌ No test SGF files found. Please check dataset availability.")
        return 1

    print("\n" + "=" * 60)

    # Test 3: Pipeline modules
    if not test_pipeline_modules(sgf_file):
        print("\n❌ Pipeline test failed.")
        return 1

    print("\n" + "=" * 60)
    print("🎉 All tests passed!")
    print("\nNext steps:")
    print("1. Check the generated output in output/pipeline_runs/")
    print("2. Review GO_PIPELINE_USAGE.md for detailed usage instructions")
    print("3. Customize src/configs/default_config.yaml for your needs")
    print("4. For 3D rendering, ensure Blender GPU support is configured")

    return 0


if __name__ == "__main__":
    sys.exit(main())