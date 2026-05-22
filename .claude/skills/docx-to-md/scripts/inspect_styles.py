"""
inspect_styles.py — Step 1 of the DOCX-to-Markdown workflow.

Scans the first 300 paragraphs of a Word document and prints every paragraph
style name found, with example text. Use the output to populate the custom_map
in get_heading_level() inside convert_to_md.py.

Usage:
    Set DOCX_PATH below, then run:
        python inspect_styles.py
"""
import docx

DOCX_PATH = r'path\to\document.docx'

doc = docx.Document(DOCX_PATH)

styles_found = {}
for para in doc.paragraphs[:300]:
    style = para.style.name if para.style else 'No Style'
    text = ''.join(r.text for r in para.runs).strip()[:80]
    if style not in styles_found:
        styles_found[style] = []
    if text and len(styles_found[style]) < 3:
        styles_found[style].append(text)

print('=' * 70)
print('PARAGRAPH STYLES FOUND IN DOCUMENT')
print('=' * 70)
for style, examples in sorted(styles_found.items()):
    print(f'\n{style}:')
    for ex in examples:
        print(f'  - {ex}')
