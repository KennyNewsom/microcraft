"""Find the highest reliable Microcraft rate without opening a saved world."""
import argparse
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / p) for p in ('host', '.tools/diagnostics', '.tools/python')]
from baud import RATES, profile
from ports import select_port
from chunks import ChunkStore, Pager
from link import Link, LinkError
import serial


def reset(uid):
    from pyocd.core.helpers import ConnectHelper
    from pyocd.core.target import Target
    session = ConnectHelper.session_with_chosen_probe(
        unique_id=uid, target_override='nrf52833', blocking=False,
        options={'auto_unlock': False, 'connect_mode': 'attach', 'no_config': True,
                 'frequency': 1000000, 'resume_on_disconnect': True,
                 'cmsis_dap.prefer_v1': True, 'cmsis_dap.limit_packets': True})
    if session is None or session.probe.unique_id.lower() != uid:
        raise RuntimeError('Could not find the selected board for reset.')
    with session:
        session.target.reset(Target.ResetType.SYSTEM)
    time.sleep(.3)


def trial(port, rate):
    link = Link(port)
    report = link.boot(rate, lambda n: print(f'  {n}/10000 exact echoes'))
    cap = struct.unpack('<12I', link.command(4))
    with tempfile.TemporaryDirectory() as directory:
        pager = Pager(link, ChunkStore(directory), cap[8], True, cap[11])
        start = time.monotonic()
        pager.view(0, (0, 0))
        for key in list(pager.loaded):
            pager.read(key)
        report['chunks'] = len(pager.loaded)
        report['view_seconds'] = round(time.monotonic() - start, 3)
        pager.close()
    return report


def benchmark(port, uid):
    attempts = []
    winner = None
    try:
        for rate in RATES:
            print(f'Testing {rate:,} baud')
            port.baudrate = 115200
            reset(uid)
            port.reset_input_buffer()
            try:
                result = trial(port, rate)
            except LinkError as error:
                print(f'FAIL at {rate:,}: {error}')
                attempts.append({'baud': rate, 'error': str(error)})
                continue
            attempts.append(result)
            winner = rate
            print('PASS', result)
            break
    finally:
        reset(uid)
    path = profile(uid)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(boardId=uid, baud=winner, attempts=attempts), indent=2))
    temp.replace(path)
    if not winner:
        raise RuntimeError('No speed passed. Disconnect WebUSB editors and rerun the benchmark.')
    print(f'Saved {winner:,} baud for this board. Ready for normal startup.')


def main():
    from importlib.util import find_spec
    if find_spec('pyocd') is None or find_spec('hid') is None:
        raise SystemExit('Install benchmark support first: python -m pip install --target .tools/diagnostics pyocd==0.47.0 hidapi')
    parser = argparse.ArgumentParser()
    parser.add_argument('--board-id')
    args = parser.parse_args()
    config = ROOT / 'microcraft.local.json'
    settings = json.loads(config.read_text()) if config.exists() else {}
    port = None if args.board_id else os.getenv('MICROCRAFT_PORT') or settings.get('serialPort')
    preferred = args.board_id or os.getenv('MICROCRAFT_BOARD_ID') or settings.get('boardId')
    device = select_port(port, preferred)
    uid = device['boardId'].lower()
    if not uid.startswith(('9904', '9905', '9906')) or (args.board_id and args.board_id.lower() != uid):
        raise ValueError('Selected micro:bit V2 is not connected.')
    print('Benchmarking', device['port'], uid)
    with serial.Serial(device['port'], 115200, timeout=.05, write_timeout=1) as connection:
        benchmark(connection, uid)


if __name__ == '__main__':
    main()
