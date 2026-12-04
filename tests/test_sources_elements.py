"""Complex elements retain original evidence, typed context and version boundaries."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/research-map/scripts'
sys.path.insert(0, str(SCRIPTS))
import sources
import view_sources
from view_reader import Reader
from contracts import ContractError


class SourceElementTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / 'paper.pdf').write_bytes(b'%PDF synthetic equation and table')
        self.sha = sources.register(self.root, 'paper.pdf', source_id='SRC-test')['document_sha256']
        (self.root / 'assets').mkdir()
        (self.root / 'assets/page.png').write_bytes(b'synthetic visual evidence')
        self.asset = dict(path='assets/page.png', sha256=sources.hash_bytes(b'synthetic visual evidence'))

    def text(self, name, text):
        return dict(id=name, page=0, kind='text', text=text, generated=False,
                    bbox=[0, 0, 100, 100], representation=dict(kind='extracted_text'))

    def bundle(self):
        original = dict(id='original', page=0, kind='figure', assets=[self.asset],
                        generated=False, bbox=[0, 0, 200, 200], representation=dict(kind='original_region'),
                        context_refs=[dict(role='caption', passage_id='caption')])
        equation = dict(id='eq', page=0, kind='equation', generated=True,
                        equation=dict(format='latex', value='x = y + 1'),
                        representation=dict(kind='transformation', derived_from=['original']),
                        context_refs=[dict(role='definition', passage_id='defs'),
                                      dict(role='assumption', passage_id='assumptions')])
        table = dict(id='table', page=0, kind='table', generated=True,
                     table=dict(rows=2, columns=2, cells=[
                         dict(row=0, column=0, text='Dose', role='column_header'),
                         dict(row=1, column=0, text='2', role='data', unit='mg')]),
                     representation=dict(kind='transformation', derived_from=['original']),
                     context_refs=[dict(role='header', passage_id='header'), dict(role='unit', passage_id='unit')])
        return dict(schema_version='source-extraction@2', source_id='SRC-test', document_sha256=self.sha,
                    producer=dict(name='synthetic fixture', version='1', configuration={}),
                    pages=[dict(index=0, status='processed', width=1000, height=1000)],
                    passages=[equation, table, original, self.text('defs', 'x denotes dose.'),
                              self.text('assumptions', 'Assume independent observations.'),
                              self.text('caption', 'Reported dose relation.'),
                              self.text('header', 'Dose by group'), self.text('unit', 'Milligrams')],
                    limitations=['Synthetic representation, no extractor fidelity claim.'])

    def ingest(self, bundle=None):
        try:
            key = sources.ingest(self.root, bundle or self.bundle(), base=self.root)
        except ContractError as exc:
            self.fail('The normalized complex-element contract must accept this valid package: ' + str(exc))
        return key

    def selector(self, key, passage='eq'):
        return f'source:SRC-test:{self.sha}:{key}:{passage}'

    def test_equation_recovers_definition_assumption_and_original_caption(self):
        key = self.ingest()
        report = sources.query(self.root, 'read', self.selector(key))
        self.assertEqual(report['status'], 'complete')
        self.assertEqual(report['entries'][0]['id'], 'eq')
        entries = {e['id']: e for e in report['entries']}
        self.assertEqual(set(entries), {'eq', 'defs', 'assumptions', 'original', 'caption'})
        self.assertEqual(entries['eq']['equation']['value'], 'x = y + 1')
        self.assertTrue(entries['eq']['generated'])
        self.assertFalse(entries['original']['generated'])
        self.assertEqual(entries['original']['bbox'], [0, 0, 200, 200])
        self.assertTrue(entries['original']['assets'][0]['path'].endswith('/assets/page.png'))

    def test_table_cells_headers_units_and_lexical_search(self):
        key = self.ingest()
        report = sources.query(self.root, 'read', self.selector(key, 'table'))
        self.assertEqual({e['id'] for e in report['entries']}, {'table', 'header', 'unit', 'original', 'caption'})
        self.assertEqual(report['entries'][0]['table']['cells'][1]['unit'], 'mg')
        self.assertEqual([e['id'] for e in sources.query(self.root, 'search', 'mg')['entries']], ['table'])
        self.assertEqual([e['id'] for e in sources.query(self.root, 'search', 'x = y')['entries']], ['eq'])

    def test_search_normalizes_canonical_unicode_in_both_directions(self):
        bundle = self.bundle()
        bundle['passages'] = [self.text('a', 'cafe\u0301'), self.text('b', 'CAFÉ')]
        self.ingest(bundle)
        for query in ('café', 'CAFE\u0301'):
            report = sources.query(self.root, 'search', query)
            self.assertEqual([e['id'] for e in report['entries']], ['a', 'b'])
            self.assertEqual(report['status'], 'complete')
            self.assertEqual([e['text'] for e in report['entries']], ['cafe\u0301', 'CAFÉ'])

    def test_pdf_accent_candidates_preserve_evidence_and_follow_exact_matches(self):
        bundle = self.bundle()
        bundle['producer']['name'] = 'poppler'
        bundle['passages'] = [self.text('a', '39 novas caracterı\u0301sticas'),
                              self.text('z', '39 novas características')]
        key = self.ingest(bundle)
        before = {p: p.read_bytes() for p in (self.root / 'literature').rglob('*') if p.is_file()}
        first = sources.query(self.root, 'search', '39 características', limit=1)
        self.assertEqual([e['id'] for e in first['entries']], ['z'])
        self.assertEqual(first['status'], 'complete')
        self.assertEqual(first['next_offset'], 1)
        second = sources.query(self.root, 'search', '39 características', limit=1, offset=1)
        self.assertEqual([e['id'] for e in second['entries']], ['a'])
        self.assertEqual(second['status'], 'partial')
        self.assertTrue(any('Approximate PDF accent match' in issue for issue in second['issues']))
        self.assertEqual(first['snapshot'], second['snapshot'])
        self.assertEqual(second['entries'][0]['text'], '39 novas caracterı\u0301sticas')
        self.assertEqual(second['entries'][0]['selector'], self.selector(key, 'a'))
        reverse = sources.query(self.root, 'search', 'caracterı\u0301sticas')
        self.assertEqual([e['id'] for e in reverse['entries']], ['a', 'z'])
        read = sources.query(self.root, 'read', self.selector(key, 'a'))
        self.assertEqual(read['entries'][0]['text'], bundle['passages'][0]['text'])
        self.assertEqual(before, {p: p.read_bytes() for p in (self.root / 'literature').rglob('*') if p.is_file()})

    def test_search_does_not_fold_bare_dotless_i_math_accents_or_hyphens(self):
        bundle = self.bundle()
        bundle['producer']['name'] = 'poppler'
        bundle['passages'].extend([
            self.text('turkish', 'kır sınır'), self.text('accent', 'café'),
            self.text('math', 'ı\u0301 + 𝑖 + α'), self.text('hyphen', 'co-operate'),
        ])
        bundle['passages'][0]['equation']['value'] = 'caracterı\u0301sticas'
        bundle['passages'][1]['table']['cells'][0]['text'] = 'caracterı\u0301sticas'
        self.ingest(bundle)
        for query in ('kir', 'sinir', 'cafe', 'í', 'cooperate', 'características'):
            with self.subTest(query=query):
                self.assertEqual(sources.query(self.root, 'search', query)['entries'], [])

    def test_pdf_accent_fallback_does_not_apply_to_other_producers(self):
        bundle = self.bundle()
        bundle['passages'] = [self.text('text', 'caracterı\u0301sticas')]
        self.ingest(bundle)
        self.assertEqual(sources.query(self.root, 'search', 'características')['entries'], [])

    def test_pdf_fallback_stays_in_text_with_literal_ascii_neighbors(self):
        bundle = self.bundle()
        bundle['producer']['name'] = 'poppler'
        metadata = self.text('metadata', 'unrelated')
        metadata['context'] = 'características'
        bundle['passages'] = [metadata, self.text('neighbor', 'aı\u0301é')]
        self.ingest(bundle)
        for query in ('caracterı\u0301sticas', 'aíé'):
            with self.subTest(query=query):
                self.assertEqual(sources.query(self.root, 'search', query)['entries'], [])

    def test_pdf_fallback_excludes_ocr_derived_text_and_math_compatibility(self):
        bundle = self.bundle()
        bundle['producer']['name'] = 'poppler'
        original = self.text('original', '𝑖')
        ocr = self.text('ocr', 'caracterı\u0301sticas')
        ocr['representation']['kind'] = 'ocr'
        derived = self.text('derived', 'caracterı\u0301sticas')
        derived['generated'] = True
        derived['representation'] = dict(kind='manual_correction', derived_from=['original'])
        bundle['passages'] = [original, ocr, derived]
        self.ingest(bundle)
        self.assertEqual(sources.query(self.root, 'search', 'características')['entries'], [])
        self.assertNotIn('original', [e['id'] for e in sources.query(self.root, 'search', 'i')['entries']])

    def test_derived_representations_require_traceable_explicit_generation(self):
        self.ingest()
        for kind in ('transformation', 'generated_description', 'translation', 'manual_correction'):
            with self.subTest(kind=kind):
                bundle = self.bundle()
                bundle['passages'][0]['representation']['kind'] = kind
                self.ingest(bundle)
                bundle['passages'][0]['generated'] = False
                with self.assertRaises(ContractError):
                    sources.ingest(self.root, bundle, base=self.root)
                bundle['passages'][0]['generated'] = True
                bundle['passages'][0]['representation']['derived_from'] = []
                with self.assertRaises(ContractError):
                    sources.ingest(self.root, bundle, base=self.root)

    def test_bad_references_and_provenance_cycles_rejected_without_publication(self):
        self.ingest()
        before = list((self.root / 'literature').rglob('record.json'))
        for target in ('missing', 'eq', 'source:SRC-other:' + '0' * 64):
            bundle = self.bundle()
            bundle['passages'][0]['context_refs'][0]['passage_id'] = target
            with self.assertRaises(ContractError):
                sources.ingest(self.root, bundle, base=self.root)
        bundle = self.bundle()
        bundle['passages'][2]['generated'] = True
        bundle['passages'][2]['representation'] = dict(kind='transformation', derived_from=['eq'])
        with self.assertRaises(ContractError):
            sources.ingest(self.root, bundle, base=self.root)
        self.assertEqual(list((self.root / 'literature').rglob('record.json')), before)

    def test_table_bounds_spans_overlap_and_wrong_element_kind_rejected(self):
        self.ingest()
        for change in ({'row': 2}, {'column_span': 3}, {'row_span': 0}):
            bundle = self.bundle()
            bundle['passages'][1]['table']['cells'][1].update(change)
            with self.assertRaises(ContractError):
                sources.ingest(self.root, bundle, base=self.root)
        bundle = self.bundle()
        bundle['passages'][1]['table']['cells'].append(copy.deepcopy(bundle['passages'][1]['table']['cells'][0]))
        with self.assertRaises(ContractError):
            sources.ingest(self.root, bundle, base=self.root)
        bundle = self.bundle()
        bundle['passages'][1]['kind'] = 'text'
        with self.assertRaises(ContractError):
            sources.ingest(self.root, bundle, base=self.root)

    def test_context_cycles_terminate_with_explicit_continuation(self):
        bundle = self.bundle()
        bundle['passages'][3]['context_refs'] = [dict(role='neighbor', passage_id='eq')]
        key = self.ingest(bundle)
        entries = []
        offset = 0
        while offset is not None:
            report = sources.query(self.root, 'read', self.selector(key), limit=1, offset=offset)
            self.assertEqual(len(report['entries']), 1)
            entries.extend(e['id'] for e in report['entries'])
            offset = report['next_offset']
            self.assertLessEqual(len(entries), 5)
        self.assertEqual(len(entries), 5)
        self.assertEqual(len(set(entries)), 5)

    def test_reextraction_preserves_old_context_and_legacy_bundle(self):
        old = self.ingest()
        bundle = self.bundle()
        bundle['passages'][3]['text'] = 'x denotes something revised.'
        new = self.ingest(bundle)
        self.assertNotEqual(old, new)
        report = sources.query(self.root, 'read', self.selector(old))
        self.assertIn('x denotes dose.', [e.get('text') for e in report['entries']])
        self.assertTrue(all(e['extraction_sha256'] == old for e in report['entries']))
        legacy = self.bundle()
        legacy['schema_version'] = 'source-extraction@1'
        legacy['passages'] = [self.text('legacy', 'Legacy evidence')]
        del legacy['passages'][0]['representation']
        legacy_key = self.ingest(legacy)
        self.assertEqual(len(sources.query(self.root, 'read', self.selector(legacy_key, 'legacy'))['entries']), 1)

    def test_private_context_asset_withholds_entire_package_and_snapshot(self):
        key = self.ingest()
        asset = next((self.root / 'literature').rglob('page.png'))
        policy = self.root / '.research/policy.json'
        policy.parent.mkdir()
        policy.write_text(json.dumps(dict(version=1, resources=[
            dict(match=asset.relative_to(self.root).as_posix(), **{'class': 'restricted'}),
            dict(match='paper.pdf', **{'class': 'public'}),
            dict(match='literature/**', **{'class': 'public'})],
            rules={'restricted': dict(model_egress=False, network_egress=False),
                   'public': dict(model_egress=True, network_egress=False)})))
        first = sources.query(self.root, 'read', self.selector(key))
        self.assertEqual(first['entries'], [])
        self.assertEqual(first['status'], 'partial')
        asset.write_bytes(b'changed private context')
        second = sources.query(self.root, 'read', self.selector(key))
        self.assertEqual(first['snapshot'], second['snapshot'])
        self.assertNotIn(self.sha, json.dumps(second))

    def test_view_context_is_navigation_not_scientific_impact(self):
        key = self.ingest()
        (self.root / 'study.md').write_text('Bounded proposition.\n')
        sources.record_use(self.root, self.selector(key), 'study.md', 'L1', 'fixture', 'read', 'supports', [])
        nodes = view_sources.collect(Reader('model'), self.root, [])
        equation = next(e for e in nodes if e['selector'] == self.selector(key))
        self.assertEqual(set(equation['context']), {self.selector(key, p) for p in ('defs', 'assumptions', 'original', 'caption')})
        original = next(e for e in nodes if e['selector'] == self.selector(key, 'original'))
        self.assertEqual(original['related'], [])

    def test_large_structured_preview_is_explicitly_partial_and_bounded(self):
        bundle = self.bundle()
        bundle['passages'][0]['equation']['value'] = 'x' * 100000
        key = self.ingest(bundle)
        report = sources.query(self.root, 'read', self.selector(key))
        self.assertEqual(report['status'], 'partial')
        self.assertTrue(report['entries'][0]['truncated'])
        self.assertLess(len(json.dumps(report)), 70000)
        self.assertEqual(sources.read_bytes(next((self.root / 'literature').rglob('record.json'))),
                         sources.canonical(bundle))
