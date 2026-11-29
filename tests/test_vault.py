import os

import pytest
from hoard import api
from hoard.contract import Context
from hoard.testing import make_epub

from kobold import KIND
from kobold.vault import books_by_folder, shelf_folders, vault_folders, vault_names

SCI_FI = "01_Fiction/02_Sci-Fi"


@pytest.fixture
def device(context_with, tmp_path):
    root = tmp_path / "kobo"
    make_epub(root / "00_Nook" / "reading.epub", title="Reading", chapters=("One.",))
    make_epub(root / SCI_FI / "Delany, Samuel R." / "Nova.epub", title="Nova", chapters=("Two.",))
    make_epub(root / SCI_FI / "Delany, Samuel R." / "Dhalgren.epub", title="Dhalgren", chapters=("Three.",))
    make_epub(root / "01_Fiction" / "Emma.epub", title="Emma", chapters=("Four.",))
    (root / SCI_FI / "Delany, Samuel R." / "Nova.sdr").mkdir()
    (root / "02_NonFiction" / "01_History").mkdir(parents=True)
    (root / "02_NonFiction" / ".hidden").mkdir()
    (root / ".adds" / "koreader").mkdir(parents=True)
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(root), KOBOLD_SOURCES=str(tmp_path / "library")))
    api.update(KIND, ctx)
    return ctx


def test_the_folders_of_the_vault_are_those_its_indexed_books_lie_in(device):
    assert {"01_Fiction", SCI_FI, f"{SCI_FI}/Delany, Samuel R."} <= vault_folders(device), (
        "every folder above an indexed vault book should be known, as a path from the device root"
    )


def test_a_shelf_without_books_is_still_a_shelf(device):
    assert {"02_NonFiction", "02_NonFiction/01_History"} <= vault_folders(device), (
        "a genre folder made by hand should be filed into before it holds anything"
    )


@pytest.mark.parametrize("stranger", ["00_Nook", ".adds", ".hidden", ".sdr"])
def test_the_nook_hidden_folders_and_sidecars_are_not_shelves(device, stranger):
    assert not any(stranger in folder for folder in vault_folders(device)), f"{stranger} holds no vault books"


def test_the_names_of_the_vault_are_its_indexed_books(device):
    assert sorted(vault_names(device)) == ["Dhalgren.epub", "Emma.epub", "Nova.epub"], "the nook's book is not in the vault"


def test_books_are_counted_by_the_folder_they_lie_in(device):
    assert books_by_folder(device) == {f"{SCI_FI}/Delany, Samuel R.": 2, "01_Fiction": 1}, "a count for each folder that holds books"


def test_asking_about_the_vault_does_not_walk_the_device(device, mocker):
    walked = mocker.spy(os, "walk")
    vault_folders(device), vault_names(device), books_by_folder(device)
    assert walked.call_count == 0, "the index already knows where every book is; only the shelves' own two levels are listed"


def test_the_shelves_are_listed_two_levels_deep_and_no_deeper(device):
    assert shelf_folders(device) == {"01_Fiction", SCI_FI, "02_NonFiction", "02_NonFiction/01_History"}, (
        "genre is the first two levels; author folders are known from the books in them"
    )


def test_names_come_back_composed(context_with, tmp_path):
    root = tmp_path / "kobo"
    make_epub(root / "01_Fiction" / "Stanisläw Lem - Solaris.epub", title="Solaris")
    (root / "Nook").mkdir()
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(root), KOBOLD_SOURCES=str(tmp_path / "library")))
    api.update(KIND, ctx)
    assert vault_names(ctx) == ["Stanisläw Lem - Solaris.epub"], "a decomposed name on disk should come back composed"


def test_without_an_index_or_a_device_the_vault_is_empty():
    nowhere = Context(data="", cache="")
    assert (vault_folders(nowhere), vault_names(nowhere)) == (set(), []), "nothing set, nothing known, no error"
