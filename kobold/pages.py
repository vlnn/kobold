from __future__ import annotations

import html
import time
from pathlib import Path

LINKS = (("index.html", "Gallery"), ("atlas.html", "Atlas"))


def beside(name: str) -> str:
    return (Path(__file__).parent / name).read_text(encoding="utf-8")


def text(told: str) -> str:
    return html.escape(told, quote=True)


def counted(count: int, one: str, many: str | None = None) -> str:
    return f"{count} {one if count == 1 else many or one + 's'}"


def made_on(now: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(now))


def link(page: str, name: str, here: str) -> str:
    marked = ' class="here"' if page == here else ""
    return f'<a href="{page}"{marked}>{name}</a>'


def nav(here: str) -> str:
    return f"<nav>{''.join(link(page, name, here) for page, name in LINKS)}</nav>"


def scripted(names: tuple) -> str:
    return "".join(f"<script>{beside(name)}</script>\n" for name in names)


def document(title: str, style: str, body: str, scripts: tuple) -> str:
    meta = '<meta charset="utf-8"><meta name="viewport" content="width=device-width">'
    head = f"<head>{meta}<title>{text(title)}</title><style>{beside(style)}</style></head>"
    return f'<!doctype html>\n<html lang="en">{head}\n<body>\n{body}\n{scripted(scripts)}</body></html>\n'
