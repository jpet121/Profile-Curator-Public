import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import curator as c
from test_curator import project


class Fidelity(unittest.TestCase):
    def test_diff_lines(self):
        self.assertEqual(c._diff('A\u2028B\n', 'C\n'),
                         '--- original.md\n+++ README.md\n@@ -1 +1 @@\n-A\u2028B\n+C\n')
        self.assertTrue(c._diff('A\rB\r\n', 'C\n').endswith('-A\rB\r\n+C\n'))

    def test_description(self):
        row = dict(name='demo', description='ordinary')
        for text, expected in [('===', r'\==='), ('=', r'\='), ('= ok', '= ok'), ('ordinary', 'ordinary')]:
            draft = c.markdown('sample-owner', {c.OTHER: ['demo']}, {'demo': row}, {'demo': text})
            self.assertTrue(draft.endswith('  \n   ' + expected + '\n'), draft)

    def test_profile_bytes(self):
        original = '\ufeffA\u2028B\r\n'.encode()
        batch = json.dumps([project('sample-owner')]).encode('utf-8-sig')
        payload = json.dumps({'content': base64.b64encode(original).decode()}).encode('utf-8-sig')
        for fallback in (False, True):
            with self.subTest(fallback=fallback), tempfile.TemporaryDirectory() as root:
                responses = [io.BytesIO(batch)]
                responses.extend([OSError(), io.BytesIO(payload)] if fallback else [io.BytesIO(original)])
                responses.append(io.BytesIO(b'Unknown'))
                with patch.object(c.urllib.request, 'urlopen', side_effect=responses):
                    folder = c.run('sample-owner', Path(root)).parent
                self.assertEqual((folder / 'original.md').read_bytes(), original)
                self.assertIn(b'-' + original, (folder / 'changes.diff').read_bytes())

    def test_project_bom(self):
        with patch.object(c.urllib.request, 'urlopen', return_value=io.BytesIO('tests'.encode('utf-8-sig'))):
            self.assertEqual(c.readme(project('demo')), 'tests')
