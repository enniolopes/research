"""Source library acceptance contracts; no optional PDF libraries required."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/research-map/scripts'
sys.path.insert(0, str(SCRIPTS))


class SourcesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'paper.pdf').write_bytes(b'%PDF-fixture-original')
        self.sha = hashlib.sha256((self.root / 'paper.pdf').read_bytes()).hexdigest()

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / 'research.py'), 'sources',
                                 *args, '--root', str(self.root)], capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return json.loads(result.stdout) if result.stdout else {}

    def register(self, path='paper.pdf', source='SRC-demo'):
        return self.cli('register', path, '--source-id', source)

    def bundle(self, text='The estimator requires independent observations.', coverage='processed'):
        return dict(schema_version='source-extraction@1', source_id='SRC-demo',
                    document_sha256=self.sha,
                    producer=dict(name='fixture', version='1', configuration={}),
                    pages=[dict(index=0, status=coverage, width=600000, height=800000)],
                    passages=[dict(id='p1', page=0, kind='text', text=text, generated=False,
                                   bbox=[1000, 2000, 500000, 20000])], limitations=[])

    def ingest(self, bundle=None):
        (self.root / 'bundle.json').write_text(json.dumps(bundle or self.bundle()))
        return self.cli('ingest', 'bundle.json')

    def test_register_ingest_search_read_and_restart(self):
        self.register()
        self.ingest()
        result = self.cli('search', 'independent')
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(len(result['entries']), 1)
        item = result['entries'][0]
        self.assertIn('independent observations', item['text'])
        self.assertEqual(item['document_sha256'], self.sha)
        self.assertEqual(item['page'], 0)
        self.assertFalse(item['generated'])
        self.assertEqual(self.cli('read', item['selector'])['entries'][0]['text'], item['text'])
        self.assertFalse((self.root / 'RESEARCH.map').exists())
        self.assertFalse((self.root / '.research/project.json').exists())

    def test_register_is_idempotent_and_versions_are_not_overwritten(self):
        self.register()
        first = sorted(str(p) for p in self.root.rglob('*'))
        self.register()
        self.assertEqual(first, sorted(str(p) for p in self.root.rglob('*')))
        (self.root / 'copy.pdf').write_bytes((self.root / 'paper.pdf').read_bytes())
        self.register('copy.pdf')
        (self.root / 'new.pdf').write_bytes(b'%PDF-new-version')
        self.register('new.pdf')
        report = self.cli('check')
        self.assertEqual(report['documents'], 2)
        self.assertEqual((self.root / 'paper.pdf').read_bytes(), b'%PDF-fixture-original')

    def test_alias_state_describes_the_returned_original_path(self):
        self.register()
        (self.root / 'copy.pdf').write_bytes((self.root / 'paper.pdf').read_bytes())
        self.register('copy.pdf')
        self.ingest()
        first = self.cli('search', 'independent')['entries'][0]
        (self.root / first['original_path']).write_bytes(b'changed alias')
        second = self.cli('search', 'independent')['entries'][0]
        if second['original_state'] == 'current':
            self.assertEqual(hashlib.sha256((self.root / second['original_path']).read_bytes()).hexdigest(), self.sha)

    def test_nonobject_bundle_reports_structured_error(self):
        (self.root / 'bundle.json').write_text('[]')
        report = self.cli('ingest', 'bundle.json', ok=False)
        self.assertEqual(report['status'], 'error')

    def test_stale_and_missing_original_keep_historical_passage(self):
        self.register()
        self.ingest()
        (self.root / 'paper.pdf').write_bytes(b'changed')
        item = self.cli('search', 'independent')['entries'][0]
        self.assertEqual(item['original_state'], 'changed')
        (self.root / 'paper.pdf').unlink()
        item = self.cli('read', item['selector'])['entries'][0]
        self.assertEqual(item['original_state'], 'unavailable')
        self.assertIn('independent', item['text'])

    def test_partial_extraction_never_proves_absence(self):
        self.register()
        self.ingest(self.bundle(coverage='unprocessed'))
        result = self.cli('search', 'absent')
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['entries'], [])

    def test_reextract_preserves_old_selector_and_content(self):
        self.register()
        self.ingest()
        old = self.cli('search', 'independent')['entries'][0]
        self.ingest(self.bundle(text='A revised extraction says dependent.'))
        self.assertEqual(self.cli('read', old['selector'])['entries'][0]['text'], old['text'])

    def test_malformed_bundle_and_traversal_leave_no_published_extraction(self):
        self.register()
        bundle = self.bundle()
        bundle['passages'][0]['bbox'] = [0, 0, 900000, 20000]
        (self.root / 'bundle.json').write_text(json.dumps(bundle))
        self.cli('ingest', 'bundle.json', ok=False)
        self.assertEqual(self.cli('check')['extractions'], 0)
        self.cli('register', '../escape.pdf', ok=False)
        (self.root / 'alias.pdf').symlink_to(self.root / 'paper.pdf')
        self.cli('register', 'alias.pdf', ok=False)

    def test_policy_withholds_origin_and_its_public_derivative_fingerprint(self):
        self.register()
        self.ingest()
        policy = self.root / '.research/policy.json'
        policy.parent.mkdir()
        policy.write_text(json.dumps(dict(version=1, resources=[
            dict(match='paper.pdf', **{'class': 'restricted'}),
            dict(match='literature/**', **{'class': 'public'}),
            dict(match='bundle.json', **{'class': 'public'})], rules={
                'restricted': dict(model_egress=False, network_egress=False),
                'public': dict(model_egress=True, network_egress=False)})))
        first = self.cli('search', 'independent')
        self.assertEqual(first['status'], 'partial')
        self.assertEqual(first['entries'], [])
        self.assertNotIn(self.sha, json.dumps(first))
        self.assertNotIn('paper.pdf', json.dumps(first))
        (self.root / 'paper.pdf').write_bytes(b'private change')
        second = self.cli('search', 'independent')
        self.assertEqual(first['snapshot'], second['snapshot'])
        self.assertTrue(self.cli('search', 'independent', '--audience', 'local')['entries'])

    def test_pagination_has_explicit_continuation(self):
        self.register()
        bundle = self.bundle()
        bundle['passages'] += [dict(bundle['passages'][0], id='p2')]
        self.ingest(bundle)
        first = self.cli('search', 'independent', '--limit', '1')
        self.assertEqual(len(first['entries']), 1)
        self.assertEqual(first['next_offset'], 1)
        second = self.cli('search', 'independent', '--limit', '1', '--offset', '1')
        self.assertNotEqual(first['entries'][0]['selector'], second['entries'][0]['selector'])

    def test_use_and_correction_trace_old_evidence_without_retracting_other_support(self):
        self.register()
        self.ingest()
        old = self.cli('search', 'independent')['entries'][0]
        study = self.root / 'RESEARCH-STUDY.md'
        study.write_text('## Conclusion\nThe estimator is applicable.\n')
        self.cli('use', old['selector'], '--document', study.name, '--locator', 'L2',
                 '--observer', 'researcher', '--method', 'read supplied passage', '--relation', 'supports')
        # A distinct retained extraction is a second declared support, not independent by inference.
        self.ingest(self.bundle(text='The design supplies another stated condition.'))
        second = self.cli('search', 'another')['entries'][0]
        self.cli('use', second['selector'], '--document', study.name, '--locator', 'L2',
                 '--observer', 'researcher', '--method', 'read supplied passage', '--relation', 'qualifies')
        (self.root / 'erratum.md').write_text('The earlier condition needs revision.')
        self.cli('correct', '--source-id', 'SRC-demo', '--document-sha256', self.sha,
                 '--notice', 'erratum.md', '--reason', 'Condition corrected', '--passage', old['selector'])
        result = subprocess.run([sys.executable, str(SCRIPTS / 'research.py'), 'view', 'impact',
                                 'erratum.md', '--root', str(self.root), '--sources', 'literature',
                                 '--audience', 'model', '--format', 'json'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(any(e['kind'] == 'source_use' for e in report['entries']))
        self.assertEqual(report['impact'], 'candidates')
        self.assertNotIn('REFUTED', result.stdout)
        self.assertTrue(any(e['kind'] == 'source_passage' and e['selector'] == second['selector']
                            for e in report['entries']), 'Other declared support must remain inspectable')
        self.assertEqual(self.cli('read', second['selector'])['entries'][0]['text'], second['text'])

    def test_record_use_rejects_nonexistent_document_locator(self):
        self.register()
        self.ingest()
        passage = self.cli('search', 'independent')['entries'][0]['selector']
        (self.root / 'study.md').write_text('One line.\n')
        self.cli('use', passage, '--document', 'study.md', '--locator', 'L99',
                 '--observer', 'researcher', '--method', 'read', '--relation', 'supports', ok=False)

    def test_native_glob_and_library_derivatives_are_not_external_origins(self):
        (self.root / 'RESEARCH.map').write_text('## Layout\n- aggregates: result*.csv\n')
        (self.root / 'result1.csv').write_text('hidden outcome')
        self.cli('register', 'result1.csv', ok=False)
        self.register()
        self.ingest()
        derivative = next((self.root / 'literature').rglob('record.json'))
        self.cli('register', derivative.relative_to(self.root).as_posix(), ok=False)

    def test_use_publication_refuses_symlink_directory(self):
        self.register()
        self.ingest()
        passage = self.cli('search', 'independent')['entries'][0]['selector']
        (self.root / 'study.md').write_text('Conclusion.\n')
        outside = self.root / 'outside'
        outside.mkdir()
        (self.root / 'literature/uses').symlink_to(outside, target_is_directory=True)
        self.cli('use', passage, '--document', 'study.md', '--locator', 'L1',
                 '--observer', 'researcher', '--method', 'read', '--relation', 'supports', ok=False)
        self.assertEqual(list(outside.iterdir()), [])

    def test_registration_response_respects_record_policy(self):
        policy = self.root / '.research/policy.json'
        policy.parent.mkdir()
        policy.write_text(json.dumps(dict(version=1, resources=[
            dict(match='literature/sources/**', **{'class': 'restricted'}),
            dict(match='paper.pdf', **{'class': 'public'}),
            dict(match='literature/originals/**', **{'class': 'public'})], rules={
                'restricted': dict(model_egress=False, network_egress=False),
                'public': dict(model_egress=True, network_egress=False)})))
        report = self.register()
        self.assertEqual(report['status'], 'partial')
        self.assertNotIn(self.sha, json.dumps(report))
        self.assertNotIn('SRC-demo', json.dumps(report))

    def test_check_lists_registered_documents_without_extraction_and_paginates(self):
        self.register()
        (self.root / 'second.pdf').write_bytes(b'%PDF-second')
        self.register('second.pdf', 'SRC-other')
        first = self.cli('check', '--limit', '1')
        self.assertEqual(len(first['entries']), 1)
        self.assertEqual(first['next_offset'], 1)
        second = self.cli('check', '--limit', '1', '--offset', '1')
        self.assertNotEqual(first['entries'][0]['source_id'], second['entries'][0]['source_id'])
        self.assertEqual(first['extractions'], 0)
        self.assertTrue(first['entries'][0]['locations'])


if __name__ == '__main__':
    unittest.main()
