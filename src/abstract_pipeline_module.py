"""Abstract base class for data processing pipeline modules."""

from abc import ABC, abstractmethod
from typing import TypeVar, Generic, Any
from pathlib import Path

InputType = TypeVar('InputType')
OutputType = TypeVar('OutputType')


class AbstractPipelineModule(ABC, Generic[InputType, OutputType]):
    """Abstract base class for pipeline processing modules.

    Provides a framework for creating type-safe, modular data processing stages
    that generate visual outputs and maintain consistent interfaces.

    Args:
        height: Height of generated output images in pixels
        width: Width of generated output images in pixels
        output_dir: Directory path for saving generated files
    """

    def __init__(self, height: int, width: int, output_dir: Path) -> None:
        """Initialize the pipeline module with output specifications."""
        self.height = height
        self.width = width
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def parse_input_data(self, input_data: InputType) -> Any:
        """Parse and validate input data for processing.

        Args:
            input_data: Raw input data of specified InputType

        Returns:
            Parsed data ready for processing
        """

    @abstractmethod
    def process_data(self, parsed_data: Any) -> Any:
        """Apply core processing logic to parsed data.

        Args:
            parsed_data: Output from parse_input_data method

        Returns:
            Processed data ready for visualization and output construction
        """

    @abstractmethod
    def visualize_output_data(self, processed_data: Any, filename: str) -> None:
        """Generate and save visual representation of processed data.

        Args:
            processed_data: Output from process_data method
            filename: Name for the output image file
        """

    @abstractmethod
    def construct_output_data(self, processed_data: Any) -> OutputType:
        """Construct final output data in specified OutputType format.

        Args:
            processed_data: Output from process_data method

        Returns:
            Final output data in OutputType format
        """

    def run(self, input_data: InputType, filename: str) -> OutputType:
        """Execute the complete pipeline for given input data.

        Orchestrates the full processing workflow: parse → process → visualize → output.

        Args:
            input_data: Input data of specified InputType
            filename: Name for the output visualization file

        Returns:
            Processed output data of specified OutputType
        """
        parsed_data = self.parse_input_data(input_data)
        processed_data = self.process_data(parsed_data)
        self.visualize_output_data(processed_data, filename)
        return self.construct_output_data(processed_data)