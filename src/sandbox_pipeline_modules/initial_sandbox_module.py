"""Initial sandbox module: processes text files to duplicate first character."""

import sys
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from typing import Union

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from abstract_pipeline_module import AbstractPipelineModule


class InitialSandboxModule(AbstractPipelineModule[Path, str]):
    """Pipeline module that extracts and duplicates the first character from text files.

    Input: Path to a text file
    Output: String containing the first character repeated twice
    Visualization: Image with the duplicated character on white background
    """

    def parse_input_data(self, input_data: Path) -> str:
        """Read the first character from a text file.

        Args:
            input_data: Path to the text file to process

        Returns:
            First character from the file

        Raises:
            ValueError: If the file is empty
            FileNotFoundError: If the file doesn't exist
        """
        try:
            with open(input_data, 'r', encoding='utf-8') as file:
                content = file.read()
                if content:
                    return content[0]
                else:
                    raise ValueError(f"Input file is empty: {input_data}")
        except FileNotFoundError:
            raise FileNotFoundError(f"Input file not found: {input_data}")

    def process_data(self, parsed_data: str) -> str:
        """Duplicate the input character.

        Args:
            parsed_data: Single character string

        Returns:
            The character repeated twice
        """
        return parsed_data * 2

    def visualize_output_data(self, processed_data: str, filename: str) -> None:
        """Create an image with the duplicated character centered on white background.

        Args:
            processed_data: The duplicated character string
            filename: Name for the output image file
        """
        image = Image.new('RGB', (self.width, self.height), color='white')
        draw = ImageDraw.Draw(image)

        font = self._get_font()
        text = processed_data

        # Calculate centered position
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        x = (self.width - text_width) // 2
        y = (self.height - text_height) // 2

        draw.text((x, y), text, fill='black', font=font)

        output_path = self.output_dir / filename
        image.save(output_path)

    def construct_output_data(self, processed_data: str) -> str:
        """Return the processed data as final output.

        Args:
            processed_data: The duplicated character string

        Returns:
            The same duplicated character string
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