"""Decides which files an export produces."""

from dataclasses import dataclass
from typing import Optional, Tuple

from .model import Folder, Operation, Setup
from .naming import file_name, folder_stem, setup_stem


@dataclass(frozen=True)
class Target:
    setup: Setup
    folder: Optional[Folder]  # None: the operations outside of folders
    operations: Tuple[Operation, ...]
    stem: str
    file_name: str


@dataclass(frozen=True)
class Plan:
    targets: Tuple[Target, ...]
    skipped: Tuple[str, ...]  # folders without active operations


def make_plan(setups, extension):
    """Plans the export of the selected setups, given in browser order."""
    targets, skipped = [], []
    for setup_number, setup in enumerate(setups, start=1):
        for folder_number, folder in enumerate(setup.folders, start=1):
            if not folder.operations:
                skipped.append(f'{setup.name} / {folder.name}')
                continue
            stem = folder_stem(
                setup_number, folder_number, setup.name, folder.name)
            targets.append(Target(setup, folder, folder.operations, stem,
                                  file_name(stem, extension)))
        if setup.loose:
            stem = setup_stem(setup_number, setup.name)
            targets.append(Target(setup, None, setup.loose, stem,
                                  file_name(stem, extension)))
    return Plan(tuple(targets), tuple(skipped))
