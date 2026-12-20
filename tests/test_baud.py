from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'host'), str(ROOT / 'tools')]
import baud
import benchmark_baud as bench


class BaudTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(patch.object(baud, 'DIRECTORY', Path(directory.name)))
        self.reset = self.enterContext(patch.object(bench, 'reset'))
        self.trial = self.enterContext(patch.object(bench, 'trial'))

    def test_failed_stream_falls_back_only_during_benchmark(self):
        port = Mock()
        self.trial.side_effect = [bench.LinkError('CRC mismatch'), {'baud': 921600}]
        bench.benchmark(port, '9906abc')
        self.assertEqual([call.args[1] for call in self.trial.call_args_list], [1000000, 921600])
        self.assertEqual(self.reset.call_count, 3)
        self.assertEqual(baud.selected_rate('9906ABC'), 921600)
        self.assertEqual(baud.selected_rate('9904ABC'), 230400)

    def test_all_failed_invalidates_previous_success(self):
        self.trial.return_value = {'baud': 1000000}
        bench.benchmark(Mock(), '9906abc')
        self.trial.side_effect = bench.LinkError('Timeout')
        with self.assertRaisesRegex(RuntimeError, 'No speed passed'):
            bench.benchmark(Mock(), '9906abc')
        with self.assertRaisesRegex(ValueError, 'No verified speed'):
            baud.selected_rate('9906ABC')
