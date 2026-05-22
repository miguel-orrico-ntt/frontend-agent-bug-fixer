"""
fix_asterisks.py — Step 3 of the DOCX-to-Markdown workflow.

Word sometimes stores a bold phrase as adjacent runs, which python-docx renders
as **word1****word2** (four-or-more consecutive asterisks). Valid markdown never
needs four asterisks in a row, so stripping all such clusters is safe.

Usage:
    Set FILE_PATH below, then run:
        python fix_asterisks.py
"""
import re

FILE_PATH = r'path\to\output.md'

with open(FILE_PATH, 'r', encoding='utf-8') as f:
    text = f.read()

pattern = re.compile(r'\*{4,}')
count = len(pattern.findall(text))
cleaned = pattern.sub('', text)

with open(FILE_PATH, 'w', encoding='utf-8') as f:
    f.write(cleaned)

print(f'Fixed {count} extra-asterisk instance(s) in {FILE_PATH}')
