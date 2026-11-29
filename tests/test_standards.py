from collections import Counter

import pytest
from hoard.contract import Context, Spelling, Standard

from kobold import standards
from kobold.phonetic import sounds_like
from kobold.roots import vault_of
from kobold.standards import CYRILLIC, LATIN, authors, bare, genres, name_of, sound_pairs

NO_DEVICE = Context(data="", cache="")


def device_with(root, *folders) -> Context:
    for folder in folders:
        (root / folder).mkdir(parents=True, exist_ok=True)
    configured = Context(data="", cache="", config={"KOBOLD_ROOT": str(root)})
    return configured._replace(roots={"vault": tuple(vault_of("KOBOLD_ROOT")(configured))})


def spelled(*pairs) -> list:
    return [Spelling(value, count) for value, count in pairs]


@pytest.mark.parametrize(
    "spellings, expected",
    [
        (
            [("Samuel R. Delany", 3), ("Delany, Samuel R.", 1)],
            [Standard("Delany, Samuel R.", ("Samuel R. Delany",), True)],
        ),
        (
            [("Philip K. Dick", 2), ("PHILIP K. DICK", 5)],
            [Standard("Philip K. Dick", ("PHILIP K. DICK",), True)],
        ),
        (
            [("Stanislaw Lem", 4), ("Stanisław Lem", 1)],
            [Standard("Stanisław Lem", ("Stanislaw Lem",), True)],
        ),
        (
            [("O'Brien, Flann", 2), ("O’Brien, Flann", 1)],
            [Standard("O'Brien, Flann", ("O’Brien, Flann",), True)],
        ),
        (
            [("Королёв, Сергей", 2), ("Королев, Сергей", 1)],
            [Standard("Королёв, Сергей", ("Королев, Сергей",), True)],
        ),
        (
            [("Шевчук, Валерій", 2), ("Валерій Шевчук", 1)],
            [Standard("Шевчук, Валерій", ("Валерій Шевчук",), True)],
        ),
        (
            [("Strugatsky, Arkady", 1), ("Strugatsky Arkady", 1)],
            [Standard("Strugatsky, Arkady", ("Strugatsky Arkady",), True)],
        ),
    ],
)
def test_spellings_that_differ_only_in_case_marks_punctuation_or_order_are_trivial(spellings, expected):
    assert authors(spelled(*spellings), NO_DEVICE) == expected, "such variants should apply on update without asking"


@pytest.mark.parametrize(
    "spellings, expected",
    [
        (
            [("Delany, Samuel R.", 3), ("S. R. Delany", 1)],
            [Standard("Delany, Samuel R.", ("S. R. Delany",))],
        ),
        (
            [("Ursula Le Guin", 5), ("Le Guin, Ursula K.", 2)],
            [Standard("Le Guin, Ursula K.", ("Ursula Le Guin",))],
        ),
        (
            [("Delany", 1), ("Delany, Samuel R.", 2)],
            [Standard("Delany, Samuel R.", ("Delany",))],
        ),
        (
            [("Іванов, Іван Петрович", 1), ("Іванов, Іван", 4)],
            [Standard("Іванов, Іван Петрович", ("Іванов, Іван",))],
        ),
    ],
)
def test_initials_and_missing_names_wait_for_accept_under_the_fullest_spelling(spellings, expected):
    assert authors(spelled(*spellings), NO_DEVICE) == expected, "a fuller spelling should be proposed, not applied"


def test_one_group_can_hold_both_kinds_of_variant():
    found = authors(spelled(("Delany, Samuel R.", 3), ("Samuel R. Delany", 1), ("S. R. Delany", 1)), NO_DEVICE)
    assert found == [
        Standard("Delany, Samuel R.", ("Samuel R. Delany",), True),
        Standard("Delany, Samuel R.", ("S. R. Delany",)),
    ], "the trivial variants apply while the initials wait, both under one standard"


@pytest.mark.parametrize(
    "spellings",
    [
        [("Samuel Delany", 1), ("Sarah Delany", 1)],
        [("Philip K. Dick", 1), ("Philip Roth", 1)],
        [("A. Smith", 1), ("Adam Smith", 1), ("Alice Smith", 1)],
        [("D. Samuel", 1), ("Samuel Delany", 1)],
        [("Delany, Samuel R.", 1)],
        [],
    ],
)
def test_different_people_stay_apart(spellings):
    assert authors(spelled(*spellings), NO_DEVICE) == [], "only one person should be grouped"


def link(latin: str, cyrillic: str) -> Standard:
    return Standard(latin, (cyrillic,), search_only=True)


@pytest.mark.parametrize(
    "spellings, expected",
    [
        ([("Zelazny, Roger", 1), ("Желязни, Роджер", 1)], [link("Zelazny, Roger", "Желязни, Роджер")]),
        ([("Желязны, Роджер", 1), ("Zelazny, Roger", 1)], [link("Zelazny, Roger", "Желязны, Роджер")]),
        ([("Roger Zelazny", 1), ("Роджер Желязни", 1)], [link("Roger Zelazny", "Роджер Желязни")]),
        ([("Dick, Philip K.", 1), ("Дик, Филип", 1)], [link("Dick, Philip K.", "Дик, Филип")]),
        ([("Le Guin, Ursula K.", 1), ("Ле Гуин, Урсула", 1)], [link("Le Guin, Ursula K.", "Ле Гуин, Урсула")]),
    ],
)
def test_the_same_writer_in_two_scripts_is_offered_as_a_link(spellings, expected):
    assert authors(spelled(*spellings), NO_DEVICE) == expected, "a writer in two scripts is one search, two folders"


@pytest.mark.parametrize(
    "spellings",
    [
        [("Smith, Adam", 1), ("Смит, Алиса", 1)],
        [("Green, John", 1), ("Grin, John", 1), ("Грин, Джон", 1)],
        [("Smith, John", 1), ("Смит, Джон", 1), ("Шмидт, Джон", 1), ("Шмит, Джон", 1)],
        [("Dick, Philip", 1), ("Рот, Филип", 1)],
        [("Zelazny, Roger", 1), ("Лем, Станислав", 1)],
    ],
)
def test_a_link_needs_matching_surnames_fitting_given_names_and_no_other_candidate(spellings):
    assert authors(spelled(*spellings), NO_DEVICE) == [], "a doubtful pair is not offered"


def test_links_join_the_standards_of_merge_groups_and_come_after_the_merges():
    found = authors(spelled(("Zelazny, Roger", 2), ("R. Zelazny", 1), ("Желязни, Роджер", 1), ("Роджер Желязни", 1)), NO_DEVICE)
    assert found == [
        Standard("Zelazny, Roger", ("R. Zelazny",)),
        Standard("Желязни, Роджер", ("Роджер Желязни",), True),
        link("Zelazny, Roger", "Желязни, Роджер"),
    ], "each script merges its own variants first; the link joins what each script settles on"


def test_an_existing_author_folder_names_the_standard(tmp_path, context_with):
    from hoard import api
    from hoard.testing import make_epub

    from kobold import KIND

    make_epub(tmp_path / "kobo" / "01_Fiction/02_Sci-Fi/Le Guin, Ursula K." / "The Dispossessed.epub", title="The Dispossessed")
    (tmp_path / "kobo" / "Nook").mkdir()
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(tmp_path / "kobo"), KOBOLD_SOURCES=str(tmp_path / "library")))
    api.update(KIND, ctx)
    found = authors(spelled(("Ursula K. Le Guin", 5), ("Guin, Ursula K. Le", 1), ("Le Guin, Ursula K.", 1)), ctx)
    assert found[0].standard == "Le Guin, Ursula K.", "the vault's folder should win over a more common spelling"


def test_editor_marks_do_not_split_a_writer():
    found = authors(spelled(("Delany, Samuel R. (ed.)", 1), ("Delany, Samuel R.", 1)), NO_DEVICE)
    assert found == [Standard("Delany, Samuel R.", ("Delany, Samuel R. (ed.)",), True)], "(ed.) should not count as a name"


@pytest.mark.parametrize(
    "spellings, expected",
    [
        (
            [("fiction/sci-fi", 3), ("fiction/scifi", 1)],
            [Standard("fiction/sci-fi", ("fiction/scifi",), True)],
        ),
        (
            [("Thrillers", 1), ("thriller", 2)],
            [Standard("thriller", ("Thrillers",), True)],
        ),
        (
            [("fiction/sci-fi_and_fantasy", 1), ("fiction/sci-fi_fantasy", 2)],
            [Standard("fiction/sci-fi_fantasy", ("fiction/sci-fi_and_fantasy",), True)],
        ),
        (
            [("Фантастика", 1), ("фантастика", 3)],
            [Standard("фантастика", ("Фантастика",), True)],
        ),
    ],
)
def test_genres_that_differ_only_in_case_separators_or_plural_are_trivial(spellings, expected):
    assert genres(spelled(*spellings), NO_DEVICE) == expected, "such genres should merge on update"


@pytest.mark.parametrize(
    "spellings, expected",
    [
        (
            [("sci-fi", 2), ("fiction/sci-fi", 1)],
            [Standard("fiction/sci-fi", ("sci-fi",))],
        ),
        (
            [("sf", 2), ("fiction/sci-fi", 1)],
            [Standard("fiction/sci-fi", ("sf",))],
        ),
        (
            [("science fiction", 2), ("scifi", 1)],
            [Standard("scifi", ("science fiction",))],
        ),
    ],
)
def test_a_bare_or_synonymous_genre_waits_for_accept(spellings, expected):
    assert genres(spelled(*spellings), NO_DEVICE) == expected, "a guess about meaning should be proposed, not applied"


@pytest.mark.parametrize(
    "spellings",
    [
        [("fiction/fantasy", 1), ("fiction/sci-fi", 1)],
        [("fantasy", 1), ("fiction/fantasy", 1), ("kids/fantasy", 1)],
        [("fiction/classics", 1), ("nonfiction/classics", 1)],
    ],
)
def test_different_genres_stay_apart(spellings):
    assert genres(spelled(*spellings), NO_DEVICE) == [], "different genres, or an ambiguous leaf, should not merge"


def test_a_vault_folder_names_the_standard_genre(tmp_path):
    ctx = device_with(tmp_path, "01_Fiction/02_SciFi")
    found = genres(spelled(("fiction/scifi", 0), ("fiction/sci-fi", 3)), ctx)
    assert found == [Standard("fiction/scifi", ("fiction/sci-fi",), True)], "the vault's layout should win over tags"


def test_between_two_genre_folders_the_fuller_one_wins(tmp_path):
    ctx = device_with(tmp_path, "01_Fiction/02_SciFi", "01_Fiction/03_Sci-Fi")
    (tmp_path / "01_Fiction/03_Sci-Fi/a.epub").write_bytes(b"")
    (tmp_path / "01_Fiction/03_Sci-Fi/b.fb2").write_bytes(b"")
    (tmp_path / "01_Fiction/02_SciFi/c.epub").write_bytes(b"")
    found = genres(spelled(("fiction/scifi", 0), ("fiction/sci-fi", 0)), ctx)
    assert found == [Standard("fiction/sci-fi", ("fiction/scifi",), True)], "the folder holding more books should win"


def test_an_editor_mark_never_becomes_the_standard():
    found = authors(spelled(("Dozois, Gardner (ed.)", 9), ("Dozois, Gardner", 1)), NO_DEVICE)
    assert found == [Standard("Dozois, Gardner", ("Dozois, Gardner (ed.)",), True)], "the plain name should win over the anthologies"


@pytest.mark.parametrize(
    "spellings, expected",
    [
        ([("Henry James", 1), ("James Henry", 1)], [Standard("Henry James", ("James Henry",))]),
        ([("Шевчук Валерій", 1), ("Валерій Шевчук", 2)], [Standard("Валерій Шевчук", ("Шевчук Валерій",), True)]),
    ],
)
def test_reordered_names_apply_only_when_the_surname_is_certain(spellings, expected):
    assert authors(spelled(*spellings), NO_DEVICE) == expected, "two people with swapped names should not merge silently"


@pytest.mark.parametrize(
    "spellings",
    [
        [("-", 1), ("_", 1), ("&", 1), ("and", 1)],
        [("Fiction/-", 1), ("-", 1), ("Fiction/&", 1)],
    ],
)
def test_genres_without_a_word_stay_apart(spellings):
    assert genres(spelled(*spellings), NO_DEVICE) == [], "placeholder genres should not be merged into anything"


def test_plural_genres_merge_under_the_more_common_spelling():
    found = genres(spelled(("Comics", 3), ("comic", 1)), NO_DEVICE)
    assert found == [Standard("Comics", ("comic",), True)], "the spelling with more books should win"


CROWD = [
    "Zelazny, Roger",
    "Dick, Philip K.",
    "Smith, Adam",
    "Smith, Alice",
    "Green, John",
    "Roger Zelazny",
    "Желязни, Роджер",
    "Дик, Филип",
    "Смит, Адам",
    "Грин, Александр",
    "Рот, Филип",
    "Роджер Желязни",
]


def named(*spellings) -> list:
    return [name_of(Spelling(spelling, 1)) for spelling in spellings]


def every_pair_compared(names: list) -> list:
    latin = [name for name in names if name.script == LATIN]
    cyrillic = [name for name in names if name.script == CYRILLIC]
    pairs = [(a, b) for a in latin for b in cyrillic if sounds_like(bare(a), bare(b))]
    met = Counter(name for pair in pairs for name in pair)
    return [(a, b) for a, b in pairs if met[a] == 1 and met[b] == 1]


@pytest.mark.parametrize("names", [named(*CROWD), named(*reversed(CROWD)), named(*CROWD[:6]), named(*CROWD[6:]), []])
def test_sound_pairs_are_the_ones_comparing_every_latin_name_with_every_cyrillic_one_finds(names):
    assert sound_pairs(names) == every_pair_compared(names), "looking only among surnames that sound alike should find the same pairs"


def test_given_names_are_compared_only_under_surnames_that_sound_alike(mocker):
    fit = mocker.spy(standards, "givens_fit")
    sound_pairs(named("Zelazny, Roger", "Dick, Philip K.", "Green, John", "Желязни, Роджер", "Рот, Филип", "Лем, Станислав"))
    assert fit.call_count == 1, "of nine latin-cyrillic pairs only Zelazny and Желязни share a surname sound"
