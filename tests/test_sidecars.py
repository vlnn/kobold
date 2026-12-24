from pathlib import Path

import pytest
from hoard.contract import Context

from kobold import koreader, sidecars
from kobold.paths import sidecar_of
from kobold.sidecars import escort, prune_empty_dirs


@pytest.fixture
def card(tmp_path: Path) -> Path:
    root = tmp_path / "card"
    (root / "00_Inbox").mkdir(parents=True)
    (root / "00_Inbox" / "a.epub").write_bytes(b"a")
    (root / "00_Inbox" / "a.sdr").mkdir()
    (root / "00_Inbox" / "a.sdr" / "metadata.epub.lua").write_text("return {}")
    return root


@pytest.fixture
def ctx(card: Path) -> Context:
    return Context(data="", cache="", roots={"nook": (str(card / "Nook"),)})


def tree(root: Path) -> dict:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def moved(card: Path, src: str, dst: str) -> Path:
    target = card / dst
    target.parent.mkdir(parents=True, exist_ok=True)
    (card / src).rename(target)
    return target


def test_escort_moves_the_sidecar_with_its_book(card: Path, ctx: Context):
    target = moved(card, "00_Inbox/a.epub", "01_Fiction/Teague, Rowan/Teague, Rowan - Ash.epub")
    escort(str(card / "00_Inbox" / "a.epub"), str(target), ctx)
    assert (target.parent / "Teague, Rowan - Ash.sdr" / "metadata.epub.lua").exists(), "the KOReader sidecar travels with the book"
    assert not (card / "00_Inbox").exists(), "the folder the sidecar left is pruned"


def test_escort_back_restores_the_tree_to_the_byte(card: Path, ctx: Context):
    before = tree(card)
    target = moved(card, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escort(str(card / "00_Inbox" / "a.epub"), str(target), ctx)
    moved(card, "01_Fiction/a.epub", "00_Inbox/a.epub")
    escort(str(target), str(card / "00_Inbox" / "a.epub"), ctx)
    assert tree(card) == before, "escorting the way back restores the sidecar where it was"


@pytest.mark.parametrize("name", ["a.fb2", "A.fb2"])
def test_a_shared_sidecar_stays_with_the_book_still_using_it(card: Path, ctx: Context, name):
    (card / "00_Inbox" / name).write_bytes(b"fb2")
    (card / "00_Inbox" / "a.sdr" / "metadata.fb2.lua").write_text("return { fb2 = true }")
    before = tree(card)
    target = moved(card, f"00_Inbox/{name}", f"_dups/00_Inbox/{name}")
    escort(str(card / "00_Inbox" / name), str(target), ctx)
    assert (card / "00_Inbox" / "a.sdr" / "metadata.epub.lua").is_file(), "the epub's progress stays beside the epub"
    taken = card / "_dups" / "00_Inbox" / f"{Path(name).stem}.sdr" / "metadata.fb2.lua"
    assert taken.read_text() == "return { fb2 = true }", f"{name} takes only its own metadata with it"
    moved(card, f"_dups/00_Inbox/{name}", f"00_Inbox/{name}")
    escort(str(target), str(card / "00_Inbox" / name), ctx)
    assert tree(card) == before, "the way back puts the fb2's metadata into the shared sidecar again"


def test_an_unshared_sidecar_moves_whole(card: Path, ctx: Context):
    (card / "00_Inbox" / "a.sdr" / "custom-cover.png").write_bytes(b"png")
    target = moved(card, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escort(str(card / "00_Inbox" / "a.epub"), str(target), ctx)
    assert sorted(p.name for p in (card / "01_Fiction" / "a.sdr").iterdir()) == ["custom-cover.png", "metadata.epub.lua"], (
        "a sidecar only one book uses moves whole, whatever it holds"
    )


def test_escort_rewrites_koreader_paths(card: Path, ctx: Context):
    settings = card / ".adds" / "koreader" / "settings"
    settings.mkdir(parents=True)
    (settings / "collection.lua").write_text('return { ["/mnt/sd/00_Inbox/a.epub"] = 1 }')
    target = moved(card, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escort(str(card / "00_Inbox" / "a.epub"), str(target), ctx)
    sidecars.settle()
    assert "/mnt/sd/01_Fiction/a.epub" in (settings / "collection.lua").read_text(), "collections point at the new path"


BEFORE = 'return { ["/mnt/sd/00_Inbox/a.epub"] = 1, ["/mnt/sd/00_Inbox/b.epub"] = 2 }'


@pytest.fixture
def collection(card: Path) -> Path:
    settings = card / ".adds" / "koreader" / "settings"
    settings.mkdir(parents=True)
    (settings / "collection.lua").write_text(BEFORE)
    (card / "00_Inbox" / "b.epub").write_bytes(b"b")
    return settings / "collection.lua"


def escorted(card: Path, ctx: Context, src: str, dst: str) -> None:
    escort(str(card / src), str(moved(card, src, dst)), ctx)


def test_a_batch_rewrites_koreaders_files_once(card: Path, ctx: Context, collection: Path, mocker):
    rewritten = mocker.spy(koreader, "rewrite_file")
    escorted(card, ctx, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escorted(card, ctx, "00_Inbox/b.epub", "01_Fiction/b.epub")
    assert rewritten.call_count == 0, "a file as long as the reading history should not be rewritten for every book of a batch"
    sidecars.settle()
    assert rewritten.call_count == 1, "one batch, one rewrite of each file"
    assert collection.read_text() == 'return { ["/mnt/sd/01_Fiction/a.epub"] = 1, ["/mnt/sd/01_Fiction/b.epub"] = 2 }', (
        "and every move of the batch should be in it"
    )


def test_the_backup_is_what_was_there_before_the_batch(card: Path, ctx: Context, collection: Path):
    escorted(card, ctx, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escorted(card, ctx, "00_Inbox/b.epub", "01_Fiction/b.epub")
    sidecars.settle()
    assert collection.with_name("collection.lua.bak").read_text() == BEFORE, "a backup taken mid-batch would not undo the batch"


def test_a_book_moved_twice_in_a_batch_ends_where_it_stopped(card: Path, ctx: Context, collection: Path):
    escorted(card, ctx, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escorted(card, ctx, "01_Fiction/a.epub", "02_Read/a.epub")
    sidecars.settle()
    assert '"/mnt/sd/02_Read/a.epub"' in collection.read_text(), "the moves should be followed in the order they were made"


def test_a_place_left_and_taken_in_one_batch_is_not_confused(card: Path, ctx: Context, collection: Path):
    escorted(card, ctx, "00_Inbox/a.epub", "01_Fiction/a.epub")
    escorted(card, ctx, "00_Inbox/b.epub", "00_Inbox/a.epub")
    sidecars.settle()
    assert collection.read_text() == 'return { ["/mnt/sd/01_Fiction/a.epub"] = 1, ["/mnt/sd/00_Inbox/a.epub"] = 2 }', (
        "the book that took the old name should not be sent after the one that left it"
    )


def test_settling_with_nothing_moved_touches_nothing(card: Path, ctx: Context, collection: Path, mocker):
    rewritten = mocker.spy(koreader, "rewrite_file")
    sidecars.settle()
    sidecars.settle()
    assert rewritten.call_count == 0, "no moves, no rewrite, no backup"
    assert not collection.with_name("collection.lua.bak").exists(), "and no backup of nothing"


def test_a_book_without_a_sidecar_needs_no_escort(card: Path, ctx: Context):
    (card / "00_Inbox" / "b.epub").write_bytes(b"b")
    target = moved(card, "00_Inbox/b.epub", "01_Fiction/b.epub")
    escort(str(card / "00_Inbox" / "b.epub"), str(target), ctx)
    assert not (card / "01_Fiction" / "b.sdr").exists(), "no sidecar is invented"


HOLMES = "01_Fiction/03_Mystery/Doyle, Arthur Conan/Sherlock Holmes"


def folders_in(root: Path) -> set:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_dir()}


def escorted_out_of(card: Path, emptied: str, landing: str, ctx: Context) -> set:
    (card / emptied).mkdir(parents=True)
    (card / landing).mkdir(parents=True, exist_ok=True)
    (card / landing / "b.epub").write_bytes(b"b")
    escort(str(card / emptied / "b.epub"), str(card / landing / "b.epub"), ctx)
    return folders_in(card) - {"00_Inbox", "00_Inbox/a.sdr"}


@pytest.mark.parametrize(
    "emptied, landing, kept, why",
    [
        (
            HOLMES,
            "Nook",
            {"Nook", "01_Fiction", "01_Fiction/03_Mystery"},
            "a book read in the nook comes back, so its genre folder should wait for it",
        ),
        ("01_Fiction/Stoker, Bram", "Nook", {"Nook", "01_Fiction"}, "a genre folder at the top should wait as well"),
        (
            "01_Fiction/03_Mystery",
            "01_Fiction/01_Sci-Fi",
            {"01_Fiction", "01_Fiction/01_Sci-Fi"},
            "a genre whose last book is filed elsewhere should go",
        ),
        (
            "01_Fiction/03_Mystery",
            "_trash/01_Fiction/03_Mystery",
            {"_trash", "_trash/01_Fiction", "_trash/01_Fiction/03_Mystery"},
            "and so should one whose last book is thrown away",
        ),
        ("Nook/Sherlock Holmes", "01_Fiction", {"01_Fiction"}, "the nook holds no genre: what is emptied there should go"),
    ],
)
def test_a_genre_folder_waits_for_the_book_that_left_for_the_nook(card: Path, ctx: Context, emptied, landing, kept, why):
    assert escorted_out_of(card, emptied, landing, ctx) == kept, why


def test_a_genre_folder_that_was_pruned_before_the_escort_is_put_back(card: Path, ctx: Context):
    (card / "Nook").mkdir()
    (card / "Nook" / "b.epub").write_bytes(b"b")
    escort(str(card / HOLMES / "b.epub"), str(card / "Nook" / "b.epub"), ctx)
    assert (card / "01_Fiction" / "03_Mystery").is_dir(), "hoard removes the emptied folders first, so the shelf should be made again"
    assert not (card / HOLMES).parent.exists(), "but not the author's folder under it"


def test_prune_empty_dirs_stops_at_root(tmp_path: Path):
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    prune_empty_dirs(deep, tmp_path)
    assert not (tmp_path / "a").exists() and tmp_path.exists(), "an empty chain is removed but never the root"


@pytest.mark.parametrize(
    "book, sidecar",
    [
        ("x/Book.epub", "x/Book.sdr"),
        ("x/Book.epub.part", "x/Book.epub.sdr"),
        ("x/Tom 1.0.pdf", "x/Tom 1.0.sdr"),
    ],
)
def test_sidecar_of(book, sidecar):
    assert sidecar_of(Path(book)) == Path(sidecar), f"{book} sidecar should be {sidecar}"
