import unittest
from collections import Counter
from itertools import chain

from curator import organize, markdown, PINS, OTHER, FLOW


def repo(text, *tags, score=20, inactive=False):
    return dict(description=text, topics=tags, score=score, inactive=inactive, missing=False, name='demo')


class AutomaticGroups(unittest.TestCase):
    def test_data_roles_and_pin_context(self):
        rows = {'org/z': repo('Collect measurements', 'data-ingestion', score=80),
                'org/y': repo('Data cleaning for sensors'),
                'org/a': repo('Data visualization')}
        groups, evidence = organize(rows)
        self.assertEqual(groups[PINS], ['org/z'])
        self.assertEqual(groups['Data pipeline'], ['org/y', 'org/a'])
        self.assertEqual(evidence['Data pipeline']['stages'][0]['evidence'], 'data-ingestion')
        page = markdown('org', groups, rows, {}, evidence)
        self.assertIn('Collect → Prepare → Visualize', page)
        self.assertEqual(page.count('https://github.com/'), 3)
        self.assertEqual(organize(dict(reversed(list(rows.items())))), (groups, evidence))

    def test_new_subject_without_predefined_domain(self):
        rows = {'lab/a': repo('Map coral reefs'), 'lab/b': repo('Survey coral reefs'),
                'lab/c': repo('Survey forest cover', inactive=True)}
        groups, _ = organize(rows)
        self.assertEqual(groups['Coral reefs'], ['lab/a', 'lab/b'])
        self.assertEqual(groups[OTHER], ['lab/c'])

    def test_language_platform_and_single_stage_are_insufficient(self):
        rows = {'lab/a': repo('Python on Linux', 'python', 'linux', 'model-training'),
                'lab/b': repo('Linux with Python', 'python', 'linux', 'model-training')}
        self.assertEqual(organize(rows)[0], {PINS: ['lab/a', 'lab/b']})

    def test_override_and_archives(self):
        rows = {'lab/a': repo('Model training'), 'lab/b': repo('Model evaluation'),
                'lab/c': repo('Model serving', inactive=True)}
        groups, notes = organize(rows, ['b', 'a'])
        self.assertEqual(groups, {FLOW: ['lab/b', 'lab/a'], OTHER: ['lab/c']})
        self.assertFalse(notes)

    def test_multiple_workflows_and_overlapping_roles(self):
        rows = {'lab/a': repo('Feature engineering', 'continuous-integration'),
                'lab/b': repo('Model serving'), 'lab/c': repo('Release automation'),
                'lab/d': repo('Integration testing')}
        groups, _ = organize(rows)
        self.assertEqual(groups['Machine learning'], ['lab/a', 'lab/b'])
        self.assertEqual(groups['Software delivery'], ['lab/d', 'lab/c'])
        self.assertEqual(Counter(chain.from_iterable(groups.values())), Counter(rows.keys()))

    def test_topic_confirmation_and_reserved_titles(self):
        rows = {'lab/a': repo('Plan vineyard crops', 'vineyard'),
                'lab/b': repo('Track vineyard pests', 'vineyard'),
                'lab/c': repo('Proposed pins'), 'lab/d': repo('Proposed pins')}
        groups, _ = organize(rows)
        self.assertEqual(groups['Vineyard'], ['lab/a', 'lab/b'])
        self.assertEqual(groups[PINS], ['lab/c', 'lab/d'])
