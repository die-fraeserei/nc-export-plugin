import dataclasses
import os
import stat
import tempfile
import unittest

from NCExport.core import preview
from NCExport.core.model import Folder, Operation, Setup
from NCExport.core.naming import (
    file_name, folder_stem, sanitize, setup_stem)
from NCExport.core.planner import Plan, make_plan
from NCExport.core.validation import (
    export_problems, folder_problem, plan_problems)


def folder(name, active=True):
    return Folder(1, name, (Operation(2, 'op'),) if active else ())


def names(setups):
    return [t.file_name for t in make_plan(setups, 'nc').targets]


class NamingTest(unittest.TestCase):
    def test_letters_and_digits_stay(self):
        self.assertEqual(sanitize('Abc123'), 'Abc123')

    def test_each_character_becomes_one_dash(self):
        self.assertEqual(sanitize('6mm  (flat)'), '6mm---flat-')

    def test_umlauts_and_path_separators(self):
        self.assertEqual(sanitize('Fräser/ß_²'), 'Fr-ser----')

    def test_stem(self):
        self.assertEqual(folder_stem(1, 12, 'Top side', '6mm'),
                         '1-12-Top-side-6mm')
        self.assertEqual(setup_stem(2, 'Top side'), '2-Top-side')

    def test_runs_of_dashes_collapse_in_the_whole_stem(self):
        self.assertEqual(folder_stem(1, 2, 'Top - left', '(6mm) -- flat'),
                         '1-2-Top-left-6mm-flat')
        self.assertEqual(setup_stem(1, '#Top'), '1-Top')

    def test_extension_with_and_without_dot(self):
        self.assertEqual(file_name('a', 'nc'), 'a.nc')
        self.assertEqual(file_name('a', '.nc'), 'a.nc')
        self.assertEqual(file_name('a', ''), 'a')


class PlannerTest(unittest.TestCase):
    def test_numbers_follow_the_given_order(self):
        setups = [Setup(1, 'Top', (folder('A'), folder('B'))),
                  Setup(2, 'Bottom', (folder('A'),))]
        self.assertEqual(
            names(setups),
            ['1-1-Top-A.nc', '1-2-Top-B.nc', '2-1-Bottom-A.nc'])

    def test_setup_number_is_position_in_selection(self):
        self.assertEqual(names([Setup(7, 'Third', (folder('A'),))]),
                         ['1-1-Third-A.nc'])

    def test_inactive_folder_keeps_its_number(self):
        plan = make_plan([Setup(1, 'S', (
            folder('A'), folder('B', active=False), folder('C')))], 'nc')
        self.assertEqual([t.file_name for t in plan.targets],
                         ['1-1-S-A.nc', '1-3-S-C.nc'])
        self.assertEqual(plan.skipped, ('S / B',))

    def test_setup_without_folders_keeps_its_number(self):
        self.assertEqual(
            names([Setup(1, 'Empty', ()), Setup(2, 'S', (folder('A'),))]),
            ['2-1-S-A.nc'])

    def test_loose_operations_share_one_file_without_folder_number(self):
        loose = (Operation(3, 'Face1'), Operation(4, 'Face2'))
        plan = make_plan([Setup(1, 'My S', (), loose)], 'nc')
        target, = plan.targets
        self.assertEqual(target.file_name, '1-My-S.nc')
        self.assertIsNone(target.folder)
        self.assertEqual(target.operations, loose)

    def test_loose_operations_do_not_affect_folder_numbers(self):
        loose = (Operation(3, 'Face1'),)
        self.assertEqual(
            names([Setup(1, 'S', (folder('A'), folder('B')), loose),
                   Setup(2, 'T', (folder('A'),), loose)]),
            ['1-1-S-A.nc', '1-2-S-B.nc', '1-S.nc', '2-1-T-A.nc', '2-T.nc'])


class PreviewTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = directory.name
        self.plan = make_plan(
            [Setup(1, 'S', (folder('A'), folder('B', active=False)))], 'nc')
        self.target = os.path.join(self.path, '1-1-S-A.nc')

    def status(self, overwrite=False):
        return preview.preview_rows(
            self.plan, self.path, overwrite)[0].status

    def test_new_file(self):
        self.assertEqual(self.status(), preview.NEW)

    def test_existing_file(self):
        open(self.target, 'w').close()
        self.assertEqual(self.status(), preview.CONFLICT)
        self.assertEqual(self.status(overwrite=True), preview.REPLACE)

    def test_folder_with_the_same_name_cannot_be_overwritten(self):
        os.mkdir(self.target)
        self.assertEqual(self.status(overwrite=True), preview.BLOCKED)

    def test_broken_symlink_counts_as_existing(self):
        os.symlink(os.path.join(self.path, 'nowhere'), self.target)
        self.assertEqual(self.status(), preview.CONFLICT)

    def test_unknown_without_folder(self):
        rows = preview.preview_rows(self.plan, '', False)
        self.assertEqual(rows[0].status, preview.UNKNOWN)

    def test_skipped_folders_come_last(self):
        rows = preview.preview_rows(self.plan, self.path, False)
        self.assertEqual(rows[-1], preview.Row('S / B', '0', preview.SKIPPED))


class ValidationTest(unittest.TestCase):
    def test_all_problems_are_listed(self):
        self.assertEqual(len(export_problems(0, '', None)), 3)

    def test_valid(self):
        with tempfile.TemporaryDirectory(suffix=' ä') as path:
            self.assertEqual(export_problems(1, path, object()), [])

    def test_missing_folder(self):
        with tempfile.TemporaryDirectory() as path:
            self.assertIn('not exist',
                          folder_problem(os.path.join(path, 'x')))

    @unittest.skipIf(os.name == 'nt' or os.geteuid() == 0,
                     'needs POSIX permissions and a normal user')
    def test_read_only_folder(self):
        with tempfile.TemporaryDirectory() as path:
            os.chmod(path, stat.S_IRUSR | stat.S_IXUSR)
            try:
                self.assertIn('not writable', folder_problem(path))
            finally:
                os.chmod(path, stat.S_IRWXU)


class PlanProblemsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = directory.name
        self.plan = make_plan(
            [Setup(1, 'S', (folder('A'), folder('B')))], 'nc')

    def test_no_problems(self):
        self.assertEqual(plan_problems(self.plan, self.path, False), [])

    def test_nothing_to_export(self):
        plan = make_plan([Setup(1, 'S', (folder('A', active=False),))], 'nc')
        self.assertIn('no active', plan_problems(plan, self.path, False)[0])

    def test_all_existing_files_are_listed_unless_overwriting(self):
        for name in ('1-1-S-A.nc', '1-2-S-B.nc'):
            open(os.path.join(self.path, name), 'w').close()
        problem, = plan_problems(self.plan, self.path, False)
        self.assertIn('1-1-S-A.nc, 1-2-S-B.nc', problem)
        self.assertEqual(plan_problems(self.plan, self.path, True), [])

    def test_folder_in_the_way_blocks_even_when_overwriting(self):
        os.mkdir(os.path.join(self.path, '1-1-S-A.nc'))
        self.assertEqual(len(plan_problems(self.plan, self.path, True)), 1)

    def test_duplicate_names_ignore_case(self):
        a, b = self.plan.targets
        b = dataclasses.replace(b, file_name=a.file_name.upper())
        plan = Plan((a, b), ())
        self.assertIn('2 files', plan_problems(plan, '', False)[0])

    def mixed(self, *tools):
        return tuple(Operation(i, 'op', tool)
                     for i, tool in enumerate(tools))

    def test_mixed_tools_in_folder(self):
        plan = make_plan(
            [Setup(1, 'S', (Folder(1, 'A', self.mixed('T1', 'T2', 'T1')),))],
            'nc')
        problem, = plan_problems(plan, '', False)
        self.assertIn('S / A: T1; T2', problem)
        self.assertEqual(preview.preview_rows(plan, '', False)[0].status,
                         preview.MIXED_TOOLS)

    def test_operations_without_tool_do_not_count(self):
        plan = make_plan(
            [Setup(1, 'S', (Folder(1, 'A', self.mixed('T1', None)),))], 'nc')
        self.assertEqual(plan_problems(plan, '', False), [])

    def test_loose_operations_are_assumed_to_share_a_tool(self):
        plan = make_plan([Setup(1, 'S', (), self.mixed('T1', 'T2'))], 'nc')
        self.assertEqual(plan_problems(plan, '', False), [])


if __name__ == '__main__':
    unittest.main()
