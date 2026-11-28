"""HTML + theme.css → PDF via WeasyPrint with embedded Unicode fonts."""
from pathlib import Path

from app.documents.render_core import markdown_to_html, theme_dir


def pdf_available() -> bool:
    try:
        import weasyprint  # noqa: F401
        return True
    except Exception:
        return False


def render_pdf(md_text: str, out_path: Path, *, title: str | None = None) -> Path:
    try:
        from weasyprint import HTML
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "WeasyPrint is unavailable (missing pango/cairo system libraries). "
            f"Details: {e}"
        ) from e

    html = markdown_to_html(md_text, title=title)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # base_url = theme_dir so relative url("../../../assets/fonts/..") paths in theme.css resolve properly.
    HTML(string=html, base_url=str(theme_dir())).write_pdf(str(out_path))
    return out_path
