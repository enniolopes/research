"""Pinned, reported source relations must not become scientific support edges."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/research-map/scripts'
sys.path.insert(0, str(SCRIPTS))
import sources


class SourceRelationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.documents = {}
        self.passages = {}
        for name in ('left', 'right', 'basis'):
            source_id = 'SRC-' + name
            path = self.root / (name + '.pdf')
            path.write_bytes(('%PDF-synthetic-' + name).encode())
            record = sources.register(self.root, path.name, source_id=source_id)
            sha = record['document_sha256']
            bundle = dict(schema_version='source-extraction@1', source_id=source_id,
                          document_sha256=sha, producer=dict(name='fixture', version='1', configuration={}),
                          pages=[dict(index=0, status='processed', width=200000, height=300000)],
                          passages=[dict(id='p1', page=0, kind='text', text='Evidence ' + name,
                                         generated=False, bbox=[1000, 1000, 100000, 20000])], limitations=[])
            key = sources.ingest(self.root, bundle, base=self.root)
            self.documents[name] = dict(source_id=source_id, document_sha256=sha)
            self.passages[name] = f'source:{source_id}:{sha}:{key}:p1'

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / 'research.py'), 'sources', *args,
                                 '--root', str(self.root), '--audience', 'model'],
                                capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout) if result.stdout else {}

    def endpoint(self, name):
        record = self.documents[name]
        return record['source_id'] + '@' + record['document_sha256']

    def relate(self, kind='same_work', left='left', right='right', basis='basis', **kwargs):
        return self.cli('relate', '--kind', kind, '--left', self.endpoint(left), '--right', self.endpoint(right),
                        '--basis', self.passages[basis], '--observer', 'fixture researcher',
                        '--method', 'read supplied comparison passage', '--limit', 'Reported comparison only', **kwargs)

    def relations(self, *args):
        return self.cli('relations', *args)

    def records(self):
        return {path.name: path.read_bytes() for path in (self.root / 'literature/relations').glob('*.json')}

    def policy(self, denied):
        path = self.root / '.research/policy.json'; path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(dict(version=1, resources=[
            *[dict(match=name + '.pdf', **{'class': 'restricted' if name == denied else 'public'})
              for name in ('left', 'right', 'basis')],
            dict(match='literature/**', **{'class': 'public'})], rules={
                'restricted': dict(model_egress=False, network_egress=False),
                'public': dict(model_egress=True, network_egress=False)})))

    def test_each_relation_kind_pins_documents_and_reported_basis(self):
        for kind in ('same_work', 'version_of', 'same_study', 'shares_data'):
            self.relate(kind)
        entries = self.relations()['entries']
        self.assertEqual({entry['kind'] for entry in entries}, {'same_work', 'version_of', 'same_study', 'shares_data'})
        for entry in entries:
            self.assertEqual(entry['schema_version'], 'source-relation@1')
            self.assertEqual(entry['left'], self.documents['left'])
            self.assertEqual(entry['right'], self.documents['right'])
            self.assertEqual(entry['basis'], [self.passages['basis']])
            self.assertEqual(entry['inspection']['basis'], 'reported')
            self.assertEqual(entry['limits'], ['Reported comparison only'])
            self.assertTrue(entry['selector'].startswith('source-relation:'))
        self.assertEqual(len(self.records()), 4)
        for name, document in self.documents.items():
            self.assertEqual(hashlib.sha256((self.root / (name + '.pdf')).read_bytes()).hexdigest(), document['document_sha256'])
        self.assertFalse((self.root / '.research/project.json').exists())

    def test_reversed_symmetric_relations_are_idempotent_but_versions_are_directional(self):
        for kind in ('same_work', 'same_study', 'shares_data'):
            self.relate(kind)
            before = self.records()
            self.relate(kind, left='right', right='left')
            self.assertEqual(self.records(), before)
        self.relate('version_of')
        self.relate('version_of', left='right', right='left')
        versions = [e for e in self.relations()['entries'] if e['kind'] == 'version_of']
        self.assertEqual(len(versions), 2)
        self.assertEqual({(e['left']['source_id'], e['right']['source_id']) for e in versions},
                         {('SRC-left', 'SRC-right'), ('SRC-right', 'SRC-left')})
        self.assertNotEqual(versions[0]['selector'], versions[1]['selector'])

    def test_unknown_endpoint_self_relation_and_missing_basis_are_rejected(self):
        self.relate()  # First establish that this is a functioning relation interface.
        before = self.records()
        common = ['relate', '--kind', 'same_work', '--observer', 'fixture', '--method', 'read']
        self.cli(*common, '--left', 'SRC-unknown@' + '0' * 64, '--right', self.endpoint('right'),
                 '--basis', self.passages['basis'], ok=False)
        self.cli(*common, '--left', self.endpoint('left'), '--right', self.endpoint('left'),
                 '--basis', self.passages['basis'], ok=False)
        self.cli(*common, '--left', self.endpoint('left'), '--right', self.endpoint('right'), ok=False)
        self.cli(*common, '--left', self.endpoint('left'), '--right', self.endpoint('right'),
                 '--basis', self.passages['basis'].rsplit(':', 1)[0] + ':missing', ok=False)
        self.assertEqual(self.records(), before)

    def test_restricted_third_source_basis_withholds_relation_and_private_change_snapshot(self):
        self.relate()
        self.policy('basis')
        first = self.relations()
        self.assertEqual(first['status'], 'partial')
        self.assertEqual(first['entries'], [])
        encoded = json.dumps(first)
        self.assertNotIn(self.documents['basis']['document_sha256'], encoded)
        self.assertNotIn('basis.pdf', encoded)
        (self.root / 'basis.pdf').write_bytes(b'private replacement bytes')
        second = self.relations()
        self.assertEqual(second['entries'], [])
        self.assertEqual(second['snapshot'], first['snapshot'])

    def test_restricted_endpoint_withholds_names_hashes_and_selector(self):
        self.relate()
        selector = self.relations()['entries'][0]['selector']
        self.policy('left')
        report = self.relations()
        self.assertEqual(report['entries'], [])
        self.assertEqual(report['status'], 'partial')
        encoded = json.dumps(report)
        for forbidden in (selector, 'left.pdf', 'SRC-left', self.documents['left']['document_sha256']):
            self.assertNotIn(forbidden, encoded)

    def test_relation_explanation_does_not_invent_claims_or_scientific_edges(self):
        self.relate('shares_data')
        relation = self.relations()['entries'][0]
        (self.root / 'RESEARCH-STUDY.md').write_text('## Conclusion\nAn unrelated study statement.\n')
        result = subprocess.run([sys.executable, str(SCRIPTS / 'research.py'), 'view', 'explain', relation['selector'],
                                 '--root', str(self.root), '--sources', 'literature', '--audience', 'model', '--format', 'json'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'complete')
        self.assertTrue(any(e['selector'] == relation['selector'] for e in report['entries']))
        self.assertFalse(any(e['kind'] in ('claim', 'source_use', 'source_target') for e in report['entries']))
        for entry in report['entries']:
            self.assertFalse(any(target.startswith(('claim:', 'source-use:', 'source-target:'))
                                 for target in entry.get('related', [])))
        self.assertEqual(list((self.root / 'literature/uses').glob('*.json')), [])
        self.assertFalse((self.root / 'RESEARCH.map').exists())

    def test_pagination_and_source_filter_keep_explicit_continuation(self):
        for kind in ('same_work', 'same_study', 'shares_data'):
            self.relate(kind)
        first = self.relations('SRC-left', '--limit', '1')
        self.assertEqual(len(first['entries']), 1)
        self.assertEqual(first['next_offset'], 1)
        second = self.relations('SRC-left', '--limit', '1', '--offset', '1')
        self.assertNotEqual(first['entries'][0]['selector'], second['entries'][0]['selector'])
        self.assertEqual(self.relations('SRC-basis')['entries'], [])

    def test_new_relations_preserve_old_pinned_use_bytes_and_passage(self):
        (self.root / 'study.md').write_text('An earlier bounded statement.\n')
        use = sources.record_use(self.root, self.passages['left'], 'study.md', 'L1', 'fixture', 'read', 'supports', [])
        path = self.root / 'literature/uses' / (use + '.json'); before = path.read_bytes()
        old = sources.query(self.root, 'read', self.passages['left'])['entries'][0]
        self.relate('version_of')
        self.relate('shares_data')
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(sources.query(self.root, 'read', self.passages['left'])['entries'][0], old)
        self.assertEqual(list((self.root / 'literature/corrections').glob('*.json')), [])
