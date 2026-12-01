"""Checks that run before anything is exported. No Fusion imports here."""

import os
from collections import Counter

from . import preview


def folder_problem(folder):
    """Why files cannot be exported to this folder, or None if they can."""
    if not folder:
        return 'Choose an export folder.'
    if not os.path.isdir(folder):
        return 'The export folder does not exist.'
    if not os.access(folder, os.W_OK | os.X_OK):
        return 'The export folder is not writable.'
    return None


def export_problems(setup_count, folder, post):
    """Every reason why the export cannot start. Empty if it can."""
    problems = []
    if not setup_count:
        problems.append('Check at least one setup.')
    problem = folder_problem(folder)
    if problem:
        problems.append(problem)
    if not post:
        problems.append('Choose a post processor.')
    return problems


def plan_problems(plan, folder, overwrite):
    """Every reason why this plan cannot be exported. Empty if it can.

    Pass an empty folder if the final paths are not known yet.
    """
    if not plan.targets:
        return ['The checked setups contain no active operations.']

    problems = []
    for target in plan.targets:
        if target.has_mixed_tools:
            problems.append(
                f'Different tools in {target.setup.name} / '
                f'{target.folder.name}: ' + '; '.join(target.tools))

    # Compare like case-insensitive file systems do.
    counts = Counter(target.file_name.lower() for target in plan.targets)
    for name, count in counts.items():
        if count > 1:
            problems.append(f'{count} files would be named {name}.')

    if folder:
        names = {preview.CONFLICT: [], preview.BLOCKED: []}
        for target in plan.targets:
            status = preview.target_status(
                folder, target.file_name, overwrite)
            if status in names:
                names[status].append(target.file_name)
        if names[preview.CONFLICT]:
            problems.append('These files already exist: '
                            + ', '.join(names[preview.CONFLICT]))
        if names[preview.BLOCKED]:
            problems.append('Folders with these names are in the way: '
                            + ', '.join(names[preview.BLOCKED]))
    return problems
