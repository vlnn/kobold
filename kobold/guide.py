from __future__ import annotations

from hoard.items import Head

from kobold import actions

HELP = "help"
LINES = (
    ("Type to find books", "every word must begin a word of the title, the authors, the series, the year, the format or a genre you set"),
    ("+nook  +vault  +library  +untagged", "narrow the search to a place, or to books without a genre; click a counter to do the same"),
    ("-nook  -vault  -library  -untagged", "leave a place out: +library -vault -nook is what the device lacks"),
    ("↩ on a book", "a menu of what can be done with it: open, to the nook, finish, genre, fix, stamp, remove, more like it"),
    ("⇧↩ or ⌘⇧↩", "the same menu for every book the search found; so does the last row of a book's menu"),
    ("⌘↩ genre · ⌘⌥↩ reveal · ⌃↩ more like it", "straight to it, past the menu · ⌘Y Quick Look · ⌥⌘C copy the path"),
    ("→ on a row", "puts it in the field: a book becomes a search for its title, an action opens, a place in the stats becomes its filter"),
    ("⎋", "back to the search from a list such as this one"),
    (
        "update, undo, stats, tidy, spellings, names, models, random",
        "type one, even roughly, and it is the first row",
    ),
)


def lines() -> tuple:
    return tuple(Head(f"{HELP}:{number}", title, note) for number, (title, note) in enumerate(LINES))


def rows(ctx=None) -> tuple:
    return lines() + actions.every_row(ctx)
