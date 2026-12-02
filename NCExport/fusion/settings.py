"""Stores the setup selection in the document."""

from ..core.settings import decode_ids, encode_ids

GROUP = 'NCExport'
UNCHECKED = 'uncheckedSetups'


def unchecked_setups(cam):
    """IDs of the setups that were unchecked at the last export.

    Unchecked rather than checked ones are stored, so that setups created
    since then are checked, like the first time.
    """
    attribute = cam.attributes.itemByName(GROUP, UNCHECKED)
    return decode_ids(attribute.value) if attribute else set()


def store_unchecked_setups(cam, ids):
    cam.attributes.add(GROUP, UNCHECKED, encode_ids(ids))
