import os

from hoard.contract import TAGS, Command, Kind, LocalVectors, Standardize, Storage, Verb, lazy

from kobold import demo, timing  # noqa: F401  timing registers the at-exit report
from kobold.places import DEVICE, NOOK, coverable, default_verb, in_nook, removable, stampable
from kobold.roots import INBOXES_SETTING, ROOT_SETTING, SOURCES_SETTING, ground, library_of, nook_of, parent_is_dir, vault_of

# hoard reads its folders from the environment: a workflow switched to the demo is pointed there before anything looks
demo.redirect(os.environ)

DEVICE_BOOK = lazy("kobold.reading", "read_device_book")
UNDO = lazy("kobold.verbs", "undo")
LIKENESS = "kobold-hashed-v1"

IMPORT = Command("Import", "to_nook", off=DEVICE)
FINISH = Command("Finish", "done", keep=in_nook)
REMOVE = Command("Remove", "remove", keep=removable)

KIND = Kind(
    name="kobold",
    keyword="kb",
    storages=(
        Storage("nook", nook_of(ROOT_SETTING), DEVICE_BOOK, mounted=parent_is_dir, sleeps=True),
        Storage("vault", vault_of(ROOT_SETTING), DEVICE_BOOK, sleeps=True),
        Storage("library", library_of(SOURCES_SETTING, INBOXES_SETTING), lazy("kobold.reading", "read_library_book")),
    ),
    fields=("authors", "series", "year", "format"),
    evidence=lazy("kobold.reading", "evidence"),
    labels={"one": "book", "many": "books"},
    nameable=("authors",),
    tags=lazy("kobold.genres", "known_genres"),
    default_verb=default_verb,
    verbs={
        "to_nook": Verb("To the nook", lazy("kobold.verbs", "to_nook"), UNDO),
        "done": Verb("Finish", lazy("kobold.verbs", "done"), UNDO),
        "list": Verb("To a list", lazy("kobold.verbs", "to_list"), UNDO),
        "rate": Verb("Rate", lazy("kobold.ratings", "rate"), lazy("kobold.ratings", "undo")),
        "remove": Verb("Remove", lazy("kobold.verbs", "remove"), UNDO),
        "stamp": Verb("Stamp", lazy("kobold.stamp", "stamp"), lazy("kobold.stamp", "undo")),
        "explain": Verb("Dictionary", lazy("kobold.explain", "explain")),
        "cover": Verb("Cover", lazy("kobold.covers", "cover"), lazy("kobold.covers", "undo")),
        "pull": Verb("Pull into the library", lazy("kobold.pulling", "pull"), lazy("kobold.pulling", "undo")),
    },
    gather="pull",
    lint=lazy("kobold.verbs", "lint"),
    derive={"subjects": lazy("kobold.rules", "subjects")},
    suggest=lazy("kobold.rules", "suggest"),
    tagged=lazy("kobold.rules", "tagged"),
    ground=ground,
    escort=lazy("kobold.sidecars", "escort"),
    last_opened=lazy("kobold.history", "last_opened_id"),
    updated=lazy("kobold.survey", "survey"),
    like=LocalVectors(LIKENESS, lazy("kobold.likeness", "vector")),
    pictured_first=True,
    subtitle=lazy("kobold.subtitle", "subtitle"),
    standards={
        "authors": Standardize(lazy("kobold.standards", "authors"), "; "),
        TAGS: Standardize(lazy("kobold.standards", "genres")),
    },
    commands={
        "nook": Command("Open", "open", on=(NOOK,)),
        "done": FINISH,
        "finish": FINISH,
        "lib": IMPORT,
        "import": IMPORT,
        "remove": REMOVE,
        "trash": REMOVE,
        "stamp": Command("Stamp", "stamp", keep=stampable),
        "dict": Command("Dictionary", "explain", keep=in_nook),
        "cover": Command("Cover", "cover", keep=coverable),
    },
)
