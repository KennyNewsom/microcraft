from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from chunks import ChunkStore, Pager
from worlds import WorldLibrary
from test_chunks import Link


class WorldLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_independent_worlds_keep_original_and_active_selection(self):
        original = ChunkStore(self.root / 'world')
        original.save((0, 0), {12: 65})
        before = (self.root / 'world/chunks-v1/0.0.json').read_bytes()
        library = WorldLibrary(self.root)
        with patch('worlds.secrets.randbits', return_value=123):
            second = library.prepare('creative', create=True)
        self.assertEqual(second.meta['seed'], 123)
        self.assertIsNone(second.load((0, 0)))
        second.save((0, 0), {12: 4})
        library.activate('creative')
        self.assertEqual(WorldLibrary(self.root).active, 'creative')
        library.activate('default')
        self.assertEqual(library.store('default').load((0, 0)), {12: 65})
        self.assertEqual(library.store('creative').load((0, 0)), {12: 4})
        self.assertEqual((self.root / 'world/chunks-v1/0.0.json').read_bytes(), before)
        self.assertEqual(library.info()['worlds'], ['default', 'creative'])

    def test_invalid_worlds_never_escape_or_replace_saves(self):
        library = WorldLibrary(self.root)
        for name in ('../world', 'a/b', '', 'CON', 'con', 'com1', 'A', 'bad name', 'x' * 33):
            with self.assertRaises(ValueError): library.prepare(name, True)
        with self.assertRaises(ValueError): library.prepare('missing')
        library.prepare('safe', True)
        with self.assertRaises(ValueError): library.prepare('safe', True)
        with self.assertRaises(ValueError): library.prepare('default', True)
        self.assertEqual(library.active, 'default')

    def test_dirty_old_world_is_saved_before_new_seed_is_used(self):
        library = WorldLibrary(self.root)
        link = Link()
        pager = Pager(link, library.store('default'))
        pager.view(0, (0, 0))
        slot = pager.loaded[(0, 0)]['slot']
        link.slots[slot]['edits'][12] = 65
        link.slots[slot]['dirty'] = True
        pager.view(0)
        self.assertFalse(pager.loaded)
        target = library.prepare('second', True)
        library.activate('second')
        Pager(link, target)
        self.assertEqual(library.store('default').load((0, 0)), {12: 65})
        self.assertIsNone(target.load((0, 0)))

    def test_selection_write_failure_keeps_active_world(self):
        library = WorldLibrary(self.root)
        library.prepare('second', True)
        with patch('worlds.atomic_json', side_effect=OSError('disk full')):
            with self.assertRaises(OSError): library.activate('second')
        self.assertEqual(library.active, 'default')
