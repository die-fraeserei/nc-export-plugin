"""Tests how jobs are handed over, with a stand-in for Fusion."""

import importlib
import sys
import time
import types
import unittest
from types import SimpleNamespace
from unittest import mock


class App:
    def __init__(self, results):
        self.results, self.fired = list(results), []

    def fireCustomEvent(self, event_id, info=''):
        self.fired.append(info)
        return self.results.pop(0) if self.results else False

    def log(self, message):
        pass


class HandOverTest(unittest.TestCase):
    def load(self, *results):
        self.app = App(results)
        adsk = types.ModuleType('adsk')
        adsk.cam = mock.MagicMock()
        adsk.core = types.ModuleType('adsk.core')
        adsk.core.Application = SimpleNamespace(get=lambda: self.app)
        adsk.core.CustomEventHandler = object
        patch = mock.patch.dict(sys.modules, {
            'adsk': adsk, 'adsk.cam': adsk.cam, 'adsk.core': adsk.core,
            'NCExport.fusion.nc_programs': mock.MagicMock(),
            'NCExport.fusion.posts': mock.MagicMock(),
            'NCExport.fusion.reader': mock.MagicMock(),
            'NCExport.fusion.toolpaths': mock.MagicMock()})
        patch.start()
        self.addCleanup(patch.stop)
        sys.modules.pop('NCExport.commands.export_job', None)
        import NCExport.fusion as package
        for name in ('nc_programs', 'posts', 'reader', 'toolpaths'):
            attribute = mock.patch.object(
                package, name, mock.MagicMock(), create=True)
            attribute.start()
            self.addCleanup(attribute.stop)
        self.job = importlib.import_module('NCExport.commands.export_job')
        self.job.FIRE_INTERVAL_SECONDS = 0.005
        self.job._is_stopped = False
        self.ran = []
        self.job._run = self.ran.append

    def deliver(self, info):
        self.job._RunHandler().notify(SimpleNamespace(additionalInfo=info))

    def test_job_runs_once_although_the_event_arrives_twice(self):
        self.load(True)
        self.job.submit('job')
        self.job.run_when_idle()
        self.deliver('1')
        self.deliver('1')
        self.assertEqual(self.ran, ['job'])

    def test_job_runs_although_firing_reported_failure(self):
        self.load(False)
        self.job.submit('job')
        self.job.run_when_idle()
        self.deliver('1')
        self.assertEqual(self.ran, ['job'])

    def test_retries_until_delivered(self):
        self.load(False)
        self.job.submit('job')
        self.job.run_when_idle()
        deadline = time.monotonic() + 2
        while len(self.app.fired) < 3 and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertGreaterEqual(len(self.app.fired), 3)
        self.deliver('1')
        self.assertEqual(self.ran, ['job'])

    def test_late_event_does_not_start_a_newer_job(self):
        self.load()
        self.job.submit('old')
        self.assertTrue(self.job.discard_undelivered())
        self.job.submit('new')
        self.deliver('1')
        self.assertEqual(self.ran, [])
        self.deliver('2')
        self.assertEqual(self.ran, ['new'])

    def test_cancelled_dialog_fires_nothing(self):
        self.load()
        self.job.run_when_idle()
        self.assertEqual(self.app.fired, [])


if __name__ == '__main__':
    unittest.main()
