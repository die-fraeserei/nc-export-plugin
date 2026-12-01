"""Moves finished files into the export folder. No Fusion imports here."""

import os
import shutil
import uuid


class DeliveryError(Exception):
    """Delivery failed. Says which files did and did not arrive."""

    def __init__(self, reason, delivered, missing):
        super().__init__(reason)
        self.delivered, self.missing = tuple(delivered), tuple(missing)


def deliver(names, source, target, overwrite):
    """Copies all files first, and only then puts them in place.

    Most failures, such as a full disk, thus leave the target unchanged.
    """
    suffix = f'.{uuid.uuid4().hex}.part'
    delivered = []
    try:
        for name in names:
            shutil.copyfile(os.path.join(source, name),
                            os.path.join(target, f'.{name}{suffix}'))
        for name in names:
            path = os.path.join(target, name)
            if not overwrite and os.path.lexists(path):
                raise FileExistsError(f'{name} already exists.')
            os.replace(os.path.join(target, f'.{name}{suffix}'), path)
            delivered.append(name)
    except OSError as error:
        raise DeliveryError(
            str(error), delivered,
            [name for name in names if name not in delivered]) from error
    finally:
        for name in names:
            try:
                os.remove(os.path.join(target, f'.{name}{suffix}'))
            except OSError:
                pass  # already in place, or never created
