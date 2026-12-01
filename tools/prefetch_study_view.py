#!/usr/bin/env python3
"""Experimental host acquisition through the public model-facing view CLI.

No raw study reads, model calls, or study writes. Matching observable snapshot
identities are a best-effort consistency check, not an atomic transaction.
Different query coverage can conservatively reject an otherwise unchanged study.
The byte bound limits the serialized bundle forwarded, not subprocess memory;
host CLI call counts do not enforce a model's token or tool budgets.
"""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import time

CLI = Path(__file__).resolve().parents[1] / 'skills/research-map/scripts/research.py'


def serialize(bundle):
    return json.dumps(bundle, ensure_ascii=False, separators=(',', ':'))


def acquire(*, root=None, document=None, explain=(), impact=(), timeout=30.0,
            max_bytes=1_000_000):
    """Return complete native reports, or a generic partial bundle with none.

    Order: status, explanations in supplied order, impacts in supplied order,
    closing status (identity check only; not duplicated in reports). All
    subprocesses and report transformations share one deadline. No retries.
    """
    if (root is None) == (document is None):
        raise ValueError('Supply exactly one root or document')
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('timeout must be positive and finite')
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError('max_bytes must be a positive integer')
    queries = [('status', None)] + [('explain', t) for t in explain] + [('impact', t) for t in impact] + [('status', None)]
    if any(not isinstance(t, str) or not t or t.startswith('-') for op, t in queries if op != 'status'):
        raise ValueError('Targets must be nonempty strings without a leading dash')
    bundle = {'schema_version': 'research-host-prefetch@1', 'status': 'partial',
              'host_cli_calls': 0, 'reports': []}
    largest_failure = {**bundle, 'host_cli_calls': len(queries)}
    if len(serialize(largest_failure).encode('utf-8')) > max_bytes:
        raise ValueError('max_bytes cannot contain the failure envelope')
    deadline = time.monotonic() + timeout
    identity = None
    try:
        for index, (operation, target) in enumerate(queries):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ValueError('deadline')
            command = [sys.executable, '-B', str(CLI), 'view', operation]
            if target is not None:
                command.append(target)
            command.extend(['--root' if root is not None else '--document', str(root if root is not None else document), '--audience', 'model', '--format', 'json'])
            bundle['host_cli_calls'] += 1
            response = subprocess.run(command, capture_output=True, text=True, timeout=remaining)
            if time.monotonic() >= deadline or response.returncode != 0:
                raise ValueError('execution')
            report = json.loads(response.stdout)
            if not isinstance(report, dict) or report.get('schema_version') != 'research-view@1' or report.get('operation') != operation or report.get('status') != 'complete':
                raise ValueError('incomplete')
            snapshot = report.get('snapshot')
            if not isinstance(snapshot, dict) or not isinstance(snapshot.get('id'), str) or not snapshot['id'] or snapshot.get('input') not in ('study', 'document') or 'revision' not in snapshot:
                raise ValueError('identity')
            observed = (snapshot['id'], snapshot['revision'], snapshot['input'])
            if identity is not None and observed != identity:
                raise ValueError('drift')
            identity = observed
            if index < len(queries) - 1:
                bundle['reports'].append(report)
            bundle['status'] = 'complete'
            if len(serialize(bundle).encode('utf-8')) > max_bytes:
                raise ValueError('size')
            if time.monotonic() >= deadline:
                raise ValueError('deadline')
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        # Do not forward earlier reports, exception messages, stderr or paths.
        bundle['status'] = 'partial'
        bundle['reports'] = []
    return bundle


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--root', type=Path)
    source.add_argument('--document', type=Path)
    parser.add_argument('--explain', action='append', default=[])
    parser.add_argument('--impact', action='append', default=[])
    parser.add_argument('--timeout', type=float, default=30.0)
    parser.add_argument('--max-bytes', type=int, default=1_000_000)
    args = parser.parse_args(argv)
    try:
        bundle = acquire(**vars(args))
    except ValueError:
        parser.error('Invalid acquisition limits or targets')
    print(serialize(bundle))
    return 0 if bundle['status'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
