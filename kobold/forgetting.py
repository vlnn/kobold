from __future__ import annotations

from contextlib import closing

from hoard import api
from hoard.contract import Change

from kobold import KIND

FORGOTTEN = "forget"
FORGET = "DELETE FROM sightings WHERE id = ? AND storage = ? AND locator = ?"


def lost(found) -> list:
    return [(sighting.id, sighting.storage, sighting.locator) for sighting in found.sightings if not sighting.reachable]


def forget(founds, ctx) -> list[Change]:
    gone = [row for found in founds for row in lost(found)]
    with closing(api.open_database(KIND, ctx)) as con:
        con.executemany(FORGET, gone)
        con.commit()
    return [Change(book, FORGOTTEN, locator, None) for book, _, locator in gone]


def is_forgetting(change) -> bool:
    return change.kind_of_change == FORGOTTEN
