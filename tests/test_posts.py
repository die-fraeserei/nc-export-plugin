"""Tests the search for posts against a stand-in for Fusion."""

import importlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest import mock

MILLING, SETUP_SHEET = 1, 4


class Url(str):
    @property
    def leafName(self):
        return self.split('/')[-1]

    def toString(self):
        return str(self)


class Library:
    """One library with a subfolder, and one that fails."""

    cloud_error = '3 : Given URL does not point to an existing folder.'

    def urlByLocation(self, location):
        return Url(('local', 'cloud')[location])

    def doesPathExist(self, url):
        return False  # apparently so in Fusion, even for usable libraries

    def childAssetURLs(self, url):
        if url == 'cloud':
            raise RuntimeError(self.cloud_error)
        return {'local': [Url('local/masso.cps'), Url('local/sheet.cps')],
                'local/sub': [Url('local/sub/a.cps')]}[url]

    def childFolderURLs(self, url):
        return [Url('local/sub')] if url == 'local' else None

    def displayName(self, url):
        return 'Sub'

    def postConfigurationAtURL(self, url):
        return SimpleNamespace(
            description='MASSO', extension='nc',
            capability=SETUP_SHEET if 'sheet' in url else MILLING)


class FindPostsTest(unittest.TestCase):
    def find(self, library):
        adsk = types.ModuleType('adsk')
        adsk.cam = types.ModuleType('adsk.cam')
        adsk.core = types.ModuleType('adsk.core')
        adsk.cam.PostCapabilities = SimpleNamespace(
            Milling=MILLING, Turning=2, Jet=16)
        adsk.cam.LibraryLocations = SimpleNamespace(
            LocalLibraryLocation=0, CloudLibraryLocation=1)
        adsk.cam.CAMManager = SimpleNamespace(get=lambda: SimpleNamespace(
            libraryManager=SimpleNamespace(postLibrary=library)))
        adsk.core.Application = SimpleNamespace(
            get=lambda: SimpleNamespace(log=lambda message: None))
        with mock.patch.dict(sys.modules, {
                'adsk': adsk, 'adsk.cam': adsk.cam, 'adsk.core': adsk.core}):
            sys.modules.pop('NCExport.fusion.posts', None)
            posts = importlib.import_module('NCExport.fusion.posts')
            return posts.find_posts()

    def test_local_posts_are_found_although_cloud_does_not_exist(self):
        posts, unreadable = self.find(Library())
        self.assertEqual([post.url for post in posts],
                         ['local/sub/a.cps', 'local/masso.cps'])
        self.assertEqual(unreadable, [])

    def test_other_errors_are_reported(self):
        library = Library()
        library.cloud_error = 'no connection'
        posts, unreadable = self.find(library)
        self.assertEqual(len(posts), 2)
        self.assertEqual(unreadable, ['Cloud'])


if __name__ == '__main__':
    unittest.main()
