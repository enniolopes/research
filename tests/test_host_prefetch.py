"""External acquisition must respect the public model-facing view boundary."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ADAPTER = Path(__file__).resolve().parents[1] / 'tools/prefetch_study_view.py'
spec = importlib.util.spec_from_file_location('host_prefetch', ADAPTER)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


def report(operation='status', identity='same'):
    return {'schema_version': 'research-view@1', 'operation': operation,
            'status': 'complete', 'snapshot': {'id': identity, 'revision': None, 'input': 'study'},
            'entries': [{'selector': 'native:unchanged', 'text': 'Full evidence'}], 'issues': []}


class HostPrefetchTests(unittest.TestCase):
    def test_full_reports_and_command_order_preserved(self):
        reports = [report(op) for op in ('status', 'explain', 'impact', 'status')]
        with patch.object(adapter.subprocess, 'run', side_effect=[subprocess.CompletedProcess([], 0, json.dumps(r), '') for r in reports]) as invoke:
            bundle = adapter.acquire(root=Path('/study'), explain=['j1'], impact=['s1'])
        self.assertEqual(bundle['status'], 'complete')
        self.assertEqual(bundle['reports'], reports[:-1])
        self.assertEqual(bundle['host_cli_calls'], 4)
        for call in invoke.call_args_list:
            argv = call.args[0]
            self.assertIn('--audience', argv)
            self.assertEqual(argv[argv.index('--audience') + 1], 'model')
            self.assertEqual(argv[argv.index('--format') + 1], 'json')

    def test_incomplete_drift_errors_discard_all_earlier_reports(self):
        bads = [report('status', 'changed'), {**report(), 'status': 'partial'},
                {**report(), 'snapshot': {'id': None}}, {**report(), 'operation': 'impact'}]
        replies = [subprocess.CompletedProcess([], 0, json.dumps(r), '') for r in bads]
        replies += [subprocess.CompletedProcess([], 2, 'SECRET /private/source', 'SECRET'),
                    subprocess.CompletedProcess([], 0, 'invalid SECRET', '')]
        for last in replies:
            with self.subTest(last=last), patch.object(adapter.subprocess, 'run', side_effect=[subprocess.CompletedProcess([], 0, json.dumps(report()), ''), last]):
                result = adapter.acquire(root=Path('/private/source'))
                self.assertEqual(result['status'], 'partial')
                self.assertEqual(result['reports'], [])
                self.assertNotIn('SECRET', json.dumps(result))
                self.assertNotIn('/private/source', json.dumps(result))

    def test_shared_timeout_and_size_limit(self):
        ticks = iter([0, 0, 3, 3, 3, 6])
        with patch.object(adapter.time, 'monotonic', side_effect=lambda: next(ticks)), patch.object(adapter.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(report()), '')) as invoke:
            result = adapter.acquire(root=Path('/study'), timeout=5)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual([c.kwargs['timeout'] for c in invoke.call_args_list], [5, 2])
        with patch.object(adapter.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(report()), '')) as invoke:
            result = adapter.acquire(root=Path('/study'), max_bytes=200)
        self.assertEqual(result['reports'], [])
        self.assertEqual(invoke.call_count, 1)
        for value in (0, -1, float('inf'), float('nan')):
            with self.assertRaises(ValueError):
                adapter.acquire(root=Path('/study'), timeout=value)

    def test_deadline_includes_final_serialization(self):
        clock = [0]
        original = adapter.serialize
        def serialize_then_expire(bundle):
            text = original(bundle)
            if bundle['status'] == 'complete' and bundle['host_cli_calls'] == 2:
                clock[0] = 10
            return text
        with patch.object(adapter.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(adapter, 'serialize', side_effect=serialize_then_expire), patch.object(adapter.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(report()), '')):
            result = adapter.acquire(root=Path('/study'), timeout=5)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['reports'], [])

    def test_too_small_error_envelope_rejected_before_dispatch(self):
        with patch.object(adapter.subprocess, 'run') as invoke:
            with self.assertRaises(ValueError):
                adapter.acquire(root=Path('/study'), max_bytes=1)
        invoke.assert_not_called()

    def test_real_cli_policy_denial_and_restricted_canary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = root / 'RESEARCH-STUDY.md'
            document.write_text('## C1\nCANARY_PRIVATE [hidden](hidden.txt).\n## C2\nPublic reading.\n')
            (root / '.research').mkdir()
            policy = root / '.research/policy.json'
            for allowed in (False, True):
                policy.write_text(json.dumps({'version': 1, 'resources': [{'match': document.name, 'class': 'public'}], 'rules': {'public': {'model_egress': allowed, 'network_egress': False}}}))
                result = adapter.acquire(document=document)
                self.assertEqual(result['status'], 'partial')
                self.assertEqual(result['reports'], [])
                self.assertNotIn('CANARY_PRIVATE', json.dumps(result))
                self.assertNotIn('hidden.txt', json.dumps(result))
            document.write_text('## C1\nCANARY_PUBLIC permitted reading.\n')
            permitted = adapter.acquire(document=document)
            self.assertEqual(permitted['status'], 'complete')
            self.assertIn('CANARY_PUBLIC', json.dumps(permitted))

    def test_real_cli_local_selectors_unresolved_and_source_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'; clone = root / 'clone'
            source.mkdir(); document = source / 'RESEARCH-STUDY.md'
            document.write_text('## Conclusion {#j1}\nRecorded evidence supports this conclusion.\n')
            shutil.copytree(source, clone)
            copied = clone / document.name
            original = adapter.acquire(document=document)
            first = adapter.acquire(document=copied)
            self.assertEqual(first['status'], 'complete')
            old = original['reports'][0]['entries'][0]
            rejected = adapter.acquire(document=copied, explain=[old['selector']])
            self.assertEqual(rejected['status'], 'partial')
            self.assertEqual(rejected['reports'], [])
            match, = [entry for entry in first['reports'][0]['entries']
                      if all(entry[key] == old[key] for key in ('source', 'locator', 'version'))]
            selector = match['selector']
            self.assertNotEqual(selector, old['selector'])
            explained = adapter.acquire(document=copied, explain=[selector])
            self.assertEqual(explained['status'], 'complete')
            self.assertEqual(explained['reports'][1]['target'], selector)
            missing = adapter.acquire(document=copied, explain=['nonexistent-target'])
            self.assertEqual(missing['reports'], [])
            real_run = subprocess.run
            calls = []
            def mutate(*args, **kwargs):
                response = real_run(*args, **kwargs)
                calls.append(response)
                if len(calls) == 1:
                    copied.write_text(copied.read_text() + '\nChanged source.\n')
                return response
            with patch.object(adapter.subprocess, 'run', side_effect=mutate):
                changed = adapter.acquire(document=copied)
            self.assertEqual(changed['reports'], [])
            self.assertEqual(changed['status'], 'partial')
            self.assertEqual(sorted(p.name for p in clone.iterdir()), [document.name])


if __name__ == '__main__':
    unittest.main()
