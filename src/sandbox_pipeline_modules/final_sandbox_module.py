"""Final sandbox module: converts strings to ASCII codes."""

import sys
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from abstract_pipeline_module import AbstractPipelineModule


class FinalSandboxModule(AbstractPipelineModule[str, int]):
    """Pipeline module that converts string input to ASCII code of first character.

    Input: String (typically from previous pipeline stage)
    Output: Integer representing ASCII code of first character
    Visualization: Image with the ASCII code number on white background
    """

    def parse_input_data(self, input_data: str) -> str:
        """Validate and return the input string.

        Args:
            input_data: String to process

        Returns:
            The input string unchanged

        Raises:
            ValueError: If input string is empty
        """
        if not input_data:
            raise ValueError("Input string is empty")
        return input_data

    def process_data(self, parsed_data: str) -> int:
        """Convert first character of string to its ASCII code.

        Args:
            parsed_data: Non-empty string

        Returns:
            ASCII code of the first character

        Raises:
            ValueError: If input string is empty
        """
        if not parsed_data:
            raise ValueError("Input string is empty")
        return ord(parsed_data[0])

    def visualize_output_data(self, processed_data: int, filename: str) -> None:
        """Create an image with the ASCII code centered on white background.

        Args:
            processed_data: ASCII code as integer
            filename: Name for the output image file
        """
        image = Image.new('RGB', (self.width, self.height), color='white')
        draw = ImageDraw.Draw(image)

        font = self._get_font()
        text = str(processed_data)

        # Calculate centered position
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        x = (self.width - text_width) // 2
        y = (self.height - text_height) // 2

        draw.text((x, y), text, fill='black', font=font)

        output_path = self.output_dir / filename
        image.save(output_path)

    def construct_output_data(self, processed_data: int) -> int:
        """Return the ASCII code as final output.

        Args:
            processed_data: ASCII code as integer

        Returns:
            The same ASCII code integer
        """
        return processed_data

    def _get_font(self) -> ImageFont.FreeTypeFont:
        """Get a font for text rendering, with fallback to default.

        Returns:
            Font object for rendering text
        """
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Arial.ttf",  # macOS
            "C:/Windows/Fonts/arial.ttf"        # Windows
        ]

        for font_path in font_paths:
            try:
                return ImageFont.truetype(font_path, 48)
            except (IOError, OSError):
                continue

        return ImageFont.load_default()