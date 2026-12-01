"""Tests the regeneration logic against a minimal stand-in for Fusion."""

import importlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest import mock

VALID, INVALID, SUPPRESSED, NONE = range(4)


class Collection(list):
    create = classmethod(lambda cls: cls())
    count = property(len)
    add = list.append

    def item(self, index):
        return self[index]


class Operation:
    def __init__(self, id, state, on_generate=lambda op: None):
        self.operationId, self.name = id, f'op{id}'
        self.operationState, self.on_generate = state, on_generate
        self.isGenerating = self.hasError = self.hasWarning = False
        self.error = self.warning = ''

    @classmethod
    def cast(cls, item):
        return item if isinstance(item, cls) else None


class Cam:
    def __init__(self, *operations, completes=True):
        self.allOperations = Collection(operations)
        self.generated, self.completes = [], completes

    def checkValidity(self):
        pass

    def generateToolpath(self, operations):
        self.generated.append([op.operationId for op in operations])
        for op in operations:
            op.operationState = VALID
        for op in operations:
            op.on_generate(op)
        return SimpleNamespace(isGenerationCompleted=self.completes,
                               numberOfCompletedTasks=0)


class RegenerateTest(unittest.TestCase):
    def setUp(self):
        adsk = types.ModuleType('adsk')
        adsk.cam = types.ModuleType('adsk.cam')
        adsk.core = types.ModuleType('adsk.core')
        adsk.doEvents = lambda: None
        adsk.cam.Operation = Operation
        adsk.cam.OperationStates = SimpleNamespace(
            IsInvalidOperationState=INVALID, NoToolpathOperationState=NONE)
        adsk.core.ObjectCollection = Collection
        patch = mock.patch.dict(sys.modules, {
            'adsk': adsk, 'adsk.cam': adsk.cam, 'adsk.core': adsk.core})
        patch.start()
        self.addCleanup(patch.stop)
        sys.modules.pop('NCExport.fusion.toolpaths', None)
        self.toolpaths = importlib.import_module('NCExport.fusion.toolpaths')

    def run_for(self, cam, *ids, stop=lambda: ''):
        return self.toolpaths.regenerate(cam, ids, stop)

    def test_only_outdated_requested_operations_are_generated(self):
        cam = Cam(Operation(1, VALID), Operation(2, INVALID),
                  Operation(3, NONE), Operation(4, SUPPRESSED),
                  Operation(5, INVALID))
        result = self.run_for(cam, 1, 2, 3, 4)
        self.assertEqual(cam.generated, [[2, 3]])
        self.assertEqual(result.failed, ())

    def test_nothing_to_do(self):
        cam = Cam(Operation(1, VALID))
        self.assertEqual(self.run_for(cam, 1).regenerated, ())
        self.assertEqual(cam.generated, [])

    def test_dependent_operation_is_generated_in_another_pass(self):
        dependent = Operation(2, VALID)

        def invalidate(op):
            dependent.operationState = INVALID
        cam = Cam(Operation(1, INVALID, invalidate), dependent)
        result = self.run_for(cam, 1, 2)
        self.assertEqual(cam.generated, [[1], [2]])
        self.assertEqual(result.failed, ())

    def test_failure_is_reported_and_not_retried(self):
        def fail(op):
            op.operationState, op.hasError, op.error = NONE, True, 'broken'
        cam = Cam(Operation(1, INVALID, fail))
        self.assertEqual(self.run_for(cam, 1).failed, ('op1: broken',))
        self.assertEqual(len(cam.generated), 1)

    def test_permanently_outdated_operation_fails_after_some_passes(self):
        def stay(op):
            op.operationState = INVALID
        cam = Cam(Operation(1, INVALID, stay))
        self.assertEqual(len(self.run_for(cam, 1).failed), 1)
        self.assertEqual(len(cam.generated), self.toolpaths.MAX_PASSES)

    def test_warning_does_not_fail(self):
        op = Operation(1, VALID)
        op.hasWarning, op.warning = True, 'hm'
        result = self.run_for(Cam(op), 1)
        self.assertEqual((result.failed, result.warnings), ((), ('op1: hm',)))

    def test_missing_operation(self):
        self.assertIn('no longer', self.run_for(Cam(), 1).unchecked)

    def test_interruption(self):
        cam = Cam(Operation(1, INVALID), completes=False)
        result = self.run_for(cam, 1, stop=lambda: 'stopped')
        self.assertEqual(result.unchecked, 'stopped')

    def test_stall(self):
        self.toolpaths.STALL_SECONDS = self.toolpaths.POLL_SECONDS = 0
        cam = Cam(Operation(1, INVALID), completes=False)
        self.assertIn('stopped generating', self.run_for(cam, 1).unchecked)


if __name__ == '__main__':
    unittest.main()
