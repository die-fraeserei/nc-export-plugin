"""Entry point: Fusion calls run() and stop()."""

import traceback

import adsk.core

from .commands import export_dialog, export_job


def run(context):
    try:
        export_job.stop()  # leftovers of a run that ended in an error
        export_job.start()
        export_dialog.start()
    except Exception:
        _report('NC Export could not be started')


def stop(context):
    try:
        export_job.stop()
        export_dialog.stop()
    except Exception:
        _report('NC Export could not be stopped cleanly')


def _report(message):
    ui = adsk.core.Application.get().userInterface
    ui.messageBox(f'{message}:\n\n{traceback.format_exc()}', 'NC Export')
