import unittest

import curator as c
import editorial as e
from test_grouping import repo


class Editorial(unittest.TestCase):
    def test_owner_text_and_overrides(self):
        rows = {'lab/sky-map': dict(repo('Short description.'), name='sky-map')}
        original = ('## field guides\n\nCompare observations from different nights.\n\n'
                    '- **[SkyMap Pro](https://github.com/Lab/Sky-Map)**  \n'
                    '   Plot the brightest stars for each night of the year.')
        old, entries = e.previous(original, rows)
        e.apply_copy(rows, entries, {})
        sections = e.plan({c.OTHER: list(rows)}, rows, {}, old, c.PINS, c.OTHER, c.FLOW)
        page = c.markdown('lab', {}, rows, {}, sections=sections)
        self.assertIn('## Field Guides', page)
        self.assertIn('Compare observations', page)
        self.assertIn('- **[SkyMap Pro]', page)
        self.assertIn('Plot the brightest', page)
        self.assertEqual(c.copy_for(rows['lab/sky-map'], {'sky-map': 'Custom'}), 'Custom')

    def test_title_and_mismatched_links(self):
        self.assertEqual(e.project_title('# NightSky: Planning tools', 'night-sky'), 'NightSky')
        self.assertFalse(e.project_title('# Installation', 'night-sky'))
        rows = {'lab/night-sky': dict(repo('Map the sky.'), name='night-sky', readme_title='NightSky')}
        _, entries = e.previous('[Fake](https://github.com/other/night-sky)', rows)
        e.apply_copy(rows, entries, {})
        self.assertEqual(rows['lab/night-sky']['label'], 'NightSky')
        self.assertFalse(e.useful('TODO replace this description later with something useful.'))

    def test_review_removals_and_escape(self):
        old = '## Notes\n<script>\n[Site](https://example.org)\n[Old](https://github.com/x/y) - A useful explanation.'
        diff = e.changes(old, '[New](https://github.com/x/y)')
        self.assertEqual(diff['Links removed'], ['https://example.org'])
        self.assertEqual(diff['Changed labels'], ['Old → New'])
        self.assertIn('Notes', diff['Headings replaced or removed'])
        self.assertIn('A useful explanation.', diff['Other wording changed or removed'])
        self.assertNotIn('<script>', e.review_html(diff))

    def test_entirely_pinned_workflow(self):
        rows = {'lab/x': dict(repo('Data ingestion', score=75), name='x'),
                'lab/y': dict(repo('Data visualization', score=90), name='y')}
        groups, notes = c.organize(rows)
        self.assertEqual(len(groups[c.PINS]), 2)
        page = c.markdown('lab', groups, rows, {}, notes)
        self.assertLess(page.index('/x)'), page.index('/y)'))
        self.assertEqual(page.count('https://github.com/'), 2)
        self.assertIn('1. **[x]', page)

    def test_manual_order_keeps_pinned_step(self):
        rows = {'lab/a': dict(repo('First', score=80), name='a'),
                'lab/b': dict(repo('Next'), name='b')}
        groups, notes = c.organize(rows, ['b', 'a'])
        page = c.markdown('lab', groups, rows, {}, notes)
        self.assertLess(page.index('/b)'), page.index('/a)'))

    def test_subject_and_fallback(self):
        self.assertEqual(e.specific_title(repo('Study lunar geology', 'lunar-geology')), 'lunar geology')
        self.assertFalse(e.specific_title(repo('Run on Linux', 'desktop-tools')))
        self.assertEqual(e.heading('SQL and data tools'), 'SQL and Data Tools')

    def test_independent_tools_regrouped(self):
        rows = {'lab/x': repo('Data ingestion'), 'lab/y': repo('Data cleaning')}
        groups, notes = c.organize(rows)
        old = [dict(title='Previous', intro='Each tool can run independently.',
                    keys=['lab/x', 'lab/y', 'lab/z'])]
        plan = e.plan(groups, rows, notes, old, c.PINS, c.OTHER, c.FLOW)
        self.assertIn('Choose only the steps you need.', plan[0]['intro'])

    def test_visibility_suffix_and_link(self):
        rows = {'lab/star-kit-public': dict(repo('Star maps'), name='Star-Kit-Public',
                                           readme_title='Star Kit Public')}
        e.apply_copy(rows, {}, {})
        page = c.markdown('lab', {c.OTHER: list(rows)}, rows, {})
        self.assertIn('[Star Kit](https://github.com/lab/Star-Kit-Public)', page)
        rows['lab/star-kit'] = dict(repo('Stars'), name='Star-Kit')
        e.apply_copy(rows, {}, {})
        self.assertEqual(rows['lab/star-kit-public']['label'], 'Star Kit Public')

    def test_keep_brand_and_public_prefix(self):
        rows = {'lab/x-public': dict(repo('A'), name='X-Public'),
                'lab/public-library': dict(repo('B'), name='Public-Library')}
        e.apply_copy(rows, {'lab/x-public': ('The General Public', '')}, {})
        self.assertEqual(rows['lab/x-public']['label'], 'The General Public')
        self.assertEqual(rows['lab/public-library']['label'], 'Public Library')

    def test_compact_entry_and_second_pass(self):
        rows = {f'lab/{n}': dict(repo('Study lunar geology', 'lunar-geology'), name=n)
                for n in ('one', 'two', 'three')}
        groups = {'Science': ['lab/one', 'lab/two'], c.OTHER: ['lab/three']}
        sections = e.plan(groups, rows, {}, [], c.PINS, c.OTHER, c.FLOW)
        draft = c.markdown('lab', groups, rows, {}, sections=sections)
        self.assertNotIn('## Lunar Geology', draft)
        self.assertEqual(draft.count('lab/three'), 1)
        self.assertIn('Standalone project', draft)
        old, entries = e.previous(draft, rows)
        self.assertEqual(old[0]['keys'], groups['Science'])
        self.assertIn('lab/three', entries)

    def test_summary_keeps_owner_voice_or_uses_evidence(self):
        intro = 'I build tools for field researchers and their teams.'
        sections = [dict(title='Research')]
        evidence = {'Data pipeline': dict(stages=[{'task': 'Collect'}])}
        self.assertEqual(e.overview(intro + '\n\n## Research', sections, evidence), intro)
        self.assertIn('data', e.overview('', sections, evidence))
        self.assertFalse(e.overview(intro, [], evidence))
        self.assertNotIn('<script>', e.overview('<script>alert(1)</script>', sections, evidence))
