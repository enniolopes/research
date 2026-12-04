"""Synthetic PDF checks for the optional local Poppler adapter."""
import hashlib
import io
import importlib.util
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('sources_pdf', Path(__file__).resolve().parents[1] / 'skills/research-map/scripts/sources_pdf.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def fixture():
    stream = b'BT /F1 12 Tf 40 120 Td (Local source evidence) Tj ET'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [3 0 R 6 0 R] /Count 2 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Rotate 90 /Resources << >> >>']
    data = b'%PDF-1.4\n'; offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data)); data += str(i).encode() + b' 0 obj\n' + obj + b'\nendobj\n'
    start = len(data)
    data += b'xref\n0 7\n0000000000 65535 f \n'
    data += b''.join(f'{offset:010} 00000 n \n'.encode() for offset in offsets[1:])
    return data + f'trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n'.encode()


def rotated_rectangles(*, extra_text=False, origin=(40, 120)):
    """Four 200x300pt pages with the same Helvetica anchor at PDF (40,120)."""
    stream = f'BT /F1 12 Tf {origin[0]} {origin[1]} Td (Anchor) Tj ET'.encode()
    if extra_text:
        stream += b' BT /F1 12 Tf 40 40 Td (Other block) Tj ET'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [5 0 R 6 0 R 7 0 R 8 0 R] /Count 4 >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream']
    for rotation in (0, 90, 180, 270):
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 300] /Rotate {rotation} /Resources << /Font << /F1 3 0 R >> >> /Contents 4 0 R >>'.encode())
    data = b'%PDF-1.4\n'; offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f'{index} 0 obj\n'.encode() + obj + b'\nendobj\n'
    start = len(data)
    data += b'xref\n0 9\n0000000000 65535 f \n'
    data += b''.join(f'{offset:010} 00000 n \n'.encode() for offset in offsets[1:])
    return data + f'trailer\n<< /Size 9 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n'.encode()


@unittest.skipUnless(all(shutil.which(t) for t in ('pdfinfo', 'pdftotext', 'pdftoppm')), 'optional Poppler tools unavailable')
class PDFTests(unittest.TestCase):
    def cli(self, root, *args):
        sys.path.insert(0, str(Path(SPEC.origin).parent))
        import sources_cli
        stdout = io.StringIO(); stderr = io.StringIO()
        with patch.dict(sys.modules, sources_pdf=MODULE), redirect_stdout(stdout), redirect_stderr(stderr):
            code = sources_cli.main([*args, '--root', str(root)])
        self.assertEqual(stderr.getvalue(), '')
        return code, json.loads(stdout.getvalue())

    def test_cli_recovers_word_loss_and_reads_original_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / 'source.pdf').write_bytes(fixture())
            code, _ = self.cli(root, 'register', 'source.pdf', '--source-id', 'SRC-cli')
            self.assertEqual(code, 0)
            original_run = MODULE._run
            def inject(argv, *args):
                raw, err = original_run(argv, *args)
                return (raw.replace(b'Local', b'Lo\x03cal') if '-bbox-layout' in argv else raw), err
            with patch.object(MODULE, '_run', side_effect=inject):
                code, extracted = self.cli(root, 'extract', 'source.pdf', '--source-id', 'SRC-cli')
            self.assertEqual(code, 0)
            self.assertEqual(extracted['effect'], 'extracted')
            code, found = self.cli(root, 'search', 'evidence')
            self.assertEqual(code, 0)
            self.assertEqual(len(found['entries']), 1)
            passage = found['entries'][0]
            self.assertEqual(passage['text'], 'Lo�cal source evidence')
            self.assertIn('Page 1: replaced 1 XML-incompatible characters with U+FFFD; inspect the original page image.', passage['limitations'])
            code, read = self.cli(root, 'read', passage['selector'])
            self.assertEqual(code, 0)
            self.assertEqual([p['kind'] for p in read['entries']], ['text', 'figure'])
            image = read['entries'][1]
            self.assertEqual(image['page'], 0)
            self.assertTrue((root / image['assets'][0]['path']).is_file())
            self.assertEqual(image['extraction_sha256'], extracted['extraction_sha256'])

    def test_edge_text_is_clipped_in_display_space_for_every_rotation(self):
        sys.path.insert(0, str(Path(SPEC.origin).parent))
        import sources
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Baseline at y=299 in a 300pt page: glyph ascenders cross the top.
            # Rotation moves that edge to right, bottom, then left.
            (root / 'source.pdf').write_bytes(rotated_rectangles(origin=(40, 299)))
            code, _ = self.cli(root, 'register', 'source.pdf', '--source-id', 'SRC-edge')
            self.assertEqual(code, 0)
            code, result = self.cli(root, 'extract', 'source.pdf', '--source-id', 'SRC-edge')
            self.assertEqual(code, 0, result)
            record_path, = (root / 'literature').rglob('record.json')
            bundle = json.loads(record_path.read_text())
            sources.validate_record(bundle)
            dimensions = [(200000, 300000), (300000, 200000),
                          (200000, 300000), (300000, 200000)]
            edges = [(1, 0), (2, 300000), (3, 300000), (0, 0)]
            for page, (size, (axis, edge)) in enumerate(zip(dimensions, edges)):
                text = next(p for p in bundle['passages'] if p['page'] == page and p['kind'] == 'text')
                self.assertEqual(text['text'], 'Anchor')
                self.assertEqual(text['bbox'][axis], edge)
                self.assertTrue(0 <= text['bbox'][0] < text['bbox'][2] <= size[0])
                self.assertTrue(0 <= text['bbox'][1] < text['bbox'][3] <= size[1])
                self.assertTrue(any(note.startswith(f'Page {page + 1}: clipped 1 text block')
                                    for note in bundle['limitations']))
                selector = sources.selector(bundle, record_path.parent.name, text)
                read = sources.query(root, 'read', selector, audience='local')
                self.assertEqual([p['kind'] for p in read['entries']], ['text', 'figure'])
                self.assertEqual(read['entries'][1]['bbox'], [0, 0, *size])

    def test_cli_invalid_xml_is_json_error_for_both_audiences_without_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / 'source.pdf').write_bytes(fixture())
            code, _ = self.cli(root, 'register', 'source.pdf', '--source-id', 'SRC-cli')
            self.assertEqual(code, 0)
            original_run = MODULE._run
            def malformed(argv, *args):
                raw, err = original_run(argv, *args)
                return (b'<doc>WITHHELD_SOURCE_TEXT<broken></doc>' if '-bbox-layout' in argv else raw), err
            for audience in ('local', 'model'):
                with patch.object(MODULE, '_run', side_effect=malformed):
                    code, failed = self.cli(root, 'extract', 'source.pdf', '--source-id', 'SRC-cli', '--audience', audience)
                self.assertEqual(code, 1)
                self.assertEqual(failed['status'], 'error')
                self.assertNotIn('WITHHELD_SOURCE_TEXT', json.dumps(failed))
                self.assertEqual(failed['error'], 'Invalid Poppler layout XML' if audience == 'local' else 'Source operation failed; inspect inputs with an authorized local operator.')
                self.assertEqual(list((root / 'literature').rglob('record.json')), [])
            code, recovered = self.cli(root, 'extract', 'source.pdf', '--source-id', 'SRC-cli')
            self.assertEqual(code, 0)
            self.assertEqual(recovered['effect'], 'extracted')
            self.assertEqual(len(list((root / 'literature').rglob('record.json'))), 1)

    def test_extracted_text_reads_its_page_image_and_preserves_old_extraction(self):
        sys.path.insert(0, str(Path(SPEC.origin).parent))
        import sources
        import view_sources
        from view_reader import Reader
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); pdf = root / 'source.pdf'; pdf.write_bytes(rotated_rectangles(extra_text=True))
            sha = sources.register(root, pdf.name, source_id='SRC-test')['document_sha256']
            bundle = MODULE.extract(pdf, root / 'out', 'SRC-test', sha)
            self.assertEqual(bundle['schema_version'], 'source-extraction@2')
            self.assertEqual(sum(p['kind'] == 'text' for p in bundle['passages']), 8)
            # An earlier v1 package keeps its own bytes and selectors.
            import copy
            legacy = copy.deepcopy(bundle); legacy['schema_version'] = 'source-extraction@1'
            for passage in legacy['passages']:
                passage.pop('representation', None); passage.pop('context_refs', None)
            old = sources.ingest(root, legacy, base=root / 'out')
            old_selector = f'source:SRC-test:{sha}:{old}:{legacy["passages"][0]["id"]}'
            before = sources.query(root, 'read', old_selector)
            key = sources.ingest(root, bundle, base=root / 'out')
            self.assertNotEqual(old, key)
            for passage in bundle['passages']:
                if passage['kind'] != 'text':
                    self.assertEqual(passage['representation'], {'kind': 'original_region'})
                    continue
                self.assertEqual(passage['representation'], {'kind': 'extracted_text'})
                selector = f'source:SRC-test:{sha}:{key}:{passage["id"]}'
                first = sources.query(root, 'read', selector, limit=1)
                self.assertEqual(first['next_offset'], 1)
                second = sources.query(root, 'read', selector, limit=1, offset=1)
                self.assertEqual(len(second['entries']), 1)
                image = second['entries'][0]
                self.assertEqual(image['page'], passage['page'])
                self.assertEqual(image['representation'], {'kind': 'original_region'})
                self.assertEqual(passage['context_refs'], [{'role': 'neighbor', 'passage_id': image['id']}])
                self.assertEqual(image['assets'][0]['sha256'], hashlib.sha256((root / image['assets'][0]['path']).read_bytes()).hexdigest())
                self.assertIsNone(second['next_offset'])
            self.assertEqual(sources.query(root, 'read', old_selector)['entries'], before['entries'])
            text = next(p for p in bundle['passages'] if p['kind'] == 'text')
            selector = f'source:SRC-test:{sha}:{key}:{text["id"]}'
            (root / 'study.md').write_text('A bounded statement.\n')
            sources.record_use(root, selector, 'study.md', 'L1', 'fixture', 'synthetic inspection', 'supports', [])
            nodes = view_sources.collect(Reader('local'), root, [])
            node = next(n for n in nodes if n['selector'] == selector)
            self.assertEqual(len(node['context']), 1)
            context = next(n for n in nodes if n['selector'] == node['context'][0])
            self.assertEqual(context['details']['evidence']['page'], text['page'])
            self.assertEqual(context['related'], [])
            # A page link must not bypass the existing asset permissions.
            import json
            asset = sources.query(root, 'read', selector)['entries'][1]['assets'][0]['path']
            policy = root / '.research/policy.json'; policy.parent.mkdir()
            policy.write_text(json.dumps(dict(version=1, resources=[
                dict(match=asset, **{'class': 'restricted'}),
                dict(match='**', **{'class': 'public'})], rules={
                    'restricted': dict(model_egress=False, network_egress=False),
                    'public': dict(model_egress=True, network_egress=False)})))
            denied = sources.query(root, 'read', selector)
            self.assertEqual(denied['entries'], [])
            self.assertEqual(denied['status'], 'partial')

    def test_invalid_word_controls_are_visible_and_reported_by_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); pdf = root / 'source.pdf'; pdf.write_bytes(fixture())
            original_run = MODULE._run
            def inject(argv, *args):
                raw, err = original_run(argv, *args)
                if '-bbox-layout' in argv:
                    raw = raw.replace(b'Local', 'α−\x03\x12\x13β'.encode())
                return raw, err
            with patch.object(MODULE, '_run', side_effect=inject):
                bundle = MODULE.extract(pdf, root / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
            text = next(p['text'] for p in bundle['passages'] if p['kind'] == 'text')
            self.assertEqual(text, 'α−���β source evidence')
            self.assertIn('Page 1: replaced 3 XML-incompatible characters with U+FFFD; inspect the original page image.', bundle['limitations'])
            self.assertFalse(any('Page 2: replaced' in note for note in bundle['limitations']))
            self.assertEqual(bundle['producer']['configuration']['xml_text_replacement'], 'U+FFFD in word text only')
            self.assertEqual(len([p for p in bundle['passages'] if p.get('assets')]), 2)

    def test_text_image_and_unprocessed_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); pdf = root / 'source.pdf'; pdf.write_bytes(fixture())
            digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
            bundle = MODULE.extract(pdf, root / 'out', 'S1', digest, max_pages=1)
            self.assertEqual([p['status'] for p in bundle['pages']], ['processed', 'unprocessed'])
            self.assertEqual(bundle['pages'][0]['width'], 200000)
            text = next(p for p in bundle['passages'] if p['kind'] == 'text')
            self.assertIn('Local source evidence', text['text'])
            self.assertTrue(all(isinstance(v, int) and v >= 0 for v in text['bbox']))
            figure = next(p for p in bundle['passages'] if p['kind'] == 'figure')
            asset = figure['assets'][0]
            self.assertEqual(hashlib.sha256((root / 'out' / asset['path']).read_bytes()).hexdigest(), asset['sha256'])

    def test_rotated_rectangles_use_display_dimensions_and_anchor_coordinates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); pdf = root / 'source.pdf'; pdf.write_bytes(rotated_rectangles())
            bundle = MODULE.extract(pdf, root / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
            # Known physical page geometry and approximate Helvetica anchor centers,
            # transformed clockwise from PDF coordinates, independently of the parser.
            dimensions = [(200000, 300000), (300000, 200000),
                          (200000, 300000), (300000, 200000)]
            centers = [(59000, 177000), (123000, 59000),
                       (141000, 123000), (177000, 141000)]
            for index, (size, center) in enumerate(zip(dimensions, centers)):
                with self.subTest(rotation=index * 90):
                    page = bundle['pages'][index]
                    self.assertEqual((page['width'], page['height']), size)
                    text = next(p for p in bundle['passages'] if p['page'] == index and p['kind'] == 'text')
                    self.assertEqual(text['text'], 'Anchor')
                    box = text['bbox']
                    self.assertAlmostEqual((box[0] + box[2]) / 2, center[0], delta=3000)
                    self.assertAlmostEqual((box[1] + box[3]) / 2, center[1], delta=3000)
                    self.assertTrue(0 <= box[0] <= box[2] <= size[0])
                    self.assertTrue(0 <= box[1] <= box[3] <= size[1])
                    figure = next(p for p in bundle['passages'] if p['page'] == index and p['kind'] == 'figure')
                    self.assertEqual(figure['bbox'], [0, 0, *size])
                    raw = (root / 'out' / figure['assets'][0]['path']).read_bytes()
                    width, height = struct.unpack('>II', raw[16:24])
                    self.assertAlmostEqual(width / height, size[0] / size[1], delta=0.002)

    def test_original_text_fields_never_contain_adapter_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); pdf = root / 'source.pdf'; pdf.write_bytes(fixture())
            bundle = MODULE.extract(pdf, root / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
            original_text = [p['text'] for p in bundle['passages'] if not p['generated'] and 'text' in p]
            self.assertEqual(original_text, ['Local source evidence'])
            figures = [p for p in bundle['passages'] if p['kind'] == 'figure']
            self.assertEqual(len(figures), 2)
            for figure in figures:
                self.assertNotIn('text', figure)
                self.assertTrue(figure['assets'])

    def test_rejects_wrong_input_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'source.pdf'; pdf.write_bytes(fixture())
            with self.assertRaisesRegex(ValueError, 'hash'):
                MODULE.extract(pdf, Path(tmp) / 'out', 'S1', '0' * 64)

    def test_blank_rotated_page_reports_ocr_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'source.pdf'; pdf.write_bytes(fixture())
            bundle = MODULE.extract(pdf, Path(tmp) / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
            self.assertEqual(len(bundle['pages']), 2)
            self.assertTrue(any('OCR' in item for item in bundle['limitations']))
            self.assertEqual(len([p for p in bundle['passages'] if p['kind'] == 'figure']), 2)


class BoundaryTests(unittest.TestCase):
    def extract_layout(self, root, boxes, *, width='200', height='300'):
        pdf = root / 'source.pdf'; pdf.write_bytes(fixture())
        blocks = ''.join(
            f'<block xMin="{box[0]}" yMin="{box[1]}" xMax="{box[2]}" yMax="{box[3]}">'
            f'<line><word>Block {index}</word></line></block>'
            for index, box in enumerate(boxes))
        xml = f'<doc><page width="{width}" height="{height}">{blocks}</page></doc>'.encode()
        def run(argv, work, deadline):
            if argv[0] == 'pdfinfo':
                return (b'Page 1 rot: 0\n' if '-f' in argv else b'Pages: 1\n'), b''
            if '-v' in argv:
                return b'', b'poppler test'
            if '-bbox-layout' in argv:
                return xml, b''
            Path(argv[-1] + '.png').write_bytes(b'render fixture')
            return b'', b''
        with patch.object(MODULE.shutil, 'which', side_effect=lambda name: name), patch.object(MODULE, '_run', side_effect=run):
            return MODULE.extract(pdf, root / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())

    def test_outside_and_subprecision_blocks_are_omitted_with_visible_limit(self):
        boxes = [(-20, 1, -10, 10), (201, 1, 210, 10), (1, -20, 10, -10),
                 (1, 301, 10, 310), (-10, 1, 0, 10), (1, 1, 1.0001, 10),
                 (20, 30, 50, 60)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = self.extract_layout(root, boxes)
            text = [p for p in bundle['passages'] if p['kind'] == 'text']
            self.assertEqual([p['text'] for p in text], ['Block 6'])
            self.assertEqual(text[0]['bbox'], [20000, 30000, 50000, 60000])
            self.assertTrue(any(note.startswith('Page 1: omitted 6 text blocks') for note in bundle['limitations']))
            self.assertEqual(bundle['passages'][-1]['bbox'], [0, 0, 200000, 300000])
            self.assertEqual((root / 'out/assets/page-1.png').read_bytes(), b'render fixture')

    def test_invalid_geometry_never_creates_output(self):
        cases = [dict(boxes=[(10, 1, 0, 10)]), dict(boxes=[(1, 10, 10, 0)]),
                 dict(boxes=[(1, 1, 1, 10)]), dict(boxes=[(1, 1, 10, 1)]),
                 dict(boxes=[('nan', 1, 10, 10)]), dict(boxes=[(1, 1, 'inf', 10)]),
                 dict(boxes=[('-inf', 1, 10, 10)]), dict(boxes=[(1, 1, '1e308', 10)]),
                 dict(boxes=[(1, 1, 10, 10)], width='0'),
                 dict(boxes=[(1, 1, 10, 10)], height='-1'),
                 dict(boxes=[(1, 1, 10, 10)], width='1e308')]
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with self.assertRaisesRegex(ValueError, 'Invalid Poppler'):
                    self.extract_layout(root, **case)
                self.assertFalse((root / 'out').exists())

    def test_recovery_refuses_non_utf8_declarations_without_reinterpreting_text(self):
        import xml.etree.ElementTree as ET
        for declaration in (b'ISO-8859-1', b'windows-1252', b'US-ASCII'):
            raw = b'<?xml version="1.0" encoding="' + declaration + b'"?><doc><word>\xc3\xa9\x03</word></doc>'
            with self.subTest(encoding=declaration):
                with self.assertRaisesRegex(ValueError, 'Invalid Poppler layout XML'):
                    MODULE._parse_layout(raw)
        # Strict parsing retains its existing interpretation of valid XML.
        clean = b'<?xml version="1.0" encoding="ISO-8859-1"?><doc><word>\xc3\xa9</word></doc>'
        tree, counts = MODULE._parse_layout(clean)
        self.assertEqual(tree.find('word').text, ET.fromstring(clean).find('word').text)
        self.assertEqual(counts, {})

    def test_recovery_accepts_default_and_declared_utf8_without_changing_valid_text(self):
        for declaration in (b'', b'<?xml version="1.0" encoding="UTF-8"?>',
                            b"<?xml version='1.0' encoding = 'utf-8'?>"):
            with self.subTest(declaration=declaration):
                raw = declaration + '<doc><word>αé😀\x03</word></doc>'.encode('utf-8')
                tree, counts = MODULE._parse_layout(raw)
                self.assertEqual(tree.find('word').text, 'αé😀�')
                self.assertEqual(sum(counts.values()), 1)

    def test_invalid_xml_is_controlled_and_never_published(self):
        cases = [b'<doc><word>bad\x03</word><broken></doc>',
                 b'<!DOCTYPE doc [<!ENTITY x "<word>bad\x03</word>">]><doc>&x;</doc>',
                 b'<!DOCTYPE doc SYSTEM "a>b" [<!ENTITY x "<word>bad\x03</word>">]><doc>&x;</doc>',
                 b'<doc bad="\x03"><word>text</word></doc>',
                 b'<doc><!-- <word>bad\x03</word> --></doc>',
                 b'<doc><![CDATA[<word>bad\x03</word>]]></doc>',
                 b'<doc><word>bad\xff</word></doc>',
                 b'<?xml version="1.0" encoding="unknown-encoding"?><doc/>',
                 b'<doc><word>&#3;</word></doc>']
        for xml in cases:
            with self.subTest(xml=xml), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp); pdf = root / 'source.pdf'; pdf.write_bytes(fixture())
                responses = [(b'Pages: 1\n', b''), (b'Page 1 rot: 0\n', b''),
                             (b'', b'poppler test'), (xml, b'')]
                with patch.object(MODULE.shutil, 'which', side_effect=lambda name: name), patch.object(MODULE, '_run', side_effect=responses):
                    with self.assertRaisesRegex(ValueError, 'Invalid Poppler layout XML'):
                        MODULE.extract(pdf, root / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
                self.assertFalse((root / 'out').exists())

    def test_missing_capability_never_launches(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'source.pdf'; pdf.write_bytes(fixture())
            with patch.object(MODULE.shutil, 'which', return_value=None), patch.object(MODULE.subprocess, 'Popen') as launch:
                with self.assertRaisesRegex(RuntimeError, 'capabilities'):
                    MODULE.extract(pdf, Path(tmp) / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
                launch.assert_not_called()

    def test_input_byte_limit_never_launches(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'source.pdf'; pdf.write_bytes(fixture())
            with patch.object(MODULE, 'MAX_INPUT_BYTES', 1), patch.object(MODULE.subprocess, 'Popen') as launch:
                with self.assertRaisesRegex(ValueError, 'byte limit'):
                    MODULE.extract(pdf, Path(tmp) / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest())
                launch.assert_not_called()

    @unittest.skipUnless(all(shutil.which(t) for t in ('pdfinfo', 'pdftotext', 'pdftoppm')), 'optional Poppler tools unavailable')
    def test_changed_input_is_rejected_before_publication(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'source.pdf'; pdf.write_bytes(fixture())
            original_run = MODULE._run
            def mutate_after_render(argv, *args):
                result = original_run(argv, *args)
                if Path(argv[0]).name == 'pdftoppm':
                    pdf.write_bytes(pdf.read_bytes() + b'\n% changed\n')
                return result
            with patch.object(MODULE, '_run', side_effect=mutate_after_render):
                with self.assertRaisesRegex(ValueError, 'hash changed'):
                    MODULE.extract(pdf, Path(tmp) / 'out', 'S1', hashlib.sha256(pdf.read_bytes()).hexdigest(), max_pages=1)
            self.assertFalse((Path(tmp) / 'out').exists())
