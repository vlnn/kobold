import shutil
import threading
from pathlib import Path

import pytest
from hoard import api
from hoard.items import Head, Item
from hoard.testing import make_epub, make_fb2

from kobold import KIND, coverfile, coverlookup, covers, views, window
from kobold.coverlookup import Candidate
from tests import pictures_made as made

GOOD, OTHER, TINY, OWN = made.jpeg(400, 600), made.png(500, 800), made.png(60, 90), made.png(300, 450)
SMALL, BLANK, LINE, PIXEL = made.png(160, 240), made.jpeg(400, 600, detailed=False), made.jpeg(600, 4), made.jpeg(1, 1)
PRINT = made.jpeg(420, 640)
PICTURES = {"print": PRINT, "good": GOOD, "other": OTHER, "tiny": TINY, "small": SMALL, "blank": BLANK, "line": LINE, "pixel": PIXEL}
NOVA = Candidate("Open Library", "Nova", "Samuel R. Delany", "good")
NOVA_TINY = Candidate("Open Library", "Nova", "Samuel R. Delany", "tiny")
SUPERNOVA = Candidate("Open Library", "Supernova", "Someone Else", "other")


@pytest.fixture
def device(tmp_path) -> Path:
    root = tmp_path / "kobo"
    make_epub(root / "Nook" / "nova.epub", title="Nova", authors=("Samuel R. Delany",), chapters=("Nova text.",))
    make_epub(root / "Nook" / "ubik.epub", title="Ubik", authors=("Philip K Dick",), chapters=("Ubik text.",), cover=GOOD)
    make_epub(root / "Nook" / "tiny.epub", title="Triton", authors=("Samuel R. Delany",), chapters=("Triton text.",), cover=TINY)
    (root / "Nook" / "scan.pdf").write_bytes(b"%PDF-1.4")
    return root


@pytest.fixture
def library(tmp_path) -> Path:
    root = tmp_path / "Calibre Library"
    make_epub(root / "Dhalgren.epub", title="Dhalgren", authors=("Samuel R. Delany",), chapters=("Dhalgren text.",))
    return root


@pytest.fixture
def online(mocker):
    def offered(*candidates):
        look = coverlookup.Lookups(
            search=mocker.Mock(return_value=list(candidates)),
            picture=mocker.Mock(side_effect=PICTURES.__getitem__),
            more=mocker.Mock(return_value=[]),
            editions=mocker.Mock(return_value=[]),
        )
        mocker.patch("kobold.covers.lookups_for", return_value=look)
        return look

    return offered


@pytest.fixture
def ctx(context_with, device, library, tmp_path):
    (tmp_path / "pictures").mkdir()
    settings = context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_COVERS=str(tmp_path / "pictures"))
    ctx = api.context(KIND, settings)
    api.update(KIND, ctx)
    return ctx


def books(ctx) -> dict:
    return {row.title: row for row in api.filter(KIND, "", ctx).rows if isinstance(row, Item)}


def act(ctx, verb: str, *titles: str) -> str:
    return api.act(KIND, verb, [books(ctx)[title].id for title in titles], ctx)


def cover_in(device: Path, name: str) -> bytes:
    return coverfile.current(device / "Nook" / name)


def test_a_book_without_a_cover_gets_the_one_open_library_has_for_it(ctx, device, online):
    online(NOVA)
    assert act(ctx, "cover", "Nova") == "Cover: Nova", "the notification should name the book"
    assert cover_in(device, "nova.epub") == GOOD, "the picture should be in the file on the reader"


@pytest.mark.parametrize(
    ("title", "file", "offered", "why"),
    [
        ("Ubik", "ubik.epub", Candidate("Open Library", "Ubik", "Philip K Dick", "other"), "its cover is good enough"),
        ("Nova", "nova.epub", SUPERNOVA, "the only candidate is another book"),
        ("Nova", "nova.epub", NOVA_TINY, "the only candidate is a poor picture itself"),
    ],
)
def test_the_automatic_pass_leaves_a_book_alone_when(ctx, device, online, title, file, offered, why):
    online(offered)
    before = cover_in(device, file)
    assert act(ctx, "cover", title) == "Cover: nothing to do", f"nothing should be written when {why}"
    assert cover_in(device, file) == before, "and the file keeps what it had"


def test_a_poor_cover_is_replaced(ctx, device, online):
    online(Candidate("Open Library", "Triton", "Samuel R. Delany", "good"))
    act(ctx, "cover", "Triton")
    assert cover_in(device, "tiny.epub") == GOOD, "a 60×90 cover should give way to a good one"


def test_a_better_candidate_is_tried_after_a_poor_one(ctx, device, online):
    online(NOVA_TINY, NOVA)
    act(ctx, "cover", "Nova")
    assert cover_in(device, "nova.epub") == GOOD, "the first good picture of the same book should be taken"


def test_a_book_with_a_good_cover_is_not_even_asked_about(ctx, online):
    look = online(NOVA)
    act(ctx, "cover", "Ubik")
    look.search.assert_not_called()


def test_a_lookup_that_fails_costs_nothing(ctx, device, online, mocker):
    online().search.side_effect = OSError("offline")
    assert act(ctx, "cover", "Nova") == "Cover: nothing to do", "a network failure should be no more than no cover"


def test_undo_puts_the_file_back_to_the_byte(ctx, device, online):
    online(NOVA)
    before = (device / "Nook" / "nova.epub").read_bytes()
    act(ctx, "cover", "Nova")
    assert api.act(KIND, "undo", [], ctx) == "Undid Cover", "undo should name the verb"
    assert (device / "Nook" / "nova.epub").read_bytes() == before, "the book should be exactly as it was"


def test_the_book_stays_the_same_book_in_the_index(ctx, online):
    online(NOVA)
    before = books(ctx)["Nova"].id
    act(ctx, "cover", "Nova")
    assert books(ctx)["Nova"].id == before, "a new cover should not make a new book"


@pytest.mark.parametrize(("title", "offered"), [("Nova", True), ("Ubik", True), ("scan", True), ("Dhalgren", False)])
def test_cover_is_offered_for_every_book_on_the_reader(ctx, title, offered):
    listed = {row.title for row in api.filter(KIND, "cover", ctx).rows if isinstance(row, Item)}
    assert (title in listed) == offered, f"{title} should {'be' if offered else 'not be'} offered a cover"


def picker(ctx, title: str) -> tuple:
    book = books(ctx)[title].id
    return book, window.listed("", views.cover_for(book), ctx).rows


def test_the_picker_lists_every_candidate_with_its_picture_and_size(ctx, online):
    online(NOVA, SUPERNOVA, Candidate("Open Library", "Nova", "Samuel R. Delany", "small"))
    _, rows = picker(ctx, "Nova")
    assert [(row.title, row.subtitle) for row in rows] == [
        ("Open Library", "Nova · Samuel R. Delany · 400×600"),
        ("Open Library", "Supernova · Someone Else · 500×800"),
        ("Open Library", "Nova · Samuel R. Delany · 160×240"),
    ], "the choice is yours, so another book's cover and a small one are listed too"
    assert Path(rows[0].icon).read_bytes() == GOOD, "each row shows the picture it would write"


@pytest.mark.parametrize("junk", ["tiny", "blank", "line", "pixel"])
def test_the_picker_leaves_out_what_is_no_cover_at_all(ctx, online, junk):
    online(Candidate("Open Library", "Nova", "Samuel R. Delany", junk), NOVA)
    _, rows = picker(ctx, "Nova")
    assert [row.subtitle for row in rows] == ["Nova · Samuel R. Delany · 400×600"], f"a {junk} picture should not be offered"


def test_the_automatic_pass_passes_over_an_empty_picture(ctx, device, online):
    online(Candidate("Open Library", "Nova", "Samuel R. Delany", "blank"), NOVA)
    act(ctx, "cover", "Nova")
    assert cover_in(device, "nova.epub") == GOOD, "the first drawn picture of the same book should be taken"


def test_pictures_are_fetched_side_by_side(ctx, online):
    look = online(NOVA, SUPERNOVA)
    together = threading.Barrier(2, timeout=5)
    look.picture.side_effect = lambda url: (together.wait(), PICTURES[url])[1]
    assert len(picker(ctx, "Nova")[1]) == 2, "two downloads that each wait for the other only finish when run at once"


def test_your_own_pictures_are_offered_too(ctx, online, tmp_path):
    online()
    (tmp_path / "pictures" / "mine.png").write_bytes(OWN)
    (tmp_path / "pictures" / "notes.txt").write_text("not a picture")
    _, rows = picker(ctx, "Nova")
    assert [(row.title, row.subtitle) for row in rows] == [("mine.png", "your picture · 300×450")], (
        "pictures of the covers folder are candidates"
    )


def test_the_picker_says_when_there_is_nothing(ctx, online):
    online()
    _, rows = picker(ctx, "Nova")
    assert [type(row) for row in rows] == [Head] and rows[0].title == "No covers found", "an empty list should explain itself"


def test_the_candidates_are_looked_up_once(ctx, online):
    look = online(NOVA)
    picker(ctx, "Nova")
    picker(ctx, "Nova")
    assert look.search.call_count == 1, "redrawing the list should not ask Open Library again"


def uid_of(document: dict, title: str) -> str:
    return next(row["uid"] for row in document["update"]["ids"]["books"]["data"]["src"] if row["title.text"] == title)


def chosen_in_menu(ctx, title: str, entry: str) -> dict:
    book = books(ctx)[title].id
    menu = window.menu("one", "", book, ctx=ctx)
    variables = menu["variables"]
    return window.menu("one", "", uid_of(menu, entry), variables["view"], variables["back"], variables["backview"], ctx)


def test_cover_in_a_books_menu_opens_the_picker(ctx, online):
    online(NOVA)
    document = chosen_in_menu(ctx, "Nova", "Cover…")
    assert document["variables"]["view"] == views.cover_for(books(ctx)["Nova"].id), "the menu entry should lead to the candidates"
    variables = document["variables"]
    back = window.leave(variables["view"], variables["back"], variables["backview"], ctx)
    assert back["variables"]["view"].startswith(f"menu #{books(ctx)['Nova'].id} "), "and a step back should return to the book's menu"


def test_return_on_a_candidate_writes_it_even_over_a_good_cover(ctx, device, online):
    online(Candidate("Open Library", "Ubik", "Philip K Dick", "other"))
    picking = chosen_in_menu(ctx, "Ubik", "Cover…")
    view = picking["variables"]["view"]
    document = window.act("default", "", uid_of(picking, "Open Library"), view, ctx=ctx)
    assert cover_in(device, "ubik.epub") == OTHER, "what you pick is written, whatever was there"
    assert document["update"]["ids"]["notice"]["text"] == "Cover: Ubik", "and the footer says so"
    assert document["variables"]["view"] == "", "the window goes back to the search"


def test_a_pick_is_used_once(ctx, device, online):
    online(Candidate("Open Library", "Ubik", "Philip K Dick", "other"))
    book = books(ctx)["Ubik"].id
    covers.pick(book, picker(ctx, "Ubik")[1][0].icon, ctx)
    act(ctx, "cover", "Ubik")
    assert not covers.picks_of(book, ctx).exists(), "the pick and the cached candidates should be cleared"
    assert act(ctx, "cover", "Ubik") == "Cover: nothing to do", "so a later automatic pass leaves the good cover alone"


def test_old_kept_copies_are_thinned(tmp_path):
    for n in range(5):
        (tmp_path / f"{n}.epub").write_text("x")
        shutil.copystat(tmp_path / f"{n}.epub", tmp_path / f"{n}.epub")
    covers.thinned(tmp_path, most=2)
    assert len(list(tmp_path.iterdir())) == 2, "only the newest copies for undo are kept"


def test_the_window_shows_the_new_cover(ctx, online):
    online(Candidate("Open Library", "Ubik", "Philip K Dick", "other"))
    assert Path(books(ctx)["Ubik"].icon).read_bytes() == GOOD, "before, the row shows the cover the file has"
    covers.pick(books(ctx)["Ubik"].id, picker(ctx, "Ubik")[1][0].icon, ctx)
    act(ctx, "cover", "Ubik")
    assert Path(books(ctx)["Ubik"].icon).read_bytes() == OTHER, "afterwards it should show the new one, not a remembered thumbnail"


def test_a_picture_readers_may_not_show_is_not_offered(ctx, online, tmp_path):
    online()
    (tmp_path / "pictures" / "mine.webp").write_bytes(made.webp(300, 450))
    assert [type(row) for row in picker(ctx, "Nova")[1]] == [Head], "only jpeg and png are put into books"


def test_quick_look_on_a_candidate_shows_its_picture(ctx, online, mocker):
    online(NOVA)
    popen = mocker.patch("kobold.window.subprocess.Popen")
    book, rows = picker(ctx, "Nova")
    window.look("", "cover:0", views.cover_for(book), ctx=ctx)
    assert popen.call_args.args[0] == ["qlmanage", "-p", rows[0].icon], "⌘Y should open the candidate, large, before you pick it"


def test_a_candidate_is_drawn_with_its_picture_in_the_list_and_the_pane(ctx, online):
    online(NOVA)
    book, rows = picker(ctx, "Nova")
    document = window.search("", views.cover_for(book), ctx)
    (shown,) = document["update"]["ids"]["books"]["data"]["src"]
    assert shown["cover.image"] == {"type": "file", "src": rows[0].icon}, (
        "the row, and the pane that copies it, should show the picture and not a stock symbol"
    )
    assert shown["action"], "and the pane should say what ↩ does"


PDF = "Nook/scan.pdf"
SIDE = "Nook/scan.sdr"


def pick_for(ctx, title: str, picture: bytes, tmp_path) -> None:
    chosen = tmp_path / "chosen.jpg"
    chosen.write_bytes(picture)
    covers.pick(books(ctx)[title].id, str(chosen), ctx)


def test_a_pdf_gets_its_cover_beside_it_where_koreader_looks(ctx, device, tmp_path):
    before = (device / PDF).read_bytes()
    pick_for(ctx, "scan", GOOD, tmp_path)
    assert act(ctx, "cover", "scan") == "Cover: scan", "the notification should name the book"
    assert (device / SIDE / "cover.jpg").read_bytes() == GOOD, "the picture goes into the sidecar as cover.jpg"
    assert (device / PDF).read_bytes() == before, "and the pdf itself is not rewritten"


def test_kobold_shows_that_cover_for_the_pdf(ctx, tmp_path):
    assert books(ctx)["scan"].icon is None, "a pdf has no picture of its own"
    pick_for(ctx, "scan", GOOD, tmp_path)
    act(ctx, "cover", "scan")
    assert Path(books(ctx)["scan"].icon).read_bytes() == GOOD, "the window should show what the reader will"


def test_the_automatic_pass_leaves_a_pdf_to_the_picker(ctx, device, online):
    online(Candidate("Open Library", "scan", "", "good"))
    assert act(ctx, "cover", "scan") == "Cover: nothing to do", "its first page cannot be judged, so nothing is assumed"
    assert not (device / SIDE).exists(), "and no sidecar is made for it"


def test_undo_takes_a_first_sidecar_cover_away(ctx, device, tmp_path):
    pick_for(ctx, "scan", GOOD, tmp_path)
    act(ctx, "cover", "scan")
    api.act(KIND, "undo", [], ctx)
    assert not (device / SIDE / "cover.jpg").exists(), "there was none before"
    assert books(ctx)["scan"].icon is None, "and the window forgets it too"


def test_undo_puts_the_previous_sidecar_cover_back(ctx, device, tmp_path):
    (device / SIDE).mkdir()
    (device / SIDE / "cover.png").write_bytes(OTHER)
    pick_for(ctx, "scan", GOOD, tmp_path)
    act(ctx, "cover", "scan")
    assert [path.name for path in (device / SIDE).iterdir()] == ["cover.jpg"], "the new cover replaces the old"
    api.act(KIND, "undo", [], ctx)
    assert {path.name: path.read_bytes() for path in (device / SIDE).iterdir()} == {"cover.png": OTHER}, "undo restores the one you had"


def test_a_cover_beside_an_epub_is_the_one_kobold_shows(ctx, device):
    (device / "Nook" / "ubik.sdr").mkdir()
    (device / "Nook" / "ubik.sdr" / "cover.png").write_bytes(OTHER)
    (device / "Nook" / "ubik.epub").touch()
    api.update(KIND, ctx)
    assert Path(books(ctx)["Ubik"].icon).read_bytes() == OTHER, "KOReader prefers the sidecar cover, so kobold shows that"


def test_a_kept_copy_returns_across_drives(tmp_path, mocker):
    mocker.patch("os.replace", side_effect=OSError(18, "Cross-device link"))
    saved, target = tmp_path / "kept.epub", tmp_path / "book.epub"
    saved.write_text("before")
    target.write_text("after")
    covers.brought_back(saved, target)
    assert target.read_text() == "before" and not saved.exists(), "the Mac's copy is copied onto the card, not renamed there"


def test_a_book_that_cannot_be_rewritten_gets_its_cover_beside_it(ctx, device, tmp_path):
    make_fb2(device / "Nook" / "wide.fb2", title="Wide", body="Text in sixteen bits.", encoding="utf-16")
    api.update(KIND, ctx)
    before = (device / "Nook" / "wide.fb2").read_bytes()
    pick_for(ctx, "Wide", GOOD, tmp_path)
    assert act(ctx, "cover", "Wide") == "Cover: Wide", "the book should still get its cover"
    assert (device / "Nook" / "wide.sdr" / "cover.jpg").read_bytes() == GOOD, "in the sidecar, as for a pdf"
    assert (device / "Nook" / "wide.fb2").read_bytes() == before, "and the file is left as it was"


WIKI_NOVA = Candidate("Wikipedia (en)", "Nova (novel)", "1968 novel by Samuel R. Delany", "other")


def test_wikipedia_pictures_follow_open_librarys_in_the_picker(ctx, online):
    online(NOVA).more.return_value = [WIKI_NOVA]
    _, rows = picker(ctx, "Nova")
    assert [(row.title, row.subtitle) for row in rows] == [
        ("Open Library", "Nova · Samuel R. Delany · 400×600"),
        ("Wikipedia (en)", "Nova (novel) · 1968 novel by Samuel R. Delany · 500×800"),
    ], "each says where it is from and what page it illustrates"


def test_the_automatic_pass_never_takes_a_wikipedia_picture(ctx, device, online):
    look = online()
    look.more.return_value = [Candidate("Wikipedia (en)", "Nova", "Samuel R. Delany", "good")]
    assert act(ctx, "cover", "Nova") == "Cover: nothing to do", "a page's picture may be a film poster, so it is yours to pick"
    look.more.assert_not_called()


def test_one_source_failing_leaves_the_other(ctx, online):
    look = online(NOVA)
    look.more.side_effect = OSError("wikipedia is away")
    assert len(picker(ctx, "Nova")[1]) == 1, "Open Library's candidates should still be listed"


def test_a_picture_that_will_not_download_is_left_out(ctx, online):
    look = online(NOVA, Candidate("Open Library", "Nova", "Samuel R. Delany", "missing"))
    look.picture.side_effect = lambda url: PICTURES[url] if url in PICTURES else (_ for _ in ()).throw(OSError("404"))
    assert len(picker(ctx, "Nova")[1]) == 1, "the rest of the list should not be lost with it"


WORK = Candidate("Open Library", "Nova", "Samuel R. Delany", "tiny", "/works/OL56833W")
PRINTED = [
    Candidate("Open Library", "Nova", "Gollancz · 2001 · eng", "print", "/books/OL1M", "eng"),
    Candidate("Open Library", "Нова", "Folio · 2019 · ukr", "small", "/books/OL2M", "ukr"),
    Candidate("Open Library", "Nova", "Bantam · 1969 · eng", "good", "/books/OL3M", "eng"),
]


def test_the_picker_lists_the_covers_of_a_works_editions_before_its_own(ctx, online):
    look = online(WORK, SUPERNOVA)
    look.editions.return_value = PRINTED
    _, rows = picker(ctx, "Nova")
    assert [row.subtitle for row in rows] == [
        "Nova · Gollancz · 2001 · eng · 420×640",
        "Нова · Folio · 2019 · ukr · 160×240",
        "Nova · Bantam · 1969 · eng · 400×600",
        "Supernova · Someone Else · 500×800",
    ], "editions in the order they came, then the works themselves; the work's own tiny cover is left out"
    assert look.editions.call_args.args == ("/works/OL56833W", ("eng",)), (
        "only the work that is this book is opened, with the book's language"
    )


def test_the_first_work_is_opened_when_none_is_surely_the_book(ctx, online):
    look = online(Candidate("Open Library", "Supernova", "Someone Else", "other", "/works/OL9W"))
    picker(ctx, "Nova")
    assert look.editions.call_args.args[0] == "/works/OL9W", "the best guess still deserves its editions"


def test_a_long_list_of_editions_is_cut(ctx, online):
    look = online(WORK)
    look.editions.return_value = [
        Candidate("Open Library", "Nova", f"Press {n}", f"picture {n}", f"/books/OL{n}M", "eng") for n in range(30)
    ]
    look.picture.side_effect = lambda url: made.jpeg(400, 600)
    assert len(picker(ctx, "Nova")[1]) == 12, "a classic with a hundred editions should not flood the list"


def test_editions_that_cannot_be_listed_leave_the_works(ctx, online):
    look = online(NOVA)
    look.editions.side_effect = OSError("no listing")
    assert len(picker(ctx, "Nova")[1]) == 1, "the work's own cover is still offered"


def test_the_automatic_pass_prefers_an_edition_in_the_books_language(ctx, device, online):
    look = online(Candidate("Open Library", "Nova", "Samuel R. Delany", "good", "/works/OL56833W"))
    look.editions.return_value = PRINTED
    act(ctx, "cover", "Nova")
    assert cover_in(device, "nova.epub") == PRINT, "the newest English edition's cover comes before the work's default"


def test_the_automatic_pass_does_not_take_another_languages_edition(ctx, device, online):
    look = online(Candidate("Open Library", "Nova", "Samuel R. Delany", "good", "/works/OL56833W"))
    look.editions.return_value = [PRINTED[1]]
    act(ctx, "cover", "Nova")
    assert cover_in(device, "nova.epub") == GOOD, "a Ukrainian cover on an English book is yours to pick, not kobold's"
