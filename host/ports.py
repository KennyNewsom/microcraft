"""Discover micro:bit serial ports without opening any serial connection."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.tools/python'))
from serial.tools import list_ports


def discover(ports=None):
    ports = list_ports.comports() if ports is None else ports
    return sorted(({'port': p.device, 'boardId': p.serial_number or ''} for p in ports
                   if p.vid == 0x0d28 and p.pid == 0x0204 and
                   (p.serial_number or '').lower().startswith('99')), key=lambda p: p['port'])


def select_port(port=None, board_id=None, ports=None, *, strict=False):
    devices = discover(ports)
    if port:
        return next((p for p in devices if p['port'].lower() == port.lower()),
                    {'port': port, 'boardId': ''})
    if board_id:
        matching = [p for p in devices if p['boardId'].lower() == board_id.lower()]
        if len(matching) == 1:
            return matching[0]
        if strict:
            raise ValueError('Selected micro:bit is no longer available. Run the launcher again.')
    if len(devices) == 1:
        return devices[0]
    if not devices:
        raise ValueError('No micro:bit detected. Connect it with a USB data cable.')
    choices = ', '.join(p['port'] + ' (' + p['boardId'] + ')' for p in devices)
    raise ValueError('Multiple micro:bits detected: ' + choices +
                     '. Set MICROCRAFT_BOARD_ID or boardId in microcraft.local.json, or connect only one board.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port')
    parser.add_argument('--board-id')
    parser.add_argument('--list', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(discover() if args.list else select_port(args.port, args.board_id)))
    except ValueError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
