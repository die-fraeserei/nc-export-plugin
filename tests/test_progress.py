import importlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest import mock


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.dialog = mock.MagicMock(wasCancelled=False)
        adsk = types.ModuleType('adsk')
        adsk.core = types.ModuleType('adsk.core')
        adsk.doEvents = self.events = mock.MagicMock()
        adsk.core.Application = SimpleNamespace(get=lambda: SimpleNamespace(
            userInterface=SimpleNamespace(
                createProgressDialog=lambda: self.dialog)))
        patch = mock.patch.dict(
            sys.modules, {'adsk': adsk, 'adsk.core': adsk.core})
        patch.start()
        self.addCleanup(patch.stop)
        sys.modules.pop('NCExport.commands.progress', None)
        self.module = importlib.import_module('NCExport.commands.progress')

    def test_bar_is_never_full(self):
        with self.module.Progress('t') as progress:
            progress.update('m', 3, 3)
        self.assertLess(self.dialog.progressValue, self.dialog.maximumValue)

    def test_cancellation_is_remembered_and_dialog_left_alone(self):
        with self.module.Progress('t') as progress:
            progress.update('before', 0, 3)
            self.dialog.wasCancelled = True
            self.assertTrue(progress.is_cancelled())
            self.dialog.wasCancelled = False
            progress.update('after', 1, 3)
            self.assertTrue(progress.is_cancelled())
        self.assertEqual(self.dialog.message, 'before')

    def test_hidden_after_an_error(self):
        with self.assertRaises(ValueError):
            with self.module.Progress('t'):
                raise ValueError
        self.dialog.hide.assert_called_once_with()

    def test_events_are_processed_even_without_change(self):
        with self.module.Progress('t') as progress:
            progress.update('m', 0, 1)
            progress.update('m', 0, 1)
        self.assertEqual(self.events.call_count, 2)
