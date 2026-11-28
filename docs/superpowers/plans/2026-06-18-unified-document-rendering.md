# Unified Document Rendering — Implementation Plan

> **For agentic workers:** Use subagent-driven development or sequential plan execution to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate polished, visually consistent `.md`, `.docx`, `.pdf`, and `.xlsx` artifacts with complete Unicode/extended-Latin glyph fidelity from a single Markdown source, while ensuring frontend previews match exported files (WYSIWYG).

**Architecture:** Markdown -> HTML (`markdown-it-py`) -> shared design language (`theme.css` + `reference.docx` + bundled fonts) rendering to PDF (WeasyPrint), DOCX (Pandoc + `reference.docx`), and XLSX (openpyxl styled). Existing MCP tools (`generate_pdf`, `generate_word_document`, `generate_excel`) become thin wrappers over `app/documents/`, **preserving tool names and schemas** so agent integrations remain intact.

**Tech Stack:** Python (`markdown-it-py`, `weasyprint`, `pypandoc`/`pandoc`, `python-docx`, `openpyxl`), React 19 + TypeScript + Tailwind (`xlsx` / SheetJS for spreadsheet preview), Docker (`pandoc` + `libpango`/`libcairo`).

## Global Constraints

- Python dependencies: `python-docx>=1.1.0`, `openpyxl>=3.1.0` (existing) plus `weasyprint>=62`, `markdown-it-py>=3.0`, `mdit-py-plugins>=0.4`, `pypandoc>=1.13`.
- **Preserve tool names and schemas** for `generate_pdf`, `generate_word_document`, `generate_excel`, and `generate_report`. Replace handler internals only.
- **Do not modify** `read_spreadsheet`, `edit_spreadsheet`, `read_document`, `edit_document`, or `convert_document`.
- If a rendering engine binary or system library is absent, gate cleanly via `check_fn` and return an honest error — **never** silently fall back to broken-font output or write empty files on error.
- Resolve output directory via `_get_output_dir()` in `data.py`; preserve `{success, output, data, artifacts}` return shape and `download_url = f"/api/v1/artifacts/download/{filename}"`.
- Bundle open-licensed fonts (`Noto Sans` + `JetBrains Mono`, OFL) inside `assets/fonts/` with zero dependency on host system fonts.
- Tests depending on optional binaries use `pytest.importorskip(...)` or `shutil.which(...)` so local environments without binaries skip cleanly while Docker/CI runs full verification.

---

## File Structure

**New (backend):**
- `app/documents/__init__.py` — public API: `markdown_to_html`, `render_pdf`, `render_docx`, `render_xlsx`, `theme_css_path`, `theme_dir`, `fonts_dir`.
- `app/documents/render_core.py` — Markdown -> HTML (`markdown-it-py` + GFM plugins).
- `app/documents/pdf.py` — HTML + `theme.css` -> PDF (WeasyPrint).
- `app/documents/docx.py` — Markdown -> DOCX (Pandoc + `reference.docx`).
- `app/documents/xlsx.py` — tabular data -> styled XLSX.
- `app/documents/theme/theme.css` — shared typography & layout stylesheet for PDF and frontend preview.
- `app/documents/theme/build_reference_docx.py` — generator script for `reference.docx`.
- `app/documents/theme/reference.docx` — Word style template artifact.
- `assets/fonts/` — `NotoSans-{Regular,Bold,Italic,BoldItalic}.ttf`, `JetBrainsMono-{Regular,Bold}.ttf`.

**Modified (backend):**
- `app/mcp/tools/data.py` — delegate `handle_generate_pdf`, `handle_generate_word_document`, `handle_generate_excel` to `app/documents/`; add `check_fn` gates.
- `app/api/v1/endpoints/artifacts.py` — separate `xlsx`/`xls` into `preview_type="spreadsheet"`.
- `pyproject.toml` — add rendering dependencies.
- `Dockerfile` — install `pandoc` and WeasyPrint system libraries (`libcairo2`, `libpango-1.0-0`, etc.).

**New / Modified (frontend):**
- `frontend/src/components/artifacts/viewers/SpreadsheetViewer.tsx` — new SheetJS viewer.
- `frontend/src/components/artifacts/viewers/index.ts` — export `SpreadsheetViewer`.
- `frontend/src/components/artifacts/FileViewer.tsx` — route `'spreadsheet'` preview type.
- `frontend/src/types/artifacts.ts` — add `'spreadsheet'` to `PreviewType`.
- `frontend/public/fonts/` + `frontend/src/styles/document-theme.css` — bundled fonts matching backend theme.
- `frontend/package.json` — add `xlsx` dependency.

---

## Task 1: Dependencies + Docker System Packages

**Files:**
- Modify: `pyproject.toml`
- Modify: `Dockerfile`
- Create: `tests/test_document_deps.py`

- [ ] **Step 1: Write failing test** verifying `markdown-it-py`, `weasyprint`, `mdit-py-plugins`, and `pypandoc` are declared in `pyproject.toml`.
- [ ] **Step 2: Run test to verify failure.**
- [ ] **Step 3: Add Python dependencies** to `[project] dependencies` in `pyproject.toml`.
- [ ] **Step 4: Add system packages to `Dockerfile`** (`libcairo2`, `libffi-dev`, `libgdk-pixbuf-2.0-0`, `libharfbuzz0b`, `libpango-1.0-0`, `libpangoft2-1.0-0`, `pandoc`).
- [ ] **Step 5: Install locally and verify test passes.**
- [ ] **Step 6: Commit.**

---

## Task 2: Bundle Fonts + `theme.css` + `reference.docx`

**Files:**
- Create: `assets/fonts/` (6 `.ttf` font files)
- Create: `app/documents/theme/theme.css`
- Create: `app/documents/theme/build_reference_docx.py`
- Create: `app/documents/theme/reference.docx`
- Create: `tests/test_document_theme.py`

- [ ] **Step 1: Write failing tests** checking all 6 `.ttf` files exist (`> 10KB`), `theme.css` declares `@font-face` for `Noto Sans` and `JetBrains Mono`, and `reference.docx` exists (`> 1KB`).
- [ ] **Step 2: Verify test fails.**
- [ ] **Step 3: Bundle static OFL font files** (`NotoSans-Regular/Bold/Italic/BoldItalic.ttf`, `JetBrainsMono-Regular/Bold.ttf`) into `assets/fonts/` for full Unicode and extended-Latin diacritic coverage.
- [ ] **Step 4: Author `app/documents/theme/theme.css`** declaring `@font-face` rules relative to `assets/fonts/`, CSS variables (`--ink`, `--muted`, `--accent: #2563eb`, `--border`, `--code-bg`), A4 `@page` pagination counters, and clean typography for headings, code blocks, blockquotes, and tables.
- [ ] **Step 5: Author `app/documents/theme/build_reference_docx.py`** to extract Pandoc's default `reference.docx` and override Word named styles (`Normal`, `Body Text`, `Heading 1-4`, `Title`, `Source Code`, `Verbatim Char`) to match `Noto Sans` / `JetBrains Mono` and `#2563EB`.
- [ ] **Step 6: Run `python -m app.documents.theme.build_reference_docx`** to generate `reference.docx`.
- [ ] **Step 7: Run `python -m pytest tests/test_document_theme.py -v`** -> PASS.
- [ ] **Step 8: Commit.**

---

## Task 3: `render_core` — Markdown -> HTML

**Files:**
- Create: `app/documents/__init__.py`
- Create: `app/documents/render_core.py`
- Create: `tests/test_render_core.py`

**Interfaces:**
- `markdown_to_html(md_text: str, *, title: str | None = None) -> str` — full HTML document with UTF-8 charset and inlined `theme.css`.
- `render_body(md_text: str) -> str` — HTML fragment only.
- `theme_css_path() -> Path`, `theme_dir() -> Path`, `fonts_dir() -> Path`.

- [ ] **Step 1: Write failing tests** verifying headings, tables, extended-Latin Unicode diacritics (e.g., `"\u0103\u00e2\u0111\u00ea\u00f4\u01a1\u01b0"`), bold/italic/code, charset + `@font-face`, strikethrough, and task-list checkboxes.
- [ ] **Step 2: Verify failure.**
- [ ] **Step 3: Create `app/documents/__init__.py`** with lazy `__getattr__` imports for `render_pdf`, `render_docx`, and `render_xlsx`.
- [ ] **Step 4: Create `app/documents/render_core.py`** using `MarkdownIt("commonmark", {"html": False, "linkify": True, "typographer": True}).enable("table").enable("strikethrough")` plus `tasklists_plugin`.
- [ ] **Step 5: Run `python -m pytest tests/test_render_core.py -v`** -> PASS.
- [ ] **Step 6: Commit.**

---

## Task 4: `pdf` — HTML + Theme -> PDF (WeasyPrint)

**Files:**
- Create: `app/documents/pdf.py`
- Create: `tests/test_render_pdf.py`

**Interfaces:**
- `pdf_available() -> bool`
- `render_pdf(md_text: str, out_path: Path, *, title: str | None = None) -> Path` — raises `RuntimeError` if WeasyPrint or system Pango/Cairo libraries are unavailable; resolves font URLs via `base_url=str(theme_dir())`.

- [ ] **Step 1: Write failing tests** (using `pytest.importorskip("weasyprint")` and `pytest.importorskip("pdfplumber")`) asserting PDF creation (`> 2KB`) and lossless Unicode text extraction (`"\u0103\u00e2\u0111\u00ea\u00f4\u01a1\u01b0"`).
- [ ] **Step 2: Verify failure (or clean skip if local WeasyPrint absent).**
- [ ] **Step 3: Implement `app/documents/pdf.py`.**
- [ ] **Step 4: Run tests (full pass verified in Docker).**
- [ ] **Step 5: Commit.**

---

## Task 5: `docx` — Markdown -> DOCX (Pandoc + `reference.docx`)

**Files:**
- Create: `app/documents/docx.py`
- Create: `tests/test_render_docx.py`

**Interfaces:**
- `docx_available() -> bool` (`shutil.which("pandoc") is not None`)
- `render_docx(md_text: str, out_path: Path, *, title: str | None = None) -> Path` — runs `pypandoc.convert_text(..., format="gfm", extra_args=["--from", "gfm", "--to", "docx", "--reference-doc", ...])`; raises `RuntimeError` when `pandoc` is missing.

- [ ] **Step 1: Write failing tests** (skip cleanly if `pandoc` not on `PATH`) verifying Heading styles, table count, and Unicode text fidelity via `python-docx`.
- [ ] **Step 2: Verify failure/skip.**
- [ ] **Step 3: Implement `app/documents/docx.py`.**
- [ ] **Step 4: Run tests.**
- [ ] **Step 5: Commit.**

---

## Task 6: `xlsx` — Tabular Data -> Styled XLSX

**Files:**
- Create: `app/documents/xlsx.py`
- Create: `tests/test_render_xlsx.py`

**Interfaces:**
- `xlsx_available() -> bool`
- `render_xlsx(out_path, *, sheets=None, headers=None, rows=None, title=None) -> Path` — supports both single-sheet (`headers` + `rows` + `title`) and multi-sheet (`sheets=[{name, headers, rows}]`) layouts with accent `#2563EB` bold white header, zebra row shading (`#FAFBFC`), frozen header pane (`A2`), auto-sized column widths (capped at 60), and Unicode-safe `Calibri` font.

- [ ] **Step 1: Write failing tests** verifying single-sheet styling, frozen header, Unicode cell text, and multi-sheet names.
- [ ] **Step 2: Verify failure.**
- [ ] **Step 3: Implement `app/documents/xlsx.py`.**
- [ ] **Step 4: Run `python -m pytest tests/test_render_xlsx.py -v`** -> PASS.
- [ ] **Step 5: Commit.**

---

## Task 7: Wire into `app/mcp/tools/data.py` (Preserve Schemas, Add `check_fn`)

**Files:**
- Modify: `app/mcp/tools/data.py` (`handle_generate_excel`, `handle_generate_pdf`, `handle_generate_word_document`, tool registrations)
- Create: `tests/test_data_tools_render_integration.py`

- [ ] **Step 1: Write failing integration tests** confirming `handle_generate_excel` applies the new styled renderer (`freeze_panes == "A2"`) and `handle_generate_word_document` either succeeds via Pandoc or fails honestly mentioning `pandoc`.
- [ ] **Step 2: Verify failure.**
- [ ] **Step 3: Delegate `handle_generate_excel` to `app.documents.xlsx.render_xlsx`** and remove the legacy `_fill_sheet` helper.
- [ ] **Step 4: Delegate `handle_generate_pdf` to `app.documents.pdf.render_pdf`** and wire `check_fn=_check_pdf_available`.
- [ ] **Step 5: Delegate `handle_generate_word_document` to `app.documents.docx.render_docx`**, wire `check_fn=_check_docx_render_available`, and remove orphaned manual Markdown parser helpers (`_parse_markdown_table`, `_add_formatted_text`) once verified unused.
- [ ] **Step 6: Run tests and confirm registry still loads all three tools with unchanged schemas.**
- [ ] **Step 7: Commit.**

---

## Task 8: Golden Markdown End-to-End Test

**Files:**
- Create: `tests/fixtures/golden.md`
- Create: `tests/test_documents_golden_e2e.py`

- [ ] **Step 1: Create `tests/fixtures/golden.md`** covering headings, bold/italic/strikethrough/inline code, nested lists, GFM task lists, aligned tables, blockquotes, fenced code blocks, and extended Unicode test tokens.
- [ ] **Step 2: Write end-to-end tests** verifying HTML, PDF (when WeasyPrint + pdfplumber installed), DOCX (when Pandoc installed), and XLSX preserve both document structure and extended Unicode characters verbatim.
- [ ] **Step 3: Run `python -m pytest tests/test_documents_golden_e2e.py -v`** -> PASS (with clean skips only where optional binaries are absent).
- [ ] **Step 4: Commit.**

---

## Task 9: Backend `preview_type = "spreadsheet"` for `.xlsx`/`.xls`

Previously `.xlsx`/`.xls` mapped to `"document"`, causing the frontend to route spreadsheets into `DocxViewer` (Mammoth) and fail.

**Files:**
- Modify: `app/api/v1/endpoints/artifacts.py` (`_PREVIEW_EXTENSIONS`)
- Create: `tests/test_preview_type_spreadsheet.py`

- [ ] **Step 1: Write failing test** asserting `_get_preview_type("data.xlsx") == "spreadsheet"`, `_get_preview_type("old.xls") == "spreadsheet"`, while `.docx`/`.pptx` remain `"document"`.
- [ ] **Step 2: Update `_PREVIEW_EXTENSIONS`** to split `"spreadsheet": {"xlsx", "xls"}` from `"document": {"docx", "doc", "pptx", "ppt"}`.
- [ ] **Step 3: Run test** -> PASS.
- [ ] **Step 4: Commit.**

---

## Task 10: Frontend `SpreadsheetViewer` (SheetJS)

**Files:**
- Modify: `frontend/package.json` (add `xlsx`)
- Create: `frontend/src/components/artifacts/viewers/SpreadsheetViewer.tsx`
- Modify: `frontend/src/components/artifacts/viewers/index.ts`
- Modify: `frontend/src/types/artifacts.ts` (add `'spreadsheet'` to `PreviewType`)
- Modify: `frontend/src/components/artifacts/FileViewer.tsx` (lazy import + `case 'spreadsheet'`)

- [ ] **Step 1: Install `xlsx`** in `frontend/package.json`.
- [ ] **Step 2: Add `'spreadsheet'` to `PreviewType`.**
- [ ] **Step 3: Create `SpreadsheetViewer.tsx`** fetching the binary workbook via `getDownloadUrl(filePath, taskId)`, parsing with `XLSX.read(buf, { type: 'array' })`, and rendering multi-sheet tabs plus styled zebra tables with accent headers.
- [ ] **Step 4: Export `SpreadsheetViewer`** from `viewers/index.ts` and route `case 'spreadsheet'` lazily in `FileViewer.tsx`.
- [ ] **Step 5: Run `npm run build --prefix frontend`** -> PASS.
- [ ] **Step 6: Commit.**

---

## Task 11: Frontend Document Theme Matching Backend Fonts

**Files:**
- Create: `frontend/public/fonts/` (copy `NotoSans-*` and `JetBrainsMono-*` from `assets/fonts/`)
- Create: `frontend/src/styles/document-theme.css`
- Modify: `frontend/src/main.tsx` (import `./styles/document-theme.css`)
- Modify: `frontend/src/components/ui/MarkdownRenderer.tsx` (apply `.doc-theme`)
- Modify: `frontend/src/components/artifacts/viewers/DocxViewer.tsx` (apply `.doc-theme`)

- [ ] **Step 1: Copy bundled fonts** from `assets/fonts/` to `frontend/public/fonts/`.
- [ ] **Step 2: Create `frontend/src/styles/document-theme.css`** defining `@font-face` rules for `Noto Sans` and `JetBrains Mono` with `font-display: swap` and `.doc-theme` utility selectors.
- [ ] **Step 3: Import `document-theme.css` in `frontend/src/main.tsx`.**
- [ ] **Step 4: Add `doc-theme` class to `MarkdownRenderer.tsx` and `DocxViewer.tsx`.**
- [ ] **Step 5: Verify `npm run build --prefix frontend`** and confirm `.md`/`.docx` previews render with `Noto Sans` and `JetBrains Mono`.
- [ ] **Step 6: Commit.**

---

## Global Verification

- [ ] Backend unit & integration tests pass (`pytest tests/test_render_*.py tests/test_data_tools_render_integration.py tests/test_preview_type_spreadsheet.py tests/test_documents_golden_e2e.py tests/test_document_theme.py tests/test_document_deps.py -v`).
- [ ] Docker image builds cleanly (`docker build -t nexus-test .`) and runs `test_render_pdf.py` + `test_render_docx.py` with 100% Unicode glyph fidelity.
- [ ] Frontend builds cleanly (`npm run build --prefix frontend`) and previews `.md`, `.pdf`, `.docx`, and `.xlsx` accurately.
- [ ] MCP registry preserves exact tool names and parameter schemas for `generate_pdf`, `generate_word_document`, and `generate_excel`.

## Out of Scope (YAGNI)

- Custom multi-theme white-label branding.
- PowerPoint (`.pptx`) generation.
- Custom PDF headers/footers beyond page numbering.
