import unittest
import tempfile
import shutil
import json
from pathlib import Path
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from run_pipeline import run_pipeline


class TestRunPipeline(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

        # Create a test file
        self.test_file = Path(self.temp_dir) / "test_input.txt"
        self.test_file.write_text("Hello World")

        # Create a test directory with multiple files
        self.test_dir = Path(self.temp_dir) / "test_files"
        self.test_dir.mkdir()

        for i, content in enumerate(["Apple", "Banana", "Cherry"]):
            test_file = self.test_dir / f"file{i+1}.txt"
            test_file.write_text(f"{content} content for testing")

        self.original_cwd = os.getcwd()
        os.chdir(Path(__file__).parent.parent)

        # Clean up any existing output
        output_dir = Path("output/pipeline_runs")
        if output_dir.exists():
            shutil.rmtree(output_dir)

    def tearDown(self):
        os.chdir(self.original_cwd)
        shutil.rmtree(self.temp_dir)

    def test_run_pipeline_creates_output_structure(self):
        run_pipeline(["initial", "final"], self.test_file)

        output_dir = Path("output/pipeline_runs")
        self.assertTrue(output_dir.exists())

        run_dirs = list(output_dir.iterdir())
        self.assertEqual(len(run_dirs), 1)

        run_dir = run_dirs[0]
        self.assertTrue(run_dir.is_dir())

        initial_dir = run_dir / "initial"
        final_dir = run_dir / "final"
        self.assertTrue(initial_dir.exists())
        self.assertTrue(final_dir.exists())

        run_data_file = run_dir / "run_data.json"
        self.assertTrue(run_data_file.exists())

    def test_run_data_json_structure(self):
        run_pipeline(["initial", "final"], self.test_file)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        run_dir = run_dirs[0]
        run_data_file = run_dir / "run_data.json"

        with open(run_data_file, 'r') as f:
            run_data = json.load(f)

        self.assertIn("pipeline_stages", run_data)
        self.assertIn("datapoints", run_data)
        self.assertEqual(run_data["pipeline_stages"], ["initial", "final"])

        datapoints = run_data["datapoints"]
        self.assertEqual(len(datapoints), 1)

        datapoint_id = list(datapoints.keys())[0]
        datapoint_data = datapoints[datapoint_id]

        self.assertIn("initial", datapoint_data)
        self.assertIn("final", datapoint_data)

        initial_file = Path(datapoint_data["initial"])
        final_file = Path(datapoint_data["final"])

        self.assertTrue(initial_file.exists())
        self.assertTrue(final_file.exists())

        self.assertTrue(initial_file.name.endswith(".png"))
        self.assertTrue(final_file.name.endswith(".png"))

    def test_pipeline_output_files_exist(self):
        run_pipeline(["initial", "final"], self.test_file)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        run_dir = run_dirs[0]

        initial_files = list((run_dir / "initial").glob("*.png"))
        final_files = list((run_dir / "final").glob("*.png"))

        self.assertEqual(len(initial_files), 1)
        self.assertEqual(len(final_files), 1)

    def test_pipeline_with_custom_dimensions(self):
        run_pipeline(["initial", "final"], self.test_file, height=128, width=128)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        self.assertEqual(len(run_dirs), 1)

        run_data_file = run_dirs[0] / "run_data.json"
        self.assertTrue(run_data_file.exists())

    def test_datapoint_id_uniqueness(self):
        run_pipeline(["initial", "final"], self.test_file)
        run_pipeline(["initial", "final"], self.test_file)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        self.assertEqual(len(run_dirs), 2)

        run_data_files = [run_dir / "run_data.json" for run_dir in run_dirs]

        datapoint_ids = []
        for run_data_file in run_data_files:
            with open(run_data_file, 'r') as f:
                run_data = json.load(f)
            datapoint_ids.extend(run_data["datapoints"].keys())

        self.assertEqual(len(datapoint_ids), len(set(datapoint_ids)))

    def test_folder_processing_multiple_files(self):
        run_pipeline(["initial", "final"], self.test_dir)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        run_dir = run_dirs[0]
        run_data_file = run_dir / "run_data.json"

        with open(run_data_file, 'r') as f:
            run_data = json.load(f)

        datapoints = run_data["datapoints"]
        self.assertEqual(len(datapoints), 3)  # Should process 3 files

        # Check that all output files exist
        for datapoint_id, file_data in datapoints.items():
            initial_file = Path(file_data["initial"])
            final_file = Path(file_data["final"])
            self.assertTrue(initial_file.exists())
            self.assertTrue(final_file.exists())

    def test_folder_processing_output_files_count(self):
        run_pipeline(["initial", "final"], self.test_dir)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        run_dir = run_dirs[0]

        initial_files = list((run_dir / "initial").glob("*.png"))
        final_files = list((run_dir / "final").glob("*.png"))

        self.assertEqual(len(initial_files), 3)  # 3 input files
        self.assertEqual(len(final_files), 3)    # 3 input files

    def test_empty_folder_raises_error(self):
        empty_dir = Path(self.temp_dir) / "empty"
        empty_dir.mkdir()

        with self.assertRaises(ValueError) as context:
            run_pipeline(["initial", "final"], empty_dir)

        self.assertIn("No .txt files found", str(context.exception))

    def test_nonexistent_path_raises_error(self):
        nonexistent_path = Path(self.temp_dir) / "nonexistent"

        with self.assertRaises(ValueError) as context:
            run_pipeline(["initial", "final"], nonexistent_path)

        self.assertIn("Input source does not exist", str(context.exception))

    def test_single_file_still_works(self):
        run_pipeline(["initial", "final"], self.test_file)

        output_dir = Path("output/pipeline_runs")
        run_dirs = list(output_dir.iterdir())
        run_dir = run_dirs[0]
        run_data_file = run_dir / "run_data.json"

        with open(run_data_file, 'r') as f:
            run_data = json.load(f)

        datapoints = run_data["datapoints"]
        self.assertEqual(len(datapoints), 1)  # Should process 1 file


if __name__ == '__main__':
    unittest.main()