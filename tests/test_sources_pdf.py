"""Synthetic PDF checks for the optional local Poppler adapter."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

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


def rotated_rectangles():
    """Four 200x300pt pages with the same Helvetica anchor at PDF (40,120)."""
    stream = b'BT /F1 12 Tf 40 120 Td (Anchor) Tj ET'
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
