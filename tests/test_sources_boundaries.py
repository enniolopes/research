"""Publication, concurrency and authority boundaries for optional source evidence."""
import hashlib
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/research-map/scripts'
sys.path.insert(0, str(SCRIPTS))
import contracts
import sources
import view

# Captured from HEAD's contracts.py before the optional sources implementation.
# A source adapter must not change the existing supervised scientific contracts.
PRE_SOURCES_RULES_SHA256 = '3614ce07af098a808374282f4ce84c13f3307c874ce66df9ea4c95b9ffcdb438'


class SourceBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / 'paper.pdf').write_bytes(b'%PDF-synthetic-external-evidence')
        self.document_sha = hashlib.sha256((self.root / 'paper.pdf').read_bytes()).hexdigest()
        sources.register(self.root, 'paper.pdf', source_id='SRC-boundary')
        (self.root / 'assets').mkdir()
        self.asset = b'synthetic visual evidence bytes'
        (self.root / 'assets/figure.png').write_bytes(self.asset)

    def bundle(self, text='Independent observations are required.'):
        return dict(schema_version='source-extraction@1', source_id='SRC-boundary',
                    document_sha256=self.document_sha,
                    producer=dict(name='synthetic fixture', version='1', configuration={}),
                    pages=[dict(index=0, status='processed', width=200000, height=200000)],
                    passages=[dict(id='p1', page=0, kind='text', text=text,
                                   bbox=[1000, 1000, 100000, 20000], generated=False,
                                   assets=[dict(path='assets/figure.png', sha256=hashlib.sha256(self.asset).hexdigest())])],
                    limitations=[])

    def test_t08_interrupted_publication_is_invisible_and_retry_is_idempotent(self):
        bundle = self.bundle()
        with patch.object(sources.os, 'rename', side_effect=OSError('simulated interruption before publication')):
            with self.assertRaisesRegex(OSError, 'simulated interruption'):
                sources.ingest(self.root, bundle, base=self.root)
        self.assertEqual(sources.query(self.root, 'search', 'Independent')['entries'], [])
        first_identity = sources.ingest(self.root, bundle, base=self.root)
        first = sources.query(self.root, 'search', 'Independent')
        self.assertEqual(len(first['entries']), 1)
        first_entry = first['entries'][0]
        self.assertEqual((self.root / first_entry['assets'][0]['path']).read_bytes(), self.asset)
        second_identity = sources.ingest(self.root, bundle, base=self.root)
        second = sources.query(self.root, 'read', first_entry['selector'])
        self.assertEqual(first_identity, second_identity)
        self.assertEqual(second['entries'], first['entries'])
        self.assertEqual(len(sources.query(self.root, 'search', 'Independent')['entries']), 1)

    def test_t09_competing_writer_cannot_publish_and_retry_preserves_identity(self):
        entered = threading.Event()
        release = threading.Event()
        failures = []

        def hold_writer():
            try:
                with sources.writer(self.root):
                    entered.set()
                    if not release.wait(5):
                        raise AssertionError('writer release timed out')
            except BaseException as exc:
                failures.append(exc)
                entered.set()

        thread = threading.Thread(target=hold_writer)
        thread.start()
        try:
            self.assertTrue(entered.wait(5), 'writer did not acquire lock')
            self.assertFalse(failures)
            with self.assertRaises(contracts.ContractError):
                sources.ingest(self.root, self.bundle(), base=self.root)
            self.assertEqual(sources.query(self.root, 'search', 'Independent')['entries'], [])
        finally:
            release.set()
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertFalse(failures)
        identity = sources.ingest(self.root, self.bundle(), base=self.root)
        self.assertEqual(sources.ingest(self.root, self.bundle(), base=self.root), identity)
        self.assertEqual(len(sources.query(self.root, 'search', 'Independent')['entries']), 1)

    def test_t11_two_unstable_reads_return_no_entries_or_snapshot(self):
        sources.ingest(self.root, self.bundle(), base=self.root)
        self.assertEqual(len(sources.query(self.root, 'search', 'Independent')['entries']), 1)
        with patch.object(sources.Reader, 'stable', side_effect=[False, False]) as stable:
            report = sources.query(self.root, 'search', 'Independent')
        self.assertEqual(stable.call_count, 2)
        self.assertEqual(report['status'], 'partial')
        self.assertEqual(report['entries'], [])
        self.assertIsNone(report['snapshot'])
        self.assertIsNone(report['next_offset'])
        self.assertTrue(report['issues'])

    def test_t15_external_claim_token_does_not_create_native_claim(self):
        sources.ingest(self.root, self.bundle(text='claim:C1 is mentioned in the external source.'), base=self.root)
        entry = sources.query(self.root, 'search', 'claim:C1')['entries'][0]
        self.assertEqual(entry['kind'], 'text')
        study = self.root / 'RESEARCH-STUDY.md'
        study.write_text('## Conclusion\nA local statement with declared external support.\n')
        sources.record_use(self.root, entry['selector'], study.name, 'L2',
                           'fixture researcher', 'read supplied fixture passage', 'supports', [])
        args = SimpleNamespace(operation='explain', target='claim:C1', root=self.root,
                               document=None, review=None, audience='local', sources='literature')
        report = view.query(args)
        self.assertEqual(report['status'], 'not_found')
        self.assertEqual(report['entries'], [])
        # The same explicit evidence-use path remains navigable as external evidence.
        args.target = entry['selector']
        passage = view.query(args)
        self.assertEqual(passage['status'], 'complete')
        self.assertTrue(any(item['kind'] == 'source_passage' for item in passage['entries']))
        self.assertFalse(any(item['kind'] == 'claim' for item in passage['entries']))
        self.assertFalse((self.root / 'RESEARCH.map').exists())
        self.assertFalse((self.root / '.research/project.json').exists())

    def test_t16_existing_supervised_rules_fingerprint_is_unchanged(self):
        self.assertEqual(contracts.RULES_SHA256, PRE_SOURCES_RULES_SHA256)

    def test_native_origin_aliases_are_rejected_before_registration(self):
        for name in ('analysis-plan.md', 'RESEARCH.map'):
            (self.root / name).write_text('Native state')
            for alias in (name, './' + name, '././' + name):
                with self.subTest(path=alias):
                    with self.assertRaises(contracts.ContractError):
                        sources.register(self.root, alias, source_id='SRC-native')
        for field in ('aggregates', 'notebooks', 'documents', 'protocol', 'decisions'):
            for scope in ('results', './results', 'results//', './results/*.csv'):
                (self.root / 'RESEARCH.map').write_text(f'## Layout\n- {field}: {scope}\n')
                (self.root / 'results').mkdir(exist_ok=True)
                (self.root / 'results/out.csv').write_text('Native outcome')
                for alias in ('results/out.csv', './results/out.csv', 'results//out.csv'):
                    with self.subTest(field=field, scope=scope, path=alias):
                        with self.assertRaises(contracts.ContractError):
                            sources.register(self.root, alias, source_id='SRC-native')
        self.assertFalse((self.root / 'literature/sources/SRC-native').exists())
        # An alias outside the native scope remains an external source.
        registered = sources.register(self.root, './paper.pdf', source_id='SRC-alias')
        self.assertEqual(registered['original_path'], './paper.pdf')

    def test_native_import_alias_is_rejected_before_ingestion(self):
        (self.root / 'analysis-plan.md').write_text('Native plan')
        with self.assertRaises(contracts.ContractError):
            sources.ingest(self.root, self.bundle(), base=self.root,
                           imported_from={'path': './analysis-plan.md', 'sha256': 'a' * 64})
        self.assertFalse(list((self.root / 'literature').glob('sources/*/extractions/*')))

    def test_historical_native_aliases_are_withheld_without_rewriting_records(self):
        sources.ingest(self.root, self.bundle(text='NATIVE_OUTCOME_CANARY'), base=self.root)
        source_path, original = sources.records(self.root)[0]
        source_path.unlink()
        for alias, layout in (('./analysis-plan.md', ''), ('./RESEARCH.map', ''),
                              ('./results/out.csv', 'results'),
                              ('results/out.csv', './results//*.csv')):
            with self.subTest(path=alias, scope=layout):
                (self.root / 'RESEARCH.map').write_text(f'## Layout\n- aggregates: {layout}\n')
                # Reconstruct the immutable record an older runtime could admit.
                record = dict(original, original_path=alias)
                historical = source_path.with_name(contracts.digest(record) + '.json')
                historical.write_bytes(contracts.canonical(record))
                before = {p: p.read_bytes() for p in (self.root / 'literature').rglob('*') if p.is_file()}
                report = sources.query(self.root, 'search', 'NATIVE_OUTCOME_CANARY')
                self.assertEqual(report['status'], 'partial')
                self.assertEqual(report['entries'], [])
                self.assertNotIn('NATIVE_OUTCOME_CANARY', str(report))
                self.assertEqual(before, {p: p.read_bytes() for p in before})
                historical.unlink()
