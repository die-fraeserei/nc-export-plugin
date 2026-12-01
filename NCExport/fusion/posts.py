"""Finds the post processors in the user's local and cloud libraries."""

import traceback
from dataclasses import dataclass

import adsk.cam
import adsk.core

_MISSING_FOLDER = 'does not point to an existing folder'

# Setup sheet and other helper posts do not produce machine code.
_MACHINING = (adsk.cam.PostCapabilities.Milling
              | adsk.cam.PostCapabilities.Turning
              | adsk.cam.PostCapabilities.Jet)


@dataclass(frozen=True)
class Post:
    url: str    # identifies the post; labels need not be stable
    label: str  # shown in the dialog
    extension: str  # of the files it creates, as declared by the post


def find_posts():
    """Returns (posts, names of the libraries that could not be fully read)."""
    library = adsk.cam.CAMManager.get().libraryManager.postLibrary
    locations = adsk.cam.LibraryLocations
    posts, unreadable = [], []
    for name, location in (('Local', locations.LocalLibraryLocation),
                           ('Cloud', locations.CloudLibraryLocation)):
        found = []
        try:
            complete = _collect(
                library, library.urlByLocation(location), name, found)
        except Exception as error:
            # Do not ask doesPathExist() beforehand: it can deny library
            # roots that can be listed.
            if _MISSING_FOLDER in str(error):
                # Normal for a library that was never used.
                adsk.core.Application.get().log(
                    f'NC Export: the {name} post library has no folder.')
                complete = True
            else:
                _log()  # must not take the other library down
                complete = False
        if not complete:
            unreadable.append(name)
        adsk.core.Application.get().log(
            f'NC Export: {len(found)} posts in the {name} library.')
        posts += sorted(found, key=lambda post: post.label.lower())
    return posts, unreadable


def _collect(library, folder, path, found):
    """Adds all posts below a library folder. Returns whether all were read."""
    complete = True
    for url in library.childAssetURLs(folder) or []:
        try:
            config = library.postConfigurationAtURL(url)
            if config is None:
                complete = False
            elif config.capability & _MACHINING:
                name = config.description or url.leafName
                found.append(Post(
                    url.toString(), f'{name} ({url.leafName}) [{path}]',
                    config.extension))
        except Exception:
            _log()
            complete = False
    for child in library.childFolderURLs(folder) or []:
        try:
            child_path = f'{path}/{library.displayName(child) or child.leafName}'
            complete = _collect(library, child, child_path, found) and complete
        except Exception:
            _log()
            complete = False
    return complete


def _log():
    adsk.core.Application.get().log(traceback.format_exc())
