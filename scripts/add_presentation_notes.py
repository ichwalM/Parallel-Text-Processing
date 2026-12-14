#!/usr/bin/env python3
"""Embed the readable Indonesian presenter script without changing slide content."""
from pathlib import Path
import re
from pptx.util import Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/presentasi'

def read_sections():
    raw = (OUT / 'NASKAH_PRESENTER.md').read_text()
    sections = re.findall(r'^## Slide (\d+) — ([^\n]+)\n(.*?)(?=^## Slide |\Z)', raw, re.M | re.S)
    assert [int(n) for n, _, _ in sections] == list(range(1, len(sections) + 1))
    return raw, sections

def apply_notes(deck):
    _, sections = read_sections()
    assert len(deck.slides) == len(sections)
    for slide, (number, title, body) in zip(deck.slides, sections):
        tf = slide.notes_slide.notes_text_frame
        old = tf.text
        # Retain source attribution while keeping the spoken script first.
        source = old.split('Sumber: ', 1)[-1].strip() if 'Sumber: ' in old else ''
        source = source.split('\n', 1)[0]
        tf.text = f'SLIDE {number} — {title}\n\n{body.strip()}\n\nREFERENSI PRESENTER (tidak dibacakan)\nSumber: {source}'
        for paragraph in tf.paragraphs:
            paragraph.font.name = 'Arial'
            paragraph.font.size = Pt(14)

def write_docx():
    from docx import Document
    from docx.shared import Pt as DPt, Inches
    raw, sections = read_sections()
    doc = Document()
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = 'KELOMPOK 7 · PARALLEL TEXT PROCESSING · NASKAH PRESENTER'
    sec.top_margin = sec.bottom_margin = Inches(.7)
    normal = doc.styles['Normal']
    normal.font.name = 'Arial'
    normal.font.size = DPt(12)
    normal.paragraph_format.space_after = DPt(9)
    normal.paragraph_format.line_spacing = 1.15
    doc.add_heading('Naskah presenter', 0)
    doc.add_paragraph('Parallel Text Processing — Kelompok 7', style='Subtitle')
    for paragraph in raw.split('## Slide 01', 1)[0].split('\n\n')[1:]:
        doc.add_paragraph(paragraph.replace('**', ''))
    for number, title, body in sections:
        doc.add_page_break()
        doc.add_heading(f'Slide {number} — {title}', 1)
        for paragraph in body.strip().split('\n\n'):
            p = doc.add_paragraph(paragraph)
            if paragraph.startswith('['):
                for run in p.runs:
                    run.italic = True
    doc.save(OUT / 'NASKAH_PRESENTER.docx')

if __name__ == '__main__':
    import hashlib, json
    from zipfile import ZipFile
    from pptx import Presentation
    path = OUT / 'Parallel-Text-Processing-Kelompok-7-Pengujian.pptx'
    with ZipFile(path) as z:
        slides_before = {n: z.read(n) for n in z.namelist() if re.match(r'ppt/slides/slide\d+\.xml$', n)}
    deck = Presentation(path)
    apply_notes(deck)
    deck.save(path)
    write_docx()
    with ZipFile(path) as z:
        assert all(z.read(n) == content for n, content in slides_before.items()), 'Visible slide content changed'
    reopened = Presentation(path)
    _, sections = read_sections()
    for slide, (number, title, body) in zip(reopened.slides, sections):
        assert body.strip() in slide.notes_slide.notes_text_frame.text
    prov_path = OUT / 'presentation_provenance.json'
    prov = json.loads(prov_path.read_text())
    prov['pptx_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    prov['presenter_script'] = 'NASKAH_PRESENTER.md'
    prov['presenter_script_sha256'] = hashlib.sha256((OUT/'NASKAH_PRESENTER.md').read_bytes()).hexdigest()
    prov_path.write_text(json.dumps(prov, indent=2)+'\n')
    check_path = OUT / 'PRESENTATION_CHECK.json'
    check = json.loads(check_path.read_text())
    check.update(readable_script_all_slides=True, slide_count=len(sections), notes_match_script=True, visible_slide_xml_unchanged=True, script_docx=True)
    check_path.write_text(json.dumps(check, indent=2)+'\n')
    print(f'PASS: {len(sections)} full scripts embedded; reopened notes match; visible slide XML unchanged; Word script created')
