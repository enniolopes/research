"""Development diagnostic contracts, independent of private corpus documents."""
import importlib.util
from pathlib import Path
import unittest

TOOL = Path(__file__).resolve().parents[1] / 'tools/run_source_corpus.py'
spec = importlib.util.spec_from_file_location('corpus_diagnostic', TOOL)
corpus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(corpus)


class CorpusTests(unittest.TestCase):
    def test_probe_preserves_full_word_and_combining_marks(self):
        for text, expected in [('Caracterizac\u0327a\u0303o de dados', 'Caracterizac\u0327a\u0303o'),
                               ('MINISTE\u0301RIO da educac\u0327a\u0303o', 'MINISTE\u0301RIO'),
                               ('123 (independent), evidence', '(independent),')]:
            with self.subTest(text=text):
                self.assertEqual(corpus.probe_token(text), expected)
        self.assertIsNone(corpus.probe_token('123 αβγ'))

    def check(self, status='partial', issues=None):
        return dict(status=status, documents=1, extractions=1,
                    issues=['Some source pages were not processed.'] if issues is None else issues)

    def test_expected_page_cap_is_partial_not_failure(self):
        self.assertEqual(corpus.library_status(0, self.check(), 153, 20, 20), 'expected_partial')
        self.assertEqual(corpus.library_status(0, self.check('complete', []), 8, 8, 20), 'complete')

    def test_other_failures_are_never_excused_by_page_cap(self):
        for code, check, total, processed in [
            (1, self.check(), 153, 20),
            (0, self.check(issues=['Some source evidence is unavailable or invalid.']), 153, 20),
            (0, self.check(), 153, 19),
            (0, self.check(), 8, 8),
            (0, self.check('complete', []), 153, 20),
            (0, dict(self.check('complete', []), documents=0), 8, 8),
            (0, self.check('complete', []), 0, 0),
        ]:
            with self.subTest(code=code, check=check, total=total, processed=processed):
                self.assertEqual(corpus.library_status(code, check, total, processed, 20), 'operational_failure')

    def test_later_page_source_is_not_omitted(self):
        pages = {
            0: dict(entries=[{'source_id': 'A'}], snapshot='same', next_offset=50),
            50: dict(entries=[{'source_id': 'B'}], snapshot='same', next_offset=None),
        }
        offsets = []
        def fetch(offset):
            offsets.append(offset)
            return pages[offset]
        self.assertEqual([e['source_id'] for e in corpus.all_entries(fetch)], ['A', 'B'])
        self.assertEqual(offsets, [0, 50])

    def test_pagination_rejects_stalled_cursor_or_changed_snapshot(self):
        for second in [dict(entries=[], snapshot='same', next_offset=50),
                       dict(entries=[], snapshot='changed', next_offset=None)]:
            pages = {0: dict(entries=[], snapshot='same', next_offset=50), 50: second}
            with self.subTest(second=second), self.assertRaises(ValueError):
                corpus.all_entries(pages.__getitem__)


class AttemptTests(unittest.TestCase):
    def test_leading_hyphen_probe_is_query_text_not_cli_option(self):
        import json
        import shutil
        import subprocess
        import sys
        import tempfile
        from test_sources_pdf import fixture
        if not all(shutil.which(t) for t in ('pdfinfo', 'pdftotext', 'pdftoppm')):
            self.skipTest('optional Poppler tools unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); inputs = root / 'inputs'; inputs.mkdir()
            # Same byte length preserves the synthetic PDF stream/xref offsets.
            raw = fixture().replace(b'Local source evidence', b'--independent sources')
            (inputs / 'source.pdf').write_bytes(raw)
            attempt = root / 'attempt'
            corpus.freeze(inputs, attempt, max_pages=1)
            proc = subprocess.run([sys.executable, str(TOOL), 'run', str(attempt)],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads((attempt / 'report.json').read_text())
            self.assertTrue(report['results'][0]['checks']['search'])

    def test_freeze_preserves_existing_attempt_and_detects_drift(self):
        import json
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / 'inputs'
            inputs.mkdir()
            source = inputs / 'source.pdf'
            source.write_bytes(b'original')
            attempt = root / 'attempt'
            corpus.freeze(inputs, attempt)
            original = {p.name: p.read_bytes() for p in attempt.iterdir()}
            with self.assertRaises(FileExistsError):
                corpus.freeze(inputs, attempt)
            self.assertEqual(original, {p.name: p.read_bytes() for p in attempt.iterdir()})
            added = inputs / 'added.pdf'
            added.write_bytes(b'additional document')
            with self.assertRaisesRegex(ValueError, 'Corpus membership changed'):
                corpus.run(attempt)
            added.unlink()
            with patch.object(corpus, 'fingerprints', return_value={'changed': 'code'}):
                with self.assertRaisesRegex(ValueError, 'Candidate changed'):
                    corpus.run(attempt)
            source.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Corpus changed'):
                corpus.run(attempt)
            source.write_bytes(b'original')
            protocol = json.loads((attempt / 'protocol.json').read_text())
            protocol['max_pages'] = 100
            (attempt / 'protocol.json').write_text(json.dumps(protocol))
            with self.assertRaisesRegex(ValueError, 'Frozen inputs changed'):
                corpus.run(attempt)
            self.assertFalse((attempt / 'started.json').exists())

    def test_attempt_keeps_failure_and_cannot_be_reexecuted(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / 'inputs'
            inputs.mkdir()
            (inputs / 'unsupported.txt').write_text('not PDF')
            attempt = root / 'attempt'
            corpus.freeze(inputs, attempt)
            report = corpus.run(attempt)
            self.assertEqual(report['counts']['operational_failure'], 1)
            self.assertEqual(report['fidelity'], 'not_assessed')
            before = {str(p.relative_to(attempt)): p.read_bytes()
                      for p in attempt.rglob('*') if p.is_file()}
            with self.assertRaises(FileExistsError):
                corpus.run(attempt)
            self.assertEqual(before, {str(p.relative_to(attempt)): p.read_bytes()
                                      for p in attempt.rglob('*') if p.is_file()})

    def test_real_pdf_cli_with_expected_partial_and_complete(self):
        import json
        import shutil
        import subprocess
        import sys
        import tempfile
        from test_sources_pdf import fixture
        if not all(shutil.which(t) for t in ('pdfinfo', 'pdftotext', 'pdftoppm')):
            self.skipTest('optional Poppler tools unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / 'inputs'
            inputs.mkdir()
            (inputs / 'document.pdf').write_bytes(fixture())
            for cap, expected in ((1, 'expected_partial'), (20, 'complete')):
                attempt = root / str(cap)
                freeze = subprocess.run([sys.executable, str(TOOL), 'freeze', str(inputs),
                                         str(attempt), '--max-pages', str(cap)], capture_output=True, text=True)
                self.assertEqual(freeze.returncode, 0, freeze.stderr)
                run = subprocess.run([sys.executable, str(TOOL), 'run', str(attempt)],
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                report = json.loads((attempt / 'report.json').read_text())
                self.assertEqual(report['counts'][expected], 1)
                self.assertTrue(report['results'][0]['checks']['search'])
                self.assertTrue(report['results'][0]['checks']['read'])
                self.assertEqual(report['results'][0]['fidelity'], 'not_assessed')
