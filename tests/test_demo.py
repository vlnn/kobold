import os
import subprocess
import sys

import pytest

from kobold import demo

REAL = {
    "KOBOLD_ROOT": "/Volumes/kobo",
    "KOBOLD_SOURCES": "~/Books",
    "KOBOLD_INBOXES": "~/Downloads",
    "KOBOLD_KEEP_VAULT": "1",
}


@pytest.fixture
def environ(tmp_path) -> dict:
    return {**REAL, "alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache"), "HOME": "/home/me"}


@pytest.fixture
def switched_on(environ) -> dict:
    demo.mark(environ)
    return environ


def test_the_demo_is_off_until_it_is_marked(environ):
    assert not demo.is_on(environ), "a workflow nobody switched should read the real library"


def test_an_unmarked_workflow_keeps_its_settings(environ):
    before = dict(environ)
    demo.redirect(environ)
    assert environ == before, "redirecting should change nothing while the demo is off"


def test_the_demo_folder_lies_in_the_workflow_data(environ):
    assert demo.folder_of(environ) == os.path.join(environ["alfred_workflow_data"], "demo"), "the demo should live beside the real index"


@pytest.mark.parametrize(
    ("setting", "inside"),
    [
        ("KOBOLD_ROOT", "kobo"),
        ("KOBOLD_SOURCES", "library"),
        ("KOBOLD_INBOXES", "downloads"),
        ("alfred_workflow_data", "data"),
        ("alfred_workflow_cache", "cache"),
    ],
)
def test_a_marked_workflow_reads_the_demo_places(switched_on, setting, inside):
    folder = demo.folder_of(switched_on)
    demo.redirect(switched_on)
    assert switched_on[setting] == os.path.join(folder, inside), f"{setting} should point into the demo folder"


def test_the_demo_vault_is_not_copied_into_the_demo_library(switched_on):
    demo.redirect(switched_on)
    assert switched_on["KOBOLD_KEEP_VAULT"] == "", "books that only the vault holds should stay that way in the demo"


def test_demo_books_get_no_dictionaries_on_their_way_to_the_nook(switched_on):
    demo.redirect(switched_on)
    assert switched_on["KOBOLD_DICTIONARIES"] == "0", "a book without a text has nobody to look up, and the lookups take seconds each"


def test_the_demo_has_its_own_genres(switched_on):
    switched_on["KOBOLD_GENRES"] = "erotic\nchess"
    demo.redirect(switched_on)
    assert switched_on["KOBOLD_GENRES"].splitlines() == list(demo.GENRES), (
        "a demo is the same for everyone, and nobody's own list is filmed"
    )
    assert {"drama", "poetry", "fiction/sci-fi"} <= set(demo.GENRES), "with a genre for every demo book"


def test_settings_the_demo_does_not_own_are_left_alone(switched_on):
    demo.redirect(switched_on)
    assert switched_on["HOME"] == "/home/me", "only the places should be redirected"


def test_redirecting_twice_is_redirecting_once(switched_on):
    demo.redirect(switched_on)
    once = dict(switched_on)
    demo.redirect(switched_on)
    assert switched_on == once, "a worker that inherits the demo settings should not nest another demo inside"


def test_a_redirected_workflow_still_knows_its_real_folder(switched_on):
    folder = demo.folder_of(switched_on)
    demo.redirect(switched_on)
    assert demo.folder_of(switched_on) == folder, "leaving needs the folder the demo was made in"
    assert demo.is_on(switched_on), "a redirected workflow is in the demo"


def test_restoring_gives_back_every_setting(switched_on):
    before = dict(switched_on)
    demo.redirect(switched_on)
    demo.restore(switched_on)
    assert switched_on == before, "leaving should put the real places back exactly"


def test_restoring_drops_a_setting_that_was_not_there(tmp_path):
    environ = {"XDG_DATA_HOME": str(tmp_path)}
    demo.mark(environ)
    demo.redirect(environ)
    demo.restore(environ)
    assert environ == {"XDG_DATA_HOME": str(tmp_path)}, "a setting the terminal never had should not be left behind empty"


def test_unmarking_turns_the_demo_off(switched_on):
    demo.unmark(switched_on)
    assert not demo.is_on(switched_on), "the next keystroke should read the real library again"


def test_unmarking_a_workflow_that_was_never_marked_is_harmless(environ):
    demo.unmark(environ)
    assert not demo.is_on(environ), "leaving twice should not fail"


# the suite's own process may have been started in a demo: the keystroke under test should not inherit that
def root_seen_by_a_keystroke(environ: dict) -> str:
    script = "import os, kobold; print(os.environ['KOBOLD_ROOT'])"
    fresh = {name: value for name, value in environ.items() if name != demo.LEFT}
    return subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True, env=fresh).stdout.strip()


def test_importing_the_kind_redirects_a_marked_workflow(switched_on):
    seen = root_seen_by_a_keystroke({**os.environ, **switched_on})
    assert seen == os.path.join(demo.folder_of(switched_on), "kobo"), "every keystroke, action and worker should start in the demo"


def test_importing_the_kind_leaves_an_unmarked_workflow_alone(environ):
    assert root_seen_by_a_keystroke({**os.environ, **environ}) == "/Volumes/kobo", "without the mark the real device is read"


@pytest.mark.parametrize(("environ", "sign"), [({demo.LEFT: "{}"}, "demo library"), ({}, "")])
def test_a_redirected_workflow_says_so(environ, sign):
    assert demo.sign(environ) == sign, "the footer should tell a demo from the real library"
