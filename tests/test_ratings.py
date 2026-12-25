from __future__ import annotations

import pytest
from hoard import api

from kobold import KIND, facts, gallery, menus, ratepick, ratings, window
from kobold.progress import metadata_of, read_progress, read_review
from tests import test_series
from tests.test_series import DEAD_CITY, NAMES, SHELF, TORON, TOWERS, entry, menu_of, uid
from tests.test_verbs import act, books, found_of, tag, tree
from tests.test_window import ids, rows_of, titles, uid_of, where

reader = test_series.reader
shelf = test_series.shelf

KOREADER = """return {
    ["doc_pages"] = 312,
    ["percent_finished"] = 1,
    ["summary"] = {
        ["modified"] = "2026-10-02",
        ["note"] = "Braces {like these} and a \\"quote\\" stay.",
        ["rating"] = 3,
        ["status"] = "complete",
    },
}
"""
UNRATED = KOREADER.replace('        ["rating"] = 3,\n', "")
NO_SUMMARY = "return { percent_finished = 0.4 }"


def as_lua_reads(lua: str) -> dict:
    lupa = pytest.importorskip("lupa")

    def plain(value):
        return {key: plain(inner) for key, inner in value.items()} if lupa.lua_type(value) == "table" else value

    return plain(lupa.LuaRuntime().execute(lua))


@pytest.mark.parametrize(("given", "shown"), [(5, "★★★★★"), (3, "★★★☆☆"), (1, "★☆☆☆☆"), (0, "")])
def test_a_rating_is_shown_as_stars(given, shown):
    assert ratings.stars(given) == shown, f"{given} should be shown as {shown!r}"


@pytest.mark.parametrize(
    ("lua", "given", "why"),
    [
        (KOREADER, 5, "a rating the reader has is replaced"),
        (UNRATED, 4, "a summary without one gets it"),
        (NO_SUMMARY, 2, "a sidecar without a summary gets one"),
        ("return {}", 1, "and so does an empty one"),
    ],
)
def test_a_rating_is_written_where_koreader_keeps_it(lua, given, why):
    written = ratings.with_rating(lua, given)
    assert read_review(written).rating == given, why
    assert as_lua_reads(written)["summary"]["rating"] == given, "and KOReader should read it as Lua"


@pytest.mark.parametrize("lua", [KOREADER, UNRATED, NO_SUMMARY])
def test_writing_a_rating_leaves_the_rest_of_the_sidecar_as_it_was(lua):
    before, after = as_lua_reads(lua), as_lua_reads(ratings.with_rating(lua, 4))
    after.get("summary", {}).pop("rating", None)
    before.get("summary", {}).pop("rating", None)
    assert {**after, "summary": after["summary"] or None} == {**before, "summary": before.get("summary") or None}, (
        "the progress, the note and the status are the reader's, and stay"
    )


@pytest.mark.parametrize("lua", [KOREADER, UNRATED])
def test_no_rating_takes_it_out_of_the_sidecar(lua):
    written = ratings.with_rating(lua, 0)
    assert "rating" not in as_lua_reads(written)["summary"], "a book without a rating has none for the reader either"
    assert read_review(written).note.startswith("Braces"), "and its note stays"


def test_a_sidecar_already_as_asked_is_not_rewritten():
    assert ratings.with_rating(KOREADER, 3) == KOREADER and ratings.with_rating(UNRATED, 0) == UNRATED, "nothing to change, nothing changed"


def rated(ctx, given: int, *titles_: str) -> str:
    ratings.pick(given, ctx)
    return act(ctx, ratings.RATE, *titles_)


def sidecar_of(reader, title: str):
    return metadata_of(reader / SHELF / NAMES[title])


def test_a_rating_is_kept_by_kobold(shelf):
    rated(shelf, 4, DEAD_CITY, "Nova")
    assert ratings.own(shelf) == {uid(shelf, DEAD_CITY): 4, uid(shelf, "Nova"): 4}, "kobold's own record is the one that counts"


def test_a_rating_is_copied_beside_a_book_the_reader_has_opened(shelf, reader):
    rated(shelf, 4, DEAD_CITY)
    lua = sidecar_of(reader, DEAD_CITY).read_text(encoding="utf-8")
    assert read_review(lua).rating == 4, "the reader's book status page should show the stars"
    assert read_progress(lua).percent == 0.4, "and still know how far the book was read"


def test_a_book_the_reader_never_opened_gets_no_sidecar(shelf, reader):
    rated(shelf, 4, TORON, "Nova")
    assert not sidecar_of(reader, TORON).exists(), "kobold does not make the reader's files, it only writes into them"


def test_undo_takes_a_rating_back(shelf, reader):
    rated(shelf, 2, DEAD_CITY)
    before = tree(reader)
    rated(shelf, 5, DEAD_CITY, TORON)
    api.act(KIND, "undo", [], shelf)
    assert ratings.own(shelf) == {uid(shelf, DEAD_CITY): 2}, "the rating before should be back, and the book that had none has none"
    assert tree(reader) == before, "and the sidecar should read as before"


def test_the_same_rating_again_changes_nothing(shelf, reader):
    rated(shelf, 4, DEAD_CITY)
    before = tree(reader)
    assert rated(shelf, 4, DEAD_CITY).endswith("nothing to do"), "rating a book as it is rated should say so"
    assert tree(reader) == before, "and write nothing"


def test_no_rating_clears_it(shelf, reader):
    rated(shelf, 4, DEAD_CITY)
    rated(shelf, 0, DEAD_CITY)
    assert ratings.own(shelf) == {}, "kobold should forget the rating"
    assert read_review(sidecar_of(reader, DEAD_CITY).read_text(encoding="utf-8")).rating == 0, "and take it from the reader"


def finish(ctx, title: str) -> None:
    act(ctx, "to_nook", title)
    tag(ctx, title, "fiction/sci-fi")
    act(ctx, "done", title)


def can(ctx, title: str) -> list:
    return facts.facts(found_of(ctx, title), ctx)["can"]


def test_only_a_book_that_was_read_can_be_rated(shelf):
    finish(shelf, DEAD_CITY)
    assert ratings.RATE in can(shelf, DEAD_CITY), "a book filed with Finish was read"
    assert ratings.RATE not in can(shelf, TORON), "a book on the shelf that was not is not rated"
    assert ratings.RATE not in can(shelf, "Ubik"), "nor is a book still being read"


def test_a_nook_book_the_reader_calls_finished_can_be_rated(shelf, reader):
    metadata_of(reader / "Nook" / "ubik.epub").parent.mkdir()
    metadata_of(reader / "Nook" / "ubik.epub").write_text(KOREADER, encoding="utf-8")
    assert ratings.RATE in can(shelf, "Ubik"), "read to the end on the reader, it waits for Finish and can be rated meanwhile"


def test_a_rated_book_can_be_rated_again_after_its_finish_was_undone(shelf):
    rated(shelf, 4, TORON)
    assert ratings.RATE in can(shelf, TORON), "a rating should always be open to change"


def test_a_row_shows_its_stars(shelf):
    rated(shelf, 4, DEAD_CITY)
    row = next(row for row in rows_of(window.search("towers", "", shelf)) if row["title.text"] == DEAD_CITY)
    assert "★★★★☆" in row["subtitle.text"], "the stars should stand in the row of the book"
    assert "★" not in books(shelf)[TORON].subtitle, "and a book without a rating shows none"


def picker(ctx, title: str, after: bool = False) -> str:
    return ratings.view_for(uid(ctx, title), after)


def picker_rows(ctx, title: str) -> list:
    return rows_of(window.search("", picker(ctx, title), ctx))


def test_the_picker_offers_five_to_one_and_none(shelf):
    assert [row["title.text"] for row in picker_rows(shelf, DEAD_CITY)] == ["★★★★★", "★★★★☆", "★★★☆☆", "★★☆☆☆", "★☆☆☆☆", ratepick.NONE], (
        "the best first, and a way to leave the book without a rating"
    )


def test_the_picker_says_which_rating_the_book_has(shelf):
    rated(shelf, 4, DEAD_CITY)
    notes = {row["title.text"]: row["subtitle.text"] for row in picker_rows(shelf, DEAD_CITY)}
    assert ratepick.HERE in notes["★★★★☆"] and ratepick.HERE not in notes["★★★★★"], "the row of the book's own rating should say so"


def test_the_picker_says_what_the_reader_has(shelf, reader):
    sidecar_of(reader, DEAD_CITY).write_text(KOREADER, encoding="utf-8")
    notes = {row["title.text"]: row["subtitle.text"] for row in picker_rows(shelf, DEAD_CITY)}
    assert ratepick.ON_THE_READER in notes["★★★☆☆"], "stars given on the reader are a hint for the ones given here"


def pressed(ctx, title: str, choice: str, after: bool = False) -> dict:
    view = picker(ctx, title, after)
    return window.act("default", "", uid_of(ctx, "", choice, view), view, ctx=ctx)


def test_return_in_the_picker_rates_the_book(shelf):
    document = pressed(shelf, DEAD_CITY, "★★★★☆")
    assert ratings.own(shelf) == {uid(shelf, DEAD_CITY): 4}, "↩ on a row should give the book its stars"
    assert ids(document)["notice"]["text"] == f"Rate: {DEAD_CITY} · ★★★★☆", "the footer should say which"
    assert document["variables"]["view"] == "", "and the window should be back at the search"


def test_the_menu_of_a_finished_book_leads_to_the_picker(shelf):
    finish(shelf, DEAD_CITY)
    menu = menu_of(shelf, DEAD_CITY)
    document = window.menu("one", "", entry(menu, menus.LABELS[ratings.RATE])["uid"], *where(menu), shelf)
    assert document["variables"]["view"] == picker(shelf, DEAD_CITY), "Rate… should open the stars"
    assert entry(menu_of(shelf, TORON), menus.LABELS[ratings.RATE]) is None, "and a book that was not read does not offer them"


def finished_in_menu(ctx, title: str) -> dict:
    act(ctx, "to_nook", title)
    tag(ctx, title, "fiction/sci-fi")
    menu = menu_of(ctx, title)
    return window.menu("one", "", entry(menu, "Finish")["uid"], *where(menu), ctx)


def test_finish_asks_how_the_book_was(shelf):
    document = finished_in_menu(shelf, DEAD_CITY)
    assert document["variables"]["view"] == picker(shelf, DEAD_CITY, after=True), "a book just finished is the one to rate"
    assert ids(document)["notice"]["text"] == f"Finish: {DEAD_CITY} · {ratings.ASKED}", "the footer says it was filed and what is asked"
    assert titles(document)[0] == ratepick.NOT_NOW, "and the first row lets Finish stay one key: ↩ again and it is done"


def test_finish_does_not_ask_when_told_not_to(shelf, context_with):
    quiet = shelf._replace(config={**shelf.config, ratings.ON_DONE: "0"})
    document = finished_in_menu(quiet, DEAD_CITY)
    assert not ratings.is_view(document["variables"]["view"]), "with the setting off Finish goes on as it did"


def test_a_book_that_could_not_be_finished_is_not_asked_about(shelf):
    menu = menu_of(shelf, "Ubik", "ubik")
    document = window.menu("one", "", entry(menu, "Finish")["uid"], *where(menu), shelf)
    assert document["variables"]["view"] == f"tag #{uid(shelf, 'Ubik')}", "a book without a genre goes to the genre picker, as before"


@pytest.mark.parametrize(
    ("choice", "kept", "said"), [("★★★★★", 5, "Rate: {book} · ★★★★★ · next in {series}"), (ratepick.NOT_NOW, 0, "next in {series}")]
)
def test_after_the_stars_the_next_book_of_the_series_is_offered(shelf, choice, kept, said):
    finished_in_menu(shelf, DEAD_CITY)
    document = pressed(shelf, DEAD_CITY, choice, after=True)
    assert ratings.of(uid(shelf, DEAD_CITY), shelf) == kept, "the stars are given, or not"
    assert document["variables"]["view"] == f"menu #{uid(shelf, TORON)} to_nook", "and the next book's menu opens, as it did after Finish"
    assert ids(document)["notice"]["text"] == said.format(book=DEAD_CITY, series=TOWERS), "with the footer saying why"


def test_after_the_stars_of_a_book_without_a_next_the_search_is_back(shelf):
    act(shelf, "to_nook", TORON)
    finished_in_menu(shelf, DEAD_CITY)
    document = pressed(shelf, DEAD_CITY, ratepick.NOT_NOW, after=True)
    assert document["variables"]["view"] == "", "the next one is in the nook already, so there is nothing to offer"


def test_rating_a_book_any_other_time_offers_no_next_book(shelf):
    finish(shelf, DEAD_CITY)
    assert pressed(shelf, DEAD_CITY, "★★★★★")["variables"]["view"] == "", "only a book just finished leads on to the next"


def shown(ctx, title: str):
    return next(book for book in gallery.books(ctx) if book.title == title)


def test_the_gallery_shows_kobolds_rating_before_the_readers(shelf, reader):
    sidecar_of(reader, DEAD_CITY).write_text(KOREADER, encoding="utf-8")
    assert shown(shelf, DEAD_CITY).rating == 3, "without one of kobold's the reader's stars are shown"
    ratings.keep({uid(shelf, DEAD_CITY): 5, uid(shelf, "Nova"): 4}, shelf)
    assert shown(shelf, DEAD_CITY).rating == 5, "kobold's own count before the reader's"
    assert shown(shelf, "Nova").rating == 4, "and a book that was never on the reader has them too"
