import importlib.util
import json
import plistlib
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.version_info < (3, 11), reason="hoard.build reads plist.toml with tomllib")

SOURCE = Path(__file__).parent.parent / "workflow" / "assemble.py"


@pytest.fixture(scope="module")
def assemble():
    spec = importlib.util.spec_from_file_location("assemble", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def plist(assemble):
    script_filter = {"type": assemble.FILTER, "uid": "F", "config": {"keyword": "kb"}}
    classic = {
        "bundleid": "com.example.k",
        "name": "Kobold",
        "description": "Books",
        "objects": [script_filter],
        "connections": {},
        "uidata": {},
    }
    return assemble.with_window(classic)


def of_type(plist, kind) -> dict:
    return next(item for item in plist["objects"] if item["type"] == kind)


def test_the_window_takes_over_the_keyword(assemble, plist):
    assert of_type(plist, assemble.KEYWORD)["config"]["keyword"] == "kb", "kb should open the window"
    assert of_type(plist, assemble.FILTER)["config"]["keyword"] == assemble.CLASSIC_KEYWORD, (
        "the classic list should move aside, not vanish"
    )


def test_the_keyword_leads_to_the_window(assemble, plist):
    keyword, shown = of_type(plist, assemble.KEYWORD), of_type(plist, assemble.WINDOW)
    assert [link["destinationuid"] for link in plist["connections"][keyword["uid"]]] == [shown["uid"]], "the keyword should open the window"


def test_the_window_opens_the_bundle_inside_alfred(assemble, plist):
    assert of_type(plist, assemble.WINDOW)["config"] == {"path": assemble.BUNDLE, "launchmode": 0, "stackview": False}, (
        "the window object should point at the bundle and open inside Alfred"
    )


def test_every_object_has_a_place_on_the_canvas(assemble, plist):
    new = {of_type(plist, assemble.KEYWORD)["uid"], of_type(plist, assemble.WINDOW)["uid"]}
    assert new <= set(plist["uidata"]), "Alfred needs a position for every object"


@pytest.mark.parametrize("name", ["KOBOLD_ROOT", "hoard_chat_url"])
def test_settings_reach_the_window_scripts(assemble, name):
    ui = assemble.with_settings({"variablesconfig": {"typed": {}}}, ["KOBOLD_ROOT", "hoard_chat_url"])
    assert ui["variablesconfig"][name] == {"src": "variable", "scriptenv": True, "default": ""}, f"{name} should be exported to the scripts"


@pytest.mark.parametrize(
    ("label", "expected", "why"),
    [
        ("pr14.abc1234", "0.13.0+pr14.abc1234", "a test build should say which pull request and commit it is"),
        ("", "0.13.0", "a release keeps the plain version"),
        ("pr14; rm -rf", "0.13.0", "a label that is not plain letters, digits and dots is ignored"),
    ],
)
def test_a_labelled_build_carries_the_label_in_its_version(assemble, label, expected, why):
    assert assemble.with_label({"version": "0.13.0"}, label)["version"] == expected, why


def test_the_label_comes_from_the_environment(assemble, monkeypatch):
    monkeypatch.setenv(assemble.LABEL_SETTING, "pr14.abc1234")
    assert assemble.build_label() == "pr14.abc1234", "CI should be able to label a build without touching the files"


@pytest.mark.parametrize(
    ("label", "expected", "why"),
    [
        ("pr14.abc1234", "0.13.0+pr14.abc1234", "the stats read this file, so a test build should be told apart there too"),
        ("", "0.13.0", "a release keeps the plain version"),
        ("pr14; rm -rf", "0.13.0", "a label that is not plain is ignored here as in the plist"),
    ],
)
def test_a_labelled_build_names_the_label_in_its_versions(assemble, label, expected, why):
    versions = assemble.with_labelled_kind({"hoard": "1.14.0", "kobold": "0.13.0"}, label)
    assert versions == {"hoard": "1.14.0", "kobold": expected}, why


def test_the_staged_workflow_tells_its_label_where_the_stats_look(assemble, monkeypatch, tmp_path):
    monkeypatch.setenv(assemble.LABEL_SETTING, "pr14.abc1234")
    folder = assemble.staged(SOURCE.parent.parent, tmp_path)
    versions = json.loads((folder / assemble.VERSIONS).read_text(encoding="utf-8"))
    with open(folder / "info.plist", "rb") as handle:
        assert versions["kobold"] == plistlib.load(handle)["version"], "the stats and Alfred should name the same build"
    assert versions["kobold"].endswith("+pr14.abc1234"), "and that build is the labelled one"


@pytest.fixture
def with_way_in(assemble, plist):
    act = {
        "type": assemble.ACTION,
        "uid": "A",
        "config": {"script": '/usr/bin/python3 hoard.py act "$verb" "$1"', "type": 0, "scriptargtype": 1},
    }
    plist["objects"].append(act)
    return assemble.with_way_in(plist)


def test_a_link_from_the_atlas_reaches_the_workflow(assemble, with_way_in):
    trigger = of_type(with_way_in, assemble.TRIGGER)
    assert trigger["config"] == {"triggerid": assemble.FROM_ATLAS, "availableviaurlhandler": True}, (
        "the browser can only follow a link, so the trigger should answer alfred://runtrigger"
    )


def test_the_link_keeps_the_picked_books_and_then_opens_the_window(assemble, with_way_in):
    trigger, shown = of_type(with_way_in, assemble.TRIGGER), of_type(with_way_in, assemble.WINDOW)
    (to_script,) = with_way_in["connections"][trigger["uid"]]
    script = next(item for item in with_way_in["objects"] if item["uid"] == to_script["destinationuid"])
    assert script["config"]["script"] == '/usr/bin/python3 -m kobold.picks "$1"', (
        "run as the workflow's other scripts are, with what the link carried"
    )
    assert [link["destinationuid"] for link in with_way_in["connections"][script["uid"]]] == [shown["uid"]], (
        "what the script prints is the search the window opens with"
    )
    assert {trigger["uid"], script["uid"]} <= set(with_way_in["uidata"]), "Alfred needs a position for every object"


def test_the_classic_action_keeps_its_own_script(assemble, with_way_in):
    scripts = [item["config"]["script"] for item in with_way_in["objects"] if item["type"] == assemble.ACTION]
    assert sorted(scripts) == ['/usr/bin/python3 -m kobold.picks "$1"', '/usr/bin/python3 hoard.py act "$verb" "$1"'], (
        "the new script is a copy, not the old one changed"
    )


def test_the_atlas_calls_the_trigger_the_workflow_has(assemble):
    from kobold import atlas

    plist_toml = (SOURCE.parent / "plist.toml").read_text(encoding="utf-8")
    assert f"alfred://runtrigger/com.anokhin.kobold/{assemble.FROM_ATLAS}/?argument=" == atlas.IN_KOBOLD, (
        "the link names the bundle and the trigger"
    )
    assert 'bundleid = "com.anokhin.kobold"' in plist_toml, "and the bundle is this workflow"
