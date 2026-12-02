"""Progress dialog with a cancel button."""

import adsk
import adsk.core


class Progress:
    """Shown for the duration of a with block."""

    def __init__(self, title):
        self._title = title
        self._dialog = None
        self._is_cancelled = False
        self._shown = None

    def __enter__(self):
        ui = adsk.core.Application.get().userInterface
        self._dialog = ui.createProgressDialog()
        self._dialog.isCancelButtonShown = True
        self._dialog.show(self._title, 'Checking operations...', 0, 1)
        return self

    def __exit__(self, *_):
        self._dialog.hide()

    def update(self, message, done, total):
        """Shows progress and lets Fusion process a click on Cancel."""
        # Once cancelled, the dialog is gone. Changing it could reopen it.
        if not self.is_cancelled() and self._shown != (message, done, total):
            self._shown = (message, done, total)
            # One step more than needed: a full bar could close the dialog.
            self._dialog.maximumValue = total + 1
            self._dialog.progressValue = min(done, total)
            # % introduces placeholders in the messages of progress dialogs.
            self._dialog.message = message.replace('%', '')
        adsk.doEvents()

    def is_cancelled(self):
        # Remembered, so that a cancellation can never be lost.
        self._is_cancelled = self._is_cancelled or self._dialog.wasCancelled
        return self._is_cancelled
