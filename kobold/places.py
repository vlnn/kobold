from __future__ import annotations

NOOK, VAULT, LIBRARY = "nook", "vault", "library"
DEVICE = (NOOK, VAULT)
UNFINISHED = "unfinished"
STAMPABLE = ("EPUB", "FB2")


def default_verb(found) -> str:
    return "open" if found.on(NOOK) else "to_nook"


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


def removable(found) -> bool:
    return on_device(found) and (found.on(LIBRARY) or is_unfinished(found))


def stampable(found) -> bool:
    label = found.entity.fields[-1]
    return on_device(found) and bool(found.tags) and not is_unfinished(found) and label.split(" ")[0] in STAMPABLE


def offers(found) -> list:
    offered = (
        ("to_nook", not found.on(NOOK)),
        ("done", found.on(NOOK)),
        ("fix", found.on(VAULT)),
        ("stamp", stampable(found)),
        ("explain", found.on(NOOK)),
        ("remove", removable(found)),
    )
    return [verb for verb, fits in offered if fits]
