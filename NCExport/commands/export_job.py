"""Runs an export after the dialog has closed.

Toolpath generation may stall inside of a running command, so the dialog only
submits a job, which a custom event runs as soon as Fusion is idle.
"""

import tempfile
import threading
import time
import traceback
from dataclasses import dataclass
from typing import Any, Tuple

import adsk.core

from ..core.files import DeliveryError, deliver
from ..core.planner import Plan, make_plan
from ..core.validation import folder_problem, plan_problems
from ..fusion import nc_programs, posts, reader, toolpaths
from .progress import Progress

EVENT_ID = 'NCExport_runJob'
TITLE = 'NC Export'
FIRE_ATTEMPTS = 20
FIRE_INTERVAL_SECONDS = 0.25
MAX_LINES = 25  # message boxes do not scroll

_handlers = []
_pending = None  # (token, job)
_last_token = 0
_is_running = False
_is_stopped = True


@dataclass(frozen=True)
class Job:
    document: Any
    setup_ids: Tuple[int, ...]  # in browser order
    folder: str
    post: posts.Post
    overwrite: bool
    plan: Plan  # what the user saw in the preview


def start():
    global _is_stopped
    app = adsk.core.Application.get()
    event = app.registerCustomEvent(EVENT_ID)
    if not event:
        raise RuntimeError(f'Could not register the event {EVENT_ID}.')
    handler = _RunHandler()
    event.add(handler)
    _handlers.append(handler)
    _is_stopped = False


def stop():
    global _pending, _is_stopped
    _is_stopped = True  # ends a running job at the next opportunity
    _pending = None
    adsk.core.Application.get().unregisterCustomEvent(EVENT_ID)
    _handlers.clear()


def is_running():
    return _is_running


def discard_undelivered():
    """Drops a job that was submitted but never ran. Returns if there was one."""
    global _pending
    was_pending, _pending = _pending is not None, None
    return was_pending


def submit(job):
    """Stores the job. It runs after run_when_idle() has been called."""
    global _pending, _last_token
    _last_token += 1
    _pending = (str(_last_token), job)


def run_when_idle():
    if not _pending:
        return
    token, _ = _pending
    app = adsk.core.Application.get()
    # The result is only logged: what counts is whether the event arrives.
    queued = app.fireCustomEvent(EVENT_ID, token)
    app.log(f'{TITLE}: fired event for job {token}, result: {queued}')
    if not queued:
        threading.Thread(
            target=_keep_firing, args=(app, token), daemon=True).start()


def _keep_firing(app, token):
    # Runs in a worker thread, where firing events is the only API call
    # that is allowed.
    for _ in range(FIRE_ATTEMPTS):
        time.sleep(FIRE_INTERVAL_SECONDS)
        pending = _pending
        if _is_stopped or not pending or pending[0] != token:
            return  # delivered, discarded or replaced
        app.fireCustomEvent(EVENT_ID, token)


class _RunHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        global _pending, _is_running
        # The same event can arrive twice, so only accept the waiting job.
        pending = _pending
        if (not pending or _is_running
                or args.additionalInfo != pending[0]):
            return
        _pending = None
        job = pending[1]
        _is_running = True
        try:
            _run(job)
        except Exception:
            _message(traceback.format_exc())
        finally:
            _is_running = False


def _run(job):
    with Progress(TITLE) as progress:
        text = _execute(job, progress)
    # Only now, so that the progress dialog does not cover the message.
    _message(text)


def _execute(job, progress):
    """Does the export and returns the message for the user."""
    def interruption():
        if _is_stopped:
            return 'The add-in was stopped.'
        if progress.is_cancelled():
            return 'The export was cancelled.'
        if adsk.core.Application.get().activeDocument != job.document:
            return 'Another document was activated.'
        return ''

    reason = interruption()
    if reason:
        return _aborted(reason)

    result = toolpaths.regenerate(
        reader.active_cam(),
        [operation.id for target in job.plan.targets
         for operation in target.operations],
        interruption,
        lambda done, total: progress.update(
            f'Regenerating toolpaths: {done} of {total} done', done, total))

    reason = result.unchecked or interruption()
    if reason:
        return _aborted(reason)
    if result.failed:
        return _aborted('These operations have no usable toolpath:', result.failed)

    # Document and disk may have changed while toolpaths were generated.
    setups = {setup.operationId: setup
              for setup in reader.setups(reader.active_cam())}
    if not all(setup_id in setups for setup_id in job.setup_ids):
        return _aborted('A setup was deleted during the export.')
    plan = make_plan([reader.read_setup(setups[setup_id])
                      for setup_id in job.setup_ids], job.post.extension)
    if plan != job.plan:
        return _aborted('The operations were changed during the export.')
    problem = folder_problem(job.folder)
    problems = [problem] if problem else plan_problems(
        plan, job.folder, job.overwrite)
    if problems:
        return _aborted('The export is no longer possible:', problems)

    names = [target.file_name for target in plan.targets]
    with tempfile.TemporaryDirectory(prefix='NCExport-') as staging:
        try:
            nc_programs.post_all(reader.active_cam(), plan, job.post, staging,
                                 job.folder, interruption,
                                 lambda done, total: progress.update(
                                     f'Posting file {done + 1} of {total}',
                                     done, total))
        except nc_programs.PostError as error:
            return _aborted(str(error))
        # Last chance to cancel: files are put in place without interruption.
        progress.update('Writing files', len(names), len(names))
        reason = interruption()
        if reason:
            return _aborted(reason)
        try:
            deliver(names, staging, job.folder, job.overwrite)
        except DeliveryError as error:
            if error.delivered:
                return '\n\n'.join((
                    f'The export is incomplete: {error}',
                    _list('Written:', error.delivered),
                    _list('NOT written:', error.missing)))
            return _aborted(str(error))

    return '\n\n'.join(filter(None, (
        _list(f'Exported {len(names)} files to {job.folder}:', names),
        _list('Regenerated:', result.regenerated),
        _list('Operations with warnings:', result.warnings))))


def _aborted(reason, lines=()):
    return ('Nothing was exported.\n\n'
            + (_list(reason, lines) if lines else reason))


def _list(title, lines):
    if not lines:
        return ''
    lines = list(lines)
    if len(lines) > MAX_LINES:
        more = len(lines) - MAX_LINES
        adsk.core.Application.get().log('\n'.join([title] + lines))
        lines = lines[:MAX_LINES] + [
            f'... and {more} more, see the Text Commands window']
    return '\n'.join([title] + lines)


def _message(text):
    ui = adsk.core.Application.get().userInterface
    ui.messageBox(text, TITLE)
