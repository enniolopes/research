"""Optional local Poppler baseline; no OCR, model, network or semantic inference.

Coordinates are integer millipoints in Poppler's displayed-page coordinate space.
Whole-page renders preserve visual context, not an interpretation of figures.
"""
import hashlib
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

MAX_INPUT_BYTES = 64 * 1024 * 1024
MAX_OUTPUT_BYTES = 32 * 1024 * 1024


def _parse_layout(raw):
    """Recover literal XML-incompatible word characters, never XML structure."""
    try:
        return ET.fromstring(raw), {}
    except LookupError as exc:
        raise ValueError('Invalid Poppler layout XML') from exc
    except ET.ParseError:
        pass
    incompatible = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]')
    # Skip comments, CDATA and processing instructions as whole tokens so a
    # word-looking string inside them cannot authorize a repair.
    words = re.compile(r'<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<word\b[^<>]*>([^<>]*)</word>', re.S)
    counts = []
    def replace(match):
        text = match.group(1)
        if text is None:
            return match.group()
        repaired, count = incompatible.subn('\ufffd', text)
        counts.append(count)
        start, end = match.span(1)
        return match.group()[:start - match.start()] + repaired + match.group()[end - match.start():]
    try:
        text = raw.decode('utf-8')
        encoding = re.match(r'''\ufeff?<\?xml\s+[^?]*\bencoding\s*=\s*(['"])([^'"]+)\1''', text)
        if encoding and encoding[2].lower() != 'utf-8':
            raise ValueError('Recovery requires UTF-8 XML')
        if re.search(r'''<!DOCTYPE\b(?:[^>"']|"[^"]*"|'[^']*')*\[''', text):
            raise ValueError('Internal DTD recovery is unsupported')
        repaired = words.sub(replace, text)
        tree = ET.fromstring(repaired)
        nodes = [node for node in tree.iter() if node.tag.rsplit('}', 1)[-1] == 'word']
        if not any(counts) or len(nodes) != len(counts):
            raise ValueError('Unsupported Poppler word layout')
    except (ET.ParseError, UnicodeError, ValueError) as exc:
        raise ValueError('Invalid Poppler layout XML') from exc
    return tree, {node: count for node, count in zip(nodes, counts) if count}


def _hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _run(argv, work, deadline):
    """Bound runtime and monitor all temporary output, including render files."""
    stdout = work / 'stdout'; stderr = work / 'stderr'
    with stdout.open('wb') as out, stderr.open('wb') as err:
        process = subprocess.Popen(argv, stdout=out, stderr=err, shell=False)
        try:
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Poppler extraction timeout')
                if sum(p.stat().st_size for p in work.iterdir() if p.is_file()) > MAX_OUTPUT_BYTES:
                    raise ValueError('Poppler output byte limit exceeded')
                if process.poll() is not None:
                    break
                time.sleep(0.01)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
    if process.returncode:
        raise ValueError('Poppler command failed: ' + Path(argv[0]).name)
    return stdout.read_bytes(), stderr.read_bytes()


def _mp(value):
    number = float(value) * 1000
    if not math.isfinite(number) or number < 0:
        raise ValueError('Invalid Poppler coordinate')
    return round(number)


def _page_bbox(block, width, height):
    """Intersect signed Poppler bounds with the displayed page, then quantize.

    The returned region locates the visible intersection, not every character in
    the unchanged extracted text. Callers report clipping/omission explicitly.
    """
    box = [float(block.attrib[key]) * 1000 for key in ('xMin', 'yMin', 'xMax', 'yMax')]
    if (not all(math.isfinite(value) for value in box)
            or box[0] >= box[2] or box[1] >= box[3]):
        raise ValueError('Invalid Poppler text bounds')
    clipped = [max(0, box[0]), max(0, box[1]), min(width, box[2]), min(height, box[3])]
    bbox = [round(value) for value in clipped]
    if bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
        return None, False
    return bbox, clipped != box


def extract(pdf: Path, output_dir: Path, source_id: str, document_sha256: str,
            *, timeout=60, max_pages=100) -> dict:
    """Extract into a new output directory; fail explicitly on unavailable tools.

    The timeout covers the complete tool sequence. Input is limited to 64 MiB;
    monitored temporary output is limited to 32 MiB. Renders use at most 1600
    pixels on either axis. Monitoring may overshoot its cap between polls.
    """
    if not isinstance(max_pages, int) or isinstance(max_pages, bool) or not 1 <= max_pages <= 100:
        raise ValueError('max_pages must be between 1 and 100')
    if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('timeout must be positive and finite')
    pdf = Path(pdf).resolve(); output_dir = Path(output_dir)
    if pdf.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError('PDF input byte limit exceeded')
    if _hash(pdf) != document_sha256:
        raise ValueError('PDF input hash mismatch')
    commands = {name: shutil.which(name) for name in ('pdfinfo', 'pdftotext', 'pdftoppm')}
    missing = [name for name, executable in commands.items() if executable is None]
    if missing:
        raise RuntimeError('Unavailable optional Poppler capabilities: ' + ', '.join(missing))
    if output_dir.exists():
        raise ValueError('Output directory must not already exist')
    deadline = time.monotonic() + timeout
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        info, _ = _run([commands['pdfinfo'], str(pdf)], work, deadline)
        match = re.search(rb'^Pages:\s+(\d+)\s*$', info, re.M)
        if not match:
            raise ValueError('Poppler did not report PDF page count')
        total = int(match.group(1))
        if not 1 <= total <= 100000:
            raise ValueError('PDF page count outside supported bounds')
        selected = min(total, max_pages)
        page_info, _ = _run([commands['pdfinfo'], '-f', '1', '-l', str(selected), str(pdf)], work, deadline)
        rotations = {int(number) - 1: int(rotation) for number, rotation in
                     re.findall(rb'^Page\s+(\d+) rot:\s+(-?\d+)\s*$', page_info, re.M)}
        if set(rotations) != set(range(selected)) or any(value % 90 for value in rotations.values()):
            raise ValueError('Poppler did not report supported per-page rotations')
        _, version = _run([commands['pdftotext'], '-v'], work, deadline)
        xml, _ = _run([commands['pdftotext'], '-f', '1', '-l', str(selected), '-bbox-layout', str(pdf), '-'], work, deadline)
        tree, replacements = _parse_layout(xml)
        elements = [node for node in tree.iter() if node.tag.rsplit('}', 1)[-1] == 'page']
        if len(elements) != selected:
            raise ValueError('Poppler page count mismatch')
        pages = []; passages = []; images = []
        limitations = ['Whole-page figures are rendered visual context, not semantic figure extraction.',
                       'Text order, tables and equations are not semantically verified; OCR is unavailable.',
                       'Rendering is rasterized at a maximum dimension of 1600 pixels.']
        for index, page in enumerate(elements):
            replaced = sum(replacements.get(node, 0) for node in page.iter())
            if replaced:
                limitations.append(f'Page {index + 1}: replaced {replaced} XML-incompatible characters with U+FFFD; inspect the original page image.')
            width = _mp(page.attrib['width']); height = _mp(page.attrib['height'])
            if width <= 0 or height <= 0:
                raise ValueError('Invalid Poppler page dimensions')
            # bbox-layout retains unrotated page dimensions but rotates text boxes.
            # Match the displayed page using metadata, without raster ratio rounding.
            if rotations[index] % 180:
                width, height = height, width
            pages.append({'index': index, 'status': 'processed', 'width': width, 'height': height})
            page_start = len(passages)
            text_count = 0
            clipped_count = omitted_count = 0
            for block in page.iter():
                if block.tag.rsplit('}', 1)[-1] != 'block':
                    continue
                lines = []
                for line in block:
                    words = [''.join(word.itertext()) for word in line if word.tag.rsplit('}', 1)[-1] == 'word']
                    if words:
                        lines.append(' '.join(words))
                text = '\n'.join(lines).strip()
                if not text:
                    continue
                bbox, clipped = _page_bbox(block, width, height)
                if bbox is None:
                    omitted_count += 1
                    continue
                clipped_count += clipped
                passages.append({'id': f'p{len(passages)+1}', 'page': index, 'kind': 'text', 'text': text,
                                 'bbox': bbox, 'generated': False,
                                 'representation': {'kind': 'extracted_text'}})
                text_count += 1
            if clipped_count:
                limitations.append(f'Page {index + 1}: clipped {clipped_count} text block bounds to the displayed page; extracted text is unchanged and may include off-page characters. Inspect the original page image.')
            if omitted_count:
                limitations.append(f'Page {index + 1}: omitted {omitted_count} text blocks with no positive-area page intersection at millipoint precision; inspect the original PDF.')
            if not text_count:
                limitations.append(f'Page {index + 1}: no extractable text; OCR unavailable.')
            name = f'page-{index + 1}'
            _run([commands['pdftoppm'], '-f', str(index + 1), '-l', str(index + 1), '-singlefile',
                  '-scale-to', '1600', '-png', str(pdf), str(work / name)], work, deadline)
            rendered = work / (name + '.png')
            if not rendered.is_file():
                raise ValueError('Poppler did not produce expected page image')
            images.append(rendered)
            image_id = f'p{len(passages)+1}'
            for passage in passages[page_start:]:
                passage['context_refs'] = [{'role': 'neighbor', 'passage_id': image_id}]
            passages.append({'id': image_id, 'page': index, 'kind': 'figure',
                             'bbox': [0, 0, width, height], 'generated': False,
                             'representation': {'kind': 'original_region'},
                             'assets': [{'path': 'assets/' + rendered.name, 'sha256': _hash(rendered)}]})
        for index in range(selected, total):
            pages.append({'index': index, 'status': 'unprocessed', 'width': 0, 'height': 0})
        if selected < total:
            limitations.append('Page limit reached; unprocessed page dimensions are unknown (0).')
        if _hash(pdf) != document_sha256:
            raise ValueError('PDF input hash changed during extraction')
        output_dir.mkdir(parents=True, exist_ok=False)
        assets = output_dir / 'assets'; assets.mkdir()
        for rendered in images:
            shutil.copyfile(rendered, assets / rendered.name)
        return {'schema_version': 'source-extraction@2', 'source_id': source_id,
                'document_sha256': document_sha256,
                'producer': {'name': 'poppler', 'version': version.decode('utf-8', 'replace').splitlines()[0],
                             'configuration': {'max_pages': max_pages, 'render_max_pixels': 1600,
                                               'xml_text_replacement': 'U+FFFD in word text only'}},
                'pages': pages, 'passages': passages, 'limitations': limitations}
