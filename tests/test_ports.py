from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from ports import discover, select_port


def device(port, uid, vid=0x0d28, pid=0x0204):
    return SimpleNamespace(device=port, serial_number=uid, vid=vid, pid=pid)


class PortDiscoveryTests(unittest.TestCase):
    def test_launcher_choice_never_switches_to_remaining_board(self):
        devices = [device('COM8', '9906BLUE')]
        with self.assertRaisesRegex(ValueError, 'no longer available'):
            select_port(board_id='9904yellow', ports=devices, strict=True)
        self.assertEqual(select_port(board_id='9906blue', ports=devices, strict=True)['port'], 'COM8')

    def test_single_board_follows_changed_com_port(self):
        self.assertEqual(select_port(ports=[device('COM12', '9904YELLOW')])['port'], 'COM12')
        self.assertEqual(select_port(board_id='9904yellow', ports=[device('COM19', '9904YELLOW')])['port'], 'COM19')

    def test_multiple_boards_need_identity_instead_of_first_port(self):
        devices = [device('COM5', '9904YELLOW'), device('COM7', '9906BLUE')]
        with self.assertRaisesRegex(ValueError, 'Multiple micro:bits'): select_port(ports=devices)
        self.assertEqual(select_port(board_id='9906blue', ports=devices)['port'], 'COM7')
        self.assertEqual(select_port(board_id='9904yellow', ports=devices)['port'], 'COM5')

    def test_bluetooth_and_other_usb_serial_devices_are_not_selected(self):
        self.assertEqual(discover([device('COM6', None, None, None), device('COM3', 'OTHER')]), [])
        with self.assertRaisesRegex(ValueError, 'No micro:bit'): select_port(ports=[])

    def test_only_connected_board_and_explicit_override(self):
        devices = [device('COM10', '9904YELLOW')]
        self.assertEqual(select_port(board_id='9906blue', ports=devices)['port'], 'COM10')
        self.assertEqual(select_port(port='COM10', ports=devices)['boardId'], '9904YELLOW')
