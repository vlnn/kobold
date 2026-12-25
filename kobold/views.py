from __future__ import annotations

from typing import NamedTuple

SEARCH = ""
STATS = "stats"
FIX = "fix"
READING_THE_DEVICE = (FIX,)
HELP = "help"
ARTICLE = "article"
ANSWER = "answer"
MENU = "menu"
COVER = "cover"
SOURCES = "sources"
EVERY = "#*"
LIST = "list"
RATE = "rate"
NARROWED = ("tag", "retag", "std", "name", "fix", MENU, STATS, HELP, COVER, SOURCES, LIST, RATE)
UNTAGGED_IN_NOOK = "+nook +untagged"
BACK = "← back"
SEARCH_HINT = "Search books · +nook +vault +library +untagged · help"
HINTS = {
    "tag": f"Type to narrow the genres, or name a new one · {BACK}",
    "retag": f"Type to narrow the genres, or name a new one · {BACK}",
    "std": f"Type to narrow the spellings · {BACK}",
    "name": f"Type to narrow the names · {BACK}",
    "fix": f"Type to narrow the steps · {BACK}",
    STATS: f"Type to narrow the stats · +nook +vault +library +untagged · {BACK}",
    SOURCES: f"↩ switches a source on or off · the first row makes the dictionary · {BACK}",
    COVER: f"↩ puts the picture into the book · type to narrow · {BACK}",
    LIST: f"↩ puts the book on the list · type a name for a new one, with / for a sublist · {BACK}",
    RATE: f"↩ gives the book these stars · type 1 to 5 · {BACK}",
    MENU: f"Pick what to do · type to narrow · → do it · {BACK}",
    HELP: f"Type to narrow the help · ↩ opens a line's article · {BACK}",
    ARTICLE: f"Type to search the help again · {BACK}",
    ANSWER: f"Type to search the help again · ↩ opens a line's article · {BACK}",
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


def is_article(view: str) -> bool:
    return name_of(view) == ARTICLE


def is_answer(view: str) -> bool:
    return name_of(view) == ANSWER


def article(number: int) -> str:
    return f"{ARTICLE} {number}"


def article_number(view: str) -> str:
    return " ".join(view.split()[1:2])


def kept(view: str, typed: str) -> str:
    if (is_article(view) or is_answer(view)) and typed.strip():
        return HELP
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


def sources_for(book: str) -> str:
    return f"{SOURCES} #{book}"


def is_sources(view: str) -> bool:
    return name_of(view) == SOURCES


def cover_for(book: str) -> str:
    return f"{COVER} #{book}"


def is_cover(view: str) -> bool:
    return name_of(view) == COVER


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


# a view opened from a menu steps back to that menu, so its way back holds the menu's own: "<length of the view>:<view><typed>"
def behind(menu: Spot) -> tuple:
    return f"{len(menu.backview)}:{menu.backview}{menu.back}", menu.view


def menu_behind(spot: Spot) -> Spot | None:
    length, _, rest = spot.back.partition(":")
    if not (is_menu(spot.backview) and length.isdigit()):
        return None
    return Spot("", spot.backview, rest[int(length) :], rest[: int(length)])
