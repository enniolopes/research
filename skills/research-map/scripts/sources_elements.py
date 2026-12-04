"""Typed element validation and bounded navigation within one retained extraction."""
from collections import deque
import re
import unicodedata

from contracts import ContractError

DERIVED = {'transformation', 'generated_description', 'translation', 'manual_correction'}


def validate(passages):
    """Validate declared structure, not semantic fidelity or scientific adequacy."""
    by_id = {p['id']: p for p in passages}
    dependencies = {}
    for passage in passages:
        identity = passage['id']
        representation = passage['representation']
        derived = representation.get('derived_from', [])
        references = [r['passage_id'] for r in passage.get('context_refs', [])]
        if any(ref == identity or ref not in by_id for ref in references + derived):
            raise ContractError('Element references must resolve to other passages in this extraction')
        if len(derived) != len(set(derived)):
            raise ContractError('Duplicate derivation input')
        kind = representation['kind']
        if kind in DERIVED:
            if not passage['generated'] or not derived:
                raise ContractError('Derived representations require generation flag and retained inputs')
        elif passage['generated'] or derived:
            raise ContractError('Original representations cannot claim generated or derived content')
        elif 'bbox' not in passage:
            raise ContractError('Original representations require a page region')
        elif kind == 'original_region' and not passage.get('assets'):
            raise ContractError('Original region requires a retained visual asset')
        elif kind in {'extracted_text', 'ocr'} and not passage.get('text'):
            raise ContractError('Text extraction requires text')
        for field in ('equation', 'table'):
            if field in passage and (passage['kind'] != field or kind not in DERIVED):
                raise ContractError('Structured element requires matching kind and explicit transformation provenance')
        if 'table' in passage:
            validate_table(passage['table'])
        dependencies[identity] = set(derived)
    # Iterative topological elimination avoids recursion depth on long derivations.
    children = {identity: [] for identity in by_id}
    for identity, parents in dependencies.items():
        for parent in parents:
            children[parent].append(identity)
    ready = deque(identity for identity, parents in dependencies.items() if not parents)
    visited = 0
    while ready:
        identity = ready.popleft()
        visited += 1
        for child in children[identity]:
            dependencies[child].remove(identity)
            if not dependencies[child]:
                ready.append(child)
    if visited != len(passages):
        raise ContractError('Derived representations must not contain provenance cycles')


def validate_table(table):
    rectangles = []
    for cell in table['cells']:
        row, column = cell['row'], cell['column']
        end_row, end_column = row + cell.get('row_span', 1), column + cell.get('column_span', 1)
        if end_row > table['rows'] or end_column > table['columns']:
            raise ContractError('Table cell outside declared dimensions')
        rectangles.append((row, end_row, column, end_column))
    # Sparse tables do not allocate a grid proportional to declared dimensions.
    # deferred: quadratic overlap scan; replace if measured large-table cost matters.
    active = []
    for rectangle in sorted(rectangles):
        row, end_row, column, end_column = rectangle
        active = [other for other in active if other[1] > row]
        if any(column < other[3] and other[2] < end_column for other in active):
            raise ContractError('Table cells overlap')
        active.append(rectangle)


def context_entries(entries, target):
    """Breadth-first, target-first context; local IDs never cross extraction versions."""
    first = next((e for e in entries if e['selector'] == target), None)
    if first is None:
        return []
    same = {e['id']: e for e in entries if
            (e['source_id'], e['document_sha256'], e['extraction_sha256']) ==
            (first['source_id'], first['document_sha256'], first['extraction_sha256'])}
    return [same[identity] for identity in context_ids(same, first['id'])]


def context_ids(by_id, first, limit=None):
    """Reuse a package index; stop traversal when a caller's preview is filled."""
    result, seen, pending = [], {first}, deque([first])
    while pending and (limit is None or len(result) < limit):
        identity = pending.popleft()
        item = by_id[identity]
        result.append(identity)
        references = [ref['passage_id'] for ref in item.get('context_refs', [])]
        references.extend(item.get('representation', {}).get('derived_from', []))
        for reference in references:
            if reference not in seen:
                seen.add(reference)
                pending.append(reference)
    return result


def search_key(text):
    """Canonical, case-insensitive retrieval only; never rewrite evidence."""
    return unicodedata.normalize('NFC', unicodedata.normalize('NFC', text).casefold())


def _pdf_accent_key(text):
    # Poppler can emit dotless i + acute for an accented i inside Latin prose.
    # This is a retrieval hypothesis, not a Unicode equivalence or text repair.
    return search_key(re.sub(r'(?<=[a-z])ı\u0301(?=[a-z])', 'i\u0301', search_key(text)))


def searchable(entry):
    values = [str(entry.get(key, '')) for key in ('text', 'context', 'section', 'source_id')]
    values.append(entry.get('equation', {}).get('value', ''))
    for cell in entry.get('table', {}).get('cells', []):
        values.extend([cell['text'], cell.get('unit', '')])
    return search_key(' '.join(values))


def search_entries(entries, target):
    """Return canonical matches first, plus explicitly identified PDF candidates."""
    terms = search_key(target).split()
    alternate_terms = _pdf_accent_key(target).split()
    exact, approximate = [], []
    for entry in entries:
        text = searchable(entry)
        if all(term in text for term in terms):
            exact.append(entry)
        elif (entry.get('kind') == 'text'
              and entry.get('producer', {}).get('name') == 'poppler'
              and entry.get('representation', {}).get('kind') == 'extracted_text'):
            alternate = _pdf_accent_key(entry.get('text', ''))
            if all(term in text or alternate_term in alternate
                   for term, alternate_term in zip(terms, alternate_terms)):
                approximate.append(entry)
    return (sorted(exact, key=lambda e: e['selector']) + sorted(approximate, key=lambda e: e['selector']),
            {entry['selector'] for entry in approximate})
