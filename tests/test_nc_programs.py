"""Tests posting against a stand-in that behaves as the probe observed."""

import importlib
import os
import sys
import tempfile
import types
import unittest
from types import SimpleNamespace
from unittest import mock

from NCExport.core.model import Folder, Operation as Op, Setup
from NCExport.core.planner import make_plan


class Base:
    @classmethod
    def cast(cls, item):
        return item if isinstance(item, cls) else None


class FakeOperation(Base):
    def __init__(self, id, suppressed=False):
        self.operationId, self.name = id, f'op{id}'
        self.isSuppressed, self.operationState = suppressed, 0
        self.parent = None


class Attributes(dict):
    def add(self, group, name, value):
        self[group, name] = SimpleNamespace(value=value)

    def itemByName(self, group, name):
        return self.get((group, name))


class Parameters(dict):
    def itemByName(self, name):
        return SimpleNamespace(value=self.setdefault(
            name, SimpleNamespace(value=None)))


class Program:
    def __init__(self, name, items):
        self.name, self.operations, self.attributes = name, items, Attributes()
        self.parameters, self.behavior = Parameters(), None

    def value(self, name):
        return self.parameters['nc_program_' + name].value

    def postProcess(self, options):
        self.behavior = options.postProcessExecutionBehavior
        return self.write(self)

    @staticmethod
    def write(program):
        path = os.path.join(program.value('output_folder'),
                            program.value('filename') + '.nc')
        with open(path, 'w') as file:
            file.write('G0')
        return True


class Programs(list):
    @property
    def count(self):
        return len(self)

    def item(self, index):
        return self[index]

    def createInput(self):
        return SimpleNamespace()

    def add(self, program_input):
        self.append(Program(program_input.displayName,
                            program_input.operations))
        return self[-1]


class PostAllTest(unittest.TestCase):
    def setUp(self):
        adsk = types.ModuleType('adsk')
        adsk.cam = types.ModuleType('adsk.cam')
        adsk.core = types.ModuleType('adsk.core')
        config = object()
        adsk.cam.CAMManager = SimpleNamespace(get=lambda: SimpleNamespace(
            libraryManager=SimpleNamespace(postLibrary=SimpleNamespace(
                postConfigurationAtURL=lambda url: config))))
        adsk.cam.Operation = FakeOperation
        adsk.cam.Setup = type('FakeSetup', (Base,), {})
        adsk.cam.OperationStates = SimpleNamespace(SuppressedOperationState=2)
        adsk.cam.NCProgramPostProcessOptions = SimpleNamespace(
            create=SimpleNamespace)
        adsk.cam.PostProcessExecutionBehaviors = SimpleNamespace(
            PostProcessExecutionBehavior_Fail='fail')
        adsk.core.URL = SimpleNamespace(create=lambda url: url)
        adsk.core.Application = SimpleNamespace(
            get=lambda: SimpleNamespace(log=lambda message: None))
        patch = mock.patch.dict(sys.modules, {
            'adsk': adsk, 'adsk.cam': adsk.cam, 'adsk.core': adsk.core})
        patch.start()
        self.addCleanup(patch.stop)
        for name in ('reader', 'nc_programs'):
            sys.modules.pop(f'NCExport.fusion.{name}', None)
        # Both: "from . import reader" prefers the attribute of the package.
        import NCExport.fusion as package
        package.reader = importlib.import_module('NCExport.fusion.reader')
        self.module = importlib.import_module('NCExport.fusion.nc_programs')
        self.progress = []
        self.items = [FakeOperation(10)]
        for name, value in (
                ('setups', lambda cam: [SimpleNamespace(operationId=1),
                                        SimpleNamespace(operationId=2)]),
                ('items_to_post', lambda setup, folder: self.items)):
            attribute = mock.patch.object(self.module.reader, name, value)
            attribute.start()
            self.addCleanup(attribute.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.staging = directory.name
        self.cam = SimpleNamespace(ncPrograms=Programs())
        folder = Folder(5, 'A', (Op(10, 'op10'),))
        self.setups = [Setup(1, 'S', (folder,)), Setup(2, 'T', (folder,))]

    def post(self, setups=None, stop=lambda: ''):
        for name in os.listdir(self.staging):
            os.remove(os.path.join(self.staging, name))
        self.module.post_all(
            self.cam, make_plan(setups or self.setups, '.nc'),
            SimpleNamespace(url='u', label='l'), self.staging, '/out', stop,
            lambda *progress: self.progress.append(progress))

    def test_posts_every_target(self):
        self.post()
        self.assertEqual(sorted(os.listdir(self.staging)),
                         ['1-1-S-A.nc', '2-1-T-A.nc'])
        program = self.cam.ncPrograms[0]
        self.assertEqual(program.behavior, 'fail')
        self.assertIs(program.value('openInEditor'), False)
        self.assertIs(program.value('postToFusionTeam'), False)
        self.assertEqual(program.value('name'), '1-1-S-A')
        self.assertEqual(self.progress, [(0, 2), (1, 2)])

    def test_output_folder_is_the_export_folder_afterwards(self):
        self.post()
        for program in self.cam.ncPrograms:
            self.assertEqual(program.value('output_folder'), '/out')

    def test_programs_are_reused_although_names_change(self):
        own = Program('mine', [])
        self.cam.ncPrograms.append(own)
        self.post()
        second = self.cam.ncPrograms[2]
        self.post(self.setups[1:])
        self.assertEqual(len(self.cam.ncPrograms), 3)
        self.assertEqual(second.name, '1-1-T-A')
        self.assertEqual((own.name, own.parameters), ('mine', {}))

    def failing(self, write, text):
        with mock.patch.object(Program, 'write', staticmethod(write)):
            with self.assertRaises(self.module.PostError) as caught:
                self.post()
        self.assertIn(text, str(caught.exception))
        self.assertEqual(
            self.cam.ncPrograms[0].value('output_folder'), '/out')

    def test_post_reports_failure(self):
        self.failing(lambda program: False, 'failed')

    def test_post_raises(self):
        def broken(program):
            raise RuntimeError('tool number')
        self.failing(broken, 'tool number')

    def test_post_writes_nothing(self):
        self.failing(lambda program: True, 'wrote nothing')

    def test_unexpected_active_operation(self):
        self.items = [FakeOperation(10), FakeOperation(11)]
        with self.assertRaises(self.module.PostError):
            self.post()

    def test_suppressed_operation_is_fine(self):
        self.items = [FakeOperation(10), FakeOperation(11, suppressed=True)]
        self.post()

    def test_interruption(self):
        with self.assertRaises(self.module.PostError):
            self.post(stop=lambda: 'stopped')
        self.assertEqual(len(self.cam.ncPrograms), 0)
