"""Reads CAM data from the active Fusion document."""

import adsk.cam
import adsk.core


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
