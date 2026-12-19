from __future__ import annotations

from pathlib import Path

from kobold.paths import sidecar_of
from kobold.places import NOOK

SHELF = "kobold"
MARK = "connected.txt"
IN_USE = "✓ dictionary in use on the reader"
WAITING = "○ dictionary made · open the book on the reader to connect it"
MISSING = "– no dictionary"
FAILED = "✗ dictionary connected, but the plugin failed"
OUTDATED = "✗ the firstmention plugin on the reader is older than this kobold · install it again"
EMPTY = "✗ the plugin read no names from"
PLUGIN = 2


def shelf_of(book: Path) -> Path:
    return sidecar_of(book) / SHELF


def is_made(book: Path) -> bool:
    return any(not found.name.startswith(".") for found in shelf_of(book).glob("*.ifo"))


def told(book: Path) -> dict | None:
    try:
        lines = (shelf_of(book) / MARK).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    return dict(line.partition(" ")[::2] for line in lines if line.strip())


def plugin_of(report: dict) -> int:
    version = report.get("plugin", "")
    return int(version) if version.isdigit() else 0


def in_use(report: dict) -> str:
    if "names" in report and plugin_of(report) < PLUGIN:
        return OUTDATED
    if report.get("problem"):
        return f"{FAILED}: {report['problem']}"
    if report.get("names") == "0":
        return f"{EMPTY}: {report.get('terms', 'no terms file')}"
    if "marked" not in report:
        return IN_USE
    return f"{IN_USE} · {report['marked']} of {report.get('names', '?')} names underlined ahead"


def note_at(book: Path) -> str:
    if not is_made(book):
        return MISSING
    report = told(book)
    return WAITING if report is None else in_use(report)


def note(found) -> str:
    locator = found.locator_in(NOOK)
    return note_at(Path(locator)) if locator else ""
