import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import curator as app


class LocalData(unittest.TestCase):
    def test_optional_account(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'DATA', Path(tmp)):
            self.assertEqual(app.default_account(), '')
            (Path(tmp) / 'account.txt').write_text('demo-user\n', encoding='utf-8')
            self.assertEqual(app.default_account(), 'demo-user')

    def test_private_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            owner = Path(tmp) / 'first'
            owner.mkdir()
            (owner / 'copy.json').write_text('{"sample":"custom"}')
            (owner / 'workflow.json').write_text('["sample"]')
            self.assertEqual(app._load_descriptions(owner), {'sample': 'custom'})
            self.assertEqual(app.workflow(owner), ['sample'])
            self.assertEqual(app._load_descriptions(Path(tmp) / 'second'), {})
            self.assertEqual(app.workflow(Path(tmp) / 'second'), [])
        with self.assertRaises(ValueError):
            app._export({}, app.HOME)

    def test_custom_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'groups.json'
            path.write_text('{"categories":[{"title":"Weather","any":["cloud"],"minimum":1}]}')
            _, rules = app.local_groups(path.parent)
            pool, groups = {'demo': None}, {}
            app._custom_categories({'demo': dict(focus='Cloud atlas', score=50)}, pool, groups, rules)
            self.assertEqual(groups, {'Weather': ['demo']})
            self.assertFalse(pool)
            path.write_text('{"categories":[{"title":"Broken"}]}')
            with self.assertRaises(ValueError):
                app.local_groups(path.parent)

    def test_workflow_title_in_export(self):
        from test_curator import project
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'DATA', Path(tmp)):
            folder = Path(tmp) / 'accounts' / 'sample-owner'
            folder.mkdir(parents=True)
            (folder / 'workflow.json').write_text('["atlas"]')
            (folder / 'groups.json').write_text('{"workflow":"Map Making"}')
            data = (None, {'sample-owner/atlas': project('atlas')})
            with patch.object(app, '_load_projects', return_value=data), \
                    patch.object(app, 'readme', return_value='Setup'), \
                    patch.object(app, 'live_pins', return_value=[]):
                files = app.scan('sample-owner', allow_new=True)
            self.assertIn('## Map Making', files['README.md'])
