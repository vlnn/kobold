import importlib.util
from pathlib import Path

import pytest

SOURCE = Path(__file__).parent.parent / "workflow" / "video.py"
DEMOS = Path(__file__).parent.parent / "demos"


def loaded():
    spec = importlib.util.spec_from_file_location("video", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


video = loaded()
SCENARIOS = sorted(DEMOS.glob("*.demo"))


def scripts(steps: list) -> list:
    return [step.script for step in steps]


def test_blank_lines_and_comments_are_not_steps():
    assert video.steps_of("\n# what this shows\n   \nwait 1\n") == video.steps_of("wait 1"), "a scenario may be annotated"


def test_a_wait_only_pauses():
    (step,) = video.steps_of("wait 1.5")
    assert (step.script, step.pause) == ("", 1.5), "nothing is sent to Alfred while the viewer reads"


@pytest.mark.parametrize(
    ("chord", "script"),
    [
        ("↩", "key code 36"),
        ("↓", "key code 125"),
        ("←", "key code 123"),
        ("⎋", "key code 53"),
        ("⇥", "key code 48"),
        ("⌘↩", "key code 36 using {command down}"),
        ("⌘⇧↩", "key code 36 using {command down, shift down}"),
        ("⌃↩", "key code 36 using {control down}"),
        ("⌘⌥↩", "key code 36 using {command down, option down}"),
        ("⌘L", 'keystroke "l" using {command down}'),
        ("⌘Y", 'keystroke "y" using {command down}'),
        ("⌃[", 'keystroke "[" using {control down}'),
        ("⌘.", 'keystroke "." using {command down}'),
    ],
)
def test_a_key_is_pressed_as_the_help_writes_it(chord, script):
    (step,) = video.steps_of(f"key {chord}")
    assert step.script == f'tell application "System Events" to {script}', f"{chord} should be sent as {script}"


def test_several_keys_on_a_line_are_pressed_one_after_another():
    assert scripts(video.steps_of("key ↓ ↓ ↩")) == scripts(video.steps_of("key ↓\nkey ↓\nkey ↩")), "a line may hold a run of keys"


def test_text_is_typed_a_letter_at_a_time_by_one_script():
    (step,) = video.steps_of("type we")
    assert step.script.splitlines() == [
        'tell application "System Events"',
        'repeat with letter in characters of "we"',
        "keystroke (letter as text)",
        "delay 0.2",
        "end repeat",
        "end tell",
    ], "a viewer should see the line being typed, evenly, which one call a letter would not give"


def test_typing_is_slow_enough_to_follow():
    assert 3 <= 1 / video.A_LETTER <= 5, "three to five letters a second is what a viewer reads along with"
    assert video.BETWEEN_LETTERS < video.A_LETTER, "the delay asked of the script leaves room for the keystroke itself"


def test_a_key_leaves_time_to_see_what_it_did():
    assert video.AFTER_A_KEY >= 1.4 and video.AFTER_TYPING >= 1.8, "a list that changes is looked at before the next key"


def test_typing_is_given_the_time_it_takes_and_the_list_time_to_search():
    (short,), (long,) = video.steps_of("type we"), video.steps_of("type wells +library")
    assert long.pause - short.pause == pytest.approx(12 * video.A_LETTER), "every letter has its share of the timeline"
    assert short.pause == pytest.approx(2 * video.A_LETTER + video.AFTER_TYPING), "and the search runs once the typing stops"


@pytest.mark.parametrize(("typed", "sent"), [('"', '\\"'), ("\\", "\\\\")])
def test_a_typed_quote_or_backslash_cannot_end_the_applescript(typed, sent):
    (step,) = video.steps_of(f"type {typed}")
    assert f'characters of "{sent}"' in step.script, f"{typed} should be escaped"


def test_letters_the_keyboard_layout_may_lack_are_pasted():
    (step,) = video.steps_of("type франко")
    assert step.paste == "франко", "System Events types by key, and a Latin layout has no key for ф"
    assert step.script == 'tell application "System Events" to keystroke "v" using {command down}', "so the word goes through the clipboard"


def test_opening_asks_alfred_for_the_keyword_and_presses_return():
    asked, pressed = video.steps_of("open")
    assert asked.script == 'tell application "Alfred" to search "kb "', "kb opens kobold's window"
    assert pressed.script == 'tell application "System Events" to key code 36', "once ↩ is pressed on the keyword"


def test_opening_can_bring_a_line_along():
    asked, _ = video.steps_of("open +nook")
    assert asked.script == 'tell application "Alfred" to search "kb +nook"', "as kb +nook does when typed in Alfred"


def test_a_caption_is_kept_and_the_window_asked_to_show_it():
    (step,) = video.steps_of("caption just one more kobold feature...")
    assert step.caption == "just one more kobold feature...", "the recorder writes the caption where the window keeps it"
    assert step.script.endswith('keystroke "l" using {command down, option down}'), (
        "and ⌥⌘L has the window show what is kept, with no sheet"
    )


def test_a_caption_without_words_takes_the_caption_off():
    (step,) = video.steps_of("caption")
    assert step.caption == "", "an empty caption is kept as none"
    assert step.script.endswith('keystroke "l" using {command down, option down}'), "and the window is asked to show that"


def test_a_step_that_is_no_caption_keeps_none():
    assert all(step.caption is None for step in video.steps_of("type we\nkey ↩\nwait 1")), "only a caption touches the kept caption"


def test_a_caption_is_kept_before_its_key_is_pressed(mocker):
    done = []
    mocker.patch.object(video, "keep_caption", side_effect=lambda words: done.append(("kept", words)))
    mocker.patch.object(video, "told", side_effect=lambda script: done.append(("pressed", script.splitlines()[-1][-12:])))
    video.send(video.steps_of("caption now this")[0])
    assert [what for what, _ in done] == ["kept", "pressed"], "the window can only show a caption that is already kept"
    assert done[0] == ("kept", "now this"), "with the words of the scenario"


def test_clearing_selects_the_line_and_deletes_it():
    assert [step.script.rsplit(" to ")[-1] for step in video.steps_of("clear")] == ['keystroke "a" using {command down}', "key code 51"], (
        "an action leaves its search in the field, and the next one starts from an empty line"
    )


def test_a_line_that_is_no_step_is_refused_with_its_number():
    with pytest.raises(ValueError, match="line 2.*jump"):
        video.steps_of("wait 1\njump around")


def test_a_key_nobody_knows_is_refused():
    with pytest.raises(ValueError, match="⌘⌘"):
        video.steps_of("key ⌘⌘")


def test_the_length_of_a_scenario_is_what_its_steps_take():
    steps = video.steps_of("wait 2\nkey ↩")
    assert video.length_of(steps) == pytest.approx(2 + video.AFTER_A_KEY + video.CALL), "a pause and a key, and the call that presses it"


def test_a_recording_lasts_as_long_as_its_scenario_and_ends_by_itself():
    command = video.recording("/tmp/a.mov", (100, 200, 900, 640), 29.2)
    assert command[:2] == ["screencapture", "-v"], "macOS records the screen itself"
    assert "-V30" in command, "screencapture saves the video when its own time is up: nothing has to stop it"
    assert "-R100,200,900,640" in command, "only the window is filmed, with nothing of the desktop around it"
    assert command[-1] == "/tmp/a.mov", "into the file asked for"


class Clock:
    def __init__(self, a_call_takes: float):
        self.now = 0.0
        self.a_call_takes = a_call_takes
        self.slept = []

    def __call__(self) -> float:
        return self.now

    def call(self, _step) -> None:
        self.now += self.a_call_takes

    def sleep(self, seconds: float) -> None:
        self.slept.append(round(seconds, 3))
        self.now += seconds


@pytest.mark.parametrize("a_call_takes", [0.05, 0.15, 0.3])
def test_steps_keep_to_the_timeline_however_long_a_call_takes(a_call_takes):
    clock, steps = Clock(a_call_takes), video.steps_of("key ↩ ↓\nwait 2\nkey ↩")
    video.play_all(steps, send=clock.call, clock=clock, sleep=clock.sleep)
    assert clock.now == pytest.approx(max(video.length_of(steps), 0)), "the video is cut at the planned length, so playing ends there"


def test_a_call_that_overruns_its_slot_is_not_waited_for_twice():
    clock, steps = Clock(5), video.steps_of("key ↩")
    video.play_all(steps, send=clock.call, clock=clock, sleep=clock.sleep)
    assert clock.slept == [0], "a late step is followed at once"


def test_the_whole_screen_is_filmed_when_the_window_cannot_be_found():
    assert not any(part.startswith("-R") for part in video.recording("/tmp/a.mov", None, 30)), "better a wide video than none"


@pytest.mark.parametrize(("answer", "frame"), [("100, 200, 900, 640\n", (100, 200, 900, 640)), ("", None), ("missing value", None)])
def test_the_window_frame_is_read_from_what_system_events_answers(answer, frame):
    assert video.frame_in(answer) == frame, f"{answer!r} should be read as {frame}"


def test_a_video_is_stored_beside_its_scenario(tmp_path):
    scenario = tmp_path / "01-read.demo"
    assert video.video_of(scenario) == tmp_path / "01-read.mov", "the folder of scenarios is the folder of videos"


def test_scenarios_are_played_in_the_order_of_their_names(tmp_path):
    for name in ("02-b.demo", "01-a.demo", "notes.txt"):
        (tmp_path / name).write_text("wait 1\n")
    assert [path.name for path in video.scenarios_in(tmp_path)] == ["01-a.demo", "02-b.demo"], "only scenarios, in order"


@pytest.mark.parametrize(
    ("ffmpeg", "named", "why"),
    [
        ("/usr/local/bin/ffmpeg", "01-a.mp4", "with ffmpeg the video that stays is the lighter one"),
        (None, "01-a.mov", "without it the recording stays as it was made"),
    ],
)
def test_a_dry_run_prints_what_would_be_sent(tmp_path, capsys, mocker, ffmpeg, named, why):
    mocker.patch("shutil.which", return_value=ffmpeg)
    (tmp_path / "01-a.demo").write_text("open\nwait 1\n")
    video.main([str(tmp_path), "--dry-run"])
    printed = capsys.readouterr().out
    assert 'search "kb "' in printed, "a scenario can be read back before Alfred is touched"
    assert f"→ {named} " in printed, why
    assert not list(tmp_path.glob("01-a.m*")), "and nothing is recorded"


def test_there_are_scenarios_to_play():
    assert SCENARIOS, "make video needs something to film"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda path: path.name)
def test_every_shipped_scenario_can_be_read(scenario):
    steps = video.steps_of(scenario.read_text(encoding="utf-8"))
    assert steps[0].script == 'tell application "Alfred" to search "kb "' or "search" in steps[0].script, (
        "a scenario starts by opening the window"
    )
    assert video.length_of(steps) < 120, "a demo should be short enough to watch"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda path: path.name)
def test_every_shipped_scenario_says_what_it_shows(scenario):
    assert any(line.startswith("caption ") for line in scenario.read_text(encoding="utf-8").splitlines()), (
        "a video without a caption leaves the viewer guessing"
    )


class Recorder:
    def __init__(self, ends_after: int, said: bytes = b""):
        self.asked = []
        self.ends_after = ends_after
        self.said = said

    def communicate(self, timeout=None):
        self.asked.append("wait")
        if self.asked.count("wait") < self.ends_after:
            raise video.subprocess.TimeoutExpired("screencapture", timeout)
        return b"", self.said

    def send_signal(self, sent):
        self.asked.append(sent)


@pytest.mark.parametrize(
    ("ends_after", "asked"),
    [(1, ["wait"]), (2, ["wait", video.signal.SIGINT, "wait"])],
)
def test_a_recording_is_left_to_end_and_only_interrupted_when_it_does_not(ends_after, asked):
    recorder = Recorder(ends_after)
    video.stopped(recorder, limit=30)
    assert recorder.asked == asked, "its own time limit saves the video; an interrupt is for a recorder that outstays it"


def test_what_the_recorder_said_is_kept_for_the_report():
    assert video.stopped(Recorder(1, b"screencapture: cannot record\n"), limit=30) == "screencapture: cannot record", (
        "when no video was written its words are all there is to go on"
    )


def test_a_video_that_was_written_is_reported(tmp_path):
    target = tmp_path / "a.mov"
    target.write_bytes(b"moov")
    assert video.written(target, "") == target, "the path is only printed for a file that is there"


@pytest.mark.parametrize("left", [None, b""], ids=["no file", "an empty file"])
def test_a_video_that_was_not_written_is_an_error_that_says_why(tmp_path, left):
    target = tmp_path / "a.mov"
    if left is not None:
        target.write_bytes(left)
    with pytest.raises(video.NotFilmed, match="(?s)a.mov was not written.*cannot record.*Screen Recording"):
        video.written(target, "screencapture: cannot record")


def test_a_still_of_the_last_frame_is_taken_beside_the_video(tmp_path):
    scenario = tmp_path / "01-read.demo"
    assert video.still_of(scenario) == tmp_path / "01-read.png", "a picture for a README, lighter than any video"
    assert video.shot(str(video.still_of(scenario)), (100, 200, 900, 640)) == [
        "screencapture",
        "-x",
        "-R100,200,900,640",
        str(tmp_path / "01-read.png"),
    ], "the same frame as the video films"


def test_a_video_is_made_lighter_at_half_its_size(tmp_path):
    command = video.lightening(tmp_path / "a.mov", tmp_path / "a.mp4")
    assert command[0] == "ffmpeg" and command[-1] == str(tmp_path / "a.mp4"), "ffmpeg writes the mp4 beside the recording"
    assert "scale=iw/2:-2" in " ".join(command), "a retina recording is twice the size anyone watches it at"
    assert "-an" in command, "there is no sound to keep"


def test_the_recording_is_replaced_by_the_lighter_video(tmp_path, mocker):
    recording = tmp_path / "a.mov"
    recording.write_bytes(b"moov")
    mocker.patch.object(video.shutil, "which", return_value="/opt/homebrew/bin/ffmpeg")
    run = mocker.patch.object(video.subprocess, "run", side_effect=lambda command, **_: Path(command[-1]).write_bytes(b"mp4"))
    assert video.lightened(recording) == tmp_path / "a.mp4", "the mp4 is what is reported"
    assert not recording.exists(), "and the heavy recording is not left beside it"
    run.assert_called_once()


def test_the_recording_is_kept_where_there_is_no_ffmpeg(tmp_path, mocker):
    recording = tmp_path / "a.mov"
    recording.write_bytes(b"moov")
    mocker.patch.object(video.shutil, "which", return_value=None)
    assert video.lightened(recording) == recording, "macOS has no converter of its own to count on"


def test_the_recording_is_kept_when_ffmpeg_fails(tmp_path, mocker):
    recording = tmp_path / "a.mov"
    recording.write_bytes(b"moov")
    mocker.patch.object(video.shutil, "which", return_value="/opt/homebrew/bin/ffmpeg")
    mocker.patch.object(video.subprocess, "run", side_effect=video.subprocess.CalledProcessError(1, "ffmpeg"))
    assert video.lightened(recording) == recording and recording.exists(), "a failed conversion should not cost the recording"


GONE = "Alfred's window is gone"


def test_keys_are_only_pressed_while_alfred_has_a_window():
    guarded = video.guarded('tell application "System Events" to key code 36').splitlines()
    assert guarded[:3] == [
        'tell application "System Events"',
        f'if not (exists window 1 of process "Alfred") then error "{GONE}"',
        "end tell",
    ], "a key sent after Alfred closed would be typed into whatever is in front, a terminal say"
    assert guarded[3] == 'tell application "System Events" to key code 36', "the key follows the check in the same call"


def test_asking_alfred_itself_needs_no_window_yet():
    asked = 'tell application "Alfred" to search "kb "'
    assert video.guarded(asked) == asked, "the search is what brings the window up"


def test_every_key_is_sent_guarded(mocker):
    told = mocker.patch.object(video, "told")
    video.send(video.steps_of("key ↩")[0])
    assert GONE in told.call_args.args[0], "no step presses a key unchecked"


def test_a_closed_window_ends_the_run_with_its_reason(mocker, tmp_path):
    (tmp_path / "01-a.demo").write_text("open\nkey ↩\n")
    gone = video.subprocess.CalledProcessError(1, "osascript", stderr=f"execution error: {GONE} (-2700)")
    mocker.patch.object(video.sys, "platform", "darwin")
    mocker.patch.object(video, "clipboard", return_value="")
    mocker.patch.object(video, "copy")
    mocker.patch.object(video, "film", side_effect=gone)
    with pytest.raises(SystemExit, match="Alfred's window closed.*nothing more was typed"):
        video.main([str(tmp_path)])


def test_the_size_of_kobolds_window_is_read_from_the_bundle():
    assert video.window_size() == (900, 640), "ui.json says how large the window opens"


@pytest.mark.parametrize(
    ("frame", "is_it"),
    [((100, 200, 900, 640), True), ((100, 200, 901, 639), True), ((300, 180, 680, 420), False), (None, False)],
    ids=["kobold's window", "a point off", "Alfred's own results", "no window"],
)
def test_kobolds_window_is_told_from_alfreds_results_by_its_size(frame, is_it):
    assert video.is_kobolds(frame) == is_it, "kb answered by another workflow shows Alfred's list, where ↩ acts on a book"


def test_filming_does_not_start_in_a_window_that_is_not_kobolds(mocker):
    mocker.patch.object(video, "window_frame", return_value=(300, 180, 680, 420))
    with pytest.raises(video.NotFilmed, match="(?s)680×420.*not kobold's window"):
        video.kobolds_frame()


def test_kobolds_frame_is_what_gets_filmed(mocker):
    mocker.patch.object(video, "window_frame", return_value=(100, 200, 900, 640))
    assert video.kobolds_frame() == (100, 200, 900, 640), "the frame asked for once is the frame filmed"


def test_the_window_is_opened_by_the_keyword_it_has_in_this_alfred(monkeypatch):
    monkeypatch.setenv("KOBOLD_KEYWORD", "kob")
    asked, _ = video.steps_of("open +nook")
    assert asked.script == 'tell application "Alfred" to search "kob +nook"', "a keyword changed in Alfred is the one to type"


@pytest.mark.parametrize("unset", ["", "  "])
def test_the_keyword_is_kb_unless_another_is_named(monkeypatch, unset):
    monkeypatch.setenv("KOBOLD_KEYWORD", unset)
    asked, _ = video.steps_of("open")
    assert asked.script == 'tell application "Alfred" to search "kb "', "kb is what a release opens the window with"


def test_a_wrong_window_names_the_keyword_tried_and_how_to_give_another(mocker, monkeypatch):
    monkeypatch.setenv("KOBOLD_KEYWORD", "kb")
    mocker.patch.object(video, "window_frame", return_value=(300, 180, 680, 420))
    with pytest.raises(video.NotFilmed, match="(?s)kb and ↩ opened.*make video KEYWORD="):
        video.kobolds_frame()


def a_checkout(root: Path, sources: dict) -> Path:
    (root / "kobold").mkdir(parents=True)
    for name, text in sources.items():
        (root / "kobold" / name).write_text(text)
    return root


@pytest.mark.parametrize(
    ("installed", "differing", "why"),
    [
        ({"window.py": "new", "caption.py": "same"}, [], "the same files are the same build"),
        ({"window.py": "old", "caption.py": "same"}, ["window.py"], "a file that differs is an older build"),
        ({"caption.py": "same"}, ["window.py"], "a file the installed build lacks is one too"),
    ],
)
def test_an_installed_build_is_compared_with_the_checkout(tmp_path, installed, differing, why):
    checkout = a_checkout(tmp_path / "checkout", {"window.py": "new", "caption.py": "same"})
    assert video.differing(a_checkout(tmp_path / "installed", installed), checkout) == differing, why


def an_installed_workflow(preferences: Path, folder: str, bundle_id: str) -> Path:
    home = preferences / "workflows" / folder
    home.mkdir(parents=True)
    with open(home / "info.plist", "wb") as handle:
        video.plistlib.dump({"bundleid": bundle_id}, handle)
    return home


def test_the_installed_workflow_is_found_by_its_bundle_id(tmp_path):
    an_installed_workflow(tmp_path, "user.workflow.A", "com.example.other")
    kobold = an_installed_workflow(tmp_path, "user.workflow.B", video.BUNDLE_ID)
    assert video.installed_in(tmp_path) == kobold, "Alfred names workflow folders by a random id"


def test_no_installed_workflow_is_found_where_there_is_none(tmp_path):
    assert video.installed_in(tmp_path) is None, "preferences kept somewhere else cannot be checked, and are not guessed at"


def test_alfreds_preferences_are_where_alfred_says(tmp_path):
    said = tmp_path / "prefs.json"
    said.write_text('{"current": "/Users/me/Sync/Alfred.alfredpreferences"}')
    assert video.preferences(said) == Path("/Users/me/Sync/Alfred.alfredpreferences"), "synced preferences are not in the default place"
    assert video.preferences(tmp_path / "none.json") == Path(video.DEFAULT_PREFERENCES).expanduser(), "else the default is tried"


def test_filming_stops_when_alfred_runs_an_older_kobold(mocker, tmp_path):
    (tmp_path / "01-a.demo").write_text("open\nwait 1\n")
    mocker.patch.object(video.sys, "platform", "darwin")
    mocker.patch.object(video, "out_of_date", return_value=["window.py", "caption.py"])
    film = mocker.patch.object(video, "film")
    with pytest.raises(SystemExit, match="(?s)not this checkout.*window.py, caption.py.*make window"):
        video.main([str(tmp_path)])
    film.assert_not_called()
