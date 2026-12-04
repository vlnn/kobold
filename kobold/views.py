from __future__ import annotations

from typing import NamedTuple

SEARCH = ""
STATS = "stats"
FIX = "fix"
READING_THE_DEVICE = (FIX,)
HELP = "help"
MENU = "menu"
EVERY = "#*"
NARROWED = ("tag", "retag", "std", "name", "fix", MENU, STATS)
UNTAGGED_IN_NOOK = "+nook +untagged"
BACK = "⎋ back to the search"
SEARCH_HINT = "Search books · +nook +vault +library +untagged · help"
HINTS = {
    "tag": f"Type to narrow the genres, or name a new one · {BACK}",
    "retag": f"Type to narrow the genres, or name a new one · {BACK}",
    "std": f"Type to narrow the spellings · {BACK}",
    "name": f"Type to narrow the names · {BACK}",
    "fix": f"Type to narrow the steps · {BACK}",
    STATS: f"Type to narrow the stats · +nook +vault +library +untagged · {BACK}",
    MENU: f"Pick what to do · type to narrow · {BACK}",
}


class Spot(NamedTuple):
    typed: str = ""
    view: str = SEARCH
    back: str = ""
    backview: str = SEARCH


def name_of(view: str) -> str:
    return view.split()[0] if view.split() else SEARCH


def is_picker(view: str) -> bool:
    words = view.split()
    return len(words) > 1 and words[1].startswith("#")


def reads_the_device(view: str) -> bool:
    return name_of(view) in READING_THE_DEVICE


def narrows(view: str) -> bool:
    return name_of(view) in NARROWED


def kept(view: str, typed: str) -> str:
    return view if narrows(view) or not typed.strip() else SEARCH


def asked(view: str, typed: str) -> str:
    return f"{view} {typed.strip()}" if typed.strip() else view


def hint(view: str) -> str:
    return HINTS.get(name_of(view), f"Type to search · {BACK}") if view else SEARCH_HINT


def of_follow_up(then: str) -> tuple:
    view = " ".join(then.split())
    return (SEARCH, UNTAGGED_IN_NOOK) if view == "tag" else (view, "")


def menu_for(book: str, lead: str) -> str:
    return f"{MENU} #{book} {lead}"


def lead_of(view: str) -> str:
    return " ".join(view.split()[2:3])


def menu_for_all(typed: str) -> str:
    return f"{MENU} {EVERY} {typed.strip()}"


def is_menu(view: str) -> bool:
    return name_of(view) == MENU


def takes_all(view: str) -> bool:
    return view.split()[1:2] == [EVERY]


def searched(view: str) -> str:
    return " ".join(view.split()[2:])


def book_of(view: str) -> str:
    return view.split()[1][1:]
