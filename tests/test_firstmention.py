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


def test_a_dictionary_names_itself_in_its_info_file(core):
    assert (
        core.bookname("StarDict's dict ifo file\nversion=2.4.2\nbookname=I, Claudius (kobold)\nwordcount=3\n") == "I, Claudius (kobold)"
    ), "KOReader knows a dictionary by this name"


@pytest.mark.parametrize(
    ("source", "target", "differs"),
    [
        ({"size": 10, "modification": 5}, None, True),
        ({"size": 10, "modification": 5}, {"size": 10, "modification": 9}, False),
        ({"size": 12, "modification": 5}, {"size": 10, "modification": 9}, True),
        ({"size": 10, "modification": 9}, {"size": 10, "modification": 5}, True),
    ],
)
def test_a_file_is_copied_when_it_is_missing_or_changed(core, lua, source, target, differs):
    there = lua.table_from(target) if target else None
    assert core.differs(lua.table_from(source), there) == differs, f"{source} over {target} should {'copy' if differs else 'stay'}"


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
        ({"matched_word_suffix": ","}, True),
        ({"matched_word_suffix": "\u2019s,"}, True),
        ({"matched_word_suffix": ".\u201d"}, True),
        ({"matched_word_prefix": "\u201c"}, True),
        ({"matched_word_prefix": "("}, True),
        ({"matched_word_suffix": "-born"}, False),
    ],
)
def test_whole_words_count_with_their_possessive_and_punctuation(core, lua, extra, whole):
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
    marks = core.first_mentions(search, core.parse_terms(TERMS), 5000, 24)
    assert marks_of(marks) == [("Livia", "p1", "p1+"), ("Drusus Julius Caesar", "p2", "p2+"), ("Drusus", "p4", "p4+")], (
        "later mentions, under any of the person's names, should not be marked"
    )


def test_a_part_of_a_longer_word_is_not_a_mention(core, lua):
    hits = [hit(lua, "Livia", "p1", matched_word_suffix="n"), hit(lua, "Livia", "p2", matched_word_suffix="'s")]
    search, _ = searching(lua, hits)
    assert marks_of(core.first_mentions(search, core.parse_terms(TERMS), 5000, 24)) == [("Livia", "p2", "p2+")], (
        "the first whole-word mention is the one to mark"
    )


def test_a_search_that_overflows_is_repeated_for_the_names_it_missed(core, lua):
    crowded = [hit(lua, "Livia", "p1"), hit(lua, "Livia", "p2")]
    search, asked = searching(lua, crowded, [hit(lua, "Castor", "p9")], [])
    marks = core.first_mentions(search, core.parse_terms(TERMS), 2, 24)
    assert asked == ["Livia Drusilla|Castor|Drusus|Livia", "Castor", "Drusus"], "the names left over are searched in halves"
    assert marks_of(marks) == [("Livia", "p1", "p1+"), ("Drusus Julius Caesar", "p9", "p9+")], (
        "a name crowded out of the first search is still found"
    )


def test_a_name_too_common_to_get_past_is_given_up(core, lua):
    behind = [hit(lua, "Livia", "p1"), hit(lua, "Livia", "p2")]
    search, asked = searching(lua, behind, behind, behind, behind)
    marks = core.first_mentions(search, core.parse_terms("Livia\tLivia\nCastor\tCastor\n"), 2, 24, lua.eval("function() return false end"))
    assert asked == ["Castor|Livia", "Livia", "Castor"] and marks_of(marks) == [], "each name is tried alone once, then left"


def test_the_number_of_searches_is_bounded(core, lua):
    flood = [hit(lua, "Livia", "p1", matched_word_suffix="n")] * 2
    search, asked = searching(lua, *([flood] * 10))
    core.first_mentions(search, core.parse_terms(TERMS), 2, 3)
    assert len(asked) == 3, "a book that keeps overflowing should not be searched for ever"


def test_only_hits_that_count_are_marked(core, lua):
    hits = [hit(lua, "Livia", "p1"), hit(lua, "Livia", "p7"), hit(lua, "Castor", "p8")]
    search, _ = searching(lua, hits)
    ahead = lua.eval("function(found) return found.start ~= 'p1' end")
    assert marks_of(core.first_mentions(search, core.parse_terms(TERMS), 5000, 24, ahead)) == [
        ("Livia", "p7", "p7+"),
        ("Drusus Julius Caesar", "p8", "p8+"),
    ], "a mention behind the reader is passed over for the next one"


@pytest.mark.parametrize(
    ("names", "marked", "problem", "expected"),
    [
        (150, 43, None, "connected\nplugin 2\nnames 150\nmarked 43\nterms f00.terms.tsv\n"),
        (
            150,
            0,
            "main.lua:12:\n attempt  to index",
            "connected\nplugin 2\nnames 150\nmarked 0\nterms f00.terms.tsv\nproblem main.lua:12: attempt to index\n",
        ),
    ],
)
def test_the_report_for_kobold_is_one_fact_a_line(core, names, marked, problem, expected):
    assert core.report(names, marked, problem, "f00.terms.tsv") == expected, "kobold reads the mark line by line"


def test_the_plugin_and_kobold_agree_on_the_plugins_version(core):
    from kobold import connected

    assert core.VERSION == connected.PLUGIN, "kobold calls a plugin old by this number, so the two are raised together"


def test_names_are_counted_by_headword(core):
    assert core.headword_count(core.parse_terms(TERMS)) == 3, "two spellings of Livia are one name"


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


BOOK = "/books/claudius.fb2"
CARRIED = "/books/claudius.sdr/kobold"
INSTALLED = "/dict/kobold/f00"
IFO = "StarDict's dict ifo file\nversion=2.4.2\nbookname=I, Claudius (kobold)\nwordcount=3\n"


def carried_files() -> dict:
    return {f"{CARRIED}/f00.ifo": IFO, f"{CARRIED}/f00.dict": "text", f"{CARRIED}/f00.terms.tsv": TERMS}


@pytest.fixture
def reader(lua):
    world = lua.globals()
    world.FILES, world.MTIMES, world.WRITES = lua.table_from(carried_files()), lua.table_from({}), 0
    painted, shown, saved = lua.execute(STUBS)
    plugin_class = lua.execute((PLUGIN / "main.lua").read_text(encoding="utf-8"))
    hits = lua.table_from([hit(lua, "Livia", "p1"), hit(lua, "Castor", "p2")])
    make = lua.eval(READER)

    def opened(file=BOOK):
        return (*make(plugin_class, hits, painted, saved, file), saved)

    return opened


def files(lua) -> dict:
    return dict(lua.globals().FILES.items())


def test_opening_a_book_installs_the_dictionary_its_sidecar_carries(reader, lua):
    reader()
    installed = files(lua)
    assert installed[f"{INSTALLED}/f00.ifo"] == IFO and installed[f"{INSTALLED}/f00.dict"] == "text", (
        "KOReader only reads its own dictionary folder"
    )
    assert installed[f"{INSTALLED}/source.txt"] == CARRIED, "the copy remembers the sidecar it came from"


def test_the_dictionary_answers_for_its_own_book_only(reader, lua):
    plugin, _, _ = reader()
    assert list(plugin.ui.dictionary.preferred_dictionaries.values()) == ["I, Claudius (kobold)"], "this book asks its own dictionary first"
    assert lua.globals().SETTINGS["dicts_disabled"][f"{INSTALLED}/f00.ifo"], "and no other book is answered from it"


def test_an_unchanged_dictionary_is_not_copied_again(reader, lua):
    reader()
    after_first = lua.globals().WRITES
    reader()
    assert lua.globals().WRITES - after_first == 1, "only the note of where it came from is written on a second opening"


def test_a_remade_dictionary_replaces_the_installed_one(reader, lua):
    reader()
    world = lua.globals()
    world.FILES[f"{CARRIED}/f00.dict"] = "longer text"
    reader()
    assert files(lua)[f"{INSTALLED}/f00.dict"] == "longer text", "a changed file in the sidecar is copied over"


def test_a_dictionary_whose_book_is_gone_is_cleared_away(reader, lua):
    world = lua.globals()
    world.FILES["/dict/kobold/old/old.ifo"] = IFO
    world.FILES["/dict/kobold/old/source.txt"] = "/books/gone.sdr/kobold"
    world.FILES["/dict/kobold/mine/mine.ifo"] = IFO
    reader()
    left = files(lua)
    assert "/dict/kobold/old/old.ifo" not in left, "a copy whose sidecar no longer exists is removed"
    assert "/dict/kobold/mine/mine.ifo" in left, "a folder the plugin did not make is left alone"


def test_opening_a_book_finds_and_keeps_its_first_mentions(reader):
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


def test_a_book_without_a_dictionary_is_left_alone(reader, lua):
    _, paint, saved = reader("/books/dying inside.epub")
    assert paint() == 0 and saved.firstmention is None, "no search and no marks for a book that carries no dictionary"
    assert not any(path.startswith("/dict/") for path in files(lua)), "and nothing is installed"


def test_switching_off_stops_underlining(reader):
    plugin, paint, _ = reader()
    plugin.toggle(plugin)
    assert paint() == 0, "a book switched off should show no marks"


def test_connecting_a_dictionary_leaves_a_report_in_the_sidecar_for_kobold(reader, lua):
    reader()
    assert files(lua)[f"{CARRIED}/connected.txt"] == "connected\nplugin 2\nnames 3\nmarked 2\nterms f00.terms.tsv\n", (
        "the report syncs back with the book"
    )
    assert f"{INSTALLED}/connected.txt" not in files(lua), "the report is for the sidecar, not for KOReader's folder"


def test_the_report_is_rewritten_only_when_it_changes(reader, lua):
    reader()
    stamp = lua.globals().MTIMES[f"{CARRIED}/connected.txt"]
    reader()
    assert lua.globals().MTIMES[f"{CARRIED}/connected.txt"] == stamp, "rewriting it on every opening would make the sync busy for nothing"


def test_a_failure_in_the_plugin_is_reported_and_not_raised(reader, lua):
    lua.execute("BROKEN = true")
    reader()
    report = files(lua)[f"{CARRIED}/connected.txt"]
    assert report.startswith("connected\nplugin 2\nnames 3\nmarked 0\nterms f00.terms.tsv\nproblem ") and "search broke" in report, (
        "what broke is written where kobold reads it"
    )


def test_a_book_without_a_dictionary_gets_no_mark(reader, lua):
    reader("/books/dying inside.epub")
    assert not any(path.endswith("connected.txt") for path in files(lua)), "nothing was connected"


def test_a_name_behind_the_reader_is_marked_at_its_next_mention(reader, lua):
    _, _, saved = reader()
    assert marks_of(saved.firstmention.marks) == [("Livia", "p1", "p1+"), ("Drusus Julius Caesar", "p2", "p2+")], (
        "both mentions lie at or after the page being read"
    )


def test_mentions_before_the_page_being_read_are_not_marked(reader, lua):
    lua.execute("READING_AT = 500")
    _, _, saved = reader()
    assert marks_of(saved.firstmention.marks) == [("Drusus Julius Caesar", "p2", "p2+")], "Livia was last named behind the reader"


def test_the_status_can_be_read_on_the_device(reader):
    plugin, _, _ = reader()
    assert plugin.status(plugin) == "connected\nplugin 2\nnames 3\nmarked 2\nterms f00.terms.tsv\n", "the menu shows what kobold is told"


APPLE_DOUBLE = "\x00\x05\x16\x07\x00\x02\x00\x00Mac OS X\tATTR\n\x00com.apple.provenance"


def with_mac_leftovers(lua) -> None:
    world = lua.globals()
    for name in ("f00.ifo", "f00.dict", "f00.terms.tsv"):
        world.FILES[f"{CARRIED}/._{name}"] = APPLE_DOUBLE


def test_the_files_macos_leaves_beside_each_file_are_not_the_dictionary(reader, lua):
    with_mac_leftovers(lua)
    plugin, _, saved = reader()
    assert files(lua)[f"{CARRIED}/connected.txt"] == "connected\nplugin 2\nnames 3\nmarked 2\nterms f00.terms.tsv\n", (
        "the real terms are read, not the ._ file that sorts before them"
    )
    assert list(plugin.ui.dictionary.preferred_dictionaries.values()) == ["I, Claudius (kobold)"], (
        "and the real dictionary is the one preferred"
    )


def test_those_files_are_not_copied_into_koreaders_folder(reader, lua):
    with_mac_leftovers(lua)
    reader()
    assert not any("/._" in path for path in files(lua) if path.startswith("/dict/")), "KOReader would take ._f00.ifo for a dictionary"


def test_a_copy_installed_under_such_a_name_is_cleared_away(reader, lua):
    world = lua.globals()
    world.FILES["/dict/kobold/._f00/f00.ifo"] = IFO
    world.FILES["/dict/kobold/._f00/source.txt"] = CARRIED
    reader()
    left = files(lua)
    assert "/dict/kobold/._f00/f00.ifo" not in left and f"{INSTALLED}/f00.ifo" in left, "the mistaken copy goes, the right one is installed"


@pytest.mark.parametrize(("name", "hidden"), [("._f00.ifo", True), (".DS_Store", True), ("f00.ifo", False), ("f.0.ifo", False)])
def test_a_name_that_starts_with_a_dot_is_hidden(core, name, hidden):
    assert core.is_hidden(name) == hidden, f"{name} should {'be' if hidden else 'not be'} passed over"
