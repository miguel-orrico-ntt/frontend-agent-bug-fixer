---
name: docx-to-md
description: "Convert a Word document (.docx) to Markdown using Python, preserving tables, images, and heading hierarchy. Use this skill whenever the user wants to convert, transform, or extract a .docx or Word document to Markdown (.md). Also use when the user says 'convert this document', 'turn this Word file into markdown', 'extract content from a docx', or wants to preserve tables and images from a Word file. Always prefer this skill over pandoc when the document has custom heading styles, embedded images, or merged table cells."
---

# DOCX to Markdown conversion

Convert Word documents to well-structured Markdown using Python, preserving document order, tables, images, and heading hierarchy. More reliable than `pandoc` for documents with non-standard heading styles, embedded images, or merged table cells.

## Prerequisites

```bash
pip install python-docx lxml
```

## Bundled scripts

| Script | Purpose |
|--------|---------|
| `scripts/inspect_styles.py` | Discover paragraph style names used in the document |
| `scripts/convert_to_md.py` | Convert DOCX to Markdown with tables and images |
| `scripts/fix_asterisks.py` | Remove Word bold-run artifacts (`****` clusters) |

Copy the scripts to your working directory and run them in order.

---

## Step 1 — Inspect paragraph styles

Word documents often use custom style names (`Indent 1`, `Indent 2`, `Indent 3`) instead of standard `Heading 1/2/3`. Run `inspect_styles.py` first to discover what style names are actually used:

```bash
python scripts/inspect_styles.py
```

Set `DOCX_PATH` at the top of the script to point to your document. The output lists every style name found alongside example text — use this to fill in the `custom_map` in Step 2.

**Common patterns seen in the wild:**

| Style name | Typical use | Map to |
|------------|-------------|--------|
| `Heading 1/2/3` | Standard Word headings | handled automatically |
| `Indent 1/2/3` | Custom outline levels (NTT DATA, Universo docs) | `1`, `2`, `3` |
| `Title`, `Subtitle` | Cover page titles | `1`, `2` |

---

## Step 2 — Convert

Edit the four path constants and the `custom_map` in `scripts/convert_to_md.py`:

```python
DOCX_PATH = r'path\to\input.docx'
OUT_PATH  = r'path\to\output.md'
IMG_DIR   = r'path\to\images-folder'   # images are extracted here
IMG_REL   = 'images-folder'            # this path appears in markdown ![...](IMG_REL/...)
```

Update `custom_map` inside `get_heading_level()` based on what `inspect_styles.py` found:

```python
custom_map = {
    'Indent 1': 1,   # → # heading
    'Indent 2': 2,   # → ## heading
    'Indent 3': 3,   # → ### heading
}
```

Then run:

```bash
python scripts/convert_to_md.py
```

The script walks the document body in order, processes paragraphs and tables, and extracts embedded images directly from the DOCX ZIP archive into `IMG_DIR`.

---

## Step 3 — Clean up bold-run artifacts

Word sometimes stores a single bold phrase as multiple adjacent runs, which produces `**word1****word2**` in the output. Run the cleanup script after conversion:

```bash
python scripts/fix_asterisks.py
```

Set `FILE_PATH` at the top to your output markdown file. The script removes all sequences of 4+ consecutive asterisks, which are always artifacts — valid markdown never needs them.

---

## Known pitfalls

| Symptom | Cause | Fix |
|---------|-------|-----|
| `KeyError: 'v'` on image extraction | VML namespace not registered | Already handled in script: `nsmap['v'] = 'urn:schemas-microsoft-com:vml'` |
| Headings render as plain text | Document uses custom style names | Run Step 1 and update `custom_map` in `get_heading_level()` |
| Duplicate columns in tables | Merged cells share one `_tc` element but appear multiple times in `row.cells` | Already handled: deduplication via `id(cell._tc)` |
| `**word1****word2**` in output | Word stored bold text in adjacent runs | Run Step 3 (`fix_asterisks.py`) |
| Images missing | VML-format images not detected | Already handled: script checks both `w:drawing` and `v:imagedata` |
| Images referenced but file missing | `rId` not in relationship map | Check `word/_rels/document.xml.rels`; some images link externally and cannot be extracted |
