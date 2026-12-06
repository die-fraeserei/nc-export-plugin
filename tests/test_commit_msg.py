import contextlib
import io
import unittest

from tools.commit_msg import invalid_subjects, is_valid, main


class CommitMsgTest(unittest.TestCase):
    def test_valid(self):
        for subject in ('feat: add export', 'fix(naming): keep umlauts', 'feat!: drop old names',
                        'refactor(core)!: rename planner', 'chore(main): release 0.1.0',
                        'docs: add README', 'Merge branch \'x\'', 'Revert "feat: add export"'):
            self.assertTrue(is_valid(subject), subject)

    def test_invalid(self):
        for subject in ('Step 1: scaffold', 'feature: x', 'feat:x', 'feat: ', 'Feat: x',
                        'feat(): x', 'fix add', 'wip'):
            self.assertFalse(is_valid(subject), subject)

    def test_blank_lines_ignored(self):
        self.assertEqual(invalid_subjects(['feat: a', '', 'bad']), ['bad'])

    def test_main_exit_code(self):
        self.assertEqual(main(['prog', 'feat: a']), 0)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(['prog', 'feat: a', 'oops']), 1)
        self.assertIn("'oops'", err.getvalue())


if __name__ == '__main__':
    unittest.main()
