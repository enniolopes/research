"""Acceptance oracles for source identity, coverage and interrupted observations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/research-map/scripts'
sys.path.insert(0, str(SCRIPTS))
import contracts
import sources


class SourceAcceptanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.paper = self.root / 'paper.pdf'
        self.paper.write_bytes(b'%PDF-acceptance-original')
        self.sha = hashlib.sha256(self.paper.read_bytes()).hexdigest()

    def register(self, **kwargs):
        return sources.register(self.root, 'paper.pdf', source_id='SRC-acceptance', **kwargs)

    def bundle(self, **updates):
        value = dict(schema_version='source-extraction@1', source_id='SRC-acceptance',
                     document_sha256=self.sha, producer=dict(name='fixture', version='1', configuration={}),
                     pages=[dict(index=0, status='processed', width=200000, height=300000)],
                     passages=[dict(id='p1', page=0, kind='text', text='Evidence from the supplied abstract.',
                                    generated=False, bbox=[1000, 1000, 100000, 10000])], limitations=[])
        value.update(updates)
        return value

    def ingest(self, bundle=None):
        return sources.ingest(self.root, bundle or self.bundle(), base=self.root)

    def test_same_doi_and_bibliographic_key_keep_distinct_document_versions(self):
        bib = self.root / 'references.bib'
        bib.write_text('@article{samekey, doi={10.1234/example}, author={Example}}\n')
        first = self.register(bibliography=dict(path=bib.name, key='samekey'), source_uri='https://doi.org/10.1234/example')
        self.ingest()
        old = sources.query(self.root, 'search', 'Evidence')['entries'][0]
        self.paper.write_bytes(b'%PDF-distinct-version-same-DOI')
        second = self.register(bibliography=dict(path=bib.name, key='samekey'), source_uri='https://doi.org/10.1234/example')
        self.assertNotEqual(first['document_sha256'], second['document_sha256'])
        self.ingest(self.bundle(document_sha256=second['document_sha256']))
        matches = sources.query(self.root, 'search', 'Evidence')['entries']
        self.assertEqual({p['document_sha256'] for p in matches}, {first['document_sha256'], second['document_sha256']})
        self.assertEqual(sources.query(self.root, 'read', old['selector'])['entries'][0]['text'], old['text'])
        self.assertEqual((self.root / first['archive_path']).read_bytes(), b'%PDF-acceptance-original')
        self.assertEqual((self.root / second['archive_path']).read_bytes(), self.paper.read_bytes())

    def test_catalogue_uri_and_abstract_do_not_establish_full_inspection(self):
        self.register(source_uri='https://doi.org/10.1234/catalogue-only')
        self.assertEqual(sources.query(self.root, 'search', 'Evidence')['entries'], [])
        bundle = self.bundle()
        bundle['pages'].append(dict(index=1, status='unprocessed', width=0, height=0))
        bundle['limitations'] = ['Only the supplied abstract was extracted.']
        self.ingest(bundle)
        found = sources.query(self.root, 'search', 'abstract')
        self.assertEqual(found['status'], 'partial')
        self.assertEqual(len(found['entries']), 1)
        self.assertIn('Only the supplied abstract was extracted.', found['entries'][0]['limitations'])
        self.assertIn('retrieval is not source inspection', found['coverage'])
        absent = sources.query(self.root, 'search', 'unseen full text details')
        self.assertEqual(absent['status'], 'partial')
        self.assertEqual(absent['entries'], [])
        self.assertEqual(list((self.root / 'literature/uses').glob('*.json')), [])

    def test_editorial_bibliography_changes_do_not_retarget_use_or_create_correction(self):
        bib = self.root / 'references.bib'; bib.write_text('@article{oldkey, author={Old spelling}}\n')
        self.register(bibliography=dict(path=bib.name, key='oldkey'))
        self.ingest()
        passage = sources.query(self.root, 'search', 'Evidence')['entries'][0]['selector']
        (self.root / 'study.md').write_text('A bounded statement.\n')
        use_id = sources.record_use(self.root, passage, 'study.md', 'L1', 'fixture observer',
                                    'read supplied fixture', 'supports', [])
        use_path = self.root / 'literature/uses' / (use_id + '.json')
        previous = use_path.read_bytes()
        bib.write_text('@article{newkey, author={Corrected spelling}}\n')
        self.register(bibliography=dict(path=bib.name, key='newkey'))
        self.assertEqual(use_path.read_bytes(), previous)
        self.assertEqual(json.loads(previous)['passage'], passage)
        self.assertEqual(len(sources.query(self.root, 'read', passage)['entries']), 1)
        self.assertEqual(list((self.root / 'literature/corrections').glob('*.json')), [])

    def test_real_source_and_policy_changes_retry_once_and_reject_second_change(self):
        self.register(); self.ingest()
        policy = self.root / '.research/policy.json'; policy.parent.mkdir()
        def write_policy(generation):
            policy.write_text(json.dumps(dict(version=1, resources=[dict(match='paper.pdf', **{'class': 'public'}),
                                                                      dict(match='literature/**', **{'class': 'public'})],
                                             rules={'public': dict(model_egress=True, network_egress=bool(generation % 2))})))
        for changed in ('source', 'policy'):
            for changes in (1, 2):
                with self.subTest(changed=changed, changes=changes):
                    self.paper.write_bytes(b'%PDF-acceptance-original'); write_policy(0)
                    observations = []
                    original = sources.Reader.observe_private
                    def observe(reader, path, **kwargs):
                        raw = original(reader, path, **kwargs)
                        if Path(path) == self.paper:
                            observations.append(raw)
                            if len(observations) <= changes:
                                if changed == 'source':
                                    self.paper.write_bytes(b'%PDF-changed-' + str(len(observations)).encode())
                                else:
                                    write_policy(len(observations))
                        return raw
                    with patch.object(sources.Reader, 'observe_private', observe), patch.object(sources, 'collect', wraps=sources.collect) as collect:
                        report = sources.query(self.root, 'search', 'Evidence', audience='model')
                    self.assertEqual(collect.call_count, 2)
                    self.assertEqual(len(observations), 2)
                    if changes == 2:
                        self.assertEqual(report['status'], 'partial')
                        self.assertEqual(report['entries'], [])
                        self.assertIsNone(report['snapshot'])
                        self.assertIn('Inputs changed during both read attempts.', report['issues'][0])
                    else:
                        self.assertEqual(len(report['entries']), 1)
                        self.assertIsNotNone(report['snapshot'])
                        self.assertEqual(report['entries'][0]['original_state'], 'changed' if changed == 'source' else 'current')

    def test_interruption_before_or_after_rename_has_atomic_visibility_and_retry(self):
        self.register()
        original_rename = sources.os.rename
        asset = b'complete synthetic visual evidence'
        (self.root / 'assets').mkdir()
        (self.root / 'assets/figure.png').write_bytes(asset)
        for after in (False, True):
            with self.subTest(after_publication=after):
                bundle = self.bundle(producer=dict(name='fixture', version=str(after), configuration={}))
                bundle['passages'][0]['assets'] = [dict(path='assets/figure.png', sha256=hashlib.sha256(asset).hexdigest())]
                def interrupted(source, destination):
                    if after:
                        original_rename(source, destination)
                    raise OSError('simulated publication interruption')
                with patch.object(sources.os, 'rename', interrupted):
                    with self.assertRaisesRegex(OSError, 'simulated publication interruption'):
                        self.ingest(bundle)
                visible = sources.query(self.root, 'search', 'Evidence')['entries']
                matching = [p for p in visible if p['producer']['version'] == str(after)]
                self.assertEqual(len(matching), int(after))
                for entry in matching:
                    self.assertEqual((self.root / entry['assets'][0]['path']).read_bytes(), asset)
                identity = self.ingest(bundle)
                self.assertEqual(self.ingest(bundle), identity)
                matches = [p for p in sources.query(self.root, 'search', 'Evidence')['entries']
                           if p['producer']['version'] == str(after)]
                self.assertEqual(len(matches), 1)
                self.assertEqual(matches[0]['extraction_sha256'], identity)
                self.assertEqual((self.root / matches[0]['assets'][0]['path']).read_bytes(), asset)

    def test_stale_writer_lock_requires_explicit_recovery(self):
        self.register()
        lock = self.root / 'literature/.writer'; lock.mkdir()
        with self.assertRaisesRegex(contracts.ContractError, 'inspect .writer before recovery'):
            self.ingest()
        self.assertTrue(lock.is_dir())
        self.assertEqual(sources.query(self.root, 'search', 'Evidence')['entries'], [])
        lock.rmdir()  # The operator explicitly recovers the simulated stale lock.
        self.ingest()
        self.assertEqual(len(sources.query(self.root, 'search', 'Evidence')['entries']), 1)

    def test_core_cli_with_site_packages_disabled(self):
        environment = dict(os.environ, PYTHONPATH='')
        probe = subprocess.run([sys.executable, '-S', '-c',
                                "import sys,json; print(json.dumps({'no_site':sys.flags.no_site,'paths':sys.path}))"],
                               env=environment, capture_output=True, text=True, check=True)
        isolated = json.loads(probe.stdout)
        self.assertEqual(isolated['no_site'], 1)
        self.assertFalse(any('site-packages' in path or 'dist-packages' in path for path in isolated['paths']))
        (self.root / 'bundle.json').write_text(json.dumps(self.bundle()))
        def cli(*args):
            result = subprocess.run([sys.executable, '-S', str(SCRIPTS / 'research.py'), 'sources', *args,
                                     '--root', str(self.root)], env=environment, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads(result.stdout)
        cli('register', 'paper.pdf', '--source-id', 'SRC-acceptance')
        cli('ingest', 'bundle.json')
        entry = cli('search', 'Evidence')['entries'][0]
        self.assertEqual(cli('read', entry['selector'])['entries'][0]['text'], entry['text'])
        self.assertEqual(cli('check')['documents'], 1)
