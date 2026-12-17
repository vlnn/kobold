from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa.luajit21", reason="the KOReader plugin is tested under LuaJIT")

PLUGIN = Path(__file__).parent.parent / "koreader" / "firstmention.koplugin"
TERMS = "Castor\tDrusus Julius Caesar\nDrusus\tDrusus\nLivia\tLivia\nLivia Drusilla\tLivia\n"

STUBS = (Path(__file__).parent / "lua" / "koreader_stubs.lua").read_text(encoding="utf-8")
READER = (Path(__file__).parent / "lua" / "opened_reader.lua").read_text(encoding="utf-8")


@pytest.fixture
def lua():
    runtime = lupa.LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(f"package.path = '{PLUGIN.as_posix()}/?.lua;' .. package.path")
    return runtime


@pytest.fixture
def core(lua):
    return lua.require("firstmention_core")


def hit(lua, text, start, **extra):
    return lua.table_from({"matched_text": text, "start": start, "end": start + "+", **extra})


def searching(lua, *passes):
    asked = []
    answers = iter(passes)

    def search(pattern):
        asked.append(pattern)
        return lua.table_from(next(answers))

    return search, asked


def marks_of(table) -> list:
    return [(mark.headword, mark.pos0, mark.pos1) for mark in table.values()]


def test_the_terms_file_is_read_line_by_line(core):
    entries = core.parse_terms(TERMS + "broken line\n")
    assert [(each.term, each.headword) for each in entries.values()] == [
        ("Castor", "Drusus Julius Caesar"),
        ("Drusus", "Drusus"),
        ("Livia", "Livia"),
        ("Livia Drusilla", "Livia"),
    ], "each tab-separated line is a term and its headword; anything else is skipped"


@pytest.mark.parametrize(
    ("title", "listed"),
    [
        ("I, Claudius", True),
        ("i claudius", True),
        ("  I,  CLAUDIUS ", True),
        ("Claudius the God", True),
        ("Claudius", False),
        ("Сімнадцять спалахів весни", True),
        ("", False),
        (None, False),
    ],
)
def test_a_book_is_matched_by_its_title(core, title, listed):
    titles = core.parse_titles("I, Claudius\nClaudius the God\nСімнадцять спалахів весни\n")
    assert core.is_listed(title, titles) == listed, f"{title!r} should {'be' if listed else 'not be'} one of the dictionary's books"


def test_the_search_pattern_tries_longer_names_first(core, lua):
    assert core.pattern(lua.table_from(["Livia", "Livia Drusilla", "Castor"])) == "Livia Drusilla|Castor|Livia", (
        "a full name must win over the short name inside it"
    )


@pytest.mark.parametrize(("term", "escaped"), [("A. Silanus", "A\\. Silanus"), ("Julia (elder)", "Julia \\(elder\\)"), ("Livia", "Livia")])
def test_names_are_searched_literally(core, term, escaped):
    assert core.escaped(term) == escaped, f"{term!r} should not act as a regular expression"


@pytest.mark.parametrize(
    ("extra", "whole"),
    [
        ({}, True),
        ({"matched_word_suffix": "'s"}, True),
        ({"matched_word_suffix": "\u2019s"}, True),
        ({"matched_word_suffix": "n"}, False),
        ({"matched_word_prefix": "Pseudo"}, False),
    ],
)
def test_only_whole_words_and_possessives_count(core, lua, extra, whole):
    assert core.is_whole_word(hit(lua, "Livia", "p1", **extra)) == whole, f"a hit with {extra} should {'count' if whole else 'not count'}"


def test_each_headword_is_marked_at_its_first_mention_only(core, lua):
    hits = [
        hit(lua, "Livia", "p1"),
        hit(lua, "Castor", "p2"),
        hit(lua, "Livia Drusilla", "p3"),
        hit(lua, "Drusus", "p4"),
        hit(lua, "Castor", "p5"),
    ]
    search, _ = searching(lua, hits)
    marks = core.first_mentions(search, core.parse_terms(TERMS), 5000, 8)
    assert marks_of(marks) == [("Livia", "p1", "p1+"), ("Drusus Julius Caesar", "p2", "p2+"), ("Drusus", "p4", "p4+")], (
        "later mentions, under any of the person's names, should not be marked"
    )


def test_a_part_of_a_longer_word_is_not_a_mention(core, lua):
    hits = [hit(lua, "Livia", "p1", matched_word_suffix="n"), hit(lua, "Livia", "p2", matched_word_suffix="'s")]
    search, _ = searching(lua, hits)
    assert marks_of(core.first_mentions(search, core.parse_terms(TERMS), 5000, 8)) == [("Livia", "p2", "p2+")], (
        "the first whole-word mention is the one to mark"
    )


def test_a_full_page_of_hits_is_followed_by_a_search_for_the_rest(core, lua):
    crowded = [hit(lua, "Livia", "p1"), hit(lua, "Livia", "p2")]
    search, asked = searching(lua, crowded, [hit(lua, "Castor", "p9")])
    marks = core.first_mentions(search, core.parse_terms(TERMS), 2, 8)
    assert asked == ["Livia Drusilla|Castor|Drusus|Livia", "Castor|Drusus"], "names already found should be left out of the next search"
    assert marks_of(marks) == [("Livia", "p1", "p1+"), ("Drusus Julius Caesar", "p9", "p9+")], (
        "a name crowded out of the first search should still be found"
    )


def test_searching_stops_when_nothing_new_turns_up(core, lua):
    search, asked = searching(lua, [hit(lua, "Livia", "p1", matched_word_suffix="n")] * 2)
    core.first_mentions(search, core.parse_terms(TERMS), 2, 8)
    assert len(asked) == 1, "a search that adds no mark should be the last"


def test_a_looked_up_name_is_no_longer_marked(core, lua):
    marks = lua.table_from([{"headword": "Livia"}, {"headword": "Drusus"}], recursive=True)
    left = core.still_unexplained(marks, lua.table_from({"Livia": True}))
    assert [mark.headword for mark in left.values()] == ["Drusus"], "looking a name up should clear its mark"


@pytest.mark.parametrize(
    ("width", "expected"),
    [(4, [(10, 4)]), (10, [(10, 4), (18, 2)]), (16, [(10, 4), (18, 4)]), (0, [])],
)
def test_an_underline_is_drawn_as_dashes_inside_its_box(core, width, expected):
    assert [(piece.x, piece.w) for piece in core.dashes(10, width, 4).values()] == expected, f"dashes should stay within {width}px"


@pytest.fixture
def reader(lua):
    lua.globals().FILES = lua.table_from({"/dict/claudius.books.txt": "I, Claudius\n", "/dict/claudius.terms.tsv": TERMS})
    painted, shown, saved = lua.execute(STUBS)
    plugin_class = lua.execute((PLUGIN / "main.lua").read_text(encoding="utf-8"))
    hits = lua.table_from([hit(lua, "Livia", "p1"), hit(lua, "Castor", "p2")])
    make = lua.eval(READER)

    def opened(title="I, Claudius"):
        return (*make(plugin_class, hits, painted, saved, title), saved)

    return opened


def test_opening_a_listed_book_finds_and_keeps_its_first_mentions(reader):
    _, _, saved = reader()
    assert marks_of(saved.firstmention.marks) == [("Livia", "p1", "p1+"), ("Drusus Julius Caesar", "p2", "p2+")], (
        "marks should be saved with the book"
    )


def test_only_marks_on_the_visible_page_are_underlined(reader):
    _, paint, _ = reader()
    assert paint() == 2, "one name on screen with a 10px box should get two dashes; the name on a later page none"


def test_looking_a_name_up_removes_its_underline(reader):
    plugin, paint, saved = reader()
    plugin.onWordLookedUp(plugin, "Livia")
    assert paint() == 0 and saved.firstmention.looked_up["Livia"], "a looked-up name should stay unmarked for this book"


def test_a_lookup_by_nickname_clears_the_persons_mark(reader):
    plugin, _, saved = reader()
    plugin.onWordLookedUp(plugin, "Castor")
    assert saved.firstmention.looked_up["Drusus Julius Caesar"], "a nickname should count as a lookup of its headword"


def test_a_book_without_a_dictionary_is_left_alone(reader):
    _, paint, saved = reader("Dying Inside")
    assert paint() == 0 and saved.firstmention is None, "no search and no marks for a book no dictionary lists"


def test_switching_off_stops_underlining(reader):
    plugin, paint, _ = reader()
    plugin.toggle(plugin)
    assert paint() == 0, "a book switched off should show no marks"
