"""Film the scenarios in a folder against the real Alfred, one video beside each scenario.

uv run python workflow/video.py demos            → demos/*.mp4 and a last-frame demos/*.png, one per demos/*.demo
                                                   (a .mov where there is no ffmpeg to make it lighter)
uv run python workflow/video.py demos 03         → only the scenarios whose name starts with 03
uv run python workflow/video.py demos --dry-run  → print what would be sent, touch nothing

macOS only. The terminal needs Accessibility (to press keys) and Screen Recording (to film) in
System Settings → Privacy & Security, and the kobold workflow has to be installed in Alfred.
Every scenario is played in a fresh demo library; your own books are never shown or touched.

A scenario is one step a line:
    open [words]      kb, or kb words, and ↩: the window. The first line; filming starts once it is up.
                      KOBOLD_KEYWORD=kob in the environment types kob instead, for an Alfred where the keyword was changed.
    type words        typed a letter at a time, four letters a second
    key ⌘⇧↩ ↓ ↩      keys as the help writes them, pressed one after another
    caption words     shown under the list at once. Without words: the caption is taken off.
    clear             ⌘A ⌫: an empty field, which is home
    wait 1.5          seconds for the viewer to read
    # anything        a note
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import plistlib
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

REPO = Path(__file__).resolve().parent.parent
SCENARIO = ".demo"
VIDEO = ".mov"
LIGHT = ".mp4"
STILL = ".png"
KEYWORD = "kb"
KEYWORD_SETTING = "KOBOLD_KEYWORD"
BUNDLE_ID = "com.anokhin.kobold"
DATA = f"~/Library/Application Support/Alfred/Workflow Data/{BUNDLE_ID}"
CACHE = f"~/Library/Caches/com.runningwithcrayons.Alfred/Workflow Data/{BUNDLE_ID}"

CALL = 0.15
QUICK = 0.05
BETWEEN_LETTERS = 0.2
A_LETTER = 0.25
AFTER_TYPING = 1.8
AFTER_A_KEY = 1.4
AFTER_OPENING = 1.5
AFTER_ASKING = 0.3
SHOW_CAPTION = "⌥⌘L"
AFTER_A_CAPTION = 1.0
LEAD_IN = 0.6
TAIL = 1.5
GRACE = 5

KEYS_FROM = 'tell application "System Events"'
GONE = "Alfred's window is gone"
GUARD = f'{KEYS_FROM}\nif not (exists window 1 of process "Alfred") then error "{GONE}"\nend tell'
WINDOW_CLOSED = "Alfred's window closed in the middle of a scenario, so nothing more was typed. The video of it is not complete."
NOT_KOBOLDS = (
    "{} and ↩ opened {}, not kobold's window, so nothing was filmed or pressed there.\n"
    "If the window has another keyword in your Alfred, name it: make video KEYWORD=kob\n"
    "(kb is the released one; a keyword changed in Alfred stays changed when the workflow is updated)."
)
PREFERENCES_SAID = "~/Library/Application Support/Alfred/prefs.json"
DEFAULT_PREFERENCES = "~/Library/Application Support/Alfred/Alfred.alfredpreferences"
SHOWN = 4
OLDER_BUILD = (
    "The kobold installed in Alfred is not this checkout ({} differ), so the video would show another window.\n"
    "Install this one first:  make window && open dist/kobold-window.alfredworkflow"
)
UI = REPO / "workflow" / "kobold.alfredui" / "ui.json"
SLACK = 2
SYSTEM_EVENTS = 'tell application "System Events" to '
ALFRED = 'tell application "Alfred" to '
FRAME = SYSTEM_EVENTS + 'tell process "Alfred" to get {position, size} of front window'
MODIFIERS = {"⌘": "command down", "⇧": "shift down", "⌃": "control down", "⌥": "option down"}
MODIFIER_ORDER = ("⌘", "⌃", "⌥", "⇧")
KEY_CODES = {"↩": 36, "⇥": 48, "␣": 49, "⌫": 51, "⎋": 53, "←": 123, "→": 124, "↓": 125, "↑": 126}
PERMISSIONS = (
    "Alfred could not be driven. Give this terminal Accessibility and Screen Recording in "
    "System Settings → Privacy & Security, and check that the kobold workflow is installed."
)


CANNOT_FILM = (
    "Give this terminal Screen Recording in System Settings → Privacy & Security, restart it, and try\n"
    "    screencapture -v -V3 /tmp/try.mov && ls -l /tmp/try.mov\n"
    "If that writes no file either, the terminal cannot record the screen yet."
)


class NotFilmed(RuntimeError):
    pass


class Step(NamedTuple):
    script: str = ""
    pause: float = 0.0
    paste: str = ""
    caption: str | None = None


def quoted(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def held(modifiers: str) -> str:
    down = [MODIFIERS[sign] for sign in MODIFIER_ORDER if sign in modifiers]
    return f" using {{{', '.join(down)}}}" if down else ""


def split_chord(chord: str) -> tuple:
    modifiers = "".join(sign for sign in chord[:-1] if sign in MODIFIERS)
    if len(modifiers) != len(chord) - 1 or chord[-1] in MODIFIERS or len(set(modifiers)) != len(modifiers):
        raise ValueError(f"{chord} is not a key")
    return modifiers, chord[-1]


def pressed(chord: str, pause: float = AFTER_A_KEY) -> Step:
    modifiers, key = split_chord(chord)
    stroke = f"key code {KEY_CODES[key]}" if key in KEY_CODES else f'keystroke "{quoted(key.lower())}"'
    return Step(SYSTEM_EVENTS + stroke + held(modifiers), pause)


# one script for the whole line: a call a letter would type as unevenly as osascript starts
def spelled(text: str) -> Step:
    lines = (
        'tell application "System Events"',
        f'repeat with letter in characters of "{quoted(text)}"',
        "keystroke (letter as text)",
        f"delay {BETWEEN_LETTERS}",
        "end repeat",
        "end tell",
    )
    return Step("\n".join(lines), len(text) * A_LETTER + AFTER_TYPING)


# System Events presses keys of the layout in use, which may have none for a letter of another script
def pasted(text: str, pause: float = AFTER_TYPING) -> Step:
    return Step(pressed("⌘V").script, pause, paste=text)


def typed(text: str) -> list:
    return [spelled(text) if text.isascii() else pasted(text)]


def keys(chords: str) -> list:
    return [pressed(chord) for chord in chords.split()]


def waited(seconds: str) -> list:
    return [Step(pause=float(seconds))]


# a keyword can be changed in Alfred, and a changed one outlives the workflow's updates
def keyword() -> str:
    return os.environ.get(KEYWORD_SETTING, "").strip() or KEYWORD


def opened(words: str) -> list:
    return [Step(f'{ALFRED}search "{quoted(f"{keyword()} {words}")}"', AFTER_ASKING), pressed("↩", AFTER_OPENING)]


# nobody types a caption in a video: the recorder writes it where the window keeps it, and ⌥⌘L has the window show it
def captioned(words: str) -> list:
    return [pressed(SHOW_CAPTION, AFTER_A_CAPTION)._replace(caption=words)]


def cleared(_nothing: str = "") -> list:
    return [pressed("⌘A", QUICK), pressed("⌫")]


VERBS = {"open": opened, "type": typed, "key": keys, "wait": waited, "caption": captioned, "clear": cleared}
TAKES_NOTHING = ("open", "caption", "clear")


def is_step(line: str) -> bool:
    return bool(line.strip()) and not line.lstrip().startswith("#")


def steps_of_line(line: str) -> list:
    verb, _, rest = line.strip().partition(" ")
    if verb not in VERBS or not (rest.strip() or verb in TAKES_NOTHING):
        raise ValueError(f"{line.strip()!r} is not a step")
    return VERBS[verb](rest.strip())


def numbered(text: str) -> list:
    return [(number, line) for number, line in enumerate(text.splitlines(), 1) if is_step(line)]


def read_line(number: int, line: str) -> list:
    try:
        return steps_of_line(line)
    except (ValueError, KeyError) as error:
        raise ValueError(f"line {number}: {error}") from error


def steps_of(text: str) -> list:
    return [step for number, line in numbered(text) for step in read_line(number, line)]


def opens(line: str) -> bool:
    return line.strip().partition(" ")[0] == "open"


# the window has to be up before its frame can be asked for, so the opening is played before filming starts
def acts_of(text: str) -> tuple:
    lines = numbered(text)
    opening = read_line(*lines[0]) if lines and opens(lines[0][1]) else []
    return opening, steps_of(text)[len(opening) :]


def slot_of(step: Step) -> float:
    return step.pause + (CALL if step.script else 0)


def length_of(steps: list) -> float:
    return sum(slot_of(step) for step in steps)


def frame_in(answer: str) -> tuple | None:
    parts = [part.strip() for part in answer.split(",")]
    return tuple(int(part) for part in parts) if len(parts) == 4 and all(part.lstrip("-").isdigit() for part in parts) else None


def region(frame: tuple) -> str:
    left, top, width, height = frame
    return f"-R{left},{top},{width},{height}"


# the video is saved when screencapture's own time is up, which is the one way of ending it seen to work
def recording(target: str, frame: tuple | None, seconds: float) -> list:
    return ["screencapture", "-v", "-x", f"-V{math.ceil(seconds)}", *([region(frame)] if frame else []), target]


def video_of(scenario: Path) -> Path:
    return scenario.with_suffix(VIDEO)


def still_of(scenario: Path) -> Path:
    return scenario.with_suffix(STILL)


def scenarios_in(folder: Path, starts: tuple = ()) -> list:
    found = sorted(path for path in folder.iterdir() if path.suffix == SCENARIO)
    return [path for path in found if not starts or path.name.startswith(starts)]


def told(script: str) -> str:
    return subprocess.run(["osascript", "-e", script], check=True, capture_output=True, text=True).stdout


def clipboard() -> str:
    return subprocess.run(["pbpaste"], capture_output=True, text=True).stdout


def copy(text: str) -> None:
    subprocess.run(["pbcopy"], input=text, text=True, check=True)


# keys go to whatever is in front: once Alfred's window is gone that is a terminal, and a pasted caption a command
def guarded(script: str) -> str:
    return f"{GUARD}\n{script}" if script.startswith(KEYS_FROM) else script


def keep_caption(words: str) -> None:
    sys.path.insert(0, str(REPO))
    from kobold import caption

    caption.keep(words, workflow_settings())


def send(step: Step) -> None:
    if step.caption is not None:
        keep_caption(step.caption)
    if step.paste:
        copy(step.paste)
    if step.script:
        told(guarded(step.script))


def play(step: Step) -> None:
    send(step)
    time.sleep(step.pause)


# the recording ends at the planned second, so each step is held to its slot whatever its call took
def play_all(steps: list, send=send, clock=time.monotonic, sleep=time.sleep) -> None:
    due = clock()
    for step in steps:
        send(step)
        due += slot_of(step)
        sleep(max(due - clock(), 0))


def window_size() -> tuple:
    size = json.loads(UI.read_text(encoding="utf-8"))["window"]["size"]
    return size["width"], size["height"]


def is_kobolds(frame: tuple | None) -> bool:
    return frame is not None and all(abs(found - meant) <= SLACK for found, meant in zip(frame[2:], window_size()))


def found_instead(frame: tuple | None) -> str:
    return f"a {frame[2]}×{frame[3]} window" if frame else "no window"


# when kb is answered by a list of books, ↩ acts on the first of them: nothing is filmed or pressed in such a window
def kobolds_frame() -> tuple:
    frame = window_frame()
    if not is_kobolds(frame):
        raise NotFilmed(NOT_KOBOLDS.format(keyword(), found_instead(frame)))
    return frame


def window_frame() -> tuple | None:
    try:
        return frame_in(told(FRAME))
    except subprocess.CalledProcessError:
        return None


def ended(recorder, seconds: float) -> bytes | None:
    try:
        return recorder.communicate(timeout=seconds)[1]
    except subprocess.TimeoutExpired:
        return None


def interrupted(recorder, seconds: float) -> bytes | None:
    recorder.send_signal(signal.SIGINT)
    return ended(recorder, seconds)


def stopped(recorder, limit: float) -> str:
    said = ended(recorder, limit)
    said = interrupted(recorder, GRACE) if said is None else said
    return (said or b"").decode(errors="replace").strip()


def written(target: Path, said: str) -> Path:
    if target.is_file() and target.stat().st_size:
        return target
    raise NotFilmed(f"{target.name} was not written. screencapture said: {said or 'nothing'}\n{CANNOT_FILM}")


# a retina recording is twice the size it is watched at and barely compressed: ffmpeg makes it some thirty times lighter
def lightening(source: Path, target: Path) -> list:
    picture = ["-vf", "fps=30,scale=iw/2:-2", "-c:v", "libx264", "-crf", "26", "-preset", "slow", "-pix_fmt", "yuv420p"]
    return ["ffmpeg", "-v", "error", "-y", "-i", str(source), *picture, "-an", "-movflags", "+faststart", str(target)]


def converted(source: Path, target: Path) -> bool:
    try:
        subprocess.run(lightening(source, target), check=True)
    except (subprocess.CalledProcessError, OSError):
        return False
    return target.is_file() and target.stat().st_size > 0


def can_lighten() -> bool:
    return bool(shutil.which("ffmpeg"))


def kept_of(scenario: Path) -> Path:
    return scenario.with_suffix(LIGHT if can_lighten() else VIDEO)


def lightened(recording: Path) -> Path:
    target = recording.with_suffix(LIGHT)
    if not can_lighten() or not converted(recording, target):
        return recording
    recording.unlink()
    return target


def shot(target: str, frame: tuple | None) -> list:
    return ["screencapture", "-x", *([region(frame)] if frame else []), target]


def filmed(steps: list, scenario: Path, frame: tuple) -> Path:
    target = video_of(scenario)
    seconds = LEAD_IN + length_of(steps) + TAIL
    target.unlink(missing_ok=True)
    recorder = subprocess.Popen(recording(str(target), frame, seconds), stderr=subprocess.PIPE)
    try:
        time.sleep(LEAD_IN)
        play_all(steps)
        subprocess.run(shot(str(still_of(scenario)), frame), check=False)
    finally:
        said = stopped(recorder, TAIL + GRACE)
    return lightened(written(target, said))


def workflow_settings() -> dict:
    places = {"alfred_workflow_data": os.path.expanduser(DATA), "alfred_workflow_cache": os.path.expanduser(CACHE)}
    return {**places, **os.environ}


def demo_tools() -> tuple:
    sys.path.insert(0, str(REPO))
    from kobold import demo, showcase

    return demo, showcase


def fresh_demo(settings: dict) -> None:
    demo, showcase = demo_tools()
    if demo.is_on(settings):
        showcase.switch(settings)
    showcase.switch(settings)


def demo_left(settings: dict) -> None:
    demo, showcase = demo_tools()
    if demo.is_on(settings):
        showcase.switch(settings)


def closed() -> None:
    with contextlib.suppress(subprocess.CalledProcessError):
        send(pressed("⎋"))


def film(scenario: Path) -> Path:
    opening, rest = acts_of(scenario.read_text(encoding="utf-8"))
    settings = workflow_settings()
    fresh_demo(settings)
    try:
        play_all(opening)
        return filmed(rest, scenario, kobolds_frame())
    finally:
        closed()
        demo_left(settings)


def described(step: Step) -> str:
    sent = step.script or "(wait)"
    noted = f"   ← pasted: {step.paste}" if step.paste else f"   ← caption: {step.caption}" if step.caption is not None else ""
    return f"  {step.pause:5.2f}s  {sent}{noted}"


def preview(scenario: Path) -> None:
    opening, rest = acts_of(scenario.read_text(encoding="utf-8"))
    print(f"{scenario.name} → {kept_of(scenario).name} · about {length_of(rest) + LEAD_IN + TAIL:.0f} s")
    print("\n".join(described(step) for step in [*opening, *rest]))


def preferences(said: Path | None = None) -> Path:
    try:
        return Path(json.loads((said or Path(PREFERENCES_SAID).expanduser()).read_text(encoding="utf-8"))["current"])
    except (OSError, ValueError, KeyError):
        return Path(DEFAULT_PREFERENCES).expanduser()


def bundle_id_of(plist: Path) -> str:
    try:
        with open(plist, "rb") as handle:
            return plistlib.load(handle).get("bundleid", "")
    except (OSError, ValueError):
        return ""


def installed_in(preferences: Path) -> Path | None:
    plists = sorted(preferences.glob("workflows/*/info.plist"))
    return next((plist.parent for plist in plists if bundle_id_of(plist) == BUNDLE_ID), None)


def same(one: Path, other: Path) -> bool:
    return other.is_file() and one.read_bytes() == other.read_bytes()


# a build copies the package as it is, so a source that differs from the installed one means Alfred runs another build
def differing(installed: Path, checkout: Path) -> list:
    sources = sorted((checkout / "kobold").glob("*.py"))
    return [source.name for source in sources if not same(source, installed / "kobold" / source.name)]


def out_of_date() -> list:
    installed = installed_in(preferences())
    return differing(installed, REPO) if installed else []


def named(files: list) -> str:
    return ", ".join(files[:SHOWN]) + (f" and {len(files) - SHOWN} more" if len(files) > SHOWN else "")


def film_all(scenarios: list) -> None:
    if sys.platform != "darwin":
        raise SystemExit("Filming drives the real Alfred, so it runs on macOS only. --dry-run prints the steps anywhere.")
    if stale := out_of_date():
        raise SystemExit(OLDER_BUILD.format(named(stale)))
    kept = clipboard()
    try:
        for scenario in scenarios:
            print(f"filming {scenario.name}…", flush=True)
            print(f"  {film(scenario)}", flush=True)
    except subprocess.CalledProcessError as error:
        said = (error.stderr or "").strip()
        raise SystemExit(WINDOW_CLOSED if GONE in said else f"{PERMISSIONS}\n{said}") from error
    except NotFilmed as error:
        raise SystemExit(str(error)) from error
    finally:
        copy(kept)


def main(argv=None) -> None:
    given = list(sys.argv[1:] if argv is None else argv)
    words = [word for word in given if not word.startswith("--")]
    scenarios = scenarios_in(Path(words[0] if words else REPO / "demos"), tuple(words[1:]))
    if not scenarios:
        raise SystemExit("No scenarios found: a scenario is a .demo file.")
    if "--dry-run" in given:
        for scenario in scenarios:
            preview(scenario)
    else:
        film_all(scenarios)


if __name__ == "__main__":
    main()
