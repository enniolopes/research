"""Regression checks for historical source-use origins and claim occurrences."""
import json
import subprocess
import sys
import unittest

import test_sources as fixtures


class SourceUsePrivacyTests(unittest.TestCase):
    setUp = fixtures.SourcesTests.setUp
    cli = fixtures.SourcesTests.cli
    register = fixtures.SourcesTests.register
    bundle = fixtures.SourcesTests.bundle
    ingest = fixtures.SourcesTests.ingest

    def prepare_use(self, text):
        self.register()
        self.ingest()
        passage = self.cli('search', 'independent')['entries'][0]['selector']
        self.study = self.root / 'RESEARCH-STUDY.md'
        self.study.write_text('## Conclusion\n' + text + '\n')
        self.cli('use', passage, '--document', self.study.name, '--locator', 'L2',
                 '--observer', 'researcher', '--method', 'read supplied passage',
                 '--relation', 'supports')
        (self.root / 'erratum.md').write_text('A correction to the source condition.')
        self.cli('correct', '--source-id', 'SRC-demo', '--document-sha256', self.sha,
                 '--notice', 'erratum.md', '--reason', 'Condition corrected')

    def impact(self):
        result = subprocess.run(
            [sys.executable, str(fixtures.SCRIPTS / 'research.py'), 'view', 'impact', 'erratum.md',
             '--root', str(self.root), '--sources', 'literature', '--audience', 'model',
             '--format', 'json'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_historical_use_cannot_republish_restricted_citation(self):
        self.prepare_use('PRIVATE_CANARY from [secret][result].\n\n[result]: private.csv')
        (self.root / 'private.csv').write_text('Restricted evidence.')
        policy = self.root / '.research/policy.json'
        policy.parent.mkdir()
        allowed = ['paper.pdf', 'bundle.json', 'literature/**', self.study.name, 'erratum.md']
        policy.write_text(json.dumps(dict(version=1, resources=[
            dict(match='private.csv', **{'class': 'restricted'}),
            *[dict(match=name, **{'class': 'public'}) for name in allowed]], rules={
                'restricted': dict(model_egress=False, network_egress=False),
                'public': dict(model_egress=True, network_egress=False)})))
        for changed in (False, True):
            with self.subTest(original_document_changed=changed):
                if changed:
                    self.study.write_text('## Conclusion\nA revised public proposition.\n')
                report = self.impact()
                self.assertEqual(report['status'], 'partial')
                self.assertNotIn('PRIVATE_CANARY', json.dumps(report))
                self.assertNotIn('private.csv', json.dumps(report))
                self.assertFalse(any(e['kind'] in {'source_use', 'source_target'}
                                     for e in report['entries']))

    def test_correction_reaches_exact_annotated_claim_occurrence(self):
        self.prepare_use('The estimator applies. <!-- claim:C1 result:R1 -->')
        report = self.impact()
        self.assertEqual(report['impact'], 'candidates')
        claims = [e for e in report['entries'] if e['kind'] == 'claim' and 'C1' in e['aliases']]
        self.assertEqual(len(claims), 1)
        self.assertTrue(claims[0]['locator'].startswith('L2:'))
        self.assertEqual(claims[0]['source'], self.study.name)

    def test_generic_document_view_cannot_read_library_derivatives(self):
        self.prepare_use('TARGET_PRIVATE_CANARY')
        policy = self.root / '.research/policy.json'
        policy.parent.mkdir()
        policy.write_text(json.dumps(dict(version=1, resources=[
            dict(match=name, **{'class': 'restricted'})
            for name in ['paper.pdf', self.study.name]] + [
            dict(match='literature/**', **{'class': 'public'}),
            dict(match='bundle.json', **{'class': 'public'})], rules={
                'restricted': dict(model_egress=False, network_egress=False),
                'public': dict(model_egress=True, network_egress=False)})))
        retained = next((self.root / 'literature/use-documents').glob('*.txt'))
        extraction = next((self.root / 'literature/sources').glob('*/extractions/*/record.json'))
        for path, canary in [(retained, 'TARGET_PRIVATE_CANARY'),
                             (extraction, 'The estimator requires independent observations.')]:
            with self.subTest(artifact=path.name):
                result = subprocess.run(
                    [sys.executable, str(fixtures.SCRIPTS / 'research.py'), 'view', 'status',
                     '--document', str(path), '--audience', 'model', '--format', 'json'],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertNotIn(canary, result.stdout)
                self.assertEqual(report['status'], 'partial')
                self.assertEqual(report['entries'], [])

    def test_archive_cannot_be_registered_as_origin_in_another_library(self):
        self.register()
        archive = next((self.root / 'literature/originals').glob('*.pdf'))
        self.cli('register', archive.relative_to(self.root).as_posix(),
                 '--library', 'other', '--source-id', 'SRC-copy', ok=False)
        self.assertFalse(list((self.root / 'other').glob('sources/*/documents/*.json')))

    def nested_derivative_fixture(self):
        import sources
        self.register()
        self.ingest(self.bundle(text='NESTED_PRIVATE_CANARY'))
        private_record = next((self.root / 'literature/sources').glob('*/extractions/*/record.json'))
        (self.root / 'public.pdf').write_bytes(b'Public source')
        public = sources.register(self.root, 'public.pdf', source_id='SRC-public')
        bundle = self.bundle(text='Public evidence')
        bundle.update(source_id='SRC-public', document_sha256=public['document_sha256'])
        extraction = sources.ingest(self.root, bundle, base=self.root)
        passage = sources.selector(bundle, extraction, bundle['passages'][0])
        return private_record, public, passage

    def test_use_rejects_library_derivative_as_target_before_publication(self):
        import sources
        from contracts import ContractError
        private_record, _, passage = self.nested_derivative_fixture()
        before = sorted(self.root.rglob('*'))
        with self.assertRaises(ContractError):
            sources.record_use(self.root, passage, private_record.relative_to(self.root).as_posix(),
                               'L1', 'fixture', 'synthetic use', 'supports', [])
        self.assertEqual(sorted(self.root.rglob('*')), before)

    def test_historical_derivative_target_cannot_launder_restricted_source(self):
        import sources
        from contracts import canonical, digest
        private_record, public, passage = self.nested_derivative_fixture()
        raw = private_record.read_bytes()
        sha = sources.hash_bytes(raw)
        retained = self.root / 'literature/use-documents' / (sha + '.txt')
        retained.parent.mkdir()
        retained.write_bytes(raw)
        # Recreate an old accepted record; the read boundary must reject it too.
        record = dict(schema_version='source-use@1', passage=passage,
                      document=dict(path=private_record.relative_to(self.root).as_posix(), sha256=sha),
                      retained_document=dict(path=retained.relative_to(self.root).as_posix(), sha256=sha),
                      locator='L1', excerpt=raw.decode().splitlines()[0], relation='supports',
                      inspection=dict(observer='fixture', method='synthetic historical use', basis='reported'), limits=[])
        uses = self.root / 'literature/uses'
        uses.mkdir()
        (uses / (digest(record) + '.json')).write_bytes(canonical(record))
        (self.root / 'RESEARCH-STUDY.md').write_text('## Conclusion\nPublic statement.\n')
        (self.root / 'erratum.md').write_text('Synthetic correction.')
        sources.record_correction(self.root, 'SRC-public', public['document_sha256'],
                                  'erratum.md', 'Synthetic correction', [passage])
        policy = self.root / '.research/policy.json'
        policy.parent.mkdir()
        policy.write_text(json.dumps(dict(version=1, resources=[
            dict(match='paper.pdf', **{'class': 'restricted'}),
            *[dict(match=name, **{'class': 'public'}) for name in
              ['public.pdf', 'bundle.json', 'literature/**', 'RESEARCH-STUDY.md', 'erratum.md']]], rules={
                'restricted': dict(model_egress=False, network_egress=False),
                'public': dict(model_egress=True, network_egress=False)})))
        report = self.impact()
        self.assertEqual(report['status'], 'partial')
        self.assertNotIn('NESTED_PRIVATE_CANARY', json.dumps(report))
        self.assertFalse(any(e['kind'] in {'source_use', 'source_target'} for e in report['entries']))


if __name__ == '__main__':
    unittest.main()
