"""Optional evidence-use and correction edges for the existing study view.

Only declared links connect historical passages to propositions. Corrections
identify candidates; neither bibliographic similarity nor retrieval is support.
"""
from pathlib import Path

from contracts import ContractError, digest
import sources
import sources_relations
import sources_elements
import re
import view_document

CONTEXT_LIMIT = 10


def entry(kind, identity, path, text, *, locator='record', version='', aliases=(), **details):
    return dict(kind=kind, selector=identity, label=kind.replace('_', ' ').capitalize(),
                source=path, locator=locator, version=version, text=text,
                aliases=list(aliases), related=[], details=details)


def collect(reader, root, existing, *, library=sources.LIBRARY):
    """Called only by explicitly requested explain/impact, never status."""
    root = Path(root).absolute()
    folder = sources.library_path(root, library)
    result = []
    passages = {}
    loaded = set()

    def load_passage(selector):
        source_id, _, extraction, _ = sources.split_selector(selector)
        if (source_id, extraction) not in loaded:
            loaded.add((source_id, extraction))
            items = sources.collect(reader, root, library, source_id=source_id, extraction=extraction)
            by_id = {item['id']: item for item in items}
            for item in items:
                evidence = sources.preview(item)
                context = sources_elements.context_ids(by_id, item['id'], CONTEXT_LIMIT + 1)
                node = entry('source_passage', item['selector'], item['archive_path'], evidence.get('text', ''),
                             locator='page=' + str(item['page'] + 1), version=item['extraction_sha256'],
                             aliases=[item['selector']], basis='external extracted evidence',
                             source_id=item['source_id'], document_sha256=item['document_sha256'],
                             evidence=evidence)
                node['context'] = [by_id[identity]['selector'] for identity in context[1:CONTEXT_LIMIT]]
                if len(context) > CONTEXT_LIMIT or evidence.get('truncated'):
                    node['details']['continuation'] = dict(
                        operation='sources read', target=item['selector'], library=library,
                        limit=CONTEXT_LIMIT, offset=0)
                    if evidence.get('truncated'):
                        node['details']['preview_note'] = 'Inspect the retained extraction locally for omitted content.'
                passages[item['selector']] = node
                result.append(node)
        return passages.get(selector)

    for path in reader.members_private(folder, 'uses/*.json'):
        try:
            record = sources.observe(reader, root, path)
            if record['schema_version'] != 'source-use@1' or digest(record) != path.stem:
                raise ContractError('Evidence-use identity mismatch')
            rel = path.relative_to(root).as_posix()
            doc = record['document']
            sources.use_document_path(root, doc['path'], reader=reader)
            retained = record['retained_document']
            if not sources.permitted(reader, root, [rel, doc['path'], retained['path']]):
                reader.partial('Some source uses are unavailable for this audience.')
                continue
            historical = reader.observe_private(sources.checked_path(root, retained['path']), limit=sources.MAX_RECORD)
            if sources.hash_bytes(historical) != doc['sha256'] or retained['sha256'] != doc['sha256']:
                raise ContractError('Retained document identity mismatch')
            source = view_document.Source(sources.checked_path(root, doc['path']), historical, 'source-use')
            lines = source.lines()
            match = re.fullmatch(r'L([1-9][0-9]*)', record['locator'])
            if lines is None or not match or int(match[1]) > len(lines) or lines[int(match[1])-1] != record['excerpt']:
                raise ContractError('Recorded target does not match historical document')
            cleared, _ = view_document.visible_lines(reader, source, lines)
            if cleared[int(match[1])-1] != record['excerpt']:
                reader.partial('Some historical use targets have unavailable origins.')
                continue
            passage = load_passage(record['passage'])
            if passage is None:
                reader.partial('Some source-use origins are unavailable.')
                continue
            try:
                current = reader.observe_private(sources.checked_path(root, doc['path']), limit=sources.MAX_RECORD)
                state = 'current' if sources.hash_bytes(current) == doc['sha256'] else 'changed'
            except (FileNotFoundError, NotADirectoryError):
                state = 'unavailable'
            use = entry('source_use', 'source-use:' + path.stem, rel, record['excerpt'],
                        version=path.stem, aliases=[rel], basis='reported evidence use',
                        relation=record['relation'], inspection=record['inspection'], limits=record['limits'],
                        document_state=state, document=doc, target_locator=record['locator'])
            target_id = 'source-target:' + doc['sha256'] + ':' + doc['path'] + '#' + record['locator']
            target = next((e for e in result if e['selector'] == target_id), None)
            if target is None:
                target = entry('source_target', target_id, doc['path'], record['excerpt'],
                               version=doc['sha256'], locator=record['locator'],
                               aliases=[doc['path'] + '#' + record['locator']],
                               basis='historical passage with declared evidence use', document_state=state)
                # Bind only the exact recorded occurrence, not a nearby or revised claim.
                target['related'] = [e['selector'] for e in existing if
                                     e['source'] == doc['path'] and e.get('version') == doc['sha256']
                                     and (e.get('locator') == record['locator'] or
                                          e.get('locator', '').startswith(record['locator'] + ':'))]
                result.append(target)
            passage['related'].append(use['selector'])
            use['related'].append(target_id)
            result.append(use)
            reader.expose_projection('source-use', rel, dict(record=record, document_state=state))
        except (ValueError, OSError, KeyError, UnicodeError):
            reader.partial('Some source-use evidence is invalid or unavailable.')

    for path in reader.members_private(folder, 'corrections/*.json'):
        try:
            record = sources.observe(reader, root, path)
            if record['schema_version'] != 'source-correction@1' or digest(record) != path.stem:
                raise ContractError('Correction identity mismatch')
            rel = path.relative_to(root).as_posix()
            notice = record['notice']
            if not sources.permitted(reader, root, [rel, notice['path']]):
                reader.partial('Some source corrections are unavailable for this audience.')
                continue
            # Passage-scoped corrections can refer to a passage with no recorded use.
            for selector in record['passages']:
                source_id, sha, _, _ = sources.split_selector(selector)
                if (source_id, sha) != (record['source_id'], record['affected_asset_sha256']):
                    raise ContractError('Correction scope mismatch')
                if load_passage(selector) is None:
                    raise ContractError('Correction origin unavailable')
            affected = [node for node in passages.values() if
                        node['details']['source_id'] == record['source_id'] and
                        node['details']['document_sha256'] == record['affected_asset_sha256'] and
                        (not record['passages'] or node['selector'] in record['passages'])]
            if not affected:
                reader.partial('A correction has no inspected declared uses in this query.')
                continue
            try:
                current = reader.observe_private(sources.checked_path(root, notice['path']), limit=sources.MAX_RECORD)
                state = 'current' if sources.hash_bytes(current) == notice['sha256'] else 'changed'
            except (FileNotFoundError, NotADirectoryError):
                state = 'unavailable'
            node = entry('source_correction', 'source-correction:' + path.stem, rel, record['reason'],
                         version=path.stem, aliases=[rel, notice['path']], basis='reported source correction',
                         scope='passages' if record['passages'] else 'document', uncertainty='unassessed',
                         notice_state=state, notice=notice)
            node['related'] = [p['selector'] for p in affected]
            result.append(node)
            reader.expose_projection('source-correction', rel, dict(record=record, notice_state=state))
        except (ValueError, OSError, KeyError, UnicodeError):
            reader.partial('Some source correction evidence is invalid or unavailable.')
    # Context is not an impact edge: preserve other reported support without
    # asserting that a correction affects it or that it is independent.
    uses = [node for node in result if node['kind'] == 'source_use']
    for target in (node for node in result if node['kind'] == 'source_target'):
        target['context'] = []
        for use in uses:
            if target['selector'] in use['related']:
                target['context'].append(use['selector'])
                target['context'].extend(p['selector'] for p in passages.values()
                                         if use['selector'] in p['related'])
    for item in sources_relations.collect(reader, root, library):
        result.append(entry('source_relation', item['selector'], item['record_path'], '',
                            version=item['selector'].split(':')[1], aliases=[item['selector']],
                            basis='reported document relationship', relation=item))
    return result


def note_limits(reader, selected, *, library=sources.LIBRARY):
    """Finalize continuation from the contiguous prefix actually displayed."""
    visible = {node['selector'] for node in selected}
    for node in selected:
        if node['kind'] != 'source_passage':
            continue
        details = node['details']
        order = [node['selector'], *node.get('context', [])]
        offset = 0
        for selector in order:
            if selector not in visible:
                break
            offset += 1
        if offset < len(order) or details.get('continuation'):
            details['continuation'] = dict(
                operation='sources read', target=node['selector'], library=library,
                limit=CONTEXT_LIMIT, offset=0 if details['evidence'].get('truncated') else offset)
            reader.partial('Source preview or context truncated; follow the passage continuation with the same audience.')
