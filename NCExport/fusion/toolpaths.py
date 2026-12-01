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
POLL_SECONDS = 0.05


@dataclass(frozen=True)
class Result:
    regenerated: Tuple[str, ...]
    failed: Tuple[str, ...]    # with reason
    warnings: Tuple[str, ...]  # with reason; these do not block the export
    unchecked: str = ''        # why the generation did not finish, if so


def regenerate(cam, operation_ids, should_stop):
    """Regenerates the outdated ones among the given operations."""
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
        problem = _generate(cam, outdated, should_stop)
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


def _generate(cam, operations, should_stop):
    """Generates and waits. Returns why it did not finish, or ''."""
    collection = adsk.core.ObjectCollection.create()
    for operation in operations:
        collection.add(operation)
    future = cam.generateToolpath(collection)

    progress, last_activity = None, time.monotonic()
    while not future.isGenerationCompleted:
        adsk.doEvents()  # generation only proceeds while Fusion gets time
        reason = should_stop()
        if reason:
            return reason
        now = time.monotonic()
        current = future.numberOfCompletedTasks
        if current != progress or any(op.isGenerating for op in operations):
            progress, last_activity = current, now
        elif now - last_activity > STALL_SECONDS:
            return 'Fusion stopped generating toolpaths.'
        time.sleep(POLL_SECONDS)
    return ''
