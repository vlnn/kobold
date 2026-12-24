from __future__ import annotations

import os

NOOK, VAULT, LIBRARY = "nook", "vault", "library"
DEVICE = (NOOK, VAULT)
UNFINISHED = "unfinished"
STAMPABLE = ("EPUB", "FB2")


def on_device(found) -> bool:
    return any(found.on(place) for place in DEVICE)


def device_sightings(found) -> list:
    return [s for s in found.sightings if s.storage in DEVICE and s.reachable and s.locator]


def is_unfinished(found) -> bool:
    return found.entity.fields[-1].endswith(UNFINISHED)


def has_genre(found) -> bool:
    return bool(found.tags)


def in_nook(found) -> bool:
    return found.on(NOOK)


def is_gone(sighting) -> bool:
    return bool(sighting.reachable and sighting.locator) and not os.path.exists(sighting.locator)


def is_still_in_nook(found) -> bool:
    # for a verb to ask: the index keeps a book removed on the reader until the next update
    return any(sighting.storage == NOOK and not is_gone(sighting) for sighting in found.sightings)


def is_lost(found) -> bool:
    # a device that is unplugged comes back; a library folder that is gone may not
    return bool(found.sightings) and all(s.storage == LIBRARY and not s.reachable for s in found.sightings)


def default_verb(found) -> str:
    if is_lost(found):
        return "remove"
    return "open" if found.on(NOOK) else "to_nook"


def removable(found) -> bool:
    return is_lost(found) or (on_device(found) and (found.on(LIBRARY) or is_unfinished(found)))


def stampable(found) -> bool:
    label = found.entity.fields[-1]
    return on_device(found) and bool(found.tags) and not is_unfinished(found) and label.split(" ")[0] in STAMPABLE


def coverable(found) -> bool:
    return on_device(found) and not is_unfinished(found)


def offers(found) -> list:
    offered = (
        ("to_nook", not found.on(NOOK) and not is_lost(found)),
        ("done", found.on(NOOK)),
        ("list", not is_lost(found) and not is_unfinished(found)),
        ("fix", found.on(VAULT)),
        ("stamp", stampable(found)),
        ("cover", coverable(found)),
        ("explain", found.on(NOOK)),
        ("remove", removable(found)),
    )
    return [verb for verb, fits in offered if fits]
