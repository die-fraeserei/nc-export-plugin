"""Builds the names of the exported files."""

import re


def sanitize(name):
    """Replaces each character that is not an ASCII letter or digit by '-'."""
    return re.sub('[^A-Za-z0-9]', '-', name)


def setup_stem(setup_number, setup_name):
    """For the operations that are in a setup, but not in a folder."""
    return f'{setup_number}-{sanitize(setup_name)}'


def folder_stem(setup_number, folder_number, setup_name, folder_name):
    return (f'{setup_number}-{folder_number}-'
            f'{sanitize(setup_name)}-{sanitize(folder_name)}')


def file_name(stem, extension):
    extension = extension.lstrip('.')
    return f'{stem}.{extension}' if extension else stem
