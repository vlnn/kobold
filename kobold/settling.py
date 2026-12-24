from __future__ import annotations

import re

from hoard import api
from hoard.items import Item

from kobold import KIND

SURE = 90
SET_TAG = "set_tag"
SUGGESTED = re.compile(r"suggested · (\d+)%")


def choices(rows) -> list:
    return [row for row in rows if isinstance(row, Item) and row.verb == SET_TAG]


def percent(row: Item) -> int:
    found = SUGGESTED.search(row.subtitle or "")
    return int(found.group(1)) if found else 0


def suggested(rows) -> Item | None:
    return next((row for row in choices(rows) if percent(row)), None)


# with nothing suggested and nothing typed the heading leads, where ↩ does nothing: a first genre is not a likely one
def leading(rows, typed: str) -> Item | None:
    return suggested(rows) or next(iter(choices(rows) if typed else []), None)


def sure(rows) -> Item | None:
    found = suggested(rows)
    return found if found and percent(found) >= SURE else None


def picker_of(book_id: str) -> str:
    return f"tag #{book_id} "


def sure_choice(book_id: str, ctx) -> Item | None:
    return sure(api.filter(KIND, picker_of(book_id), ctx).rows)
