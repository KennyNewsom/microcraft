"""Serial owner. JSON lines on stdio carry bounded RPCs from the PC network adapter."""
import argparse
import json
from pathlib import Path
import queue
import struct
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.tools/python'))
import serial
from link import Link
from chunks import Pager
from worlds import WorldLibrary
from ports import select_port
from baud import RATES, selected_rate


def emit(message):
    print(json.dumps(message), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port')
    parser.add_argument('--board-id')
    parser.add_argument('--selected-board')
    parser.add_argument('--baud', type=int, choices=RATES)
    args = parser.parse_args()
    device = select_port(args.port, args.selected_board or args.board_id, strict=bool(args.selected_board))
    args.port = device['port']
    args.baud = args.baud or selected_rate(device['boardId'])
    emit({'event': 'serial', 'baud': args.baud, **device})
    inbox = queue.Queue(maxsize=32)

    def read_input():
        try:
            for line in sys.stdin:
                if len(line) > 1024:
                    raise ValueError('Oversized IPC command')
                inbox.put(json.loads(line))
        finally:
            inbox.put(None)

    threading.Thread(target=read_input, daemon=True).start()
    with serial.Serial(args.port, 115200, timeout=0.05, write_timeout=1) as port:
        link = Link(port)
        report = link.boot(args.baud, lambda n: emit({'event': 'progress', 'packets': n}))
        palette = json.loads((Path(__file__).parent / 'data/states.json').read_text())['states']
        capability = link.command(4)
        if int.from_bytes(capability[4:8], 'little') != len(palette):
            raise ValueError('Firmware palette differs from PC palette; flash the matching firmware')
        revision = int.from_bytes(capability[8:12], 'little')
        if (revision not in (5, 6, 7, 8) or
                int.from_bytes(capability[12:16], 'little') != 4 or
                int.from_bytes(capability[20:24], 'little') != 100):
            raise ValueError('Firmware revision 5–8 is required; flash the matching firmware')
        buckets = int.from_bytes(capability[32:36], 'little') if revision >= 6 else 4096
        compression = int.from_bytes(capability[44:48], 'little') if revision >= 7 else 0
        library = WorldLibrary(Path(__file__).resolve().parents[1])
        pager = Pager(link, library.store(library.active), buckets, revision >= 6, compression)
        report.update(firmware_revision=revision, serial_compression=bool(compression & 1), cache_bytes=int.from_bytes(capability[:4], 'little'),
                      edit_limit=int.from_bytes(capability[28:32], 'little'),
                      runtime='bare-metal' if int.from_bytes(capability[40:44], 'little') else 'CODAL',
                      worldState=library.info(revision >= 8))
        emit({'event': 'ready', 'report': report})
        while True:
            try:
                request = inbox.get(timeout=0.2)
            except queue.Empty:
                link.command(4)
                continue
            if request is None:
                pager.close()
                break
            op = request['op']
            payload = bytes.fromhex(request.get('payload', ''))
            if op == 23:
                response = json.dumps(library.info(revision >= 8)).encode()
            elif op == 24:
                try:
                    if revision < 8:
                        raise ValueError('World switching needs firmware revision 8. Run Reflash Microcraft Firmware.bat.')
                    if pager.views or pager.loaded:
                        raise ValueError('Players must leave before switching worlds')
                    action = json.loads(payload)
                    target = library.prepare(action['name'], action.get('create') is True)
                    library.activate(action['name'])
                except (ValueError, KeyError, OSError) as error:
                    emit({'id': request['id'], 'error': str(error)})
                    continue
                pager = Pager(link, target, buckets, revision >= 6, compression)
                response = json.dumps(library.info()).encode()
            elif op == 21:
                actor, cx, cz = struct.unpack('<Bii', payload)
                pager.view(actor, (cx, cz))
                response = pager.settle()
            elif op == 22:
                response = pager.read(struct.unpack('<ii', payload))
            elif op in (4, 5, 8, 9, 10):
                response = link.command(op, payload)
                if op == 5:
                    response = pager.checkpoint_edit(response)
                if op == 10:
                    pager.view(payload[47])
                    response = pager.settle()
            else:
                raise ValueError('Invalid network RPC')
            emit({'id': request['id'], 'payload': response.hex()})


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        emit({'event': 'fatal', 'error': str(exc)})
        raise SystemExit(1)
