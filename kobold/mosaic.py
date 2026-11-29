from __future__ import annotations

from kobold import cells

PANE = "mosaicpane"
COLUMNS = 3
TILES = 9
TILE_WIDTH, TILE_HEIGHT = 78, 108
GAP = 8
ACROSS = {"position": "centre", "stretch": "horizontal"}
SMALL = {"size": 11}
HINT = "↩ does the selected action to all of them"


def tile(number: int, icon: str | None) -> dict:
    return {
        "id": f"mo_{number}",
        "type": "imageview",
        "resize": "fit",
        "cornerradius": 4,
        "contenttintcolour": "tertiaryLabelColor",
        "image": cells.cover(icon),
    }


def rows_for(count: int) -> int:
    return -(-count // COLUMNS)


def span(cells_across: int, size: int) -> int:
    return cells_across * size + (cells_across - 1) * GAP


def grid(icons: list) -> dict:
    columns, rows = min(COLUMNS, len(icons)), rows_for(len(icons))
    return {
        "id": "mo_grid",
        "type": "view",
        "layout": "grid",
        "cols": columns,
        "rows": rows,
        "spacing": GAP,
        "constraints": {"position": "centre", "size": {"width": span(columns, TILE_WIDTH), "height": span(rows, TILE_HEIGHT)}},
        "components": [tile(number, icon) for number, icon in enumerate(icons)],
    }


def label(ident: str, text: str, colour: str, font: dict) -> dict:
    return {"id": ident, "type": "label", "text": text, "textalign": "centre", "colour": colour, "font": font, "constraints": ACROSS}


def counted(total: int, shown: int) -> str:
    books = "1 book" if total == 1 else f"{total} books"
    return f"{books} · {shown} of them pictured" if total > shown else books


def panel(icons: list, total: int) -> list:
    shown = icons[:TILES]
    if not shown:
        return []
    return [
        grid(shown),
        label("mo_count", counted(total, len(shown)), "labelColor", {"size": 16, "weight": "semibold"}),
        label("mo_hint", HINT, "controlAccentColor", SMALL),
    ]
