import json
import os

import pytest

from kobold import caption, demo, window

SAID = "demonstrating cover downloads"


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def texts_in(component: dict) -> list:
    return [node["text"] for node in walk(component) if "text" in node]


def band_of(document: dict) -> dict:
    return document["replace"]["ids"][caption.BAND]


def field_of(document: dict) -> dict:
    return next(node for node in walk(document["sheet"]["root"]) if node.get("id") == caption.FIELD)


@pytest.fixture
def in_the_demo(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(demo.LEFT, json.dumps({demo.DATA: str(tmp_path)}))


@pytest.fixture
def in_the_real_library(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv(demo.LEFT, raising=False)
    monkeypatch.setenv(demo.DATA, str(tmp_path))


def test_no_caption_is_kept_until_one_is_written(in_the_demo):
    assert caption.kept() == "", "a fresh demo should say nothing"


def test_a_caption_is_kept_for_the_next_time_the_window_opens(in_the_demo):
    caption.keep(f"  {SAID}\n")
    assert caption.kept() == SAID, "every key runs a new process, so the caption is kept on disk, trimmed"


def test_an_empty_caption_takes_the_kept_one_off(in_the_demo):
    caption.keep(SAID)
    caption.keep("   ")
    assert caption.kept() == "", "an empty line is how a caption is taken off"


def test_a_caption_belongs_to_the_demo_folder(in_the_demo):
    assert caption.path_in(os.environ).startswith(demo.folder_of(os.environ)), (
        "leaving the demo removes its folder, and the caption with it"
    )


def plate_of(band: dict) -> dict:
    return next(node for node in walk(band) if "background" in node)


def test_the_band_shows_the_caption_on_a_plate_no_larger_than_the_words():
    band = caption.band(SAID)
    plate, label = plate_of(band), next(node for node in walk(band) if node.get("type") == "label")
    assert band["id"] == caption.BAND and band["constraints"] == {"region": "top"}, "the band takes the place the window keeps for it"
    assert "background" not in band and band["layout"] == "inline", "the band itself is clear and centres what it holds at its own size"
    assert plate["components"] == [label] and plate["cornerradius"] > 0, "the dark plate is as wide as the caption and no wider"
    assert label["text"] == SAID and 18 <= label["font"]["size"] <= 24, "read in a video, without taking the list's room"


def test_a_caption_is_one_line_high():
    label = next(node for node in walk(caption.band(SAID)) if node.get("type") == "label")
    assert label["linebreak"] == "truncatemiddle", "a label that wraps asks for the height of several lines, which made the band tall"


def test_the_plate_lets_the_window_show_through():
    alpha = int(plate_of(caption.band(SAID))["background"][-2:], 16) / 255
    assert 0.4 <= alpha <= 0.65, "dark enough for white letters, clear enough not to be a slab"


def test_the_band_without_a_caption_is_an_empty_view():
    assert caption.band("") == {"id": caption.BAND, "type": "view", "constraints": {"region": "top"}}, (
        "with nothing in it the band takes no room"
    )


def test_asking_opens_a_sheet_with_the_caption_to_edit():
    field = field_of(caption.asking(SAID))
    assert (field["type"], field["text"], field["focus"]) == ("textfield", SAID, True), "the caption is typed where it is shown large"
    assert field["font"]["size"] == caption.SIZE, "what is typed is seen at the size it will be shown"


def test_an_empty_field_hints_at_what_to_write():
    assert field_of(caption.asking(""))["placeholder"] == "just one more kobold feature...", "the grey line shows what a caption is for"


def test_return_in_the_sheet_hands_the_line_to_the_window_script():
    (event,) = field_of(caption.asking(""))["events"]
    action = event["action"]
    assert event["triggers"] == "actioned", "↩ in a text field is its action"
    assert (action["src"], action["async"]) == ("scripts/window", True), "the script keeps the caption and shows it"
    assert action["args"] == ["captioned", f"{{value:{caption.FIELD}.text}}"], "with the line as it stands in the field"


def test_escape_in_the_sheet_closes_the_sheet_and_not_the_window():
    (shortcut,) = caption.asking("")["sheet"]["root"]["shortcuts"]
    assert shortcut["shortcut"] == "⎋", "the root view closes the window on ⎋, and the deepest view wins"
    assert shortcut["action"]["src"] == {"sheet": {"close": caption.SHEET}}, "so the sheet answers ⎋ itself"


def test_the_sheet_says_what_the_keys_do():
    told = " ".join(texts_in(caption.asking("")["sheet"]["root"]))
    assert "↩" in told and "⎋" in told, "nobody should have to guess how to get out"


def test_the_caption_key_opens_the_sheet_in_the_demo(in_the_demo):
    caption.keep(SAID)
    assert field_of(window.caption_asked())["text"] == SAID, "⌘L edits the caption that is showing"


def test_the_caption_key_says_where_captions_live_outside_the_demo(in_the_real_library):
    document = window.caption_asked()
    assert "sheet" not in document, "a caption over your own library would be left behind by accident"
    assert document["update"]["ids"]["notice"]["text"] == "Captions belong to the demo library: type demo and ↩", "the footer says why"


def test_a_written_caption_is_kept_shown_and_the_sheet_closed(in_the_demo):
    document = window.captioned(SAID)
    assert caption.kept() == SAID, "kept for the next key"
    assert SAID in texts_in(band_of(document)), "shown under the list"
    assert document["sheet"] == {"close": caption.SHEET}, "and the sheet is gone"


def test_an_empty_line_takes_the_caption_off(in_the_demo):
    window.captioned(SAID)
    document = window.captioned("")
    assert band_of(document) == caption.band(""), "the band is emptied"
    assert caption.kept() == "", "and nothing is kept"


def test_a_caption_cannot_be_written_outside_the_demo(in_the_real_library):
    assert "replace" not in window.captioned(SAID), "a sheet left open across a switch should not caption your own library"
    assert caption.kept() == "", "and nothing is written into the real data folder"


def test_the_window_opens_with_the_caption_still_showing(in_the_demo):
    caption.keep(SAID)
    document = window.launched("wells")
    assert SAID in texts_in(band_of(document)), "a demo is many openings of the window, and the caption outlasts them"
    assert document["update"]["ids"]["query"]["text"] == "wells", "the typed line is still put in the field"


def test_the_window_opens_without_a_band_when_nothing_is_kept(in_the_demo):
    assert window.launched("") == {}, "nothing to say, nothing to do"


def test_the_window_opens_without_a_caption_outside_the_demo(in_the_real_library):
    assert window.launched("") == {}, "your own library is never captioned"


def test_switching_the_demo_takes_the_caption_off(shelved, mocker):
    mocker.patch("kobold.showcase.switch", return_value="Demo library: left · your own books are back")
    document = window.act("default", "demo", "head:go:demo", ctx=shelved)
    assert band_of(document) == caption.band(""), "a caption written in the demo should not stay over your own books"


def test_the_kept_caption_is_shown_at_once_when_asked_for(in_the_demo):
    caption.keep(SAID)
    document = window.caption_kept()
    assert SAID in texts_in(band_of(document)), "a recorder writes the caption and asks for it: no sheet, nothing typed"
    assert "sheet" not in document and "update" not in document, "and the footer keeps what the last action said"


def test_asking_for_a_caption_when_none_is_kept_empties_the_band(in_the_demo):
    caption.keep(SAID)
    caption.keep("")
    assert band_of(window.caption_kept()) == caption.band(""), "taking a caption off is asked for the same way"


def test_nothing_is_shown_for_that_key_outside_the_demo(in_the_real_library):
    assert window.caption_kept() == {}, "your own library is never captioned"
