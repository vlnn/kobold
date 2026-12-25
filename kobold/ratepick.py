from __future__ import annotations

from hoard.items import Head

from kobold import ratings

SKIP = "skip"
NOT_NOW = "Not now"
NONE = "No rating"
HERE = "it has these"
ON_THE_READER = "given on the reader"
WORDS = {5: "loved it", 4: "liked it", 3: "it was fine", 2: "not for me", 1: "did not like it"}
LEFT = "leave it without stars · type 1 to 5 for the stars"
TAKEN = "take its stars away"


def choice(name: str, title: str, note: str, arg: str) -> Head:
    return Head(f"{ratings.RATE}:{name}", title, note, verb=ratings.RATE, arg=arg)


def noted(given: int, current: int, on_reader: int) -> str:
    marks = ([HERE] if given == current else []) + ([ON_THE_READER] if given == on_reader else [])
    return " · ".join([WORDS[given], *marks])


def star_rows(current: int, on_reader: int) -> list:
    return [choice(str(given), ratings.stars(given), noted(given, current, on_reader), str(given)) for given in range(ratings.MOST, 0, -1)]


def not_now() -> list:
    return [choice(SKIP, NOT_NOW, LEFT, SKIP)]


def none(current: int, after_finish: bool) -> list:
    return [choice("0", NONE, TAKEN, "0")] if current or not after_finish else []


# after Finish the first row asks for nothing, so that ↩ twice still files a book
def rows(current: int, on_reader: int, after_finish: bool = False) -> tuple:
    return (*(not_now() if after_finish else []), *star_rows(current, on_reader), *none(current, after_finish))


# a digit typed is the stars meant; anything else narrows nothing
def narrowed(offered: tuple, typed: str) -> tuple:
    asked = typed.strip()
    return tuple(row for row in offered if row.arg == asked) or offered
