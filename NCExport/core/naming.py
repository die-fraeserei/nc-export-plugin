"""Builds the names of the exported files."""

import re


def sanitize(name):
    """Replaces each character that is not an ASCII letter or digit by '-'."""
    return re.sub('[^A-Za-z0-9]', '-', name)


def setup_stem(setup_number, setup_name):
    """For the operations that are in a setup, but not in a folder."""
    return _join(setup_number, setup_name)


def folder_stem(setup_number, folder_number, setup_name, folder_name):
    return _join(setup_number, folder_number, setup_name, folder_name)


def _join(*parts):
    # Collapse dashes only after joining, so that names that start or end
    # with a special character do not leave double dashes at the joins.
    return re.sub('-+', '-', '-'.join(sanitize(str(part)) for part in parts))


def file_name(stem, extension):
    extension = extension.lstrip('.')
    return f'{stem}.{extension}' if extension else stem
