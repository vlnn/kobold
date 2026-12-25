"""Build the Alfred 6 workflow: hoard's classic bundle plus the window in kobold.alfredui.

uv run --python 3.13 python workflow/assemble.py   → dist/kobold-window.alfredworkflow
KOBOLD_BUILD_LABEL=pr14.abc1234 marks a test build: the workflow's version becomes 0.13.0+pr14.abc1234,
in Alfred's list and in version.json, which the stats read.
"""

from __future__ import annotations

import json
import os
import plistlib
import re
import shutil
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

from hoard import build

BUNDLE = "kobold.alfredui"
ARCHIVE = "kobold-window.alfredworkflow"
CLASSIC_KEYWORD = "kbc"
FILTER = "alfred.workflow.input.scriptfilter"
KEYWORD = "alfred.workflow.input.keyword"
WINDOW = "alfred.workflow.userinterface.alfredui"
ACTION = "alfred.workflow.action.script"
TRIGGER = "alfred.workflow.trigger.external"
FROM_ATLAS = "atlas"
CLASSIC_ACT = 'hoard.py act "$verb" "$1"'
PICKS = '-m kobold.picks "$1"'
INSIDE_ALFRED = 0
OPTIONAL_ARGUMENT = 1
SETTING = {"src": "variable", "scriptenv": True, "default": ""}
LABEL_SETTING = "KOBOLD_BUILD_LABEL"
PLAIN = re.compile(r"[0-9A-Za-z.]+")
VERSIONS = "version.json"
KERNEL = "hoard"


def uid(plist: dict, role: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{plist['bundleid']}/{role}")).upper()


def script_filter(plist: dict) -> dict:
    return next(item for item in plist["objects"] if item["type"] == FILTER)


def keyword_object(plist: dict, keyword: str) -> dict:
    config = {
        "keyword": keyword,
        "argumenttype": OPTIONAL_ARGUMENT,
        "withspace": True,
        "text": plist["name"],
        "subtext": plist["description"],
    }
    return {"type": KEYWORD, "uid": uid(plist, "window-keyword"), "version": 1, "config": config}


def window_object(plist: dict) -> dict:
    config = {"path": BUNDLE, "launchmode": INSIDE_ALFRED, "stackview": False}
    return {"type": WINDOW, "uid": uid(plist, "window"), "version": 1, "config": config}


def link_to(target: dict) -> dict:
    return {"destinationuid": target["uid"], "modifiers": 0, "modifiersubtext": "", "vitoclose": False}


def with_window(plist: dict) -> dict:
    classic = script_filter(plist)
    keyword, window = keyword_object(plist, classic["config"]["keyword"]), window_object(plist)
    classic["config"]["keyword"] = CLASSIC_KEYWORD
    plist["objects"] += [keyword, window]
    plist["connections"][keyword["uid"]] = [link_to(window)]
    plist["uidata"].update({keyword["uid"]: {"xpos": 50, "ypos": 220}, window["uid"]: {"xpos": 300, "ypos": 220}})
    return plist


def of_type(plist: dict, kind: str) -> dict:
    return next(item for item in plist["objects"] if item["type"] == kind)


def trigger_object(plist: dict) -> dict:
    config = {"triggerid": FROM_ATLAS, "availableviaurlhandler": True}
    return {"type": TRIGGER, "uid": uid(plist, "atlas-trigger"), "version": 1, "config": config}


# run as the classic action is, python and all: only what it runs differs
def picks_object(plist: dict) -> dict:
    classic = of_type(plist, ACTION)
    config = {**classic["config"], "script": classic["config"]["script"].replace(CLASSIC_ACT, PICKS)}
    return {**classic, "uid": uid(plist, "atlas-picks"), "config": config}


# a link in the atlas page runs the trigger; the script keeps the picked books and its output is the search the window opens with
def with_way_in(plist: dict) -> dict:
    trigger, script, window = trigger_object(plist), picks_object(plist), of_type(plist, WINDOW)
    plist["objects"] += [trigger, script]
    plist["connections"].update({trigger["uid"]: [link_to(script)], script["uid"]: [link_to(window)]})
    plist["uidata"].update({trigger["uid"]: {"xpos": 50, "ypos": 400}, script["uid"]: {"xpos": 300, "ypos": 400}})
    return plist


def build_label() -> str:
    return os.environ.get(LABEL_SETTING, "")


def labelled(version: str, label: str) -> str:
    return f"{version}+{label}" if PLAIN.fullmatch(label) else version


def with_label(plist: dict, label: str) -> dict:
    plist["version"] = labelled(plist["version"], label)
    return plist


def with_labelled_kind(versions: dict, label: str) -> dict:
    return {name: version if name == KERNEL else labelled(version, label) for name, version in versions.items()}


def setting_names(plist: dict) -> list:
    return [entry["variable"] for entry in plist["userconfigurationconfig"]]


def with_settings(ui: dict, names: list) -> dict:
    ui["variablesconfig"].update({name: dict(SETTING) for name in names})
    return ui


def rewritten_json(path: Path, change) -> None:
    path.write_text(json.dumps(change(json.loads(path.read_text(encoding="utf-8"))), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rewritten_plist(path: Path, change) -> dict:
    with open(path, "rb") as handle:
        plist = change(plistlib.load(handle))
    with open(path, "wb") as handle:
        plistlib.dump(plist, handle, fmt=plistlib.FMT_XML)
    return plist


def unpacked_classic(repo: Path, scratch: Path) -> Path:
    folder = scratch / "workflow"
    with zipfile.ZipFile(build.bundle(repo, scratch / "classic")) as archive:
        archive.extractall(folder)
    return folder


def staged(repo: Path, scratch: Path) -> Path:
    folder = unpacked_classic(repo, scratch)
    shutil.copytree(repo / "workflow" / BUNDLE, folder / BUNDLE)
    plist = rewritten_plist(folder / "info.plist", lambda plist: with_label(with_way_in(with_window(plist)), build_label()))
    rewritten_json(folder / BUNDLE / "ui.json", lambda ui: with_settings(ui, setting_names(plist)))
    rewritten_json(folder / VERSIONS, lambda versions: with_labelled_kind(versions, build_label()))
    return folder


def shipped(folder: Path) -> list:
    return sorted(path for path in folder.rglob("*") if path.is_file() and not path.name.startswith("."))


def zipped(folder: Path, archive_path: Path) -> Path:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in shipped(folder):
            archive.write(path, str(path.relative_to(folder)))
    return archive_path


def assemble(repo=".", keep: Path | None = None) -> Path:
    repo = Path(repo).resolve()
    with tempfile.TemporaryDirectory() as scratch:
        folder = staged(repo, Path(scratch))
        if keep:
            shutil.copytree(folder, keep, dirs_exist_ok=True)
        return zipped(folder, repo / "dist" / ARCHIVE)


if __name__ == "__main__":
    print(assemble(*sys.argv[1:2], keep=Path(sys.argv[2]) if len(sys.argv) > 2 else None))
