"""Remembers the dialog settings between exports. No Fusion imports here."""

import json
import os
import sys
import tempfile
from dataclasses import asdict, dataclass, fields


@dataclass(frozen=True)
class Settings:
    folder: str = ''
    post_url: str = ''
    overwrite: bool = False


def default_path():
    """Outside of the add-in, so that updating it keeps the settings."""
    if sys.platform == 'darwin':
        base = os.path.expanduser('~/Library/Application Support')
    elif os.name == 'nt':
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
    else:
        base = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser(
            '~/.config')
    return os.path.join(base, 'NCExport', 'settings.json')


def load(path):
    """The stored settings. Anything missing or broken gets its default."""
    try:
        with open(path, encoding='utf-8') as file:
            stored = json.load(file)
    except (OSError, ValueError):
        return Settings()
    if not isinstance(stored, dict):
        return Settings()
    values = {}
    for field in fields(Settings):
        value = stored.get(field.name)
        if isinstance(value, type(field.default)):
            values[field.name] = value
    return Settings(**values)


def save(path, settings):
    """Writes the settings, replacing the old ones only when complete."""
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=directory, suffix='.part')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as file:
            json.dump(asdict(settings), file, indent=2)
        os.replace(temporary, path)
    except BaseException:
        os.remove(temporary)
        raise


def encode_ids(ids):
    return json.dumps(sorted(ids))


def decode_ids(text):
    """IDs stored by encode_ids. Broken data gives an empty set."""
    try:
        ids = json.loads(text)
    except (TypeError, ValueError):
        return set()
    if not isinstance(ids, list):
        return set()
    return {i for i in ids if isinstance(i, int) and not isinstance(i, bool)}
