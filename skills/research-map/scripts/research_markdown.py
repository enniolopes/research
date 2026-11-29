"""Read Markdown prose while preserving source line numbers."""
import re


def prose_lines(lines, *, hide_comments=False):
    """Mask fenced examples, and optionally hide HTML comments in plan prose."""
    fence = ""
    in_comment = False
    for line in lines:
        if not in_comment and (marker := re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)):
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            yield ""
            continue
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
