"""Brings toolpaths up to date."""

import time
from dataclasses import dataclass
from typing import Tuple

import adsk.cam
import adsk.core

# Regenerating one operation can invalidate others that depend on it, such
# as rest machining, so several passes can be necessary.
MAX_PASSES = 5
# Give up if Fusion has not worked on anything for this many seconds.
STALL_SECONDS = 60
# After generating, how long results may take to show up in the operations.
SETTLE_SECONDS = 5
POLL_SECONDS = 0.05


@dataclass(frozen=True)
class Result:
    regenerated: Tuple[str, ...]
    failed: Tuple[str, ...]    # with reason
    warnings: Tuple[str, ...]  # with reason; these do not block the export
    unchecked: str = ''        # why the generation did not finish, if so


def regenerate(cam, operation_ids, should_stop, on_progress):
    """Regenerates the outdated ones among the given operations.

    Calls on_progress(done, total) now and then. Fusion has no way to cancel
    a generation: if should_stop() gives a reason, we only stop waiting.
    """
    cam.checkValidity()
    operations = _operations(cam, operation_ids)
    missing = len(set(operation_ids)) - len(operations)
    if missing:
        return Result((), (), (), f'{missing} operations no longer exist.')

    regenerated = {}
    for _ in range(MAX_PASSES):
        outdated = [op for op in operations if _is_outdated(op)]
        if not outdated or any(op.hasError for op in outdated
                               if op.operationId in regenerated):
            break
        for op in outdated:
            regenerated[op.operationId] = op.name
        problem = _generate(cam, outdated, should_stop, on_progress)
        if problem:
            return Result(tuple(regenerated.values()), (), (), problem)

    return Result(
        tuple(regenerated.values()),
        tuple(f'{op.name}: {op.error.strip() or "no valid toolpath"}'
              for op in operations if op.hasError or _is_outdated(op)),
        tuple(f'{op.name}: {op.warning.strip()}'
              for op in operations if op.hasWarning and not op.hasError))


def _operations(cam, operation_ids):
    wanted = set(operation_ids)
    candidates = (adsk.cam.Operation.cast(cam.allOperations.item(i))
                  for i in range(cam.allOperations.count))
    return [op for op in candidates if op and op.operationId in wanted]


def _is_outdated(operation):
    # Operations that never have a toolpath, such as manual NC, are not
    # reported in either of these states.
    states = adsk.cam.OperationStates
    return operation.isGenerating or operation.operationState in (
        states.IsInvalidOperationState, states.NoToolpathOperationState)


def _generate(cam, operations, should_stop, on_progress):
    """Generates and waits. Returns why it did not finish, or ''.

    The future can report completion while operations are still being
    generated, so this waits for the operations themselves.
    """
    # Starting a generation again would restart it.
    idle = [op for op in operations if not op.isGenerating]
    future = None
    if idle:
        collection = adsk.core.ObjectCollection.create()
        for operation in idle:
            collection.add(operation)
        future = cam.generateToolpath(collection)

    seen, last_activity = None, time.monotonic()
    while True:
        adsk.doEvents()  # generation only proceeds while Fusion gets time
        settled = sum(_is_settled(op) for op in operations)
        on_progress(settled, len(operations))
        reason = should_stop()
        if reason:
            return reason
        completed = future is None or future.isGenerationCompleted
        if completed and settled == len(operations):
            return ''

        now = time.monotonic()
        generating = any(op.isGenerating for op in operations)
        current = (settled, completed,
                   future.numberOfCompletedTasks if future else 0)
        if current != seen or generating:
            seen, last_activity = current, now
        elif completed and now - last_activity > SETTLE_SECONDS:
            # Done, but some results are not usable. The caller reports them.
            return ''
        elif now - last_activity > STALL_SECONDS:
            return 'Fusion stopped generating toolpaths.'
        time.sleep(POLL_SECONDS)


def _is_settled(operation):
    return not operation.isGenerating and (
        operation.hasError or not _is_outdated(operation))
