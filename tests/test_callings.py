import pytest

from kobold import callings

CANDIDATES = {"Q313737": "Drusus Julius Caesar — Claudius's paternal cousin", "Q325906": "Agrippa Postumus — Claudius's second cousin"}
STRANGERS = [("Castor", "then Castor struck him"), ("Postumus", "poor Postumus was sent away")]


def test_the_model_is_shown_the_people_and_the_names_in_their_sentences(mocker):
    ask = mocker.Mock(return_value={"names": []})
    callings.guessed(CANDIDATES, STRANGERS, ask)
    question, shown, schema = ask.call_args.args
    assert "Q313737: Drusus Julius Caesar — Claudius's paternal cousin" in shown, "each candidate goes with its id"
    assert "Castor: …then Castor struck him…" in shown, "each name goes with a piece of the book"
    assert schema["properties"]["names"]["items"]["required"] == ["name", "id"], "the answer is a list of name and id"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (
            {"names": [{"name": "Castor", "id": "Q313737"}, {"name": "Postumus", "id": "Q325906"}]},
            {"Castor": "Q313737", "Postumus": "Q325906"},
        ),
        ({"names": [{"name": "Castor", "id": ""}]}, {}),
        ({"names": [{"name": "Castor", "id": "Q999"}]}, {}),
        ({"names": [{"name": "Livia", "id": "Q313737"}]}, {}),
        ({"names": ["Castor", {"id": "Q313737"}]}, {}),
        ({"oops": 1}, {}),
        (None, {}),
    ],
)
def test_only_answers_about_asked_names_and_known_people_are_kept(answer, expected):
    assert callings.guessed(CANDIDATES, STRANGERS, lambda *_: answer) == expected, f"{answer} should leave {expected}"


@pytest.mark.parametrize(("candidates", "strangers"), [({}, STRANGERS), (CANDIDATES, [])])
def test_the_model_is_not_asked_about_nothing(mocker, candidates, strangers):
    ask = mocker.Mock()
    assert callings.guessed(candidates, strangers, ask) == {}, "no people or no names means no question"
    ask.assert_not_called()


def test_without_a_model_nothing_is_guessed():
    assert callings.guessed(CANDIDATES, STRANGERS, None) == {}, "no chat server, no guesses"


def test_no_chat_server_in_the_settings_means_no_model(context_with):
    assert callings.chat_of(context_with()) is None, "a setup without a chat server should not try to ask"


def test_the_chat_server_is_asked_as_hoard_asks_it(mocker, context_with):
    mocker.patch("kobold.callings.chosen_model", return_value="qwen")
    request = mocker.patch("kobold.callings.request", return_value={"choices": [{"message": {"content": '{"names": []}'}}]})
    ask = callings.chat_of(context_with(hoard_chat_url="http://localhost:8080/v1", hoard_chat_key="k"))
    assert ask("Q?", "evidence", callings.SCHEMA) == {"names": []}, "the JSON in the reply is the answer"
    url, sent = request.call_args.args
    assert url == "http://localhost:8080/v1/chat/completions" and sent["model"] == "qwen", "the chosen chat model on the configured server"
    assert request.call_args.kwargs == {"key": "k"}, "the key from the settings goes along"
