import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import curator as c
from test_curator import project


class Accounts(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(c.username('  @Test-Account  '), 'test-account')
        self.assertEqual(c.username('A' * 39), 'a' * 39)
        for bad in ('', '@', '@@example', 'a b', '-start', 'end-', 'a--b', 'x' * 40,
                    'https://github.com/example', 'test/other', 'a?b', '<script>', 'é'):
            with self.subTest(bad=bad), patch.object(c, 'get') as fetch:
                with self.assertRaises(ValueError):
                    c.scan(bad)
                fetch.assert_not_called()

    def test_launcher_reprompts_and_cancels(self):
        cmd = [os.environ['COMSPEC'], '/d', '/c', 'Start.cmd'] if os.name == 'nt' else ['sh', 'Start.sh']
        with tempfile.TemporaryDirectory() as home:
            self.check_launcher(cmd, home)

    def check_launcher(self, cmd, home):
        env = dict(os.environ, DISPLAY='', WAYLAND_DISPLAY='', HOME=home, USERPROFILE=home)
        result = subprocess.run(cmd, cwd=c.HOME, env=env, input=b'bad/name\n\n',
                                capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.count(b'GitHub username (Enter'), 2)
        self.assertIn(b'Cancelled', result.stderr)

    def test_prompt_and_export(self):
        for owner in ('alpha-team', 'second-user'):
            calls = []
            def fetch(url, **kwargs):
                calls.append(url)
                if '/users/' in url:
                    return json.dumps([dict(project(name), full_name=owner.upper() + '/' + name,
                                            archived=name == 'tool')
                                       for name in (owner, 'tool', 'other')])
                if 'raw.githubusercontent.com' in url:
                    return '# Current profile' if '/' + owner + '/' in url else 'tests'
                return ('Pinned\n<a href="/unrelated/leak"><span class="repo">'
                        f'<a href="/{owner.upper()}/tool"><span class="repo"></ol>')
            with self.subTest(owner=owner), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(c, 'get', side_effect=fetch), \
                    patch.object(sys, 'stdin', io.StringIO('@' + owner.upper() + '\n')), \
                    patch.object(sys, 'stderr', io.StringIO()):
                folder = c.run(c.ask_username(), Path(tmp)).parent
                html = (folder / 'review.html').read_text(encoding='utf8')
                draft = (folder / 'README.md').read_text(encoding='utf8')
                scores = json.loads((folder / 'scores.json').read_bytes())
                self.assertEqual(scores['current_pins'], ['tool'])
                self.assertEqual(set(scores['rows']), {owner + '/tool', owner + '/other'})
                self.assertIn(owner + ' / LOCAL REVIEW', html)
                for text in (html, draft):
                    self.assertIn(f'https://github.com/{owner}/tool', text)
                    self.assertNotIn('unrelated', text)
                self.assertIn(f'/users/{owner}/repos?', calls[0])
                self.assertIn('https://github.com/' + owner, calls)

    def test_mismatched_owner_rejected(self):
        with patch.object(c, 'get', return_value=json.dumps([project('tool')])):
            with self.assertRaisesRegex(ValueError, 'Inventory changed'):
                c.scan('wrong-account')

    def test_missing_profile(self):
        with patch.object(c, 'get', return_value='[]'):
            with self.assertRaisesRegex(ValueError, 'public profile repository'):
                c.scan('empty-account')

    def test_workflow_configuration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c, 'HOME', Path(tmp)):
            self.assertEqual(c.workflow(), [])
            path = Path(tmp) / 'workflow.json'
            path.write_text('["Example", "Build"]')
            self.assertEqual(c.workflow(), ['example', 'build'])
            path.write_text('{}')
            with self.assertRaises(ValueError):
                c.workflow()
