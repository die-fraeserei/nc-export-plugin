"""Describes the planned files for the preview in the dialog."""

import os
from dataclasses import dataclass

NEW = 'new'
REPLACE = 'will be replaced'
CONFLICT = 'already exists'
BLOCKED = 'a folder has this name'
MIXED_TOOLS = 'different tools in folder'
SKIPPED = 'skipped, no active operations'
UNKNOWN = ''  # as long as the folder or the post is not chosen


@dataclass(frozen=True)
class Row:
    name: str
    operations: str
    status: str


def target_status(folder, file_name, overwrite):
    path = os.path.join(folder, file_name)
    # lexists, because a broken symlink also occupies the name.
    if not os.path.lexists(path):
        return NEW
    if os.path.isdir(path):
        return BLOCKED  # not even overwriting helps
    return REPLACE if overwrite else CONFLICT


def _status(target, folder, overwrite):
    if target.has_mixed_tools:
        return MIXED_TOOLS
    if not folder:
        return UNKNOWN
    return target_status(folder, target.file_name, overwrite)


def preview_rows(plan, folder, overwrite):
    """One row per planned file, then one per skipped folder.

    Pass an empty folder if the final paths are not known yet.
    """
    rows = [
        Row(target.file_name, str(len(target.operations)),
            _status(target, folder, overwrite))
        for target in plan.targets]
    rows += [Row(name, '0', SKIPPED) for name in plan.skipped]
    return rows
