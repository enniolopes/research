"""Local source identities and immutable extraction packages (stdlib only).

No record here establishes reading, scientific adequacy or supervised adoption.
The library is optional and has no database or background refresh.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
from fnmatch import fnmatchcase
import os
from pathlib import Path
import re
import shutil
import tempfile
from uuid import uuid4

import contracts
from contracts import ContractError, canonical, digest, loads
from resources import safe_path
from view_reader import Reader

MAX_RECORD = 16 * 1024 * 1024
MAX_ASSET = 64 * 1024 * 1024
LIBRARY = 'literature'


def hash_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_path(root, name):
    if not isinstance(name, str) or not name.strip() or name in {'.', './'}:
        raise ContractError('Expected a study-relative file path')
    return safe_path(Path(root).absolute(), name)


def read_bytes(path, limit=MAX_RECORD):
    if not path.is_file() or path.is_symlink():
        raise ContractError('Expected a regular file')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ContractError('Input exceeds byte limit')
    return raw


def library_path(root, library=LIBRARY):
    path = checked_path(root, library)
    if any(p.startswith('.') for p in Path(library).parts):
        raise ContractError('Library must use a visible project directory')
    return path


def external_path(root, name, *, library=LIBRARY, reader=None):
    """Do not turn native outcome/control artifacts into external literature."""
    path = checked_path(root, name)
    name = path.relative_to(root).as_posix()
    if '.research' in path.relative_to(root).parts or name in {'RESEARCH.map', 'analysis-plan.md'}:
        raise ContractError('Native study state is not an external source')
    if path.is_relative_to(library_path(root, library)) or (reader or Reader('local')).source_library_root(path) is not None:
        raise ContractError('Library derivatives cannot be registered as external origins')
    map_path = checked_path(root, 'RESEARCH.map')
    try:
        map_bytes = (reader.observe_private(map_path, limit=MAX_RECORD) if reader else read_bytes(map_path))
    except (FileNotFoundError, NotADirectoryError):
        map_bytes = None
    except ContractError:
        if map_path.exists():
            raise
        map_bytes = None
    if map_bytes is not None:
        from validate import parse_layout
        layout = parse_layout(map_bytes.decode().splitlines())
        for field in ('aggregates', 'notebooks', 'documents', 'protocol', 'decisions'):
            for raw in layout.get(field, []):
                raw = Path(raw).as_posix()
                # A glob's fixed parent is conservatively treated as native scope.
                prefix = re.split(r'[?*\[]', raw, maxsplit=1)[0].rstrip('/')
                if fnmatchcase(name, raw) or (prefix and (name == prefix or name.startswith(prefix + '/'))):
                    raise ContractError('Native study resources cannot be registered as external literature')
    return path


@contextmanager
def writer(root, library=LIBRARY):
    folder = library_path(root, library)
    folder.mkdir(parents=True, exist_ok=True)
    lock = folder / '.writer'
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ContractError('Library writer active or interrupted; inspect .writer before recovery') from exc
    try:
        publish(checked_path(root, (folder / '.source-library').relative_to(root).as_posix()), b'research-source-library@1\n')
        yield folder
    finally:
        lock.rmdir()


def publish(path, raw):
    """Publish complete bytes without overwriting an existing identity."""
    if path.exists():
        if read_bytes(path, max(MAX_ASSET, len(raw))) != raw:
            raise ContractError('Conflicting immutable source artifact')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(tmp, path)
    finally:
        os.unlink(tmp)


def validate_record(record):
    contracts.validate(record)
    if record['schema_version'] not in {'source-extraction@1', 'source-extraction@2'}:
        return
    pages = record['pages']
    if [p['index'] for p in pages] != list(range(len(pages))):
        raise ContractError('Pages must be contiguous and zero-based')
    ids = set()
    for page in pages:
        if page['status'] == 'processed' and (page['width'] <= 0 or page['height'] <= 0):
            raise ContractError('Processed page needs measured dimensions')
    for passage in record['passages']:
        if passage['id'] in ids or passage['page'] >= len(pages):
            raise ContractError('Duplicate passage or unavailable page')
        ids.add(passage['id'])
        if not (passage.get('text') or passage.get('assets') or passage.get('equation') or passage.get('table')):
            raise ContractError('Passage requires text or visual evidence')
        bbox = passage.get('bbox')
        page = pages[passage['page']]
        if bbox is not None and (len(bbox) != 4 or not (
                0 <= bbox[0] < bbox[2] <= page['width'] and
                0 <= bbox[1] < bbox[3] <= page['height'])):
            raise ContractError('Bounding box outside page in millipoints')

    if record['schema_version'] == 'source-extraction@2':
        import sources_elements
        sources_elements.validate(record['passages'])


def records(root, library=LIBRARY):
    folder = library_path(root, library)
    result = []
    for path in sorted(folder.glob('sources/*/documents/*.json')):
        checked_path(root, path.relative_to(root).as_posix())
        record = loads(read_bytes(path).decode())
        validate_record(record)
        if record['schema_version'] != 'source@1' or digest(record) != path.stem:
            raise ContractError('Source record identity mismatch')
        result.append((path, record))
    return result


def register(root, name, *, source_id=None, bibliography=None, source_uri=None, library=LIBRARY):
    root = Path(root).absolute()
    original = external_path(root, name, library=library)
    raw = read_bytes(original, MAX_ASSET)
    sha = hash_bytes(raw)
    if bibliography:
        read_bytes(checked_path(root, bibliography['path']))
    with writer(root, library) as folder:
        existing = records(root, library)
        if source_id is None:
            matches = {r['source_id'] for _, r in existing if r['document_sha256'] == sha}
            if len(matches) > 1:
                raise ContractError('Document has several sources; select a source identity')
            source_id = next(iter(matches), 'SRC-' + str(uuid4()))
        archive = folder / 'originals' / (sha + original.suffix.lower())
        record = dict(schema_version='source@1', source_id=source_id, document_sha256=sha,
                      original_path=name, archive_path=archive.relative_to(root).as_posix())
        if bibliography:
            record['bibliography'] = bibliography
        if source_uri:
            record['source_uri'] = source_uri
        validate_record(record)
        if read_bytes(original, MAX_ASSET) != raw:
            raise ContractError('Original changed while registering')
        publish(checked_path(root, record['archive_path']), raw)
        path = folder / 'sources' / source_id / 'documents' / (digest(record) + '.json')
        checked_path(root, path.relative_to(root).as_posix())
        publish(path, canonical(record))
    return record


def ingest(root, bundle, *, base, imported_from=None, library=LIBRARY):
    root, base = Path(root).absolute(), Path(base).absolute()
    record = loads(canonical(bundle).decode())
    if not isinstance(record, dict) or record.get('schema_version') not in {'source-extraction@1', 'source-extraction@2'}:
        raise ContractError('Expected source-extraction@1 or source-extraction@2')
    if imported_from:
        external_path(root, imported_from['path'], library=library)
        record['imported_from'] = imported_from
    validate_record(record)
    assets = {}
    for passage in record['passages']:
        for asset in passage.get('assets', []):
            if not asset['path'].startswith('assets/'):
                raise ContractError('Extraction assets must be below assets/')
            path = checked_path(base, asset['path'])
            raw = read_bytes(path, MAX_ASSET)
            if hash_bytes(raw) != asset['sha256']:
                raise ContractError('Extraction asset hash mismatch')
            if asset['path'] in assets and assets[asset['path']] != raw:
                raise ContractError('Conflicting extraction assets')
            assets[asset['path']] = raw
    if sum(len(raw) for raw in assets.values()) > MAX_ASSET:
        raise ContractError('Extraction assets exceed byte limit')
    with writer(root, library) as folder:
        matches = [r for _, r in records(root, library) if
                   (r['source_id'], r['document_sha256']) ==
                   (record['source_id'], record['document_sha256'])]
        if not matches:
            raise ContractError('Register the source document before ingesting')
        for source in matches:
            if hash_bytes(read_bytes(checked_path(root, source['archive_path']), MAX_ASSET)) != record['document_sha256']:
                raise ContractError('Archived source hash mismatch')
        key = digest(record)
        dest = folder / 'sources' / record['source_id'] / 'extractions' / key
        checked_path(root, dest.relative_to(root).as_posix())
        if dest.exists():
            if read_bytes(dest / 'record.json') != canonical(record):
                raise ContractError('Conflicting extraction identity')
            for name, raw in assets.items():
                if read_bytes(checked_path(dest, name), MAX_ASSET) != raw:
                    raise ContractError('Stored extraction asset changed')
            return key
        dest.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix='.pending-', dir=dest.parent))
        try:
            for name, raw in assets.items():
                publish(checked_path(staging, name), raw)
            publish(staging / 'record.json', canonical(record))
            os.rename(staging, dest)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        return key


def selector(record, extraction, passage):
    return ':'.join(('source', record['source_id'], record['document_sha256'], extraction, passage['id']))


def split_selector(value):
    match = re.fullmatch(r'source:(SRC-[A-Za-z0-9_-]+):([0-9a-f]{64}):([0-9a-f]{64}):([A-Za-z0-9_-]+)', value)
    if not match:
        raise ContractError('Invalid passage selector')
    return match.groups()


def observe(reader, root, path):
    """Private observation; publication happens only after checking all origins."""
    checked_path(root, path.relative_to(root).as_posix())
    raw = reader.observe_private(path, limit=MAX_ASSET)
    if len(raw) > MAX_RECORD:
        raise ContractError('Source record exceeds byte limit')
    data = loads(raw.decode())
    validate_record(data)
    return data


def permitted(reader, root, paths):
    try:
        return all(reader.permits_source_projection(checked_path(root, name)) for name in paths)
    except (ContractError, ValueError):
        return False


def source_origins(record):
    return [record['original_path'], record['archive_path']] + (
        [record['bibliography']['path']] if record.get('bibliography') else [])


def collect(reader, root, library=LIBRARY, *, source_id=None, extraction=None, packages=None, publish_projection=True):
    """Read library evidence; raw source contents never go through claim parsers."""
    root = Path(root).absolute()
    folder = library_path(root, library)
    if source_id and not re.fullmatch(r'SRC-[A-Za-z0-9_-]+', source_id):
        raise ContractError('Invalid source identity')
    if extraction and not re.fullmatch(r'[0-9a-f]{64}', extraction):
        raise ContractError('Invalid extraction identity')
    # deferred: scan cost grows with retained bytes; add an index only after measured query latency warrants it.
    sources = {}
    for path in reader.members_private(folder, f'sources/{source_id or "*"}/documents/*.json'):
        try:
            record = observe(reader, root, path)
            if record['schema_version'] != 'source@1' or digest(record) != path.stem:
                raise ContractError('Source identity mismatch')
            key = record['source_id'], record['document_sha256']
            sources.setdefault(key, []).append((path, record))
        except (OSError, ValueError, KeyError):
            reader.partial('Some source records are unavailable or invalid.')
    entries = []
    for path in reader.members_private(folder, f'sources/{source_id or "*"}/extractions/{extraction or "*"}/record.json'):
        try:
            record = observe(reader, root, path)
            key = record['source_id'], record['document_sha256']
            parents = sources.get(key, [])
            if record['schema_version'] not in {'source-extraction@1', 'source-extraction@2'} or digest(record) != path.parent.name or not parents:
                raise ContractError('Extraction identity or origin unavailable')
            origins = [path.relative_to(root).as_posix()]
            for source_path, source in parents:
                origins.extend([source_path.relative_to(root).as_posix(), *source_origins(source)])
                external_path(root, source['original_path'], library=library, reader=reader)
            if record.get('imported_from'):
                external_path(root, record['imported_from']['path'], library=library, reader=reader)
                origins.append(record['imported_from']['path'])
            for passage in record['passages']:
                origins.extend((path.parent / a['path']).relative_to(root).as_posix()
                               for a in passage.get('assets', []))
            if not permitted(reader, root, origins):
                reader.partial('Some source material is unavailable for this audience.')
                continue
            states = []
            for _, source in parents:
                archive = reader.observe_private(checked_path(root, source['archive_path']), limit=MAX_ASSET)
                if hash_bytes(archive) != source['document_sha256']:
                    raise ContractError('Source archive changed')
                try:
                    original = reader.observe_private(checked_path(root, source['original_path']), limit=MAX_ASSET)
                    states.append('current' if hash_bytes(original) == source['document_sha256'] else 'changed')
                except (FileNotFoundError, NotADirectoryError):
                    states.append('unavailable')
            selected_parent = next((i for i, state in enumerate(states) if state == 'current'), 0)
            original_state = states[selected_parent]
            primary = parents[selected_parent][1]
            if any(p['status'] != 'processed' for p in record['pages']):
                reader.partial('Some source pages were not processed.')
            package_entries = []
            for passage in record['passages']:
                assets = []
                for asset in passage.get('assets', []):
                    full = checked_path(path.parent, asset['path'])
                    raw = reader.observe_private(full, limit=MAX_ASSET)
                    if hash_bytes(raw) != asset['sha256']:
                        raise ContractError('Visual evidence changed')
                    assets.append(dict(asset, path=full.relative_to(root).as_posix()))
                entry = dict(passage, selector=selector(record, path.parent.name, passage),
                             source_id=key[0], document_sha256=key[1], extraction_sha256=path.parent.name,
                             original_state=original_state, original_path=primary['original_path'],
                             archive_path=primary['archive_path'],
                             producer=record['producer'], limitations=record['limitations'],
                             page_status=record['pages'][passage['page']]['status'], assets=assets)
                if 'label' in record['pages'][passage['page']]:
                    entry['page_label'] = record['pages'][passage['page']]['label']
                if record['schema_version'] == 'source-extraction@2':
                    entry['record_path'] = path.relative_to(root).as_posix()
                package_entries.append(entry)
            entries.extend(package_entries)
            if packages is not None:
                packages.append(path.parent.name)
            if publish_projection:
                reader.expose_projection('source-extraction', path.relative_to(root).as_posix(),
                                         {'extraction': digest(record), 'original_state': original_state})
        except (OSError, ValueError, KeyError, UnicodeError):
            reader.partial('Some source evidence is unavailable or invalid.')
    return entries


def query(root, operation, target='', *, audience='model', library=LIBRARY, limit=10, offset=0):
    if not 1 <= limit <= 50 or not 0 <= offset <= 1000000:
        raise ContractError('Invalid result limit or offset')
    root = Path(root).absolute()
    for _ in range(2):
        reader = Reader(audience)
        approximate = set()
        source_id = extraction = None
        if operation == 'read':
            source_id, _, extraction, _ = split_selector(target)
        entries = collect(reader, root, library, source_id=source_id, extraction=extraction)
        if operation == 'read':
            import sources_elements
            entries = sources_elements.context_entries(entries, target)
        elif operation == 'search':
            import sources_elements
            entries, approximate = sources_elements.search_entries(entries, target)
        else:
            raise ContractError('Unsupported source query')
        if reader.stable():
            break
    else:
        return dict(schema_version='source-view@1', status='partial', entries=[], snapshot=None,
                    next_offset=None, issues=['Inputs changed during both read attempts. Repeat the query.'])
    selected = [preview(entry) for entry in entries[offset:offset + limit]]
    for entry in selected:
        if entry['selector'] in approximate:
            reader.partial('Approximate PDF accent match: ' + entry['selector']
                           + '; inspect the unchanged extracted text and original page.')
    if any(entry.get('truncated') for entry in selected):
        reader.partial('Source preview truncated; inspect the retained extraction locally.')
    return dict(schema_version='source-view@1', status='partial' if reader.issues else 'complete' if entries else 'not_found',
                entries=selected, snapshot=reader.snapshot_id(),
                next_offset=offset + limit if offset + limit < len(entries) else None,
                issues=reader.issues,
                coverage='Declared library extractions only; retrieval is not source inspection or scientific support.')


def preview(entry):
    """Bound a source evidence preview for both direct queries and study views."""
    if len(canonical(entry)) > 65536:
        result = {key: entry[key] for key in ('id', 'selector', 'source_id', 'document_sha256',
                  'extraction_sha256', 'record_path', 'page', 'kind', 'generated') if key in entry}
        result['truncated'] = True
        return result
    result = dict(entry)
    for field in ('text', 'context'):
        if len(result.get(field, '')) > 12000:
            result[field] = result[field][:12000]
            result['truncated'] = True
    return result


def use_document_path(root, document, *, reader=None):
    """Scientific targets belong to study artifacts, not library derivatives.

    Apply at admission and projection: a historical record must not bypass the
    origin checks required to read a library artifact through its source view.
    """
    path = checked_path(root, document)
    if (reader or Reader('local')).source_library_root(path) is not None:
        raise ContractError('A library derivative cannot be an evidence-use target')
    return path


def record_use(root, passage, document, locator, observer, method, relation, limits, *, library=LIBRARY):
    root = Path(root).absolute()
    found = query(root, 'read', passage, audience='local', library=library)
    if not found['entries']:
        raise ContractError('Passage evidence unavailable')
    path = use_document_path(root, document)
    raw = read_bytes(path)
    lines = raw.decode('utf-8').splitlines()
    match = re.fullmatch(r'L([1-9][0-9]*)', locator)
    if not match or int(match[1]) > len(lines) or not lines[int(match[1]) - 1].strip():
        raise ContractError('Use needs an existing, nonempty document line locator')
    retained = dict(path=(library_path(root, library) / 'use-documents' / (hash_bytes(raw) + '.txt')).relative_to(root).as_posix(),
                    sha256=hash_bytes(raw))
    record = dict(schema_version='source-use@1', passage=passage, retained_document=retained,
                  document=dict(path=document, sha256=hash_bytes(raw)), locator=locator,
                  excerpt=lines[int(match[1]) - 1], relation=relation,
                  inspection=dict(observer=observer, method=method, basis='reported'), limits=limits)
    validate_record(record)
    with writer(root, library) as folder:
        if read_bytes(path) != raw:
            raise ContractError('Document changed while recording use')
        publish(checked_path(root, retained['path']), raw)
        publish(checked_path(root, (folder / 'uses' / (digest(record) + '.json')).relative_to(root).as_posix()), canonical(record))
    return digest(record)


def record_correction(root, source_id, sha, notice, reason, passages, *, library=LIBRARY):
    root = Path(root).absolute()
    if not any(r['source_id'] == source_id and r['document_sha256'] == sha for _, r in records(root, library)):
        raise ContractError('Affected historical source is not registered')
    for passage in passages:
        identity, asset, _, _ = split_selector(passage)
        if (identity, asset) != (source_id, sha) or not query(root, 'read', passage, audience='local', library=library)['entries']:
            raise ContractError('Correction passage does not belong to affected document')
    raw = read_bytes(checked_path(root, notice))
    record = dict(schema_version='source-correction@1', source_id=source_id,
                  affected_asset_sha256=sha, notice=dict(path=notice, sha256=hash_bytes(raw)),
                  reason=reason, passages=sorted(set(passages)))
    validate_record(record)
    with writer(root, library) as folder:
        if read_bytes(checked_path(root, notice)) != raw:
            raise ContractError('Correction notice changed while recording')
        publish(checked_path(root, (folder / 'corrections' / (digest(record) + '.json')).relative_to(root).as_posix()), canonical(record))
    return digest(record)
