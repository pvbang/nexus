"""Markdown → HTML (CommonMark + GFM) with inline theme.css."""
from functools import lru_cache
from pathlib import Path

from markdown_it import MarkdownIt
from mdit_py_plugins.tasklists import tasklists_plugin

_HERE = Path(__file__).parent


def theme_dir() -> Path:
    return _HERE / "theme"


def theme_css_path() -> Path:
    return theme_dir() / "theme.css"


def fonts_dir() -> Path:
    # repo_root/assets/fonts (app/documents/ → repo root is parent.parent)
    return _HERE.parent.parent / "assets" / "fonts"


@lru_cache(maxsize=1)
def _theme_css() -> str:
    return theme_css_path().read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _md() -> MarkdownIt:
    # "commonmark" preset + manually enable tables/strikethrough (GFM-like) + task lists.
    md = (
        MarkdownIt("commonmark", {"html": False, "linkify": True, "typographer": True})
        .enable("table")
        .enable("strikethrough")
    )
    md.use(tasklists_plugin, enabled=True)
    return md


def render_body(md_text: str) -> str:
    """Render only the HTML body fragment (without <html>/theme) for inline preview."""
    return _md().render(md_text)


def markdown_to_html(md_text: str, *, title: str | None = None) -> str:
    """Return a standalone UTF-8 HTML document with theme.css embedded inline."""
    body = render_body(md_text)
    head_title = f"<title>{title}</title>" if title else ""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="vi"><head><meta charset="utf-8">'
        f"{head_title}<style>{_theme_css()}</style></head>"
        f"<body>{body}</body></html>"
    )
