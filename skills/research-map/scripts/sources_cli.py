"""Explicit source-library operations; queries never extract or access a network."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from contracts import ContractError, digest, loads
import sources
import sources_relations
from view_reader import Reader


def parser():
    main = argparse.ArgumentParser(description=__doc__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--root', type=Path, default=Path('.'))
    common.add_argument('--library', default=sources.LIBRARY)
    common.add_argument('--audience', choices=['model', 'local'], default='model')
    commands = main.add_subparsers(dest='operation', required=True)
    register = commands.add_parser('register', parents=[common])
    register.add_argument('path')
    register.add_argument('--source-id')
    register.add_argument('--bibliography')
    register.add_argument('--key')
    register.add_argument('--source-uri')
    ingest = commands.add_parser('ingest', parents=[common])
    ingest.add_argument('bundle')
    extract = commands.add_parser('extract', parents=[common])
    extract.add_argument('path')
    extract.add_argument('--source-id', required=True)
    extract.add_argument('--backend', choices=['poppler'], default='poppler')
    extract.add_argument('--max-pages', type=int, default=20)
    extract.add_argument('--timeout', type=float, default=60)
    for name in ('search', 'read'):
        query = commands.add_parser(name, parents=[common])
        query.add_argument('target')
        query.add_argument('--limit', type=int, default=10)
        query.add_argument('--offset', type=int, default=0)
    check = commands.add_parser('check', parents=[common])
    check.add_argument('--limit', type=int, default=10)
    check.add_argument('--offset', type=int, default=0)
    use = commands.add_parser('use', parents=[common])
    use.add_argument('passage')
    use.add_argument('--document', required=True)
    use.add_argument('--locator', required=True)
    use.add_argument('--observer', required=True)
    use.add_argument('--method', required=True)
    use.add_argument('--relation', choices=['supports', 'contradicts', 'qualifies'], required=True)
    use.add_argument('--limit', action='append', default=[])
    correction = commands.add_parser('correct', parents=[common])
    correction.add_argument('--source-id', required=True)
    correction.add_argument('--document-sha256', required=True)
    correction.add_argument('--notice', required=True)
    correction.add_argument('--reason', required=True)
    correction.add_argument('--passage', action='append', default=[])
    relate = commands.add_parser('relate', parents=[common])
    relate.add_argument('--kind', choices=['same_work', 'version_of', 'same_study', 'shares_data'], required=True)
    for name in ('left', 'right', 'observer', 'method'):
        relate.add_argument('--' + name, required=True)
    relate.add_argument('--basis', action='append', required=True)
    relate.add_argument('--limit', action='append', default=[])
    relations = commands.add_parser('relations', parents=[common])
    relations.add_argument('target', nargs='?', default='')
    relations.add_argument('--limit', type=int, default=10)
    relations.add_argument('--offset', type=int, default=0)
    return main


def visible_result(root, record, effect, audience, *, library=sources.LIBRARY, **result):
    for _ in range(2):
        reader = Reader(audience)
        folder = sources.library_path(root, library)
        names = []
        for path in reader.members_private(folder, 'sources/*/documents/*.json'):
            candidate = sources.observe(reader, root, path)
            if (candidate.get('source_id'), candidate.get('document_sha256')) == (record['source_id'], record['document_sha256']):
                names.extend([path.relative_to(root).as_posix(), *sources.source_origins(candidate)])
        permitted = bool(names) and sources.permitted(reader, root, names)
        if permitted and result.get('extraction_sha256'):
            entries = sources.collect(reader, root, library, source_id=record['source_id'],
                                      extraction=result['extraction_sha256'])
            permitted = bool(entries)
        if reader.stable():
            if permitted:
                return dict(effect=effect, status='complete', **result)
            break
    return dict(effect=effect, status='partial', issues=['Details withheld or unstable for this audience.'])


def check(root, library, audience, *, limit=10, offset=0):
    if not 1 <= limit <= 50 or not 0 <= offset <= 1000000:
        raise ContractError('Invalid result limit or offset')
    for _ in range(2):
        reader = Reader(audience)
        folder = sources.library_path(root, library)
        groups = {}
        for path in reader.members_private(folder, 'sources/*/documents/*.json'):
            try:
                record = sources.observe(reader, root, path)
                if record['schema_version'] != 'source@1' or digest(record) != path.stem:
                    raise ContractError('Invalid source identity')
                groups.setdefault((record['source_id'], record['document_sha256']), []).append((path, record))
            except (ValueError, OSError, KeyError):
                reader.partial('Some source records are unavailable or invalid.')
        documents = []
        for (source_id, sha), group in sorted(groups.items()):
            try:
                names = [name for path, record in group for name in
                         [path.relative_to(root).as_posix(), *sources.source_origins(record)]]
                if not sources.permitted(reader, root, names):
                    reader.partial('Some source material is unavailable for this audience.')
                    continue
                locations = []
                for path, record in group:
                    sources.external_path(root, record['original_path'], library=library, reader=reader)
                    archive = reader.observe_private(sources.checked_path(root, record['archive_path']), limit=sources.MAX_ASSET)
                    if sources.hash_bytes(archive) != sha:
                        raise ContractError('Source archive changed')
                    try:
                        raw = reader.observe_private(sources.checked_path(root, record['original_path']), limit=sources.MAX_ASSET)
                        state = 'current' if sources.hash_bytes(raw) == sha else 'changed'
                    except (FileNotFoundError, NotADirectoryError):
                        state = 'unavailable'
                    location = dict(path=record['original_path'], state=state, archive_path=record['archive_path'])
                    if record.get('bibliography'):
                        location['bibliography'] = record['bibliography']
                    locations.append(location)
                item = dict(source_id=source_id, document_sha256=sha, locations=locations)
                documents.append(item)
                reader.expose_projection('source-record', source_id + ':' + sha, item)
            except (ValueError, OSError, KeyError):
                reader.partial('Some source records are unavailable or invalid.')
        packages = []
        sources.collect(reader, root, library, packages=packages)
        if reader.stable():
            return dict(status='partial' if reader.issues else 'complete', documents=len(documents),
                        extractions=len(set(packages)), entries=documents[offset:offset+limit],
                        next_offset=offset+limit if offset+limit < len(documents) else None,
                        snapshot=reader.snapshot_id(), issues=reader.issues)
    return dict(status='partial', documents=None, extractions=None, entries=[], next_offset=None, snapshot=None,
                issues=['Inputs changed during both read attempts. Repeat the query.'])


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.absolute()
    try:
        if args.operation == 'register':
            if bool(args.bibliography) != bool(args.key):
                raise ContractError('Bibliography path and key must be supplied together')
            bibliography = dict(path=args.bibliography, key=args.key) if args.key else None
            record = sources.register(root, args.path, source_id=args.source_id,
                                      bibliography=bibliography, source_uri=args.source_uri, library=args.library)
            report = visible_result(root, record, 'registered', args.audience, library=args.library,
                                    source_id=record['source_id'], document_sha256=record['document_sha256'])
        elif args.operation == 'ingest':
            path = sources.checked_path(root, args.bundle)
            raw = sources.read_bytes(path)
            bundle = loads(raw.decode())
            key = sources.ingest(root, bundle, base=path.parent,
                                 imported_from=dict(path=args.bundle, sha256=sources.hash_bytes(raw)), library=args.library)
            report = dict(effect='ingested', status='complete')
            visible = sources.query(root, 'search', '', audience=args.audience, library=args.library)
            if any(e['extraction_sha256'] == key for e in visible['entries']):
                report['extraction_sha256'] = key
        elif args.operation == 'extract':
            # Poppler is a fixed native parser: no model/network capabilities.
            # No manifest supplies executable commands. A future model adapter
            # must declare and authorize its capabilities before it is launched.
            import sources_pdf
            path = sources.external_path(root, args.path, library=args.library)
            raw = sources.read_bytes(path, sources.MAX_ASSET)
            sha = sources.hash_bytes(raw)
            parents = [r for _, r in sources.records(root, args.library)
                       if r['source_id'] == args.source_id and r['document_sha256'] == sha]
            if not parents:
                raise ContractError('Register this exact source document before extracting')
            with tempfile.TemporaryDirectory(prefix='research-extract-') as tmp:
                output = Path(tmp) / 'output'
                bundle = sources_pdf.extract(path, output, args.source_id, sha,
                                             timeout=args.timeout, max_pages=args.max_pages)
                key = sources.ingest(root, bundle, base=output, library=args.library)
            report = visible_result(root, parents[0], 'extracted', args.audience, library=args.library, extraction_sha256=key)
        elif args.operation in {'search', 'read'}:
            report = sources.query(root, args.operation, args.target, audience=args.audience,
                                   library=args.library, limit=args.limit, offset=args.offset)
        elif args.operation == 'check':
            report = check(root, args.library, args.audience, limit=args.limit, offset=args.offset)
        elif args.operation == 'relate':
            sources_relations.register(root, args.kind, args.left, args.right, args.basis,
                                       args.observer, args.method, args.limit, library=args.library)
            report = dict(effect='recorded_relation', status='complete')
        elif args.operation == 'relations':
            report = sources_relations.query(root, args.target, audience=args.audience,
                                             library=args.library, limit=args.limit, offset=args.offset)
        elif args.operation == 'use':
            key = sources.record_use(root, args.passage, args.document, args.locator,
                                     args.observer, args.method, args.relation, args.limit, library=args.library)
            report = dict(effect='recorded_use', status='complete')
        else:
            key = sources.record_correction(root, args.source_id, args.document_sha256,
                                            args.notice, args.reason, args.passage, library=args.library)
            report = dict(effect='recorded_correction', status='complete')
        print(json.dumps(report, ensure_ascii=False, allow_nan=False))
        return 0
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        # Tool output for model callers must not echo withheld source paths/text.
        message = str(exc) if args.audience == 'local' else 'Source operation failed; inspect inputs with an authorized local operator.'
        print(json.dumps(dict(status='error', error=message)))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
