# Design: Unified Document Rendering (md / docx / pdf / xlsx)

- **Date:** 2026-06-18
- **Status:** Design approved, ready for implementation plan
- **Goal:** Generate `.md`, `.docx`, `.pdf`, and `.xlsx` documents with consistent typography, clean visual polish, and full Unicode/diacritic glyph coverage across both **backend conversion** and **frontend WYSIWYG previews**.

---

## 1. Context & Current Gaps

Document generation in `app/mcp/tools/data.py` (1,244 lines) evolved ad hoc:
- `generate_pdf` relied on ReportLab with manual regex Markdown parsing and built-in Helvetica/Times fonts lacking extended Unicode glyphs (causing broken diacritics).
- `generate_word_document` used manual regex Markdown parsing and scattered inline styling.
- `generate_excel` (`openpyxl`) supported UTF-8 but applied minimal formatting.
- Frontend (React 19) included Markdown/PDF/DOCX/Code viewers but lacked an XLSX viewer for full 4-format WYSIWYG parity.

## 2. Architectural Decisions

| Area | Decision |
|------|----------|
| Core Pipeline | **Unified Markdown-first pipeline** (single content source) |
| PDF Engine | **WeasyPrint** (HTML + `theme.css` → PDF with full CSS control) |
| DOCX Engine | **Pandoc + `reference.docx`** (replaces regex Markdown parser) |
| XLSX Engine | **`openpyxl` + theme stylesheet** (native spreadsheet model) |
| Style Scope | **One polished default design system** shared across formats |
| Frontend | **WYSIWYG parity** — preview styles match exported files |

## 3. Unified Render Core Architecture

```text
                         ┌──────────────────────────────┐
   Markdown (1 source) → │ render core (markdown-it-py) │ → HTML (CommonMark + GFM)
                         └───────────────┬──────────────┘
                                         │
     ┌───────────────┬───────────────────┼──────────────────┬──────────────────┐
     ▼               ▼                   ▼                  ▼                  ▼
  .md (normalized   HTML + theme.css   HTML + theme.css    reference.docx     openpyxl
   Markdown)        → WeasyPrint       (frontend           (Pandoc)          + theme
                    → .pdf             preview)            → .docx           → .xlsx
```

One visual language lives in two paired artifacts:
1. **`theme.css`** — shared by WeasyPrint PDF rendering and the frontend preview (`@font-face`, typography, headings, tables, code blocks, margins).
2. **`reference.docx`** — styled Word template (`Heading 1–4`, `Normal`, `Code`, `Table`) matched to `theme.css`.

**Bundled Unicode Fonts (`assets/fonts/`):**
- Sans (body & headings): **Noto Sans** (full Latin-extended & diacritic glyph coverage).
- Monospace (code): **JetBrains Mono**.
- Embedded via `@font-face` in WeasyPrint PDFs, bundled in `reference.docx`, and served to the frontend.
- XLSX uses clean cross-platform fonts (Calibri/Arial) with full UTF-8 support.

## 4. Backend Modules

| Module | Responsibility | Dependency |
|--------|----------------|------------|
| `app/documents/theme/` | `theme.css`, `reference.docx`, font files | — |
| `app/documents/render_core.py` | Markdown → HTML (`markdown-it-py` + GFM tables/strikethrough/tasks) | `markdown-it-py` |
| `app/documents/pdf.py` | HTML + `theme.css` → PDF | `weasyprint` |
| `app/documents/docx.py` | Markdown → DOCX via Pandoc + `reference.docx` | `pandoc` binary |
| `app/documents/xlsx.py` | Tabular data → styled XLSX | `openpyxl` |

**Surgical scope:** `generate_pdf`, `generate_word_document`, and `generate_excel` in `data.py` become thin wrappers delegating to `app/documents/*` while keeping all MCP tool names and schemas unchanged. `read_*`, `edit_*`, and `convert_document` remain untouched.

## 5. Frontend WYSIWYG Parity

| Component | Update |
|-----------|--------|
| `MarkdownViewer` / `MarkdownRenderer` | Load bundled Unicode fonts and apply the shared `theme.css` |
| `PdfViewer` (`react-pdf`) | Renders real font-embedded PDFs directly |
| `DocxViewer` (`mammoth`) | Apply matching document theme styles |
| `SpreadsheetViewer` (NEW) | Parse `.xlsx` via SheetJS (`xlsx`) into styled multi-sheet tables |

## 6. Error Handling & Reliability
- Each engine exposes a `check_fn` verifying required binaries/libraries; missing Pandoc or WeasyPrint fails honestly instead of silently outputting broken-font files.
- Rendering errors return explicit diagnostics and never leave zero-byte artifacts on disk.

## 7. Docker & Packaging
Add `pandoc` and WeasyPrint native libraries (`libpango-1.0-0`, `libpangoft2-1.0-0`, `libharfbuzz0b`, `libffi-dev`, `libcairo2`, `libgdk-pixbuf-2.0-0`) to the backend Dockerfile stage, plus `weasyprint` and `markdown-it-py` in `pyproject.toml`.

## 8. Verification Criteria
1. **Golden Markdown fixture** covering H1–H4, bold/italic/inline code, tables, nested lists, blockquotes, fenced code, extended Latin/Unicode diacritics, and emoji exports cleanly to `.md`, `.pdf`, `.docx`, and `.xlsx`.
2. **PDF text extraction** (`pypdf`/`pdfplumber`) confirms extended Unicode text survives intact.
3. **DOCX inspection** (`python-docx`) verifies named heading styles, table counts, and intact Unicode text.
4. **XLSX inspection** (`openpyxl`) verifies header styling and UTF-8 fidelity.
5. **Smoke test** confirms MCP tool registry loading with unchanged schemas.

## 9. Out of Scope (YAGNI)
- Custom multi-brand theme packs.
- PowerPoint generation.
- Custom per-document PDF headers/footers.
