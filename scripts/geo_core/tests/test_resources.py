"""Offline checks for resources loaded outside the Python import system."""
import re
import unittest

from .. import paths
from ..design import cover, graphics
from ..layout import folio
from ..questions import question_skill
from ..reports import feature
from ..research import isolation
from ..workbench import consult


class Resources(unittest.TestCase):
    def test_skills_and_handbook(self):
        for path in (cover.SKILL, graphics.SKILL, question_skill.SOURCE):
            with self.subTest(path=path):
                self.assertTrue(path.read_text('utf8').strip())
        self.assertTrue(feature.longform().strip())
        self.assertTrue(consult.Handbook().chapters)

    def test_runtime_locations(self):
        self.assertTrue((paths.SCRIPTS / 'geo-api.py').is_file())
        self.assertEqual(folio.ROOT, paths.SCRIPTS / 'run/typography')
        self.assertTrue(isolation.WORKER.is_file())

    def test_entry_assets(self):
        root = paths.UI.parent
        index = (root / 'index.html').read_text('utf8')
        refs = re.findall(r'(?:href|src)="([^"?#]+)', index)
        local = [name for name in refs if name.endswith(('.css', '.js')) and not name.startswith('vendor/')]
        self.assertEqual(len(local), len(set(local)))
        expected = {root / 'app.js', root / 'style.css'}
        expected.update(p for p in paths.UI.rglob('*') if p.suffix in ('.js', '.css'))
        self.assertEqual({root / name for name in local}, expected)
        for css in paths.UI.rglob('*.css'):
            for raw in re.findall(r'url\(([^)]+)\)', css.read_text('utf8')):
                name = raw.strip(' "\'').split('?')[0].split('#')[0]
                if name and not name.startswith(('data:', 'https:', '/')):
                    self.assertTrue((css.parent / name).is_file(), f'{css} uses {name}')
