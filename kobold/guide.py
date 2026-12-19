from __future__ import annotations

from typing import NamedTuple

from hoard.items import Head

from kobold import actions

HELP = "help"
EXAMPLE = "example"
READ = "read"
PANE = "helppane"
ASKING = ("?", HELP)
NO_HELP = Head("none", "No help on that", "⎋ goes back to the search")
ACROSS = {"position": "centre", "stretch": "horizontal"}
EXAMPLES_HINT = "The rows are things to type, and what each does"


class Topic(NamedTuple):
    title: str
    note: str
    article: tuple = ()
    examples: tuple = ()


TOPICS = (
    Topic(
        "Type to find books",
        "every word must begin a word of the title, the authors, the series, the year, the format or a genre you set",
        (
            "The field only searches: no word is a command, and nothing changes until you press ↩ on a row.",
            "Every word must match, from its start, a word of the title, the authors, the series, the year, the format or a genre you set. "
            "Case and accents are ignored. The list shows the first 40 books; the footer says when there are more, so add a word.",
            "With nothing typed the list is home: what you are reading, then the books opened and added last.",
        ),
        (
            ("dhalgren", "one book"),
            ("delany epub", "everything by Delany, only the epubs"),
            ("delany 1975", "an author and a year"),
            ("sci-fi", "the books you tagged with a genre that has such a word"),
        ),
    ),
    Topic(
        "+nook  +vault  +library  +untagged",
        "narrow the search to a place, or to books without a genre; click a counter to do the same",
        (
            "A word that starts with + is a filter and can stand anywhere among the others. A place keeps the books that are there; "
            "+untagged keeps the books without a genre you set.",
            "A filter may be cut short while it names only one: +lib, +u. "
            "A click on a counter in the header types it, or takes it out again.",
        ),
        (
            ("+nook", "what you are reading"),
            ("delany +library", "the Delany the library holds"),
            ("+nook +untagged", "nook books that cannot be finished yet"),
        ),
    ),
    Topic(
        "-nook  -vault  -library  -untagged",
        "leave a place out: +library -vault -nook is what the device lacks",
        (
            "A word that starts with - leaves out the books that are in that place, or with -untagged the books that have no genre.",
            "A book in several places is one row, shown at its nearest: nook, then vault, then library. "
            "So leaving places out is how to ask what is only somewhere else.",
        ),
        (
            ("heinlein +library -vault -nook", "the Heinlein the device lacks"),
            ("+vault -library", "vault books the library no longer holds"),
            ("-untagged", "every book that has a genre"),
        ),
    ),
    Topic(
        "↩ on a book",
        "a menu of what can be done with it: open, to the nook, finish, genre, fix, stamp, cover, dictionary, remove, more like it",
        (
            "↩ lists what can be done with the book, the usual thing first and selected, so ↩ ↩ does it. "
            "↑ ↓ pick another, typing narrows the entries, ⎋ goes back to the search.",
            "An entry is there only when it fits: To the nook for a book that is not there, Finish for one that is, "
            "Remove only for a device book the library still holds.",
            "Every batch is one entry in the journal, and undo reverses the last one.",
        ),
        (
            ("dhalgren ↩ ↩", "To the nook, when the book is in the library or the vault"),
            ("+nook ↩ fin ↩", "Finish: typing narrows the menu to it"),
            ("dhalgren ↩ rev ↩", "shows the file in Finder"),
        ),
    ),
    Topic(
        "To the nook · Finish",
        "the nook holds what you are reading: a book comes in from the library or the vault, "
        "and is filed into the vault when you are through",
        (
            "To the nook copies a library book, or moves a vault book, into the nook under its canonical name. "
            "If it has no genre the genre picker follows; ⎋ there keeps it untagged for now.",
            "Finish files a nook book into the vault under its genre and author, "
            "and writes the genre into the file when that setting is on. "
            "A book without a genre gets the picker instead; one without an author stays until it has one.",
        ),
        (
            ("dhalgren ↩ ↩", "To the nook: Dhalgren"),
            ("+nook ⇧↩ fin ↩", "files every nook book that has a genre and an author"),
            ("undo ↩", "takes the last of these back"),
        ),
    ),
    Topic(
        "⇧↩ or ⌘⇧↩",
        "the same menu for every book the search found; so does the last row of a book's menu",
        (
            "⇧↩ lists the actions for every book the search found, not only the 40 shown. Each entry says what it would take: "
            "To the nook · 12 of the 57 books found. The side pane pictures the books, nine covers at most.",
            "It needs a search or a filter, so that nothing takes the whole library by accident.",
        ),
        (
            ("+nook ⇧↩", "Finish · N, and the other actions for the nook books"),
            ("pohl ⇧↩ genre ↩", "one genre for every Pohl"),
            ("heinlein +library -vault -nook ⇧↩ ↩", "copies them all to the nook"),
        ),
    ),
    Topic(
        "⌘↩ genre · ⌘⌥↩ reveal · ⌃↩ more like it",
        "straight to it, past the menu · ⌘Y Quick Look · ⌥⌘C copy the path",
        (
            "These keys act on the selected book without opening its menu. ⌘↩ opens the genre picker, ⌘⌥↩ shows the file in Finder, "
            "⌃↩ lists the books that read most like it.",
            "⌘Y shows the file in Quick Look and ⌥⌘C copies its path. The side pane names the keys the selected row answers.",
        ),
        (
            ("+untagged ⌘↩", "the genre picker for the first book without a genre"),
            ("dhalgren ⌃↩", "the neighbours of Dhalgren"),
            ("dhalgren ⌘Y", "a look inside without opening it"),
        ),
    ),
    Topic(
        "Genres",
        "the vault is laid out by genre: pick one with ⌘↩, accept the suggested ones, or give one to everything a search found",
        (
            "A genre is the first two folder levels of the vault: fiction/sci-fi. The picker offers the genres found there "
            "and the ones listed in the workflow's configuration, the suggested one first. Type to narrow them or to name a new one.",
            "Only genres you set are searchable. A book with a guess shows it with a question mark, and ⇧↩ offers to accept them all.",
        ),
        (
            ("+untagged ⇧↩", "Tag all N without a genre…, or Accept N suggested genres"),
            ("pohl ⇧↩ genre ↩", "Genre for all N…: one genre for every Pohl, tagged or not"),
            ("dhalgren ⌘↩ sci ↩", "picks the genre that has sci in it"),
        ),
    ),
    Topic(
        "Dictionary",
        "a nook book gets a who-is-who dictionary in KOReader, made from its own text · Dictionary… in the menu chooses its sources",
        (
            "When a book goes to the nook, kobold looks its people up on Wikidata and keeps the ones its text names. "
            "Long-press a name in KOReader and it says who that is, by kinship to the narrator when there is one.",
            "Dictionary… lists what the dictionary can be made from. Each Wikidata work of the book's title, the "
            "author's own switched on. The Wikipedia article of each, which explains the people, places and things "
            "it links to that nothing else has explained. A fan wiki of the book's world, switched off because its "
            "first sentences may give the plot away. And each file of the companions folder named after the "
            "book, a glossary or a StarDict dictionary you downloaded. ↩ switches a source on or off, and the first "
            "row makes the dictionary from those that are on. The choice is kept for the book, and after a build "
            "each source says how many entries it gave. "
            "The dictionary is kept in the book's sidecar and travels with it; "
            "the firstmention plugin in KOReader puts it to use, and the side pane says when it has.",
            "A chat model can be asked which person an unclaimed name means, when Let the chat model guess names is on. "
            "It is off unless you turn it on: the guesses are marked as such and are often wrong.",
        ),
        (
            ("+nook ↩ dict ↩", "the sources for the first nook book's dictionary"),
            ("+nook ⇧↩ dict ↩", "Make their dictionaries, for every nook book"),
        ),
    ),
    Topic(
        "Covers",
        "Cover… in a book's menu offers covers from Open Library, Wikipedia and your folder · for a whole search it fills in missing ones",
        (
            "Cover… lists the covers of the book's editions in Open Library, those in the book's own language first, each "
            "with its publisher, year and language; then the pictures of the Wikipedia pages "
            "that title finds (the Ukrainian and Russian ones too for a Cyrillic title), and the newest pictures of your "
            "covers folder when one is set. A Wikipedia picture may be a film poster: its row says which page it is from. "
            "Each row shows its picture and size; ↩ puts it into the epub or fb2 on the reader, "
            "in place of the cover it had. A pdf, djvu or mobi is not rewritten: its picture goes beside it as cover.jpg in "
            "the book's sidecar, where KOReader takes it for the cover. Undo puts everything back as it was.",
            "For every book of a search, Find covers looks only at books with no cover or a poor one: smaller than 300 pixels "
            "on its long side, or not book-shaped. It takes a picture only when Open Library's title and author agree with the "
            "book's, and leaves the rest to you. A pdf shows its first page, which cannot be judged, so pdfs are left to Cover….",
            "KOReader remembers covers it has shown: long-press the book in its file browser and refresh the cached book "
            "information to see the new one.",
        ),
        (
            ("dhalgren ↩ cov ↩", "the covers on offer for Dhalgren"),
            ("+nook ⇧↩ cov ↩", "Find covers for the nook books that lack a good one"),
        ),
    ),
    Topic(
        "Tidy · Fix · the trash",
        "Fix moves a vault book to its home; tidy lists that for the whole device, with copies and junk sent to a trash you can undo",
        (
            "Fix in a book's menu moves it to genre / author / series under its canonical name. Type tidy for the whole device: "
            "one step a row with its reason, Apply N on top. ↩ on a step runs that one alone.",
            "Of several copies of a title the best stays and the rest go to the trash, "
            "a hidden folder on the device that undo can bring back from. "
            "Empty the trash is the one action that cannot be undone.",
        ),
        (
            ("tidy ↩", "what tidying would do, nothing moved yet"),
            ("delany +vault ⇧↩ fix ↩", "fixes the places and names of the Delany in the vault"),
            ("undo ↩", "brings back what the last batch moved or trashed"),
        ),
    ),
    Topic(
        "→ on a row",
        "puts it in the field: a book becomes a search for its title, an action opens, a place in the stats becomes its filter",
        (
            "→ takes the selected row into the field. A book becomes a search for its title, with the +filters already typed kept, "
            "which is a quick way to see its other copies and editions.",
            "On an action row → opens it, as ↩ does. In the stats, → on nook, vault or library types its filter.",
        ),
        (
            ("delany →", "the field becomes the title of the first Delany"),
            ("sta →", "opens the stats"),
        ),
    ),
    Topic(
        "⎋",
        "back to the search from a list such as this one",
        (
            "⎋ leaves a menu, a picker, the help or an article for the search it was opened from, with the field as it was. "
            "In a search it closes the window.",
        ),
        (("help ↩ ⎋", "the help, and back to an empty search"),),
    ),
    Topic(
        "help or ?",
        "this list: type to narrow it · ↩ on a line opens its article, with examples · ? word in the search brings the lines on that word",
        (
            "Every line here that is not an action has an article: a few paragraphs in the side pane and examples as rows. "
            "↩ on the line opens it, and ⎋ goes back to the same lines.",
            "Typing narrows the help to the lines that hold every word. Typing over an article searches the help again.",
            "In the search, ? and a word puts the help lines on that word above the books.",
        ),
        (
            ("? ↩", "the help"),
            ("? genre", "the help lines that mention a genre, above the list"),
            ("help ↩ nook", "the help narrowed to the lines about the nook"),
        ),
    ),
    Topic(
        "update, undo, stats, tidy, spellings, names, models, random",
        "type one, even roughly, and it is the first row",
        (
            "These need no book. Type the name, even roughly (upd, sts, spell), and it is the first row, above the books the word finds. "
            "↩ runs it or opens its list.",
            "Each of them is also a row of this help, under the lines.",
        ),
        (
            ("upd ↩", "reads every place again, in the background"),
            ("sts ↩", "the stats, with bars in the side pane"),
            ("spell ↩", "spellings of one writer or genre that look alike"),
        ),
    ),
)


def line(number: int, topic: Topic) -> Head:
    return Head(f"{HELP}:{number}", topic.title, topic.note, verb=READ)


def lines() -> tuple:
    return tuple(line(number, topic) for number, topic in enumerate(TOPICS))


def explains(row: Head, words: list) -> bool:
    text = f"{row.title} {row.subtitle}".lower()
    return all(word in text for word in words)


def narrowed(rows: tuple, typed: str) -> tuple:
    words = typed.lower().split()
    return tuple(row for row in rows if explains(row, words))


def everything(ctx=None) -> tuple:
    return lines() + actions.every_row(ctx)


def rows(ctx=None, typed: str = "") -> tuple:
    return narrowed(everything(ctx), typed) or (NO_HELP,)


def asked_about(typed: str) -> str:
    first, _, rest = typed.strip().partition(" ")
    return rest.strip() if first.lower() in ASKING else ""


def about(typed: str, ctx=None) -> tuple:
    term = asked_about(typed)
    return narrowed(everything(ctx), term) if term else ()


def number_of(row: Head) -> int:
    return int(row.name.split(":")[1])


def topic_at(number: str) -> Topic | None:
    return TOPICS[int(number)] if number.isdigit() and int(number) < len(TOPICS) else None


def example_rows(topic: Topic | None) -> tuple:
    if topic is None:
        return (NO_HELP,)
    return tuple(Head(f"{EXAMPLE}:{number}", typed, does) for number, (typed, does) in enumerate(topic.examples))


def label(ident: str, text: str, colour: str, font: dict) -> dict:
    return {"id": ident, "type": "label", "text": text, "colour": colour, "font": font, "linebreak": "wordwrap", "constraints": ACROSS}


def panel(topic: Topic | None) -> list:
    if topic is None:
        return []
    paragraphs = [label(f"he_p{number}", text, "labelColor", {"size": 12}) for number, text in enumerate(topic.article)]
    return [
        label("he_title", topic.title, "labelColor", {"size": 15, "weight": "semibold"}),
        label("he_note", topic.note, "secondaryLabelColor", {"size": 11}),
        *paragraphs,
        label("he_hint", EXAMPLES_HINT, "controlAccentColor", {"size": 11}),
    ]
