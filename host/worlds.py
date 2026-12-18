"""Named PC save directories. The original world remains in its original location."""
import json
from pathlib import Path
import re
import secrets
from chunks import ChunkStore, atomic_json


class WorldLibrary:
    def __init__(self, project):
        self.project = Path(project)
        self.directory = self.project / 'worlds'
        self.pointer = self.directory / 'active.json'
        self.active = json.loads(self.pointer.read_text())['active'] if self.pointer.exists() else 'default'
        self.path(self.active)

    def path(self, name):
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,31}', name):
            raise ValueError('World names need 1–32 letters, numbers, hyphens or underscores')
        if name.lower() != name:
            raise ValueError('Use lowercase world names')
        if re.fullmatch(r'(con|prn|aux|nul|com[0-9]|lpt[0-9])', name):
            raise ValueError('That name is reserved by Windows')
        path = self.project / 'world' if name == 'default' else self.directory / name
        parent = self.project if name == 'default' else self.directory
        if path.resolve() != parent.resolve() / path.name or path.is_symlink():
            raise ValueError('World must stay inside its save directory')
        return path

    def store(self, name):
        path = self.path(name)
        if name != 'default' and not (path / 'chunks-v1/world.json').is_file():
            raise ValueError('World does not exist')
        return ChunkStore(path)

    def prepare(self, name, create=False):
        path = self.path(name)
        if create:
            if name == 'default' or path.exists():
                raise ValueError('World already exists')
            return ChunkStore(path, seed=secrets.randbits(32))
        return self.store(name)

    def activate(self, name):
        self.path(name)
        atomic_json(self.pointer, {'active': name})
        self.active = name

    def info(self, can_switch=True):
        names = ['default']
        if self.directory.exists():
            for path in sorted(self.directory.iterdir()):
                if path.is_dir() and (path / 'chunks-v1/world.json').is_file():
                    try:
                        self.path(path.name)
                        names.append(path.name)
                    except ValueError:
                        continue
        return {'active': self.active, 'canSwitch': can_switch, 'worlds': names}
