"""Reported document relationships; never scientific support or inferred merging."""
from pathlib import Path
import re

from contracts import ContractError, canonical, digest
from view_reader import Reader
import sources


def endpoint(value):
    match = re.fullmatch(r'(SRC-[A-Za-z0-9_-]+)@([0-9a-f]{64})', value)
    if not match:
        raise ContractError('Expected SRC-identity@document-sha256')
    return dict(source_id=match[1], document_sha256=match[2])


def observe_endpoint(reader, root, value, library):
    """Resolve all aliases privately before exposing any relation fingerprint."""
    folder = sources.library_path(root, library)
    parents = []
    for path in reader.members_private(folder, f'sources/{value["source_id"]}/documents/*.json'):
        record = sources.observe(reader, root, path)
        if record['schema_version'] != 'source@1' or digest(record) != path.stem:
            raise ContractError('Invalid endpoint registration')
        if (record['source_id'], record['document_sha256']) == (value['source_id'], value['document_sha256']):
            parents.append((path, record))
    if not parents:
        raise ContractError('Unregistered relation endpoint')
    names = [name for path, record in parents for name in
             [path.relative_to(root).as_posix(), *sources.source_origins(record)]]
    if not sources.permitted(reader, root, names):
        raise ContractError('Endpoint unavailable for this audience')
    states = []
    for _, record in parents:
        path = sources.external_path(root, record['original_path'], library=library, reader=reader)
        archive = reader.observe_private(sources.checked_path(root, record['archive_path']), limit=sources.MAX_ASSET)
        if sources.hash_bytes(archive) != value['document_sha256']:
            raise ContractError('Endpoint archive changed')
        try:
            raw = reader.observe_private(path, limit=sources.MAX_ASSET)
            state = 'current' if sources.hash_bytes(raw) == value['document_sha256'] else 'changed'
        except (FileNotFoundError, NotADirectoryError):
            state = 'unavailable'
        states.append(dict(path=record['original_path'], state=state))
    return states


def validate(record):
    sources.validate_record(record)
    if record['schema_version'] != 'source-relation@1' or record['left'] == record['right']:
        raise ContractError('A relation requires distinct document endpoints')
    for selector in record['basis']:
        sources.split_selector(selector)
    if record['basis'] != sorted(set(record['basis'])):
        raise ContractError('Relation basis must be unique and ordered')
    if record['kind'] != 'version_of' and (record['left']['source_id'], record['left']['document_sha256']) > (record['right']['source_id'], record['right']['document_sha256']):
        raise ContractError('Symmetric relation endpoints must be canonical')


def resolve(reader, root, record, library):
    states = [observe_endpoint(reader, root, record[side], library) for side in ('left', 'right')]
    basis = []
    for selector in record['basis']:
        source_id, _, extraction, _ = sources.split_selector(selector)
        # A partly authorized relation must not publish intermediate fingerprints.
        items = sources.collect(reader, root, library, source_id=source_id, extraction=extraction,
                                publish_projection=False)
        passage = next((item for item in items if item['selector'] == selector), None)
        if passage is None:
            raise ContractError('Relation basis unavailable')
        basis.append(dict(selector=selector, original_state=passage['original_state'],
                          page_status=passage['page_status'], limitations=passage['limitations']))
    return dict(endpoint_states=states, basis_states=basis)


def register(root, kind, left, right, basis, observer, method, limits=(), *, library=sources.LIBRARY):
    root = Path(root).absolute()
    left, right = endpoint(left), endpoint(right)
    if kind != 'version_of' and (left['source_id'], left['document_sha256']) > (right['source_id'], right['document_sha256']):
        left, right = right, left
    record = dict(schema_version='source-relation@1', kind=kind, left=left, right=right,
                  basis=sorted(set(basis)), inspection=dict(observer=observer, method=method, basis='reported'),
                  limits=list(limits))
    validate(record)
    with sources.writer(root, library) as folder:
        for _ in range(2):
            reader = Reader('local')
            resolve(reader, root, record, library)
            if reader.stable():
                break
        else:
            raise ContractError('Relation inputs changed during both attempts')
        path = folder / 'relations' / (digest(record) + '.json')
        sources.publish(sources.checked_path(root, path.relative_to(root).as_posix()), canonical(record))
    return digest(record)


def collect(reader, root, library=sources.LIBRARY, target=''):
    root = Path(root).absolute()
    if target and not re.fullmatch(r'SRC-[A-Za-z0-9_-]+', target):
        raise ContractError('Invalid relation source filter')
    entries = []
    for path in reader.members_private(sources.library_path(root, library), 'relations/*.json'):
        try:
            record = sources.observe(reader, root, path)
            validate(record)
            if digest(record) != path.stem:
                raise ContractError('Relation identity mismatch')
            if target and target not in {record['left']['source_id'], record['right']['source_id']}:
                continue
            relative = path.relative_to(root).as_posix()
            if not sources.permitted(reader, root, [relative]):
                raise ContractError('Relation unavailable for this audience')
            state = resolve(reader, root, record, library)
            entry = dict(record, selector='source-relation:' + path.stem, record_path=relative, **state)
            entries.append(entry)
            reader.expose_projection('source-relation', relative, entry)
        except (OSError, ValueError, KeyError, UnicodeError):
            reader.partial('Some source relations are unavailable or invalid.')
    return sorted(entries, key=lambda item: item['selector'])


def query(root, target='', *, audience='model', library=sources.LIBRARY, limit=10, offset=0):
    if not 1 <= limit <= 50 or not 0 <= offset <= 1000000:
        raise ContractError('Invalid result limit or offset')
    for _ in range(2):
        reader = Reader(audience)
        entries = collect(reader, root, library, target)
        if reader.stable():
            return dict(status='partial' if reader.issues else 'complete' if entries else 'not_found',
                        entries=entries[offset:offset+limit], snapshot=reader.snapshot_id(), issues=reader.issues,
                        next_offset=offset+limit if offset+limit < len(entries) else None,
                        coverage='Reported relations only; no inferred identity, independence or scientific support.')
    return dict(status='partial', entries=[], snapshot=None, next_offset=None,
                issues=['Inputs changed during both read attempts. Repeat the query.'])
