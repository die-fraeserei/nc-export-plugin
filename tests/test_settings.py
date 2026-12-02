import json
import os
import tempfile
import unittest

from NCExport.core import settings


class SettingsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, 'new', 'settings.json')

    def write(self, text):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, 'w') as file:
            file.write(text)

    def test_round_trip_creates_the_directory(self):
        stored = settings.Settings('/out ä', 'user://masso.cps', True)
        settings.save(self.path, stored)
        self.assertEqual(settings.load(self.path), stored)
        self.assertEqual(os.listdir(os.path.dirname(self.path)),
                         ['settings.json'])

    def test_defaults_without_file(self):
        self.assertEqual(settings.load(self.path), settings.Settings())

    def test_broken_file(self):
        for text in ('{', '[]', 'null'):
            self.write(text)
            self.assertEqual(settings.load(self.path), settings.Settings())

    def test_wrong_types_fall_back_per_field(self):
        self.write(json.dumps({'folder': 3, 'post_url': 'u',
                               'overwrite': 'yes', 'other': 1}))
        self.assertEqual(settings.load(self.path),
                         settings.Settings(post_url='u'))

    def test_ids(self):
        self.assertEqual(settings.decode_ids(settings.encode_ids({3, 1})),
                         {1, 3})
        for text in ('', None, '{', '{"a": 1}', '[1, "2", true, 2.5]'):
            self.assertLessEqual(settings.decode_ids(text), {1})
