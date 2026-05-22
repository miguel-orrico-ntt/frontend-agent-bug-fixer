"""
convert_to_md.py — Step 2 of the DOCX-to-Markdown workflow.

Converts a Word document to Markdown preserving document order, tables, and
embedded images. Images are extracted directly from the DOCX ZIP archive.

Usage:
    1. Set DOCX_PATH, OUT_PATH, IMG_DIR, IMG_REL below.
    2. Run inspect_styles.py and update custom_map in get_heading_level().
    3. Run:  python convert_to_md.py
    4. Run fix_asterisks.py on the output to clean up bold-run artifacts.
"""
import docx
from docx.oxml.ns import qn, nsmap
nsmap['v'] = 'urn:schemas-microsoft-com:vml'  # Register VML namespace for legacy Word images
from lxml import etree
import re, zipfile, os, shutil

# ── Configure these four values for each document ────────────────────────────
DOCX_PATH = r'path\to\input.docx'
OUT_PATH  = r'path\to\output.md'
IMG_DIR   = r'path\to\images-folder'   # images are extracted here (created if missing)
IMG_REL   = 'images-folder'            # relative path used in markdown image references
# ─────────────────────────────────────────────────────────────────────────────

os.makedirs(IMG_DIR, exist_ok=True)
doc = docx.Document(DOCX_PATH)

# Build relationship map: rId -> zip-internal path (e.g. word/media/image1.png)
# DOCX is a ZIP archive; images live in word/media/ and are referenced by relationship ID
rels = {}
with zipfile.ZipFile(DOCX_PATH) as zf:
    root = etree.fromstring(zf.read('word/_rels/document.xml.rels'))
    for rel in root:
        rid = rel.get('Id')
        typ = rel.get('Type', '')
        tgt = rel.get('Target', '')
        if 'image' in typ.lower():
            rels[rid] = 'word/' + tgt if not tgt.startswith('/') else tgt.lstrip('/')

image_counter = [0]


def get_heading_level(style_name):
    """Map Word style names to markdown heading levels (1–6). Return 0 for body text.

    Run inspect_styles.py first, then edit custom_map to match the document.
    Standard 'Heading N' styles are handled automatically.
    """
    if not style_name:
        return 0
    m = re.match(r'Heading (\d+)', style_name)
    if m:
        return int(m.group(1))
    # ── Edit this map based on inspect_styles.py output ──────────────────────
    custom_map = {
        'Indent 1': 1,
        'Indent 2': 2,
        'Indent 3': 3,
        'Title':    1,
        'Subtitle': 2,
    }
    # ─────────────────────────────────────────────────────────────────────────
    return custom_map.get(style_name, 0)


def run_text(run):
    """Convert a run to inline markdown (bold, italic, plain)."""
    t = run.text
    if not t:
        return ''
    if run.bold and run.italic:
        return f'***{t}***'
    if run.bold:
        return f'**{t}**'
    if run.italic:
        return f'*{t}*'
    return t


def para_has_image(elem):
    """Return True if the paragraph XML contains an image (DrawingML or legacy VML)."""
    return bool(
        elem.findall('.//' + qn('w:drawing')) or
        elem.findall('.//' + qn('w:pict'))    or
        elem.findall('.//' + qn('v:imagedata'))
    )


def extract_and_save_image(elem):
    """Find first image rId in paragraph, copy from DOCX ZIP to IMG_DIR, return markdown line."""
    rid, zip_path = None, None
    # Modern DrawingML: <a:blip r:embed="rId"/>
    for blip in elem.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}blip'):
        r = blip.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
        if r and r in rels:
            rid, zip_path = r, rels[r]
            break
    # Legacy VML: <v:imagedata r:id="rId"/>
    if not rid:
        for imgdata in elem.iter(qn('v:imagedata')):
            r = imgdata.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
            if r and r in rels:
                rid, zip_path = r, rels[r]
                break
    image_counter[0] += 1
    n = image_counter[0]
    if zip_path:
        ext = os.path.splitext(zip_path)[1].lower() or '.png'
        dest = f'image{n}{ext}'
        with zipfile.ZipFile(DOCX_PATH) as zf:
            with zf.open(zip_path) as src, open(os.path.join(IMG_DIR, dest), 'wb') as dst:
                shutil.copyfileobj(src, dst)
        return f'\n![image {n}]({IMG_REL}/{dest})\n'
    return f'\n![image {n}]({IMG_REL}/image{n}.png)\n'


def process_paragraph(para):
    style = para.style.name if para.style else ''
    if para_has_image(para._element):
        return extract_and_save_image(para._element)
    text = ''.join(run_text(r) for r in para.runs)
    if not text.strip():
        return ''
    lvl = get_heading_level(style)
    if lvl:
        return '#' * lvl + ' ' + text
    if 'List' in style:
        return ('1. ' if ('Number' in style or 'Numbered' in style) else '- ') + text
    return text


def get_cell_text(cell):
    parts = [t for p in cell.paragraphs
             for t in [''.join(run_text(r) for r in p.runs).strip()] if t]
    return ' '.join(parts)


def process_table(table):
    """Render table as markdown pipe format.
    Merged cells share a single _tc element — deduplication prevents ghost columns.
    """
    lines = []
    for i, row in enumerate(table.rows):
        seen, cells = set(), []
        for cell in row.cells:
            cid = id(cell._tc)
            if cid not in seen:
                seen.add(cid)
                cells.append(get_cell_text(cell).replace('\n', ' ').replace('|', r'\|'))
        lines.append('| ' + ' | '.join(cells) + ' |')
        if i == 0:
            lines.append('| ' + ' | '.join(['---'] * len(cells)) + ' |')
    return '\n'.join(lines)


def process_child(child, lines):
    tag = child.tag
    if tag == qn('w:p'):
        lines.append(process_paragraph(docx.text.paragraph.Paragraph(child, doc)))
    elif tag == qn('w:tbl'):
        lines.extend(['', process_table(docx.table.Table(child, doc)), ''])
    elif tag == qn('w:sdt'):          # content controls (e.g. auto-generated TOC)
        content = child.find(qn('w:sdtContent'))
        if content is not None:
            for sub in content:
                process_child(sub, lines)


lines = []
for child in doc.element.body:
    process_child(child, lines)

# Collapse 3+ consecutive blank lines to 2
out, blank = [], 0
for line in lines:
    if line.strip() == '':
        blank += 1
        if blank <= 2:
            out.append('')
    else:
        blank = 0
        out.append(line)

output = '\n'.join(out)
with open(OUT_PATH, 'w', encoding='utf-8') as f:
    f.write(output)
print(f'Done. Characters: {len(output)}, Images: {image_counter[0]}')
