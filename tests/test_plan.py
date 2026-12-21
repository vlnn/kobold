from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from kobold.model import Finding, Operation, Placed
from kobold.plan import plan, prefer
from tests.test_lint import named


def genres(**by_fingerprint) -> Callable[[Placed], str]:
    return lambda row: by_fingerprint.get(row.fingerprint, "")


def ops(result: list[Operation]) -> list[tuple[str, str, str]]:
    return [(o.kind, o.src, o.dst) for o in result]


@pytest.mark.parametrize(
    "candidates, winner",
    [
        ([("a.fb2", "fb2", "2001"), ("a.epub", "epub", "2001")], "a.epub"),
        ([("a.pdf", "pdf", "2020"), ("a.fb2", "fb2", "1999")], "a.fb2"),
        ([("a.epub", "epub", "2001"), ("b.epub", "epub", "2014")], "b.epub"),
        ([("00_Inbox/a.epub", "epub", ""), ("01_Fiction/a.epub", "epub", "")], "01_Fiction/a.epub"),
    ],
)
def test_prefer_picks_the_best_copy(candidates, winner):
    rows = [named(Path(p).name, folder=str(Path(p).parent) or "x", format=f, year=y) for p, f, y in candidates]
    for r, (p, _, _) in zip(rows, candidates):
        r.rel_path = p
    assert prefer(rows).rel_path == winner, f"{[c[0] for c in candidates]} should keep {winner}"


def test_exact_duplicates_keep_one_trash_the_rest():
    rows = [
        named("hlaskvyl.epub", folder="00_Inbox/bought", fingerprint="same"),
        named("hlaskvyl.epub", folder="00_Inbox/NOW", fingerprint="same"),
    ]
    findings = [Finding("exact_duplicate", "x", [r.rel_path for r in rows])]

    result = [o for o in plan(rows, findings, genres()) if o.kind == "trash"]

    assert ops(result) == [("trash", "00_Inbox/NOW/hlaskvyl.epub", "")], "identical copies are trash, the first path survives"


def test_title_duplicates_move_losers_to_dups():
    rows = [
        named("Verdigris.fb2", title="Verdigris", format="fb2", fingerprint="a"),
        named("Verdigris.epub", title="Verdigris", format="epub", fingerprint="b"),
    ]
    findings = [Finding("title_duplicate", "x", [r.rel_path for r in rows])]

    result = [o for o in plan(rows, findings, genres()) if o.kind == "dups"]

    assert ops(result) == [("dups", "00_Inbox/Verdigris.fb2", "")], "the less preferred format is set aside for review"


def test_classified_books_move_to_their_destination():
    rows = [
        named(
            "x.epub",
            folder="01_Fiction/01_Sci-Fi_Fantasy/Standalone",
            title="Ash",
            authors="Rowan Teague",
            series="",
            year="2011",
            fingerprint="f",
        ),
        named("y.epub", folder="00_Inbox", title="Ember", authors="Rowan Teague", series="", year="", fingerprint="u"),
    ]
    genre_of = genres(f="fiction/sci-fi_fantasy")

    result = plan(rows, [], genre_of)

    assert ops(result) == [
        (
            "move",
            "01_Fiction/01_Sci-Fi_Fantasy/Standalone/x.epub",
            "01_Fiction/01_Sci-Fi_Fantasy/Teague, Rowan/Teague, Rowan - Ash (2011).epub",
        )
    ], "classified books move; unclassified wait"
    assert result[0].reason == "relocate + rename", "reason should say what changes"


def test_book_already_in_place_is_not_moved():
    folder = "01_Fiction/01_Sci-Fi_Fantasy/Teague, Rowan"
    rows = [
        named(
            "Teague, Rowan - Ash (2011).epub", folder=folder, title="Ash", authors="Rowan Teague", series="", year="2011", fingerprint="f"
        )
    ]

    assert plan(rows, [], genres(f="fiction/sci-fi_fantasy")) == [], "a correctly placed book yields no operation"


def test_series_folder_only_when_several_books():
    common = {"folder": "00_Inbox", "authors": "Rowan Teague", "series": "Grey Tide", "year": ""}
    rows = [
        named("a.epub", title="Ash", series_index="1", fingerprint="a", **common),
        named("b.epub", title="Ember", series_index="2", fingerprint="b", **common),
    ]
    genre_of = genres(a="fiction", b="fiction")

    dsts = [o.dst for o in plan(rows, [], genre_of)]

    assert all("/Grey Tide/" in d for d in dsts), "two books of a series get a series folder"


def test_partials_and_duplicate_losers_are_not_relocated():
    rows = [
        named("p.epub.part", partial=True, fingerprint="p"),
        named("loser.fb2", title="Verdigris", format="fb2", fingerprint="l"),
        named("winner.epub", title="Verdigris", format="epub", fingerprint="w"),
    ]
    findings = [Finding("title_duplicate", "x", ["00_Inbox/loser.fb2", "00_Inbox/winner.epub"])]
    genre_of = genres(p="fiction", l="fiction", w="fiction")

    result = plan(rows, findings, genre_of)

    assert [o.kind for o in result if o.src.endswith("loser.fb2")] == ["dups"], "a duplicate loser gets exactly one operation"
    assert not [o for o in result if o.src.endswith(".part")], "partial downloads are left alone"


def test_books_without_author_stay_where_they_are():
    rows = [named("Хроніки 2.fb2", folder="01_Fiction/01_Sci-Fi_Fantasy/Series/Amber", title="Хроніки 2", authors="", fingerprint="f")]

    assert plan(rows, [], genres(f="fiction/sci-fi_fantasy")) == [], "without an author there is no destination worth moving to"


def test_destination_collisions_are_reported_not_planned():
    common = {"folder": "00_Inbox", "title": "Ash", "authors": "Rowan Teague", "series": "", "year": "2011"}
    rows = [named("one.epub", fingerprint="a", **common), named("two.epub", fingerprint="b", **common)]
    genre_of = genres(a="fiction", b="fiction")

    result = plan(rows, [], genre_of)

    assert [o.kind for o in result] == ["move", "skip"], "the second book cannot take the same destination"
    assert "one.epub" in result[1].reason, "the skip should name the conflicting source"


def test_series_counted_across_article_variants():
    common = {"folder": "00_Inbox", "authors": "Rowan Teague", "year": ""}
    rows = [
        named("a.epub", title="Ash", series="Grey Tide", series_index="1", fingerprint="a", **common),
        named("b.epub", title="Ember", series="The Grey Tide", series_index="2", fingerprint="b", **common),
    ]

    dsts = [o.dst for o in plan(rows, [], genres(a="fiction", b="fiction"))]

    assert all("/Grey Tide/" in d for d in dsts), "both books belong to one series folder named without the article"


SHELF = "01_Fiction/02_Sci-Fi"
QUIET, SHOUTED = "Anderson, Poul", "ANDERSON, POUL"
CORRIDORS = "ANDERSON, POUL - The Corridors of Time (2011).epub"


def anderson(title: str, year: str, folder: str, authors: str = "Poul Anderson", **overrides) -> Placed:
    author = SHOUTED if authors.isupper() else QUIET
    return named(f"{author} - {title} ({year}).epub", folder=folder, title=title, authors=authors, series="", year=year, **overrides)


def andersons(folder: str, shouting: int = 1, quiet: int = 3) -> list[Placed]:
    loud = [anderson(f"Loud {n}", "2011", folder, authors=SHOUTED, fingerprint=f"loud{n}") for n in range(shouting)]
    calm = [anderson(f"Calm {n}", "1979", folder, fingerprint=f"calm{n}") for n in range(quiet)]
    return loud + calm


def sci_fi(row: Placed) -> str:
    return "fiction/sci-fi"


def moved_by(operations: list[Operation], rows: list[Placed]) -> list[Placed]:
    landed = {o.src: o.dst for o in operations if o.kind == "move"}
    for row in rows:
        row.rel_path = landed.get(row.rel_path, row.rel_path)
        row.folder = str(Path(row.rel_path).parent)
    return rows


def test_an_author_spelled_in_capitals_shares_the_folder_of_the_others():
    rows = andersons(f"{SHELF}/{QUIET}")
    assert plan(rows, [], sci_fi) == [], "a card does not tell ANDERSON, POUL from Anderson, Poul: it is one folder, and they are in it"


def test_a_folder_left_in_capitals_is_respelled_once_for_all_its_books():
    rows = andersons(f"{SHELF}/{SHOUTED}")
    first = plan(rows, [], sci_fi)
    assert {o.dst.rsplit("/", 1)[0] for o in first} == {f"{SHELF}/{QUIET}"}, "every book should want the spelling most of them use"
    assert [o.reason for o in first] == ["relocate"] * 4, "only the folder changes"
    assert plan(moved_by(first, rows), [], sci_fi) == [], "and once it is respelled there is nothing left to do"


@pytest.mark.parametrize(
    "shouting, quiet, folder",
    [(1, 3, QUIET), (3, 1, SHOUTED), (2, 2, QUIET), (1, 1, QUIET)],
    ids=["most are quiet", "most shout", "a tie goes to the quiet one", "one of each"],
)
def test_the_spelling_most_books_use_names_the_folder(shouting, quiet, folder):
    wanted = {o.dst.rsplit("/", 1)[0] for o in plan(andersons("00_Inbox", shouting, quiet), [], sci_fi)}
    assert wanted == {f"fiction/sci-fi/{folder}"}, f"{shouting} shouting and {quiet} quiet should all go to {folder}"


def test_tidying_twice_never_moves_the_same_books_back():
    rows = andersons(f"{SHELF}/{QUIET}", shouting=2, quiet=5)
    for _ in range(3):
        rows = moved_by(plan(rows, [], sci_fi), rows)
    assert plan(rows, [], sci_fi) == [], "a plan that was applied should leave nothing to apply"


def test_a_series_spelled_in_two_cases_gets_one_folder():
    common = {"folder": "00_Inbox", "authors": "Poul Anderson", "year": ""}
    rows = [
        named("a.epub", title="Guardians", series="Time Patrol", series_index="1", fingerprint="a", **common),
        named("b.epub", title="Shield", series="Time Patrol", series_index="2", fingerprint="b", **common),
        named("c.epub", title="Year", series="TIME PATROL", series_index="3", fingerprint="c", **common),
    ]
    folders = {o.dst.rsplit("/", 1)[0] for o in plan(rows, [], sci_fi)}
    assert folders == {"fiction/sci-fi/Anderson, Poul/Time Patrol"}, "one series, one folder, in the spelling most books use"


def test_an_accent_typed_two_ways_is_one_folder():
    import unicodedata

    composed, decomposed = "Stanisław Łem", unicodedata.normalize("NFD", "Stanisław Łem")
    common = {"folder": "00_Inbox", "series": "", "year": ""}
    rows = [
        named("a.epub", title="Solaris", authors=composed, fingerprint="a", **common),
        named("b.epub", title="Fiasco", authors=composed, fingerprint="b", **common),
        named("c.epub", title="Eden", authors=decomposed, fingerprint="c", **common),
    ]
    assert len({o.dst.rsplit("/", 1)[0] for o in plan(rows, [], sci_fi)}) == 1, "the same letters should not make two folders"


def test_one_book_fixed_alone_takes_the_spelling_of_the_folder_the_others_are_in():
    loud = anderson("Loud", "2011", "00_Inbox", authors=SHOUTED, fingerprint="loud")
    standing = Counter({f"{SHELF}/{QUIET}": 178})
    (operation,) = plan([loud], [], sci_fi, frozenset({SHELF, *standing}), standing)
    assert operation.dst == f"{SHELF}/{QUIET}/ANDERSON, POUL - Loud (2011).epub", "one book should not rename a folder that 178 are in"


def test_a_book_fixed_alone_in_a_shared_folder_stays_put():
    loud = anderson("Loud", "2011", f"{SHELF}/{QUIET}", authors=SHOUTED, fingerprint="loud")
    standing = Counter({f"{SHELF}/{QUIET}": 178})
    assert plan([loud], [], sci_fi, frozenset({SHELF, *standing}), standing) == [], (
        "it is in its author's folder already, however that is spelled"
    )


def test_a_folder_that_stands_wins_a_tie_with_a_book_that_wants_another_spelling():
    quiet = anderson("Calm", "1979", "00_Inbox", fingerprint="calm")
    standing = Counter({f"{SHELF}/{SHOUTED}": 1})
    (operation,) = plan([quiet], [], sci_fi, frozenset({SHELF, *standing}), standing)
    assert operation.dst.startswith(f"{SHELF}/{SHOUTED}/"), "one book against one book: the folder that is there stays as it is spelled"
