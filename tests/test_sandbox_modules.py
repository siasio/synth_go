import unittest
import tempfile
import shutil
from pathlib import Path
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from sandbox_pipeline_modules.initial_sandbox_module import InitialSandboxModule
from sandbox_pipeline_modules.final_sandbox_module import FinalSandboxModule


class TestInitialSandboxModule(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir) / "output"
        self.module = InitialSandboxModule(height=256, width=256, output_dir=self.output_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_parse_input_data(self):
        test_file = Path(self.temp_dir) / "test.txt"
        test_file.write_text("Hello World")

        result = self.module.parse_input_data(test_file)
        self.assertEqual(result, "H")

    def test_parse_input_data_empty_file(self):
        test_file = Path(self.temp_dir) / "empty.txt"
        test_file.write_text("")

        with self.assertRaises(ValueError):
            self.module.parse_input_data(test_file)

    def test_process_data(self):
        result = self.module.process_data("A")
        self.assertEqual(result, "AA")

    def test_visualize_output_data(self):
        filename = "test_output.png"
        self.module.visualize_output_data("BB", filename)

        output_file = self.output_dir / filename
        self.assertTrue(output_file.exists())

    def test_construct_output_data(self):
        result = self.module.construct_output_data("CC")
        self.assertEqual(result, "CC")

    def test_run_full_pipeline(self):
        test_file = Path(self.temp_dir) / "test.txt"
        test_file.write_text("X")

        result = self.module.run(test_file, "full_test.png")
        self.assertEqual(result, "XX")

        output_file = self.output_dir / "full_test.png"
        self.assertTrue(output_file.exists())


class TestFinalSandboxModule(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = Path(self.temp_dir) / "output"
        self.module = FinalSandboxModule(height=256, width=256, output_dir=self.output_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_parse_input_data(self):
        result = self.module.parse_input_data("Hello")
        self.assertEqual(result, "Hello")

    def test_process_data(self):
        result = self.module.process_data("A")
        self.assertEqual(result, 65)  # ASCII code for 'A'

    def test_process_data_empty_string(self):
        with self.assertRaises(ValueError):
            self.module.process_data("")

    def test_visualize_output_data(self):
        filename = "test_output.png"
        self.module.visualize_output_data(65, filename)

        output_file = self.output_dir / filename
        self.assertTrue(output_file.exists())

    def test_construct_output_data(self):
        result = self.module.construct_output_data(97)
        self.assertEqual(result, 97)

    def test_run_full_pipeline(self):
        result = self.module.run("Z", "full_test.png")
        self.assertEqual(result, 90)  # ASCII code for 'Z'

        output_file = self.output_dir / "full_test.png"
        self.assertTrue(output_file.exists())


if __name__ == '__main__':
    unittest.main()