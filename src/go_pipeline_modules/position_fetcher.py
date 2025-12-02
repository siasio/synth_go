"""PositionFetcher module for extracting Go positions from SGF files."""

import random
import glob
from pathlib import Path
from typing import Any, Dict, List
import sys

# Add gokit to path for import
sys.path.append('../gokit')

try:
    import gokit
except ImportError:
    raise ImportError(
        "gokit library not found. Please install it with 'pip install -e ../gokit' "
        "in your conda environment."
    )

from PIL import Image, ImageDraw, ImageFont
from abstract_pipeline_module import AbstractPipelineModule
from go_pipeline_data import GoPosition
from config import load_config


class PositionFetcher(AbstractPipelineModule[Path, GoPosition]):
    """Fetches Go positions from SGF files and converts them to string format.

    This module reads SGF files from a dataset directory, randomly selects positions
    from games, and converts them to a standardized string representation.

    Input: Path to SGF directory or specific SGF file
    Output: GoPosition with 19x19 string representation
    """

    def __init__(self, height: int, width: int, output_dir: Path) -> None:
        """Initialize the PositionFetcher module.

        Args:
            height: Height of generated output images in pixels
            width: Width of generated output images in pixels
            output_dir: Directory path for saving generated files
        """
        super().__init__(height, width, output_dir)
        self.config = load_config().position_fetcher
        random.seed(self.config.get('random_seed', 42))

    def parse_input_data(self, input_data: Path) -> List[Path]:
        """Parse input path and collect SGF files.

        Args:
            input_data: Path to SGF directory or file

        Returns:
            List of SGF file paths

        Raises:
            ValueError: If no SGF files found
        """
        input_path = Path(input_data)

        if input_path.is_file() and input_path.suffix == '.sgf':
            return [input_path]
        elif input_path.is_dir():
            sgf_files = list(input_path.glob('**/*.sgf'))
            if not sgf_files:
                raise ValueError(f"No SGF files found in directory: {input_path}")
            return sgf_files
        else:
            raise ValueError(f"Invalid input path: {input_path}")

    def process_data(self, parsed_data: List[Path]) -> GoPosition:
        """Extract a random position from the SGF files.

        Args:
            parsed_data: List of SGF file paths

        Returns:
            GoPosition object with extracted position

        Raises:
            ValueError: If no valid positions found
        """
        positions_per_game = self.config.get('positions_per_game', 3)
        min_move = self.config.get('min_move_number', 50)
        max_move = self.config.get('max_move_number', 200)
        exclude_endgame = self.config.get('exclude_endgame_moves', 20)

        # Try multiple files until we find a valid position
        max_attempts = min(100, len(parsed_data))
        for _ in range(max_attempts):
            sgf_file = random.choice(parsed_data)

            try:
                game = gokit.load_sgf(str(sgf_file))

                # Count total moves in the game
                total_moves = 0
                current_node = game.root
                while current_node.children:
                    current_node = current_node.children[0]
                    if current_node.move:
                        total_moves += 1

                # Check if game is long enough
                effective_max_move = min(max_move, total_moves - exclude_endgame)
                if effective_max_move <= min_move:
                    continue

                # Choose a random move number within range
                move_number = random.randint(min_move, effective_max_move)

                # Navigate to the chosen position by replaying moves
                game_replay = gokit.new_game(board_size=19, komi=game.komi or 6.5)
                current_node = game.root
                moves_played = 0

                while current_node.children and moves_played < move_number:
                    current_node = current_node.children[0]
                    if current_node.move:
                        try:
                            game_replay.play(current_node.move)
                            moves_played += 1
                        except Exception as e:
                            print(f"Warning: Could not play move {current_node.move}: {e}")
                            break

                # Get the game state at this position
                position_array = game_replay.get_position_array()
                next_to_play = 'B' if moves_played % 2 == 0 else 'W'

                # Convert to string representation
                board_string = self._array_to_string(position_array)

                # Extract game metadata
                game_info = {
                    'file_path': str(sgf_file),
                    'total_moves': total_moves,
                    'board_size': game.board_size,
                    'komi': getattr(game, 'komi', 0.0),
                    'result': getattr(game.root, 'result', None)
                }

                return GoPosition(
                    board_string=board_string,
                    move_number=move_number,
                    next_to_play=next_to_play,
                    game_info=game_info
                )

            except Exception as e:
                print(f"Warning: Failed to process {sgf_file}: {e}")
                continue

        raise ValueError("Could not extract valid position from any SGF files")

    def _array_to_string(self, position_array) -> str:
        """Convert position array to string representation.

        Args:
            position_array: Numpy array where 1=black, -1=white, 0=empty

        Returns:
            String with 19 lines, each with 19 characters
        """
        lines = []
        for row in position_array[:19]:  # Ensure 19x19
            line = ""
            for cell in row[:19]:
                if cell == 1:
                    line += "X"  # Black
                elif cell == -1:
                    line += "O"  # White
                else:
                    line += "-"  # Empty
            lines.append(line)

        # Pad to ensure 19x19
        while len(lines) < 19:
            lines.append("-" * 19)

        return "\n".join(lines)

    def visualize_output_data(self, processed_data: GoPosition, filename: str) -> None:
        """Generate visual representation of the Go position.

        Args:
            processed_data: GoPosition object to visualize
            filename: Name for the output image file
        """
        # Create image
        img = Image.new('RGB', (self.width, self.height), 'white')
        draw = ImageDraw.Draw(img)

        # Calculate board dimensions
        margin = 30
        board_size = min(self.width - 2 * margin, self.height - 2 * margin)
        cell_size = board_size / 18
        board_start_x = (self.width - board_size) // 2
        board_start_y = (self.height - board_size) // 2

        # Draw grid lines
        for i in range(19):
            # Vertical lines
            x = int(round(board_start_x + i * cell_size))
            draw.line([x, board_start_y, x, board_start_y + board_size], fill='black', width=1)
            # Horizontal lines
            y = int(round(board_start_y + i * cell_size))
            draw.line([board_start_x, y, board_start_x + board_size, y], fill='black', width=1)

        # Draw star points
        star_points = [(3, 3), (3, 9), (3, 15), (9, 3), (9, 9), (9, 15), (15, 3), (15, 9), (15, 15)]
        for sx, sy in star_points:
            x = int(round(board_start_x + sx * cell_size))
            y = int(round(board_start_y + sy * cell_size))
            draw.rectangle([x-1, y-1, x+1, y+1], fill='black')

        # Draw stones
        lines = processed_data.board_string.split('\n')
        stone_radius = cell_size // 3
        for i, line in enumerate(lines):
            for j, char in enumerate(line):
                if char in ['X', 'O']:
                    x = board_start_x + j * cell_size
                    y = board_start_y + i * cell_size
                    color = 'black' if char == 'X' else 'white'
                    outline = 'gray' if char == 'O' else 'black'
                    draw.ellipse([x-stone_radius, y-stone_radius, x+stone_radius, y+stone_radius],
                               fill=color, outline=outline, width=2)

        # Add metadata text
        try:
            font = ImageFont.load_default()
        except:
            font = None

        info_text = f"Move: {processed_data.move_number}, Next: {processed_data.next_to_play}"
        if processed_data.game_info:
            info_text += f", File: {Path(processed_data.game_info['file_path']).name}"

        draw.text((10, 10), info_text, fill='black', font=font)

        # Save image
        output_path = self.output_dir / filename
        img.save(output_path)

    def construct_output_data(self, processed_data: GoPosition) -> GoPosition:
        """Construct final output data.

        Args:
            processed_data: Processed GoPosition

        Returns:
            The same GoPosition object
        """
        return processed_data