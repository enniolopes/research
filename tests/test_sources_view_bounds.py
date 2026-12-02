"""The study-view CLI must preserve bounded source previews and continuation."""
import json
import subprocess
import sys
import unittest
import test_sources_elements as fixtures


class SourceViewBoundsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SourceElementTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def explain(self, bundle):
        x = self.fixture
        key = x.ingest(bundle)
        selector = x.selector(key)
        import sources
        (x.root / 'RESEARCH-STUDY.md').write_text('## Conclusion\nBounded statement.\n')
        sources.record_use(x.root, selector, 'RESEARCH-STUDY.md', 'L2', 'fixture', 'read', 'supports', [])
        result = subprocess.run([sys.executable, '-B', str(fixtures.SCRIPTS / 'research.py'),
                                 'view', 'explain', selector, '--root', str(x.root), '--sources', 'literature',
                                 '--format', 'json'], capture_output=True, text=True, check=True)
        return json.loads(result.stdout), selector, len(result.stdout.encode())

    def test_large_equation_is_partial_through_view_cli(self):
        bundle = self.fixture.bundle()
        bundle['passages'][0]['equation']['value'] = 'x' * 100000
        report, selector, size = self.explain(bundle)
        self.assertEqual(report['status'], 'partial')
        node = next(e for e in report['entries'] if e['selector'] == selector)
        self.assertTrue(node['details']['evidence']['truncated'])
        self.assertLess(size, 70000)
        self.assertEqual(node['details']['continuation']['target'], selector)

    def test_context_chain_is_bounded_with_working_continuation(self):
        bundle = self.fixture.bundle()
        bundle['passages'][0]['context_refs'] = [dict(role='neighbor', passage_id='n0')]
        for i in range(250):
            passage = self.fixture.text('n' + str(i), 'Small context text.')
            if i < 249:
                passage['context_refs'] = [dict(role='neighbor', passage_id='n' + str(i + 1))]
            bundle['passages'].append(passage)
        report, selector, size = self.explain(bundle)
        self.assertEqual(report['status'], 'partial')
        nodes = [e for e in report['entries'] if e['kind'] == 'source_passage']
        self.assertLessEqual(len(nodes), 10)
        self.assertLess(size, 70000)
        first = next(e for e in nodes if e['selector'] == selector)
        continuation = first['details']['continuation']
        self.assertEqual(continuation['operation'], 'sources read')
        self.assertEqual(continuation['target'], selector)
        import sources
        following = sources.query(self.fixture.root, 'read', continuation['target'],
                                  limit=continuation['limit'], offset=continuation['offset'])
        self.assertTrue(following['entries'])
        self.assertTrue(set(e['selector'] for e in following['entries']).isdisjoint(e['selector'] for e in nodes))
        self.assertTrue(all(len(e.get('context', [])) <= 9 for e in nodes))

    def chain(self, count=25):
        bundle = self.fixture.bundle()
        bundle['passages'][0]['context_refs'] = [dict(role='neighbor', passage_id='n0')]
        for i in range(count):
            passage = self.fixture.text('n' + str(i), 'Context text.')
            if i + 1 < count:
                passage['context_refs'] = [dict(role='neighbor', passage_id='n' + str(i + 1))]
            bundle['passages'].append(passage)
        return bundle

    def impact(self, selector):
        result = subprocess.run([sys.executable, '-B', str(fixtures.SCRIPTS / 'research.py'),
                                 'view', 'impact', selector, '--root', str(self.fixture.root),
                                 '--sources', 'literature', '--format', 'json'],
                                capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def continue_read(self, node):
        import sources
        continuation = node['details'].get('continuation')
        self.assertIsNotNone(continuation, 'Unseen context requires a continuation')
        entries = []
        offset = continuation['offset']
        while offset is not None:
            report = sources.query(self.fixture.root, 'read', continuation['target'],
                                   library=continuation['library'],
                                   limit=continuation['limit'], offset=offset)
            entries.extend(report['entries'])
            offset = report['next_offset']
        return entries

    def test_impact_continuation_does_not_skip_unseen_first_page(self):
        _, selector, _ = self.explain(self.chain())
        report = self.impact(selector)
        passages = [e for e in report['entries'] if e['kind'] == 'source_passage']
        self.assertEqual([e['details']['evidence']['id'] for e in passages], ['eq'])
        remaining = self.continue_read(passages[0])
        self.assertEqual(remaining[0]['id'], 'n0')
        self.assertEqual({e['id'] for e in remaining},
                         {'n' + str(i) for i in range(25)} | {'original', 'caption'})

    def test_secondary_explain_continuation_has_no_gap(self):
        report, _, _ = self.explain(self.chain())
        passage = next(e for e in report['entries']
                       if e.get('details', {}).get('evidence', {}).get('id') == 'n6')
        remaining = self.continue_read(passage)
        self.assertEqual([e['id'] for e in remaining], ['n' + str(i) for i in range(7, 25)])

    def test_short_unexpanded_impact_context_also_has_continuation(self):
        _, selector, _ = self.explain(self.fixture.bundle())
        report = self.impact(selector)
        passage = next(e for e in report['entries'] if e['selector'] == selector)
        remaining = self.continue_read(passage)
        self.assertEqual({e['id'] for e in remaining}, {'defs', 'assumptions', 'original', 'caption'})
        self.assertEqual(report['status'], 'partial')
