"""Checks that run before anything is exported. No Fusion imports here."""

import os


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
