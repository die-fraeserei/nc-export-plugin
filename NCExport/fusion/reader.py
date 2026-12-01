"""Reads CAM data from the active Fusion document."""

import traceback

import adsk.cam
import adsk.core

from ..core import model


def active_cam():
    """The CAM product of the active document, or None if it has none."""
    document = adsk.core.Application.get().activeDocument
    if not document:
        return None
    product = document.products.itemByProductType('CAMProductType')
    return adsk.cam.CAM.cast(product)


def setups(cam):
    """All setups of the document, in browser order."""
    return [cam.setups.item(i) for i in range(cam.setups.count)]


def read_setup(setup):
    """Describes a setup and its contents as plain data."""
    folders, loose = [], []
    for child in _children(setup):
        if _is_folder(child):
            folders.append(model.Folder(
                child.operationId, child.name,
                tuple(_active_operations(child))))
        else:
            # Single operations, and patterns outside of folders.
            loose += _active_operations(child)
    return model.Setup(
        setup.operationId, setup.name, tuple(folders), tuple(loose))


def _is_folder(item):
    # CAMPattern derives from CAMFolder, so a cast to CAMFolder alone would
    # also accept patterns.
    return bool(adsk.cam.CAMFolder.cast(item)
                and not adsk.cam.CAMPattern.cast(item))


def _active_operations(item):
    """The unsuppressed operations in an item, in browser order."""
    if item.isSuppressed:
        return []  # also covers everything inside
    operation = adsk.cam.Operation.cast(item)
    if operation:
        return [model.Operation(
            operation.operationId, operation.name, _tool(operation))]
    # Folders, patterns and other containers. Items that neither cut nor
    # contain anything have no children.
    if not hasattr(item, 'children'):
        return []
    return [operation for child in _children(item)
            for operation in _active_operations(child)]


def _tool(operation):
    """Identifies the tool by number, geometry and description, if any."""
    try:
        tool = operation.tool
        return tool.description if tool else None
    except Exception:
        # Counts as a different tool, so the export does not just go ahead.
        adsk.core.Application.get().log(traceback.format_exc())
        return f'(tool of {operation.name} could not be read)'


def _children(container):
    children = container.children
    return [children.item(i) for i in range(children.count)]


def items_to_post(setup, folder_id):
    """What to post for a folder, or for the rest of the setup if None."""
    if folder_id is None:
        return [child for child in _children(setup)
                if not _is_folder(child) and _active_operations(child)]
    items = [child for child in _children(setup)
             if child.operationId == folder_id]
    if not items:
        raise LookupError('The folder no longer exists.')
    return items


def is_suppressed(item):
    """Whether an item or anything that contains it is suppressed."""
    while item and not adsk.cam.Setup.cast(item):
        if item.isSuppressed:
            return True
        item = item.parent
    return bool(item and item.isSuppressed)
