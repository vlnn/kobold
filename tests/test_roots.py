import os

import pytest
from hoard.contract import Context

from kobold.roots import device_of, device_root, inboxes_of, library_of, nook_of, vault_of


def context(**config) -> Context:
    return Context(data="", cache="", config=config)


@pytest.fixture
def device(tmp_path):
    root = tmp_path / "kobo"
    for name in ("00_Nook", "01_Fiction", "02_NonFiction", "_trash", "_dups", ".adds"):
        (root / name).mkdir(parents=True)
    (root / "loose.epub").write_bytes(b"")
    return root


def test_the_nook_is_the_top_level_folder_named_nook_after_its_order_prefix(device):
    assert nook_of("KOBOLD_ROOT")(context(KOBOLD_ROOT=str(device))) == [str(device / "00_Nook")], (
        "an existing nook folder should be used whatever its order prefix"
    )


def test_without_a_nook_folder_the_nook_is_where_the_first_import_will_make_it(tmp_path):
    (tmp_path / "kobo").mkdir()
    assert nook_of("KOBOLD_ROOT")(context(KOBOLD_ROOT=str(tmp_path / "kobo"))) == [str(tmp_path / "kobo" / "Nook")], (
        "a device without a nook should get Nook/"
    )


def test_the_vault_is_every_other_top_level_folder(device):
    assert vault_of("KOBOLD_ROOT")(context(KOBOLD_ROOT=str(device))) == [str(device / "01_Fiction"), str(device / "02_NonFiction")], (
        "the vault should leave out the nook, _trash, _dups and hidden folders"
    )


def test_a_missing_device_is_reported_as_one_unreachable_vault_root(tmp_path):
    missing = str(tmp_path / "unplugged")
    assert vault_of("KOBOLD_ROOT")(context(KOBOLD_ROOT=missing)) == [missing], (
        "an unplugged device should still be named, so hoard can say it is not reachable"
    )


@pytest.mark.parametrize("roots", [nook_of("KOBOLD_ROOT"), vault_of("KOBOLD_ROOT")])
def test_no_device_root_set_means_no_roots(roots):
    assert roots(context()) == [], "an unset device root should leave the storage without folders"


def test_the_device_root_expands_the_home_folder():
    assert device_of(context(KOBOLD_ROOT="~/kobo"), "KOBOLD_ROOT") == os.path.expanduser("~/kobo"), "~ should expand"


@pytest.mark.parametrize("roots", [nook_of("KOBOLD_ROOT"), vault_of("KOBOLD_ROOT"), library_of("KOBOLD_SOURCES", "KOBOLD_INBOXES")])
def test_every_storage_names_its_setting_for_hoards_setup_rows(roots):
    assert roots.setting in ("KOBOLD_ROOT", "KOBOLD_SOURCES"), "hoard reads .setting to say what to configure"


def test_the_device_root_is_the_folder_holding_the_nook(device):
    with_nook = context()._replace(roots={"nook": (str(device / "00_Nook"),)})
    assert device_root(with_nook) == str(device), "the device is whatever folder the kernel found the nook in"


def test_without_a_nook_root_there_is_no_device():
    assert device_root(context()) == "", "no nook root means no device"


def library(**config) -> list:
    return library_of("KOBOLD_SOURCES", "KOBOLD_INBOXES")(context(**config))


@pytest.mark.parametrize(
    "config, roots, why",
    [
        ({}, [], "no library set, nothing to read"),
        ({"KOBOLD_INBOXES": "/downloads"}, [], "folders to pull from need a library to pull into"),
        ({"KOBOLD_SOURCES": "/books"}, ["/books"], "the library alone"),
        ({"KOBOLD_SOURCES": " /books "}, ["/books"], "spaces around the path are not part of it"),
        ({"KOBOLD_SOURCES": "/books:/downloads"}, ["/books"], "there is one library folder: the first one named"),
        ({"KOBOLD_SOURCES": "/books", "KOBOLD_INBOXES": "/downloads: /torrents"}, ["/books", "/downloads", "/torrents"], "then the others"),
        ({"KOBOLD_SOURCES": "/books", "KOBOLD_INBOXES": "/books/new:/books"}, ["/books"], "a folder inside the library is read with it"),
        ({"KOBOLD_SOURCES": "/books", "KOBOLD_INBOXES": "/downloads:/downloads"}, ["/books", "/downloads"], "a folder is read once"),
    ],
)
def test_the_library_is_one_folder_and_then_the_folders_that_feed_it(config, roots, why):
    assert library(**config) == roots, why


def test_the_library_folder_may_start_at_home():
    assert library(KOBOLD_SOURCES="~/Books", KOBOLD_INBOXES="~/Downloads") == [
        os.path.expanduser("~/Books"),
        os.path.expanduser("~/Downloads"),
    ], "a path may start with ~"


@pytest.mark.parametrize(
    "config, folders, why",
    [
        ({"KOBOLD_SOURCES": "/books"}, [], "nothing named, nothing pulled from"),
        ({"KOBOLD_INBOXES": "/downloads"}, [], "without a library there is nowhere to pull to"),
        (
            {"KOBOLD_SOURCES": "/books", "KOBOLD_INBOXES": "/downloads:/books/new"},
            ["/downloads", "/books/new"],
            "any folder but the library",
        ),
        ({"KOBOLD_SOURCES": "/books", "KOBOLD_INBOXES": "/books:/books/"}, [], "the library does not feed itself"),
    ],
)
def test_the_folders_that_feed_the_library_are_those_named_apart_from_it(config, folders, why):
    assert inboxes_of("KOBOLD_SOURCES", "KOBOLD_INBOXES")(context(**config)) == folders, why
