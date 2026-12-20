"""Per-device speed selection shared by the launcher and benchmark."""
from pathlib import Path
import json

RATES = (1000000, 921600, 460800, 230400, 115200)
DIRECTORY = Path(__file__).resolve().parents[1] / '.tools' / 'baud'


def profile(board_id):
    if not board_id.isalnum():
        raise ValueError('Missing or invalid board ID')
    return DIRECTORY / (board_id.lower() + '.json')


def selected_rate(board_id):
    if board_id:
        path = profile(board_id)
        if path.exists():
            result = json.loads(path.read_text())
            if result['boardId'] != board_id.lower() or result['baud'] not in RATES:
                raise ValueError('No verified speed for this board. Run Benchmark Baud again.')
            return result['baud']
    return 230400
