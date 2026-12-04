import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from kobold import cells, dashboard, pane, scope, window
from tests.test_cells import BOOK

BUNDLE = Path(__file__).parent.parent / "workflow" / "kobold.alfredui"
PARTS = sorted(BUNDLE.glob("components/*.json"))


CHROME_HEIGHT = 93
LINE_HEIGHT = 14


def loaded(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def declared_ids() -> list:
    return [node["id"] for part in PARTS for node in walk(loaded(part)) if isinstance(node.get("id"), str)]


def cell_ids() -> set:
    return {node["id"] for node in walk(loaded(BUNDLE / "components" / "books.json")["cell"]["root"]) if "id" in node}


def test_every_id_in_the_window_is_declared_once():
    ids = declared_ids()
    assert len(ids) == len(set(ids)), "Alfred needs every id in the window to be unique"


def test_everything_a_search_updates_exists_in_the_window(shelved):
    updated = set(window.search("", "stats", shelved)["update"]["ids"]) | {"query"}
    assert updated <= set(declared_ids()), "a script should only update components the window declares"


def test_every_cell_property_a_row_sets_belongs_to_the_cell():
    components = {key.split(".")[0] for key in cells.row_of(BOOK) if "." in key}
    assert components <= cell_ids(), "a row should only fill components the cell has"


def test_the_selection_action_in_the_bundle_is_the_one_the_pane_describes():
    assert loaded(BUNDLE / "actions" / "show-selected.json") == pane.selection_action(), (
        "show-selected.json should be regenerated from kobold.pane.selection_action() when the pane changes"
    )


def component(ident: str) -> dict:
    return next(node for part in PARTS for node in walk(loaded(part)) if node.get("id") == ident)


@pytest.mark.parametrize("ident", ["jobtext", "n_library", "n_nook", "n_vault", "n_untagged"])
def test_a_label_filled_without_a_relayout_has_its_width_reserved(ident):
    assert component(ident)["constraints"]["size"]["width"] > 0, (
        f"{ident} starts empty and is filled by an update that does not re-layout, so it needs room from the start"
    )


def test_the_key_hints_have_their_lines_reserved():
    hints = component("d_action")
    assert hints["constraints"]["size"]["height"] >= 6 * LINE_HEIGHT, "a book names up to six keys and is shown without a re-layout"
    assert hints["linebreak"] == "wordwrap", "one key a line"


def test_everything_the_menu_for_all_updates_exists_in_the_window(shelved):
    updated = set(window.menu("all", "delany", "", ctx=shelved)["update"]["ids"])
    assert updated <= set(declared_ids()), "the mosaic pane should be declared before a script fills it"


def children_of(ident: str) -> list:
    return [child.get("id") for child in component(ident)["components"]]


@pytest.mark.parametrize("ident", ["d_ring", "d_reading"])
def test_the_reading_ring_and_its_note_each_take_a_line_of_the_pane(ident):
    assert ident in children_of("bookpane"), f"{ident} should be centred by the pane itself, not by a row whose width is a guess"


def test_the_reading_ring_sits_in_the_middle_of_its_line():
    assert component("d_ring")["constraints"]["position"] == "centre", "the ring should be centred under the cover"


def test_the_reading_note_is_centred_across_the_pane():
    note = component("d_reading")
    assert (note["constraints"].get("stretch"), note["textalign"]) == ("horizontal", "centre"), (
        "a note of any length should be centred without a re-layout"
    )


def test_the_stats_pane_holds_a_panel_for_every_scope():
    assert children_of("statspane") == [scope.view(name) for name in scope.SCOPES], "the cursor picks one of these panels to show"


def stats_panel() -> dict:
    return component(scope.view(scope.OVERVIEW))


def room_for_stats() -> int:
    return loaded(BUNDLE / "ui.json")["window"]["size"]["height"] - CHROME_HEIGHT


def stacked_height(pane: dict, lines: int) -> int:
    return 2 * pane["padding"] + lines * LINE_HEIGHT + (lines - 1) * pane["spacing"]


def test_the_fullest_stats_panel_fits_the_pane():
    needed = stacked_height(stats_panel(), dashboard.most_lines())
    assert needed <= room_for_stats(), "Alfred squashes every line of a panel taller than the pane, so the fullest one should fit"


def test_the_window_script_can_be_run():
    assert os.access(BUNDLE / "scripts" / "window", os.X_OK), "Alfred runs the script directly, so it should be executable"


@pytest.mark.parametrize("variable", ["typed", "picked", "seen", "watch", "view"])
def test_the_pulse_passes_what_a_tick_needs(variable):
    ui = loaded(BUNDLE / "ui.json")
    assert f"{{var:{variable}}}" in ui["pulse"]["args"], f"the pulse should hand {variable} to the tick"
    assert variable in ui["variablesconfig"], f"{variable} should have a declared source"


def script_calls() -> list:
    files = [BUNDLE / "ui.json", *PARTS, *sorted(BUNDLE.glob("actions/menu-*.json"))]
    return [node["args"] for file in files for node in walk(loaded(file)) if node.get("src") == "scripts/window"]


def test_every_script_call_names_a_mode_the_window_answers():
    assert {args[0] for args in script_calls()} <= set(window.MODES), "an event should not run a mode that no longer exists"


@pytest.mark.parametrize("mode", ["act", "menu"])
def test_a_key_passes_where_the_window_is(mode):
    spots = [args[4:] for args in script_calls() if args[0] == mode]
    assert spots and all(spot == ["{var:view}", "{var:back}", "{var:backview}"] for spot in spots), (
        f"{mode} should know the view and what to go back to"
    )


@pytest.mark.parametrize("variable", ["view", "back", "backview"])
def test_what_a_script_sets_has_a_declared_source(variable):
    assert variable in loaded(BUNDLE / "ui.json")["variablesconfig"], f"{variable} should be declared before a script sets it"


def root_shortcuts() -> dict:
    return {entry["shortcut"]: entry["action"] for entry in loaded(BUNDLE / "ui.json")["window"]["root"]["shortcuts"]}


def field_events() -> dict:
    return {event["triggers"]: event["action"] for event in component("query")["events"]}


def test_return_belongs_to_the_field():
    assert field_events()["actioned"] == "{file:actions/menu-one.json}", (
        "a focused field keeps Return to itself, so that is where ↩ is answered"
    )
    assert "↩" not in root_shortcuts(), "a shortcut for it would never be reached"


def test_shift_return_is_caught_as_the_line_break_it_types():
    assert component("query")["multiline"] is True, "only a multiline field tells ⇧↩ from ↩: it breaks the line"
    edited = field_events()["changed"]
    assert edited["src"] == "scripts/shifted" and edited["async"], "every edit is looked at for that break, off the UI thread"
    assert edited["args"][0] == "{value:self.text}", "in the text as it is now"


@pytest.mark.parametrize("name", ["window", "shifted"])
def test_the_scripts_can_be_run(name):
    assert os.access(BUNDLE / "scripts" / name, os.X_OK), f"Alfred runs {name} directly, so it should be executable"


def test_every_key_the_field_would_keep_has_command_in_it():
    plain = [key for key in root_shortcuts() if "↩" in key and "⌘" not in key and key != "⌃↩"]
    assert plain == [], "↩, ⇧↩ and ⌥↩ never leave a text field; only ⌘ and ⌃ combinations reach a shortcut"


def test_every_book_found_has_a_key_that_needs_no_trick():
    assert root_shortcuts()["⌘⇧↩"] == "{file:actions/menu-all.json}", "⌘⇧↩ should open the menu for every book found"


@pytest.mark.parametrize(("name", "scope"), [("menu-one", "one"), ("menu-all", "all")])
def test_a_shared_action_shows_it_is_working_and_then_asks_for_the_menu(name, scope):
    feedback, script = loaded(BUNDLE / "actions" / f"{name}.json")
    assert "status" in feedback["src"]["update"]["ids"], "feedback comes first"
    assert script["args"][:2] == ["menu", scope] and script["async"], "then the script, in the background"


@pytest.mark.parametrize("name", ["library", "nook", "vault", "untagged"])
def test_a_counter_is_a_button_that_toggles_its_filter(name):
    counter = component(f"n_{name}")
    assert (counter["type"], counter["bordered"]) == ("button", False), "a click belongs on a button, drawn as plain text"
    assert counter["events"][0]["action"]["args"][:2] == ["toggle", name], f"and should toggle +{name}"


def test_tab_is_left_to_the_field():
    assert "⇥" not in root_shortcuts(), "a focused field moves focus on ⇥ before a shortcut sees it"


def test_the_right_arrow_expands_the_selected_row():
    action = root_shortcuts()["→"]
    assert (action["src"], action["async"]) == ("scripts/window", True), "→ should ask the window script, off the UI thread"
    assert action["args"] == ["expand", "{value:query.text}", "{value:books.selected.uid}", "{var:view}"], (
        "with the text as it is now, the row under the cursor and the view"
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [("no\nva", "shifted no\nva uid"), ("nova", ""), ("no\tva", "")],
)
def test_the_shim_hands_over_only_a_key_the_field_typed(tmp_path, text, expected):
    shutil.copy(BUNDLE / "scripts" / "shifted", tmp_path / "shifted")
    (tmp_path / "window").write_text('#!/bin/sh\nprintf "%s" "$*"\n')
    (tmp_path / "window").chmod(0o755)
    answered = subprocess.run([tmp_path / "shifted", text, "uid"], capture_output=True, text=True, check=True).stdout
    assert answered == expected, f"{text!r} should be answered with {expected!r}"
