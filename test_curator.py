import locale
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import curator as c

c.configure('@Demo-User')


class AccountTests(unittest.TestCase):
    def test_account(self):
        self.assertEqual(c.SITE, 'https://github.com/demo-user')
        for bad in ('', '-name', 'a--b', 'a/b', 'x'*40, 'a?b'):
            with self.assertRaises(ValueError):
                c.configure(bad)


class LiteralRendering(unittest.TestCase):
    def test_literal_label_and_description(self):
        name = '_demo_'
        row = c.assess(project(name), 'tests')
        row['description'] = '# Notes [link](url) <tag>'
        groups = {c.OTHER: [name]}
        draft = c.markdown(groups, {name: row}, {})
        self.assertIn(r'[\_demo\_](' + c.SITE + '/' + name + ')', draft)
        self.assertIn(r'   \# Notes \[link\](url) &lt;tag&gt;', draft)
        html = ''.join(c.cards_for(groups, {name: row}, {}))
        self.assertIn('&lt;tag&gt;', html)
        self.assertNotIn('<tag>', html)
        for source, literal in [("1. Check", r"1\. Check"), ("- Check", r"\- Check"), ("3.14", "3.14")]:
            self.assertIn("   " + literal, c.markdown(groups, {name: row}, {name: source}))


class DescriptionLimits(unittest.TestCase):
    def test_copy_boundaries(self):
        row = dict(name='demo', description='x' * 160)
        self.assertEqual(c.copy_for(row, {}), row['description'])
        self.assertEqual(c.copy_for(row, {'demo': '  '}), 'See the repository for project details.')
        self.assertEqual(c.copy_for(row, {'demo': 'x' * 161}), 'x' * 159 + '…')
        phrase = 'Build ' + 'a' * 153
        self.assertEqual(c.copy_for(row, {'demo': phrase + ' more'}), phrase + '…')
        self.assertEqual(c.copy_for(row, {'demo': phrase + 's more'}), 'Build…')

class PlacementEligibility(unittest.TestCase):
    def test_overlap_and_blank_description(self):
        rows = {}
        for name in 'abcdef':
            repo = dict(name=name, archived=False, fork=False,
                        description='  ' if name == 'd' else 'Summary',
                        topics=['alpha-team', 'beta-team'] if name in 'abc' else ['beta-team'] if name in 'de' else [])
            rows['u/' + name] = dict(c.assess(repo, 'README'), score=40)
        groups = c.place(rows)
        self.assertEqual(groups['Alpha team'], ['u/a', 'u/b', 'u/c'])
        self.assertNotIn('Beta team', groups)
        self.assertEqual(groups[c.PINS], ['u/e', 'u/f'])
        self.assertEqual(groups[c.OTHER], ['u/d'])


class ReadmeFallback(unittest.TestCase):
    def test_unavailable_then_recovery(self):
        repo = dict(full_name='example/project', default_branch='main')
        for payload in ('null', '{"content":null}', '[]', '{"content":"aGk=!"}'):
            with self.subTest(payload=payload), patch.object(c, 'get', side_effect=[OSError(), payload]):
                self.assertEqual(c.readme(repo), '')
        with patch.object(c, 'get', side_effect=[OSError(), '{"content":"aGk=\\n"}']):
            self.assertEqual(c.readme(repo), 'hi')

class ExportRecovery(unittest.TestCase):
    def test_partial_write_preserves_previous_review(self):
        files = {'review.html': 'page', 'notes.txt': 'notes'}
        write = Path.write_bytes

        def interrupt(path, data):
            if path.name == 'notes.txt':
                write(path, data[:1])
                raise OSError('disk full')
            return write(path, data)

        with tempfile.TemporaryDirectory() as tmp, patch.object(c, 'scan', return_value=files):
            root = Path(tmp)
            previous = c.run(root)
            with patch.object(Path, 'write_bytes', interrupt), self.assertRaisesRegex(OSError, 'disk full'):
                c.run(root)
            self.assertEqual(list(root.iterdir()), [previous.parent])
            self.assertNotEqual(c.run(root), previous)
            self.assertEqual(previous.read_bytes(), b'page')




def project(name):
    return dict(name=name, full_name='demo-user/' + name, description='Check project files before you publish a release.',
                private=False, archived=False, fork=False, default_branch='main', topics=['code-review'])


class Tests(unittest.TestCase):
    def test_invalid_inventory_records(self):
        for row in (None, dict(project("x"), full_name=None), dict(project("x"), name=1),
                    project(""), dict(project("x"), private=None)):
            with self.subTest(row=row), patch.object(c, "get", return_value=json.dumps([row])):
                with self.assertRaisesRegex(ValueError, "Invalid repository record"):
                    c.inventory()

    def test_pages(self):
        page = [project(str(n)) for n in range(100)]
        with patch.object(c, 'get', side_effect=[json.dumps(page), json.dumps([project('last')])]):
            self.assertEqual(len(c.inventory()), 101)
        with patch.object(c, 'get', side_effect=[json.dumps(page), json.dumps(page)]):
            with self.assertRaises(ValueError):
                c.inventory()

    def test_flow(self):
        rows = {'demo-user/'+n: c.assess(project(n), 'tests') for n in reversed(c.ORDER)}
        self.assertEqual(c.place(rows)[c.FLOW], list(rows)[::-1])

    def test_no_profile(self):
        with patch.object(c, 'inventory', return_value={}), patch.object(c, 'live_pins', return_value=[]):
            files = c.scan()
        self.assertEqual(files['original.md'], '')
        self.assertIn(c.SITE, files['README.md'])

    def test_topics(self):
        rows = {'demo-user/'+n: c.assess(project(n), 'tests example verification') for n in 'cba'}
        self.assertEqual(len(c.place(rows)['Code review']), 3)
        rows.pop('demo-user/c')
        self.assertEqual(c.place(rows)[c.PINS], sorted(rows))

    def test_overflow(self):
        rows = {'demo-user/'+str(n): c.assess(project(str(n)), 'x') for n in range(9)}
        groups = c.place(rows)
        self.assertEqual(len(groups[c.PINS]), 6)
        self.assertEqual(len(groups[c.OTHER]), 3)
        self.assertEqual(sorted(sum(groups.values(), [])), sorted(rows))

    def test_copy(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(c, 'HOME', Path(folder)):
            self.assertEqual(c.load_edits(), {})
            path = Path(folder) / 'copy.json'
            path.write_text('{"demo": "Custom summary"}', encoding='utf8')
            row = c.assess(project('demo'), 'tests')
            self.assertEqual(c.copy_for(row, c.load_edits()), 'Custom summary')
            path.write_text('{"demo": 5}', encoding='utf8')
            with self.assertRaises(ValueError):
                c.load_edits()
        self.assertNotIn(chr(8212), c.copy_for(dict(name='new', description='Check \u2014 results'), {}))

    def test_safe_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / 'original'
            old.write_text('keep')
            for batch in [OSError(), json.dumps([project(c.USER)])]:
                with patch.object(c, 'get', side_effect=[batch, OSError(), OSError()]), self.assertRaises((OSError, ValueError)):
                    c.run(root)
            self.assertEqual(old.read_text(), 'keep')
            self.assertEqual(list(root.iterdir()), [old])

    def test_missing(self):
        with patch.object(c, 'get', side_effect=OSError()):
            self.assertIsNone(c.live_pins())
            self.assertEqual(c.readme(project('empty')), '')
        rows = {'demo-user/new': c.assess(project('new'), '')}
        self.assertIn(c.OTHER, c.place(rows))
        self.assertIn('README unavailable', c.report(c.place(rows), rows, {}, None, ''))

    def test_replacement_without_newline(self):
        batch = json.dumps([project(c.USER), project("new")])
        with patch.object(c, "get", side_effect=[batch, "Old profile", "", "Unknown"]):
            delta = c.scan()["changes.diff"]
        self.assertIn("-Old profile\n\\ No newline at end of file\n+## ", delta)

    def test_comparison(self):
        batch = json.dumps([project(c.USER), project('new')])
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(c, 'get', side_effect=[batch, 'Old profile', 'tests', 'Unknown']):
                page = c.run(Path(folder))
            if locale.getpreferredencoding(False).lower() == 'utf-8':
                self.assertIn('Proposed · new', page.read_text())
            self.assertIn('Proposed · new', page.read_text(encoding='utf8'))
            self.assertIn('Old profile', (page.parent / 'changes.diff').read_text())
            self.assertIn('-Old profile\n\\ No newline at end of file\n',
                          (page.parent / 'changes.diff').read_text(encoding='utf8'))
            self.assertEqual((page.parent / 'original.md').read_bytes(), b'Old profile')
            self.assertNotIn('demo-user/demo-user', (page.parent / 'scores.json').read_text())

    def test_reserved(self):
        rows = {'demo-user/'+n: c.assess(project(n), 'tests example verification') for n in 'abcd'}
        for row in rows.values():
            row['topics'] = ['more-projects']
        rows['demo-user/d']['inactive'] = True
        self.assertEqual(sorted(sum(c.place(rows).values(), [])), sorted(rows))

    def test_pin_evidence(self):
        link = '<a href="/demo-user/a"><span class="repo">'
        for page, expected in [
            ('Pinned\n<a href="/demo-user/b">b</a>', None),
            (link + '\nPinned\n' + link.replace('/a"', '/b"'), ['b']),
            ('Popular repositories\n' + link, None),
        ]:
            with self.subTest(page=page), patch.object(c, 'get', return_value=page):
                self.assertEqual(c.live_pins(), expected)

    def test_sources(self):
        with patch.object(c, 'get', return_value='Pinned\n<a href="/demo-user/a"><span class="repo">'):
            self.assertEqual(c.live_pins(), ['a'])
        with patch.object(c, 'get', side_effect=[OSError(), '{"content":"aGk="}']):
            self.assertEqual(c.readme(project('a')), 'hi')
        self.assertEqual(c.markdown({c.PINS:['a']}, {}, {}), '')
    def test_export_bytes(self):
        original = 'first\r\nsecond\nlast é'
        batch = json.dumps([project(c.USER), project('new')])
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(c, 'get', side_effect=[batch, original, 'tests', 'Unknown']):
                page = c.run(Path(folder))
            self.assertEqual((page.parent / 'original.md').read_bytes(), original.encode('utf8'))

class ScoreEvidence(unittest.TestCase):
    def test_blank_readme(self):
        repo = dict(name='sample', archived=False, fork=False)
        for doc in ('', ' \r\n\t'):
            with self.subTest(doc=doc):
                self.assertTrue(c.assess(repo, doc)['missing'])

    def test_example_evidence(self):
        repo = dict(name='sample', archived=False, fork=False)
        for doc, points in [('Demographics and democracy', 0), ('Examples', 10),
                            ('Demo', 10), ('Installation', 10), ('Demonstration', 10)]:
            with self.subTest(doc=doc):
                self.assertEqual(c.assess(repo, doc)['ratings']['Recruiter'][0], points)
