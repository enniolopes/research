"""Read Markdown prose while preserving source line numbers."""
from bisect import bisect_right
from pathlib import Path
import re
import string


CLAIM = re.compile(r"<!--\s*claim:(C\d+)\s+(?:inference:(I\d+)\s+)?result:(R\d+)(?:\s+decides:(H\d+))?\s*-->", re.I)


def prose_lines(lines, *, hide_comments=False):
    """Mask fenced examples, and optionally hide HTML comments in plan prose."""
    fence = ""
    fence_depth = fence_indent = 0
    in_comment = False
    for line in lines:
        quote = re.match(r"^(?: {0,3}>[ \t]?)*", line)[0]
        depth = quote.count(">")
        body = line[len(quote):]
        if fence and (depth < fence_depth or (body.strip() and not body.startswith(" " * fence_indent))):
            fence = ""
        if fence:
            body = body[fence_indent:]
        else:
            # A fence may be the first block of a list item.
            item = re.match(r"^ {0,3}(?:[-+*]|[0-9]{1,9}[.)]) {1,4}(?=[`~])", body)
            fence_indent = item.end() if item else 0
            body = body[fence_indent:]
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", body)
        if marker and not in_comment:
            if fence and depth == fence_depth and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
                yield ""
                continue
            if not fence and (marker[1][0] == "~" or "`" not in marker[2]):
                fence = marker[1]
                fence_depth = depth
        if fence:
            yield ""
            continue
        if hide_comments:
            pieces = []
            while line:
                before, delimiter, line = line.partition("-->" if in_comment else "<!--")
                if not in_comment:
                    pieces.append(before)
                if delimiter:
                    in_comment = not in_comment
                    pieces.append(" ")
            line = "".join(pieces)
        yield line


def code_span_ends(text):
    # A code span closes at the next run of the same width within its paragraph.
    next_run = {}
    closing = {}
    for run in reversed(list(re.finditer(r"`+|\n[ \t]*\n", text))):
        if run[0].startswith("\n"):
            next_run.clear()
            continue
        width = len(run[0])
        closing[run.start()] = next_run.get(width, run.end())
        next_run[width] = run.end()
    return closing


COMMENT_TOKEN = re.compile(rf"\\[{re.escape(string.punctuation)}]|`+|<!--")


def prose_comments(text):
    """Find active claim comments. Matched code spans and other comments own their contents."""
    closing = code_span_ends(text)
    resume = 0
    for token in COMMENT_TOKEN.finditer(text):
        if token.start() < resume:
            continue
        if token[0].startswith("`"):
            resume = closing.get(token.start(), token.end())
        elif token[0] == "<!--":
            if match := CLAIM.match(text, token.start()):
                yield match
                resume = match.end()
            else:
                end = text.find("-->", token.end())
                resume = len(text) if end < 0 else end + 3


def uses_markdown(name):
    return Path(name).suffix.lower() not in {".txt", ".tex"}


def claim_annotations(lines, name):
    """Yield zero-based source line, column and legacy-compatible annotation groups."""
    markdown = uses_markdown(name)

    def read(start, stop):
        block = lines[start:stop]
        text = "\n".join(block)
        if "<!--" not in text:
            return
        offsets = [0]
        for line in block:
            offsets.append(offsets[-1] + len(line) + 1)
        matches = prose_comments(text) if markdown else CLAIM.finditer(text)
        for match in matches:
            row = bisect_right(offsets, match.start()) - 1
            yield start + row, match.start() - offsets[row], match

    start = 0
    if markdown:
        paragraph = False
        for index, line in enumerate(prose_lines(lines)):
            indented = not paragraph and line[:4].expandtabs(4).startswith("    ")
            if indented or (not line and lines[index]):
                yield from read(start, index)
                start = index + 1
                paragraph = False
            else:
                paragraph = bool(line.strip()) and not re.match(r"^ {0,3}#{1,6}(?:\s|$)", line)
    yield from read(start, len(lines))
