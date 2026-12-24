import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from kobold import cells, dashboard, pane, scope, views, window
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


WHERE = ["{var:view}", "{var:back}", "{var:backview}"]
FINISH = {"type": "json", "src": {"finish": {}}}


def test_the_field_is_a_text_area_so_that_return_and_tab_reach_the_window():
    assert component("query")["type"] == "textarea", "a text field keeps ↩ and hands ⇥ to the focus ring; a text area types them"
    note, ask = field_events()["changed"]
    assert (note["src"], note["args"]) == ("scripts/typed", ["note", "{value:self.text}"]), (
        "every edit first says, at once, that a key is being worked on, or shows or hides the hint"
    )
    assert "async" not in note, "so that Working… is written before the window script answers"
    assert (ask["src"], ask["async"]) == ("scripts/typed", True), "and then asks the window script, off the UI thread"
    assert ask["args"] == ["ask", "{value:self.text}", "{value:books.selected.uid}", *WHERE, "{var:typed}"], (
        "with the text as it is now, the row under the cursor, where the window is and the line the list shows"
    )


def test_a_pause_in_typing_still_searches():
    assert field_events()["typingstopped"]["args"] == ["search", "{value:self.text}", "{var:view}"], (
        "the list should follow the field once typing stops"
    )


def test_a_label_behind_the_field_stands_in_for_its_placeholder():
    hint, field = component("hint"), component("query")
    assert (hint["type"], hint["font"]) == ("label", field["font"]), "the hint should look like a line not typed yet"
    assert hint["text"] == views.SEARCH_HINT, "and say what the search takes before any script has answered"
    assert "placeholder" not in field, "a text area has no placeholder of its own"


def test_the_line_the_window_opens_with_is_put_in_after_it_has_opened():
    events = {event["triggers"]: event["action"]["args"] for event in loaded(BUNDLE / "ui.json")["window"]["root"]["events"]}
    assert events == {"preload": ["search", "{var:typed}", ""], "launched": ["opened", "{var:typed}"]}, (
        "the rows are read before the window shows, and the field gets its line once it has the focus"
    )
    assert component("query")["text"] == "", "a text the field holds before it has the focus comes up selected"


@pytest.mark.parametrize("name", ["window", "typed"])
def test_the_scripts_can_be_run(name):
    assert os.access(BUNDLE / "scripts" / name, os.X_OK), f"Alfred runs {name} directly, so it should be executable"


def test_no_shortcut_waits_for_a_key_the_field_types():
    plain = [key for key in root_shortcuts() if key in ("↩", "⇧↩", "⌥↩", "⇥")]
    assert plain == [], "↩ and ⇥ are typed into the text area and never reach a shortcut"


@pytest.mark.parametrize(("key", "action"), [("→", "{file:actions/menu-one.json}"), ("⌘⇧↩", "{file:actions/menu-all.json}")])
def test_a_key_that_opens_a_menu_shares_its_action(key, action):
    assert root_shortcuts()[key] == action, f"{key} should do what {action} does"


@pytest.mark.parametrize(
    ("key", "args"),
    [
        ("←", ["arrow-back", *WHERE]),
        ("⌃[", ["leave", *WHERE]),
        ("⌘.", ["leave", *WHERE]),
        ("⌃I", ["expand", "{value:query.text}", "{value:books.selected.uid}", "{var:view}"]),
        ("⌘Y", ["look", "{var:typed}", "{value:books.selected.uid}", "{var:view}"]),
        ("⌥⌘C", ["copy", "{var:typed}", "{value:books.selected.uid}", "{var:view}"]),
        ("⌘L", ["caption"]),
        ("⌥⌘L", ["caption-kept"]),
    ],
)
def test_a_key_asks_the_window_script(key, args):
    action = root_shortcuts()[key]
    assert (action["src"], action["async"]) == ("scripts/window", True), f"{key} should ask the window script, off the UI thread"
    assert action["args"] == args, f"{key} should run {args[0]} with what it needs to know"


@pytest.mark.parametrize("key", ["⎋", "⌘W"])
def test_a_key_that_closes_the_window_asks_no_script(key):
    assert root_shortcuts()[key] == FINISH, f"{key} should close the window from anywhere, at once"


def test_what_the_footer_says_has_a_label_of_its_own():
    told = set(window.told("")["update"]["ids"]) | set(window.failed(OSError())["update"]["ids"])
    assert told <= set(declared_ids()), "what just happened is written left of the footer, apart from the count on its right"


@pytest.mark.parametrize(("name", "scope"), [("menu-one", "one"), ("menu-all", "all")])
def test_a_shared_action_shows_it_is_working_and_then_asks_for_the_menu(name, scope):
    feedback, script = loaded(BUNDLE / "actions" / f"{name}.json")
    assert "notice" in feedback["src"]["update"]["ids"], "feedback comes first"
    assert script["args"][:2] == ["menu", scope] and script["async"], "then the script, in the background"


@pytest.mark.parametrize("name", ["library", "nook", "vault", "untagged"])
def test_a_counter_is_a_button_that_toggles_its_filter(name):
    counter = component(f"n_{name}")
    assert (counter["type"], counter["bordered"]) == ("button", False), "a click belongs on a button, drawn as plain text"
    assert counter["events"][0]["action"]["args"][:2] == ["toggle", name], f"and should toggle +{name}"


HINT_SHOWN = '{"update":{"ids":{"hint":{"hidden":false}}}}'
HINT_HIDDEN = '{"update":{"ids":{"hint":{"hidden":true}}}}'
WORKING = '{"update":{"ids":{"notice":{"text":"Working…","colour":"secondaryLabelColor"}}}}'


def shim_answer(tmp_path, *args) -> str:
    shutil.copy(BUNDLE / "scripts" / "typed", tmp_path / "typed")
    (tmp_path / "window").write_text('#!/bin/sh\nprintf "%s" "$*"\n')
    (tmp_path / "window").chmod(0o755)
    return subprocess.run([tmp_path / "typed", *args], capture_output=True, text=True, check=True).stdout


@pytest.mark.parametrize(
    ("text", "expected"),
    [("no\nva", WORKING), ("no\tva", WORKING), ("\n", WORKING), ("nova", HINT_HIDDEN), ("", HINT_SHOWN)],
)
def test_the_shim_notes_a_typed_key_and_else_shows_or_hides_the_hint(tmp_path, text, expected):
    assert shim_answer(tmp_path, "note", text) == expected, f"{text!r} should be noted with {expected!r}"


@pytest.mark.parametrize(
    ("text", "expected"),
    [("no\nva", "typed no\nva uid"), ("no\tva", "typed no\tva uid"), ("\n", "typed \n uid"), ("nova", ""), ("", "")],
)
def test_the_shim_asks_the_window_only_about_a_typed_key(tmp_path, text, expected):
    assert shim_answer(tmp_path, "ask", text, "uid") == expected, f"{text!r} should start the window script only for ↩ or ⇥"


def test_the_shims_working_note_is_the_one_the_other_keys_write():
    shared = loaded(BUNDLE / "actions" / "menu-one.json")[0]["src"]
    assert json.loads(WORKING) == shared, "↩ should say Working… exactly as → does"


def test_the_window_keeps_a_place_for_the_caption():
    from kobold import caption

    footer = loaded(BUNDLE / "components" / "footer.json")
    assert caption.band("") in footer["components"], "the caption band is replaced by id, so the window declares it empty, above the footer"
    assert footer["constraints"] == {"region": "bottom"}, "under the list, where subtitles go"
