import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

import curator as c
from test_curator import project


class Refinement(unittest.TestCase):
    def test_false_positives(self):
        repo = dict(project('preview'), description='', topics=[])
        for doc in ('No tests. Unverified.', 'Tests planned. No benchmarks.',
                    'Data model. Command prompt. User agent.', 'Reinstall or uninstall.',
                    '<!-- pytest verification example -->', '0 tests', 'Verification pending', 'No unit tests'):
            with self.subTest(doc=doc):
                self.assertEqual(c.assess(repo, doc)['score'], 0)

    def test_positive_evidence_and_repetition(self):
        repo = dict(project('codex'), language='Python')
        doc = 'Run pytest. Verified. AI assistant. Who it helps. Use cases. Quick start. '
        for count in (1, 20):
            self.assertEqual(c.assess(repo, doc * count)['score'], 100)

    def test_priority_across_groups(self):
        rows = {'u/'+name: dict(c.assess(project(name), 'Readme'), score=score)
                for name, score in zip(['z', 'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'],
                                       [95, 65, 65, 65, 65, 65, 65, 42, 41])}
        self.assertEqual(c.place(rows)[c.PINS], ['u/z', 'u/a', 'u/b', 'u/c', 'u/d', 'u/e'])
        self.assertEqual(c.place(rows)['Code review'], ['u/f', 'u/g', 'u/h'])
        self.assertEqual(c.place(rows), c.place(dict(reversed(list(rows.items())))))

    def test_exclusions(self):
        rows = {'u/'+n: dict(c.assess(project(n), 'README'), score=99) for n in 'abcde'}
        rows['u/a']['inactive'] = True
        rows['u/b']['missing'] = True
        rows['u/c']['description'] = ' '
        self.assertEqual(c.place(rows)[c.PINS], ['u/d', 'u/e'])

    def test_throttle(self):
        for code in (403, 429):
            with patch.object(c, 'get', side_effect=HTTPError('url', code, 'limited', {}, None)):
                with self.assertRaisesRegex(ValueError, 'Retry'):
                    c.readme(project('item'))

    def test_outage(self):
        batch = json.dumps([project(n) for n in ('sample-owner', 'a', 'b')])
        with patch.object(c, 'get', side_effect=[batch, 'Original'] + [OSError()] * 5):
            with self.assertRaisesRegex(ValueError, 'README'):
                c.scan('sample-owner')

    def test_empty_warning(self):
        page = c.report('sample-owner', {}, {}, {}, ['old'], '')
        self.assertIn('Empty draft', page)
        self.assertNotIn('Unpin', page)

    def test_partial_read_failure(self):
        batch = json.dumps([project(n) for n in ('sample-owner', 'item', 'good')])
        def fetch(url, **kwargs):
            if '/users/' in url:
                return batch
            if '/item/' in url:
                raise OSError('offline')
            return 'Readable'
        with patch.object(c, 'get', fetch), self.assertRaisesRegex(ValueError, 'README'):
            c.scan('sample-owner')
        absent = HTTPError('url', 404, 'missing', {}, None)
        with patch.object(c, 'get', side_effect=[absent, absent]):
            self.assertEqual(c.readme(project('item')), '')
