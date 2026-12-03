"""Read a supplied manuscript and optional separate review without interpreting evidence.

A UTF-8 text review can bind to one manuscript with a first nonblank line
`Document-SHA256: <64 hex digits>`. The digest covers the exact manuscript
bytes. Further binding declarations make the target ambiguous.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import string
from urllib.parse import unquote, urlsplit

from research_markdown import CLAIM, claim_annotations, code_span_ends, prose_lines, uses_markdown
from validate import pointers_in, slug


HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.+?)(?:\s+#+)?\s*$")
ANCHOR = re.compile(r"\s+\{#([\w.-]+)\}\s*$")
FIELD = re.compile(r"^\s*(?:[-*]\s+)?([^:]{1,60}):(.*)$")
BINDING = re.compile(r"Document-SHA256:\s*([0-9a-f]{64})", re.I)
PAGE = re.compile(r"^\s*(?:[-*]\s+)?(?:Page|Página|p\.)\s+(\d+)\s*[:—–-]", re.I)
DESTINATION = r"(?:<([^>\n]+)>|([^\s)>]+))"
POSSIBLE_LINK = re.compile(r"\]\(\s*" + DESTINATION)
REFERENCE_LINK = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*" + DESTINATION)
# CommonMark permits a nesting limit for bare destinations (at least three levels).
# The alternatives have disjoint first characters, including escaped punctuation.
PUNCTUATION = re.escape(string.punctuation)
ESCAPED_PUNCTUATION = rf"\\[{PUNCTUATION}]"
PATH_ATOM = rf"(?:{ESCAPED_PUNCTUATION}|[^()\s<>\\]|\\(?![{PUNCTUATION}]))"
path_part = PATH_ATOM
for _ in range(8):
    path_part = rf"(?:{PATH_ATOM}|\({path_part}*\))"
LINK_TAIL = re.compile(r"\]\(\s*(?:<([^<>\n]+)>|(" + path_part + r"+))"
                       r'''(?:\s+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^)\\])*\)))?\s*\)''')
LINK_TOKEN = re.compile(rf"{ESCAPED_PUNCTUATION}|`+|\[|\]")
LABELS = {
    "question": ("research question", "question", "questão", "pergunta", "pergunta de pesquisa"),
    "claim": ("claim", "conclusion", "conclusions", "afirmação", "conclusão", "conclusões"),
    "method": ("method", "methods", "methodology", "design", "study design", "método", "métodos",
               "metodologia", "desenho", "desenho do estudo"),
    "hypothesis": ("hypothesis", "hypotheses", "hipótese", "hipóteses"),
    "uncertainty": ("uncertainty", "uncertainties", "main uncertainty", "decisive uncertainty",
                    "incerteza", "incertezas", "incerteza principal", "incerteza decisiva"),
    "next_action": ("next action", "next step", "próxima ação", "próximo passo"),
}
KINDS = {label: kind for kind, labels in LABELS.items() for label in labels}


def field_kind(label):
    if re.fullmatch(r"C\d+", label, re.I):
        return "claim"
    if re.fullmatch(r"H\d+", label, re.I):
        return "hypothesis"
    return KINDS.get(label.casefold())


class Source:
    def __init__(self, path, content, namespace):
        self.path = path
        self.name = path.name
        self.version = hashlib.sha256(content).hexdigest()
        origin = hashlib.sha256(os.fsencode(path.absolute())).hexdigest()
        self.prefix = f"{namespace}:{origin}:{self.version}"
        self.content = content

    def entry(self, kind, label, locator, *, text="", aliases=(), **details):
        return dict(kind=kind, label=label, source=self.name, version=self.version,
                    selector=f"{self.prefix}#{locator}", locator=locator,
                    aliases=list(aliases), related=[], text=text, details=details)

    def lines(self):
        if (Path(self.name).suffix.lower() == ".pdf" or self.content.startswith(b"%PDF-")
                or b"\0" in self.content):
            return None
        try:
            return self.content.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError:
            return None


def read_source(reader, path, namespace):
    try:
        if reader.permits(path):
            return Source(path, reader.read(path), namespace)
    except OSError:
        pass
    reader.partial(f"The supplied {namespace} is unavailable for this read.")
    return None


def link_path(match):
    return re.sub(ESCAPED_PUNCTUATION, lambda escape: escape[0][1], match[1] or match[2])


def origin_destinations(text):
    """Include literal examples and incomplete links when checking copied text origins."""
    for candidate in POSSIBLE_LINK.finditer(text):
        link = LINK_TAIL.match(text, candidate.start())
        yield link_path(link) if link else candidate[1] or candidate[2]


def citation_path(target):
    uri = urlsplit(target)
    if uri.scheme and uri.scheme != "file":
        return None
    return unquote(uri.path)


def inline_destinations(text):
    """Yield declared inline links, skipping escaped brackets and matched code spans."""
    if "](" not in text:
        return
    closing = code_span_ends(text)
    brackets = 0
    resume = 0
    for token in LINK_TOKEN.finditer(text):
        if token.start() < resume:
            continue
        if token[0].startswith("`"):
            resume = closing.get(token.start(), token.end())
        elif token[0] == "[":
            brackets += 1
        elif token[0] == "]" and brackets:
            brackets -= 1
            if link := LINK_TAIL.match(text, token.start()):
                yield link_path(link)
                resume = link.end()


def visible_lines(reader, source, lines):
    """Clear recognized citation origins before deriving labels, excerpts or page aliases."""
    if reader.audience != "model" or not lines:
        return lines, False
    roots = reader.policy_roots(source.path)
    definitions = {}
    boundaries = {0, len(lines)}
    headings = [i for i, line in enumerate(lines) if HEADING.match(line)]
    boundaries.update(headings or [i for i, line in enumerate(lines)
                                   if (m := FIELD.match(line)) and field_kind(m[1].strip("*_ "))])
    for index, line in enumerate(lines):
        if definition := REFERENCE_LINK.match(line):
            label = " ".join(definition[1].split()).casefold()
            definitions.setdefault(label, []).append(definition[2] or definition[3])
            boundaries.update((index, index + 1))

    ordered = sorted(boundaries)
    filtered = list(lines)
    withheld = False
    for start, end in zip(ordered, ordered[1:]):
        block = lines[start:end]
        text = "\n".join(block)
        # A standalone document supplies no native receipt or verified result origin.
        unresolved = bool(roots and CLAIM.search(text))
        # Origin checks also cover literal examples and incomplete-looking links.
        targets = []
        for target in origin_destinations(text):
            targets.append((target, [source.path.parent]))
        for label in re.findall(r"\[([^\]]+)\]", text):
            key = " ".join(label.split()).casefold()
            targets.extend((target, [source.path.parent]) for target in definitions.get(key, ()))
        targets.extend((name, roots or [source.path.parent]) for name in pointers_in(block))
        for target, bases in targets:
            try:
                path = citation_path(target)
                if path and not all(reader.permits(base / path) for base in bases):
                    unresolved = True
            except (OSError, ValueError):
                unresolved = True
        if unresolved:
            filtered[start:end] = [""] * (end - start)
            withheld = True
    if withheld:
        reader.partial("Documentary material with unresolved or restricted origins was withheld.")
    return filtered, withheld


def prose_passages(source, lines, start, end):
    for boundary in range(start, end + 1):
        if boundary < end and lines[boundary].strip():
            continue
        if start < boundary:
            locator = f"L{start + 1}"
            yield source.entry("document", f"Author — passage at {locator}", locator,
                               text="\n".join(lines[start:boundary]).strip(), basis="author-reported text")
        start = boundary + 1


def citing_passages(source, lines, start, end):
    # Keep existing paragraph selectors, even for a passage illustrating link syntax.
    # Only cited_resources turns actual inline links into dependency edges.
    return [p for p in prose_passages(source, lines, start, end) if POSSIBLE_LINK.search(p["text"])]


def document_entries(source, lines, annotations):
    """Index explicit source structure. Source prose is never a reviewer verdict."""
    blocks = []
    for index, line in enumerate(lines):
        locator = f"L{index + 1}"
        if match := HEADING.match(line):
            heading = match[1].strip()
            explicit = ANCHOR.search(heading)
            title = heading[:explicit.start()].rstrip() if explicit else heading
            blocks.append((index, title, explicit[1] if explicit else slug(title), None))
        elif match := FIELD.match(line):
            raw_field, value = match.groups()
            field = raw_field.strip("*_ ")
            kind = field_kind(field)
            if kind and not (kind == "claim" and index in annotations):
                # Markdown permits the colon inside or outside the emphasized label.
                emphasis = raw_field[:2]
                if emphasis in {"**", "__"} and not raw_field.endswith(emphasis):
                    value = value.removeprefix(emphasis)
                blocks.append((index, field, slug(field), value.strip() or None))
        for column, annotation in annotations.get(index, []):
            claim, _, result, decides = annotation.groups()
            excerpt = line[:column].rsplit("-->", 1)[-1].strip()
            if not excerpt and index and "-->" not in lines[index - 1]:
                excerpt = lines[index - 1].strip()
            yield source.entry("claim", f"Author — {claim.upper()}", f"{locator}:{column + 1}",
                               text=excerpt, aliases=[claim.upper()], basis="author annotation",
                               reported_result=result.upper(), reported_hypothesis=decides.upper() if decides else None)
    if blocks:
        yield from prose_passages(source, lines, 0, blocks[0][0])
    for position, (index, title, anchor, value) in enumerate(blocks):
        end = blocks[position + 1][0] if position + 1 < len(blocks) else len(lines)
        text = value if value is not None else "\n".join(lines[index + 1:end]).strip()
        kind = field_kind(title) or "document"
        aliases = [f"{source.name}#{anchor}", anchor]
        if re.fullmatch(r"[CH]\d+", title, re.I) and title.upper() not in aliases:
            aliases.append(title.upper())
        section = source.entry(kind, f"Author — {title}", f"L{index + 1}", text=text,
                               aliases=aliases, basis="author-reported text")
        passages = []
        if kind == "document" and re.search(r"\n\s*\n", text):
            passages = citing_passages(source, lines, index + 1, end)
            section["related"].extend(p["selector"] for p in passages)
        yield section
        yield from passages
        if value is not None:
            yield from prose_passages(source, lines, index + 1, end)


def review_binding(lines):
    """Read the single document fingerprint declared at the start of a report."""
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        return None, None
    declarations = [i for i, line in enumerate(lines) if line.strip().lower().startswith("document-sha256:")]
    match = BINDING.fullmatch(lines[first].strip())
    return first, match[1].lower() if match and declarations == [first] else None


def review_entry(reader, report, document):
    lines = report.lines() or []
    first, digest = review_binding(lines)
    if first is None:
        reader.partial("The supplied review has no usable UTF-8 text.")
        return None
    if digest == document.version:
        binding = "matched"
    elif digest:
        binding = "stale"
        reader.partial("The review identifies different document bytes.")
    else:
        binding = "unbound"
        reader.partial("The review does not identify a single verifiable document version.")
    if binding != "matched" and reader.audience == "model":
        # Quotations may originate in a different document with a different policy.
        reader.partial("Review excerpts were withheld because their document version could not be established.")
        return None
    start = first + 1 if digest else first
    cleared, _ = visible_lines(reader, report, lines[start:])
    body = "\n".join(cleared).strip()
    if not body:
        reader.partial("The review provides no assessment text.")
    pages = list(dict.fromkeys(match[1] for line in cleared if (match := PAGE.match(line))))
    aliases = [report.name]
    if binding == "matched":
        aliases.extend(f"{document.name}#page={page}" for page in pages)
    return report.entry("review", f"Reviewer report ({binding} document binding)", "report",
                        aliases=aliases, text=body, basis="external reviewer report",
                        binding=binding, scope="document", declared_document_sha256=digest,
                        reported_document_locators=[f"page {page}" for page in pages])


REVIEW_FILENAME = "RESEARCH-REVIEW.md"
STUDY_FILENAME = "RESEARCH-STUDY.md"


def citation_lines(lines):
    """Keep Markdown literals out of the citation index while retaining source positions."""
    code_markup = str.maketrans("[]<", "xxx")
    comment_markup = str.maketrans("[]", "xx")
    paragraph = False
    prepared = []
    for line in lines:
        if not paragraph and line[:4].expandtabs(4).startswith("    "):
            # A block of indented code cannot interrupt an existing prose paragraph.
            prepared.append(line.translate(code_markup))
        else:
            prepared.append(line)
            paragraph = bool(line.strip()) and not HEADING.match(line)

    text = "\n".join(prepared)
    if "<!--" not in text:
        return prepared
    closing = code_span_ends(text)
    start = resume = 0
    pieces = []
    for token in re.finditer(rf"{ESCAPED_PUNCTUATION}|`+|<!--", text):
        if token.start() < resume:
            continue
        if token[0].startswith("`"):
            resume = closing.get(token.start(), token.end())
        elif token[0] == "<!--":
            end = text.find("-->", token.end())
            resume = len(text) if end < 0 else end + 3
            pieces.append(text[start:token.start()])
            pieces.append(text[token.start():resume].translate(comment_markup))
            start = resume
    pieces.append(text[start:])
    return "".join(pieces).split("\n")


def document_excerpts(source, lines, annotations, trace_citations):
    excerpts = list(document_entries(source, lines, annotations))
    plain = all(e["details"]["basis"] == "author annotation" for e in excerpts)
    if plain and trace_citations:
        # Target each citing paragraph. An edge to the file would also reach unrelated claims.
        excerpts.extend(citing_passages(source, lines, 0, len(lines)))
    return excerpts, plain


def cited_resources(reader, source, excerpts):
    """Index local inline citations as declarations at this document version, without reading targets."""
    resources = {}
    for excerpt in excerpts:
        # A section with indexed paragraphs supplies context. Its paragraphs own the citations.
        if excerpt["related"]:
            continue
        paragraphs = re.split(r"\n[ \t]*\n", excerpt["text"])
        targets = (target for paragraph in paragraphs for target in inline_destinations(paragraph))
        for target in targets:
            try:
                dest = urlsplit(target)
                path = Path(unquote(dest.path))
                if dest.scheme or dest.netloc or not path.parts or path.is_absolute():
                    continue
                if any(part.startswith(".") for part in path.parts) or not reader.permits(source.path.parent / path):
                    continue
            except (ValueError, OSError):
                continue
            name = path.as_posix()
            if name == source.name:
                continue
            if name not in resources:
                resources[name] = source.entry("resource", name, "citation:" + name,
                                               aliases=[name], basis="local path cited in the text", cited_path=name)
            related = resources[name]["related"]
            if excerpt["selector"] not in related:
                related.append(excerpt["selector"])
    return list(resources.values())


def collect(reader, document, review=None, *, trace_citations=True):
    document = Path(document)
    source = read_source(reader, document, "document")
    if source is None:
        # A permitted review can contain quotations copied from the withheld manuscript.
        return []
    label = "Documentary study" if document.name == STUDY_FILENAME else "External manuscript"
    item = source.entry("document", label, "file", aliases=[source.name],
                        basis="supplied document bytes")
    entries = [item]
    lines = source.lines()
    withheld = False
    if lines is not None:
        cleared, withheld = visible_lines(reader, source, lines)
        annotations = {}
        for index, column, match in claim_annotations(lines, source.name):
            # Determine literal boundaries in the original, then apply policy across the whole occurrence.
            stop = index + match[0].count("\n") + 1
            if cleared[index:stop] == lines[index:stop]:
                annotations.setdefault(index, []).append((column, match))
        visible = prose_lines(lines) if uses_markdown(source.name) else lines
        lines = [line if allowed else "" for line, allowed in zip(visible, cleared)]
    if lines is None or not any(line.strip() for line in lines):
        reader.partial("Document text is unavailable; inspect the source for locators and passages.")
    else:
        excerpts, plain = document_excerpts(source, lines, annotations, trace_citations)
        if plain:
            item["text"] = "\n".join(lines).strip()
        entries.extend(excerpts)
        item["related"].extend(e["selector"] for e in excerpts)
        if trace_citations:
            prepared = citation_lines(lines)
            if prepared != lines:
                # Evidence and selectors stay bound to the original text. Only edges use
                # the projection in which editorial and example links are inactive.
                projected, _ = document_excerpts(source, prepared, annotations, True)
                original = set(item["related"])
                excerpts = [e for e in projected if e["selector"] in original]
            entries.extend(cited_resources(reader, source, excerpts))
    if review is None:
        item["details"]["review"] = "No separate review supplied."
        return entries
    if withheld:
        # A report about this manuscript can quote a withheld passage without repeating its citation.
        reader.partial("The supplied review may quote withheld manuscript material.")
        return entries
    review = Path(review)
    report = read_source(reader, review, "review")
    if report:
        if source.version == report.version:
            reader.partial("A review must be supplied as a separate document.")
        elif finding := review_entry(reader, report, source):
            entries.append(finding)
            if finding["details"]["binding"] == "matched":
                item["related"].append(finding["selector"])
                item["context"] = [finding["selector"]]
    return entries
