"""Plain description of the CAM browser tree, independent of Fusion."""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class Operation:
    id: int
    name: str


@dataclass(frozen=True)
class Folder:
    """A top-level folder of a setup, with nested folders flattened."""
    id: int
    name: str
    operations: Tuple[Operation, ...]  # active ones only


@dataclass(frozen=True)
class Setup:
    id: int
    name: str
    folders: Tuple[Folder, ...]  # all, also those without active operations
    loose: Tuple[Operation, ...] = ()  # active ones outside of folders
