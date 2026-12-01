import os
import tempfile
import unittest
from unittest import mock

from NCExport.core import files


class DeliverTest(unittest.TestCase):
    def setUp(self):
        for name in ('source', 'target'):
            directory = tempfile.TemporaryDirectory(suffix=' ä')
            self.addCleanup(directory.cleanup)
            setattr(self, name, directory.name)
        for name in 'ab':
            self.write(self.source, name, 'new')

    def write(self, directory, name, text):
        with open(os.path.join(directory, name), 'w') as file:
            file.write(text)

    def contents(self):
        result = {}
        for name in os.listdir(self.target):
            with open(os.path.join(self.target, name)) as file:
                result[name] = file.read()
        return result

    def deliver(self, overwrite=False):
        files.deliver(['a', 'b'], self.source, self.target, overwrite)

    def test_all_files_arrive_without_leftovers(self):
        self.deliver()
        self.assertEqual(self.contents(), {'a': 'new', 'b': 'new'})

    def test_overwrite(self):
        self.write(self.target, 'a', 'old')
        self.deliver(overwrite=True)
        self.assertEqual(self.contents(), {'a': 'new', 'b': 'new'})

    def test_existing_file_is_kept_without_overwrite(self):
        self.write(self.target, 'a', 'old')
        with self.assertRaises(files.DeliveryError) as caught:
            self.deliver()
        self.assertEqual(caught.exception.delivered, ())
        self.assertEqual(self.contents(), {'a': 'old'})

    def test_failed_copy_leaves_target_unchanged(self):
        self.write(self.target, 'a', 'old')
        os.remove(os.path.join(self.source, 'b'))
        with self.assertRaises(files.DeliveryError):
            self.deliver(overwrite=True)
        self.assertEqual(self.contents(), {'a': 'old'})

    def test_partial_delivery_is_reported(self):
        replace = os.replace

        def fail_for_b(source, target):
            if target.endswith('b'):
                raise OSError('broken')
            replace(source, target)
        with mock.patch('os.replace', fail_for_b):
            with self.assertRaises(files.DeliveryError) as caught:
                self.deliver()
        self.assertEqual(caught.exception.delivered, ('a',))
        self.assertEqual(caught.exception.missing, ('b',))
        self.assertEqual(self.contents(), {'a': 'new'})
