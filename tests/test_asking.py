import pytest

from kobold import asking, cells, guide, views, window

URL = "http://localhost:8080"
NOOK_LINE = [topic.title for topic in guide.TOPICS].index("To the nook · Finish")
ROW_LINE = [topic.title for topic in guide.TOPICS].index("↩ on a book")
QUESTION = "how do I put a book on my reader?"
ANSWERED = "Press ↩ on the book and pick To the nook."


def replying(mocker, *answers):
    return mocker.Mock(side_effect=list(answers))


def picks(*numbers) -> dict:
    return {"lines": list(numbers)}


def says(text: str) -> dict:
    return {"answer": text}


def ids(document: dict) -> dict:
    return document["update"]["ids"]


def titles(document: dict) -> list:
    return [row["title.text"] for row in ids(document)["books"]["data"]["src"]]


def pane_texts(document: dict) -> list:
    return [part["text"] for part in ids(document)[guide.PANE]["components"]]


def status(document: dict) -> str:
    return ids(document)["notice"]["text"]


@pytest.fixture
def with_model(shelved, mocker):
    mocker.patch("kobold.callings.chosen_model", return_value="qwen")
    return shelved._replace(config={**shelved.config, "hoard_chat_url": URL})


@pytest.fixture
def model(mocker):
    def answering(*answers):
        ask = replying(mocker, *answers)
        mocker.patch("kobold.callings.chat_of", return_value=ask)
        return ask

    return answering


def test_the_model_first_picks_lines_from_the_titles_and_notes_alone(mocker):
    ask = replying(mocker, picks(NOOK_LINE), says(ANSWERED))
    asking.answer_to(QUESTION, ask)
    question, shown, schema = ask.call_args_list[0].args
    assert QUESTION in question, "the model should see the question as it was typed"
    assert f"[{NOOK_LINE}] To the nook · Finish" in shown, "every help line goes with its number"
    assert guide.TOPICS[NOOK_LINE].article[0] not in shown, "the articles are too long to send all at once"
    assert schema == asking.PICKED, "the reply is a list of line numbers"


def test_the_model_then_answers_from_the_articles_it_picked(mocker):
    ask = replying(mocker, picks(NOOK_LINE, ROW_LINE), says(ANSWERED))
    asking.answer_to(QUESTION, ask)
    question, shown, schema = ask.call_args_list[1].args
    assert QUESTION in question, "the question goes with the articles too"
    assert all(paragraph in shown for number in (NOOK_LINE, ROW_LINE) for paragraph in guide.TOPICS[number].article), (
        "the picked articles should be shown whole"
    )
    assert "dhalgren ↩ ↩" in shown, "and their examples"
    assert guide.TOPICS[0].article[0] not in shown, "an article that was not picked is not sent"
    assert schema == asking.ANSWERED, "the reply is the answer's text"


def test_an_answer_keeps_the_question_the_text_and_the_lines(mocker):
    answer = asking.answer_to(QUESTION, replying(mocker, picks(NOOK_LINE, ROW_LINE), says(f"  {ANSWERED}\n")))
    assert answer == asking.Answer(QUESTION, ANSWERED, (NOOK_LINE, ROW_LINE)), "what the window shows is all in the answer"


@pytest.mark.parametrize(
    ("reply", "kept"),
    [
        ({"lines": [NOOK_LINE, NOOK_LINE]}, (NOOK_LINE,)),
        ({"lines": [NOOK_LINE, 999, -1]}, (NOOK_LINE,)),
        ({"lines": [0, 1, 2, 3, 4, 5]}, (0, 1, 2, 3)),
        ({"lines": [str(NOOK_LINE), True, None, 1.5]}, ()),
        ({"lines": "all of them"}, ()),
        ({"oops": 1}, ()),
        (None, ()),
    ],
)
def test_only_lines_the_help_has_are_kept_and_at_most_four(reply, kept):
    assert asking.known_lines(reply) == kept, f"{reply} should leave {kept}"


@pytest.mark.parametrize("picked", [picks(), {"oops": 1}])
def test_a_question_no_line_bears_on_is_not_put_to_the_model_twice(mocker, picked):
    ask = replying(mocker, picked)
    assert asking.answer_to(QUESTION, ask) == asking.Answer(QUESTION, asking.NOT_IN_THE_HELP), "no line, no answer to make up"
    assert ask.call_count == 1, "there is nothing to answer from"


@pytest.mark.parametrize("reply", [says(""), says("   "), {"answer": 7}, {"oops": 1}, None])
def test_an_empty_answer_says_the_help_does_not_say(mocker, reply):
    answer = asking.answer_to(QUESTION, replying(mocker, picks(NOOK_LINE), reply))
    assert answer.text == asking.NOT_IN_THE_HELP, f"{reply} is no answer"


def test_an_answer_is_remembered_for_the_window_to_show(context_with):
    ctx = context_with()
    asking.remember(asking.Answer(QUESTION, ANSWERED, (NOOK_LINE,)), ctx)
    assert asking.recalled(ctx) == asking.Answer(QUESTION, ANSWERED, (NOOK_LINE,)), "the answer should come back as it was kept"


def test_nothing_asked_yet_is_no_answer(context_with):
    assert asking.recalled(context_with()) is None, "a window opened on a stale view should find nothing"


def test_without_a_chat_model_the_help_offers_no_asking(shelved):
    assert titles(window.search(QUESTION, "help", shelved)) == ["No help on that"], "the help should be as it was"


def test_with_a_chat_model_the_help_offers_to_ask_what_was_typed(with_model):
    assert titles(window.search(QUESTION, "help", with_model)) == [f"Ask the model: {QUESTION}"], (
        "a question no line holds can still be asked"
    )


def test_the_offer_comes_after_the_lines_that_match(with_model):
    listed = titles(window.search("who-is-who", "help", with_model))
    assert listed == ["Dictionary", "Ask the model: who-is-who"], "narrowing by words stays first, and instant"


def test_an_empty_help_offers_nothing_to_ask(with_model):
    assert not [title for title in titles(window.search("", "help", with_model)) if title.startswith("Ask the model")], (
        "there is no question yet"
    )


def test_a_question_mark_in_the_search_offers_to_ask_too(with_model):
    assert titles(window.search(f"? {QUESTION}", "", with_model))[0] == f"Ask the model: {QUESTION}", "the offer leads the books"


def test_an_ordinary_search_offers_no_asking(with_model):
    assert not [title for title in titles(window.search("dhalgren", "", with_model)) if title.startswith("Ask the model")], (
        "only ? and help ask about the help"
    )


def test_the_side_pane_says_what_return_does_on_the_offer():
    assert cells.rows_of(asking.offer(QUESTION))[0]["action"] == "↩ Ask the model", "the key should be named"


def test_return_on_the_offer_shows_the_answer_and_the_lines_it_used(with_model, model):
    model(picks(NOOK_LINE, ROW_LINE), says(ANSWERED))
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert shown["variables"]["view"] == views.ANSWER, "the answer has a view of its own"
    assert pane_texts(shown)[:3] == [QUESTION, asking.ANSWER_NOTE, ANSWERED], "the question, whose words these are, and the answer"
    assert titles(shown) == ["To the nook · Finish", "↩ on a book"], "the lines the model used are the rows"
    assert ids(shown)["query"]["text"] == "", "the field is cleared for the answer"


def test_the_answer_takes_the_side_pane_alone(with_model, model):
    model(picks(NOOK_LINE), says(ANSWERED))
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert [ids(shown)[pane]["hidden"] for pane in window.PANES] == [True, True, True, False], "the help pane holds the answer"
    assert shown["update"]["relayout"] is True, "new labels need laying out"


def test_an_answer_of_several_paragraphs_is_laid_out_as_such(with_model, model):
    model(picks(NOOK_LINE), says("First do this.\n\nThen that."))
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert pane_texts(shown)[2:4] == ["First do this.", "Then that."], "each paragraph is a label"


def test_a_step_back_from_an_answer_returns_to_the_help_as_it_was_asked(with_model, model):
    model(picks(NOOK_LINE), says(ANSWERED))
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert (shown["variables"]["back"], shown["variables"]["backview"]) == (QUESTION, "help"), "← leads back to the question"


def test_asking_from_the_search_returns_to_the_search(with_model, model):
    model(picks(NOOK_LINE), says(ANSWERED))
    shown = window.act("default", f"? {QUESTION}", "head:askhelp", "", ctx=with_model)
    assert (shown["variables"]["view"], shown["variables"]["back"], shown["variables"]["backview"]) == (
        views.ANSWER,
        f"? {QUESTION}",
        "",
    ), "the answer remembers the search that asked"


def test_return_on_a_line_of_the_answer_opens_its_article(with_model, model):
    model(picks(NOOK_LINE), says(ANSWERED))
    window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    opened = window.act("default", "", f"head:help:{NOOK_LINE}", views.ANSWER, ctx=with_model)
    assert opened["variables"]["view"] == f"article {NOOK_LINE}", "a line the model used can be read in full"
    assert opened["variables"]["backview"] == views.ANSWER, "and ← leads back to the answer"


def test_typing_over_an_answer_searches_the_help_again(with_model, model):
    model(picks(NOOK_LINE), says(ANSWERED))
    window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    typed = window.search("genre", views.ANSWER, with_model)
    assert typed["variables"]["view"] == "help" and "Genres" in titles(typed), "an answer is left for the help by typing"


def test_an_answer_with_no_lines_says_so(with_model, model):
    model(picks())
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert titles(shown) == ["No help line bears on that"], "an empty list should not look broken"
    assert pane_texts(shown)[2] == asking.NOT_IN_THE_HELP, "and the pane should say the help does not say"


def test_a_model_that_cannot_be_reached_leaves_the_help_and_says_why(with_model, mocker):
    from hoard import api

    mocker.patch("kobold.callings.request", side_effect=api.ModelError("connection refused", URL))
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert "variables" not in shown, "the help stays as it is"
    assert status(shown).startswith("The chat model could not be asked: "), "the footer should say what went wrong"


def test_a_reply_that_is_not_what_was_asked_for_says_so(with_model, mocker):
    mocker.patch("kobold.callings.request", return_value={"choices": [{"message": {"content": "not json"}}]})
    shown = window.act("default", QUESTION, "head:askhelp", "help", ctx=with_model)
    assert status(shown).startswith("The chat model could not be asked: "), "a garbled reply is a failure to ask, not a crash"


def test_other_keys_do_nothing_on_the_offer(with_model, model):
    ask = model(picks(NOOK_LINE), says(ANSWERED))
    assert window.act("cmd", QUESTION, "head:askhelp", "help", ctx=with_model) == {}, "⌘↩ sets a genre, and a question has none"
    ask.assert_not_called()


def test_a_stale_answer_view_with_nothing_asked_is_no_crash(with_model):
    assert titles(window.search("", views.ANSWER, with_model)) == ["No help on that"], "a view without its answer should say so"
