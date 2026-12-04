"""Bounded development corpus diagnostic; never scientific admission.

Freeze: python3 tools/run_source_corpus.py freeze CORPUS NEW_ATTEMPT
Run:    python3 tools/run_source_corpus.py run ATTEMPT
Frozen attempts are single-use; retain failed and interrupted attempts.
"""
from pathlib import Path
import argparse
import concurrent.futures
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]
RUNTIME = REPO / 'skills/research-map/scripts'
sys.path.insert(0, str(RUNTIME))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')

def library_status(exit_code, check, total, processed, max_pages):
    if (exit_code != 0 or check.get('documents') != 1 or check.get('extractions') != 1
            or not all(type(n) is int and n > 0 for n in (total, processed, max_pages))
            or processed != min(total, max_pages)):
        return 'operational_failure'
    if processed == total and check.get('status') == 'complete' and check.get('issues') == []:
        return 'complete'
    if (processed < total and check.get('status') == 'partial'
            and check.get('issues') == ['Some source pages were not processed.']):
        return 'expected_partial'
    return 'operational_failure'


def all_entries(fetch):
    """Follow the runtime cursor, refusing to merge different snapshots."""
    offset, snapshot, entries = 0, None, []
    while True:
        page = fetch(offset)
        current = page.get('snapshot')
        if not current or (snapshot is not None and snapshot != current):
            raise ValueError('Missing or changed pagination snapshot')
        snapshot = current
        entries.extend(page['entries'])
        following = page['next_offset']
        if following is None:
            return entries
        if type(following) is not int or not offset < following <= 1000000:
            raise ValueError('Invalid pagination cursor')
        offset = following


def command(argv, directory, label, timeout=110):
    start = time.monotonic()
    with (directory / (label + '.stdout')).open('w') as out, (directory / (label + '.stderr')).open('w') as err:
        try:
            code = subprocess.run(argv, stdout=out, stderr=err, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
        except OSError as exc:
            err.write(str(exc))
            code = 'unavailable'
    return dict(exit=code, seconds=round(time.monotonic() - start, 3), argv=list(map(str, argv)))


def unchanged(path, expected):
    try:
        return sha(path) == expected
    except OSError:
        return False


def probe_token(text):
    # A regex fragment can stop before a combining accent: that fragment is not
    # canonically equivalent to the word indexed by Unicode-normalized search.
    return next((word for word in text.split() if re.search(r'[A-Za-z]{6,}', word)), None)


def worker(doc, root, max_pages):
    original = Path(doc['path'])
    folder = root / doc['id']
    folder.mkdir()
    project = folder / 'project'
    local = project / 'inputs/document.pdf'
    result = dict(id=doc['id'], sha256=doc['sha256'], input_bytes=doc['bytes'],
                  commands={}, checks={}, status='operational_failure', fidelity='not_assessed')
    cli = [sys.executable, str(RUNTIME / 'research.py'), 'sources']

    def call(args, label):
        execution = command(cli + args[:1] + ['--root', str(project), '--audience', 'local']
                            + args[1:], folder, label)
        result['commands'][label] = execution
        try:
            value = json.loads((folder / (label + '.stdout')).read_text())
        except (ValueError, OSError):
            value = {}
        return execution, value

    try:
        local.parent.mkdir(parents=True)
        shutil.copyfile(original, local)
        if original.suffix.lower() != '.pdf':
            raise ValueError('Unsupported non-PDF input')
        execution, _ = call(['register', 'inputs/document.pdf', '--source-id', doc['id']], 'register')
        if execution['exit'] != 0:
            raise ValueError('registration failed')
        execution, out = call(['extract', 'inputs/document.pdf', '--source-id', doc['id'],
                               '--max-pages', str(max_pages), '--timeout', '90'], 'extract')
        if execution['exit'] != 0:
            raise ValueError('extraction failed: ' + str(out.get('error')))
        record_path, = (project / 'literature/sources' / doc['id'] / 'extractions').glob('*/record.json')
        import sources
        import contracts
        bundle = json.loads(record_path.read_text())
        sources.validate_record(bundle)
        total = len(bundle['pages'])
        processed = sum(page['status'] == 'processed' for page in bundle['pages'])
        assets = [asset for passage in bundle['passages'] for asset in passage.get('assets', [])]
        result.update(record_path=str(record_path), pages=total, processed=processed,
                      limitations=bundle['limitations'], assets=len(assets),
                      text_characters=sum(len(p.get('text', '')) for p in bundle['passages']))
        result['checks'].update(
            schema=True, identity=contracts.digest(bundle) == record_path.parent.name,
            assets=all(unchanged(record_path.parent / asset['path'], asset['sha256']) for asset in assets),
            coverage=processed == min(total, max_pages) and all(
                page['status'] == 'unprocessed' for page in bundle['pages'][max_pages:]))
        execution, check = call(['check'], 'check')
        status = library_status(execution['exit'], check, total, processed, max_pages)
        result.update(check_status=check.get('status'), check_output=check)
        result['checks']['library'] = status != 'operational_failure'
        passage = next((p for p in bundle['passages']
                        if probe_token(p.get('text', ''))), None)
        if passage:
            token = probe_token(passage['text'])

            def fetch(offset):
                execution, found = call(['search', '--limit', '50', '--offset', str(offset), '--', token],
                                        f'search-{offset}')
                if execution['exit'] != 0:
                    raise ValueError('search failed')
                return found

            found = all_entries(fetch)
            selector = sources.selector(bundle, record_path.parent.name, passage)
            result['checks']['search'] = any(entry.get('selector') == selector for entry in found)
            execution, found = call(['read', selector], 'read')
            result['checks']['read'] = execution['exit'] == 0 and any(
                entry.get('selector') == selector for entry in found.get('entries', []))
        else:
            result['query_not_tested'] = 'No qualifying extracted token; retrieval not assessed'
        comparison = folder / 'mutool.txt'
        result['mutool'] = command(['mutool', 'draw', '-F', 'txt', '-o', str(comparison),
                                    str(local), f'1-{min(total, max_pages)}'], folder, 'mutool', 90)
        result['mutool_bytes'] = comparison.stat().st_size if comparison.exists() else None
        result['status'] = status if all(result['checks'].values()) else 'operational_failure'
    except Exception as exc:
        result.update(status='operational_failure', error=f'{type(exc).__name__}: {exc}')
    result['checks']['original_unchanged'] = unchanged(original, doc['sha256'])
    result['checks']['copy_unchanged'] = unchanged(local, doc['sha256'])
    if not all(result['checks'].values()):
        result['status'] = 'operational_failure'
    save(folder / 'result.json', result)
    return result


def fingerprints():
    return {str(p.relative_to(REPO)): sha(p)
            for p in [Path(__file__).resolve(), *sorted(RUNTIME.glob('*.py'))]}


def freeze(corpus, output, max_pages=20):
    """Create a new attempt without reading extraction results or overwriting files."""
    corpus, output = corpus.resolve(), output.resolve()
    if max_pages < 1 or output == corpus or corpus in output.parents:
        raise ValueError('Require a positive page cap and output outside the corpus')
    files = sorted(p for p in corpus.iterdir() if p.is_file())
    if not files:
        raise ValueError('Empty corpus')
    manifest = [dict(id=f'SRC-CORPUS-{i:03d}', path=str(p), bytes=p.stat().st_size,
                     sha256=sha(p)) for i, p in enumerate(files, 1)]
    protocol = dict(
        kind='development diagnostic; not reserved S5 or scientific admission',
        frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        candidate_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
        code_hashes=fingerprints(), corpus=str(corpus), max_pages=max_pages, workers=2, timeout_seconds=90,
        selection='all regular files; first min(max_pages,total) pages; non-PDF fails explicitly',
        previous_exposure='development corpus; previously exposed or exposure unknown; never reserved',
        classification=['complete', 'expected_partial', 'operational_failure'],
        partial_rule='Only the page-budget remainder; all other mechanical checks must pass',
        fidelity='not_assessed; requires separate original-based answer keys and review',
        failure_policy='one attempt per file; preserve errors and interrupted attempts; no selective rerun',
        pagination='follow next_offset to exhaustion within one snapshot',
        admission_thresholds='none; descriptive development diagnostic',
        platform=platform.platform(), python=sys.version, network=False)
    output.mkdir(parents=True, exist_ok=False)
    save(output / 'manifest.json', manifest)
    save(output / 'protocol.json', protocol)
    save(output / 'freeze.json', {name: sha(output / name) for name in ('manifest.json', 'protocol.json')})
    return protocol


def run(output):
    output = output.resolve()
    frozen = json.loads((output / 'freeze.json').read_text())
    if set(frozen) != {'manifest.json', 'protocol.json'} or any(
            sha(output / name) != value for name, value in frozen.items()):
        raise ValueError('Frozen inputs changed; create a new attempt')
    protocol = json.loads((output / 'protocol.json').read_text())
    manifest = json.loads((output / 'manifest.json').read_text())
    if fingerprints() != protocol['code_hashes']:
        raise ValueError('Candidate changed; freeze a new attempt')
    if not membership_unchanged(protocol, manifest):
        raise ValueError('Corpus membership changed; freeze a new attempt')
    if any(not unchanged(Path(doc['path']), doc['sha256']) for doc in manifest):
        raise ValueError('Corpus changed; freeze a new attempt')
    # Exclusive creation prevents a second execution, including after interruption.
    with (output / 'started.json').open('x') as handle:
        json.dump({'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, handle)
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=protocol['workers']) as pool:
        for result in pool.map(lambda doc: worker(doc, output, protocol['max_pages']), manifest):
            results.append(result)
            save(output / 'progress.json', results)
            print(result['id'], result['status'], flush=True)
    report = dict(kind=protocol['kind'], scheduled=len(manifest), results=results,
                  counts={status: sum(r['status'] == status for r in results)
                          for status in protocol['classification']},
                  fidelity='not_assessed',
                  code_unchanged=fingerprints() == protocol['code_hashes'],
                  membership_unchanged=membership_unchanged(protocol, manifest),
                  originals_unchanged=all(unchanged(Path(d['path']), d['sha256']) for d in manifest))
    save(output / 'report.json', report)
    return report


def membership_unchanged(protocol, manifest):
    try:
        current = {str(p) for p in Path(protocol['corpus']).iterdir() if p.is_file()}
        return current == {doc['path'] for doc in manifest}
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    prepare = commands.add_parser('freeze')
    prepare.add_argument('corpus', type=Path)
    prepare.add_argument('output', type=Path)
    prepare.add_argument('--max-pages', type=int, default=20)
    execute = commands.add_parser('run')
    execute.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        if args.operation == 'freeze':
            freeze(args.corpus, args.output, args.max_pages)
            print('Frozen; extraction not run:', args.output)
        else:
            report = run(args.output)
            print(json.dumps({k: v for k, v in report.items() if k != 'results'}))
            return int(bool(report['counts']['operational_failure'])
                       or not report['code_unchanged'] or not report['originals_unchanged']
                       or not report['membership_unchanged'])
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f'{exc}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
