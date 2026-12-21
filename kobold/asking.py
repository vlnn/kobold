from __future__ import annotations

import json
import os
from typing import NamedTuple

from hoard.items import Head

from kobold import callings, guide

ASK = "ask_help"
OFFER = "askhelp"
FILE = "answer.json"
MOST_LINES = 4
PICK = (
    "These are the lines of the help of kobold, a tool that keeps ebooks on a Mac and an e-reader. "
    "Which lines answer the question? Give the numbers of at most four, the most useful first, and none when no line bears on it."
)
ANSWER = (
    "Answer the question about kobold, a tool that keeps ebooks on a Mac and an e-reader, from these help articles alone. "
    "Be brief: four sentences at most, in the language of the question. "
    "Name keys, filters and menu entries exactly as the articles write them. When the articles do not say, say that the help does not say."
)
PICKED = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "integer"}}}, "required": ["lines"]}
ANSWERED = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
NOT_IN_THE_HELP = "The help does not say."
ANSWER_NOTE = "the chat model's answer, made from the help lines listed · it may be wrong, and the lines are there to check it"
ANSWER_HINT = "↩ on a line opens its article"
OFFER_NOTE = "the chat model answers from this help and names the lines it used"
NO_LINES = Head("none", "No help line bears on that", "⎋ goes back")


class Answer(NamedTuple):
    question: str
    text: str
    lines: tuple = ()


def contents() -> str:
    return "\n".join(f"[{number}] {topic.title} — {topic.note}" for number, topic in enumerate(guide.TOPICS))


def examples_of(topic: guide.Topic) -> str:
    return "\n".join(f"{typed} — {does}" for typed, does in topic.examples)


def article_of(number: int) -> str:
    topic = guide.TOPICS[number]
    return "\n".join((f"[{number}] {topic.title}", topic.note, *topic.article, "Examples:", examples_of(topic)))


def articles(numbers: tuple) -> str:
    return "\n\n".join(article_of(number) for number in numbers)


def put(instructions: str, question: str) -> str:
    return f"{instructions}\n\nQuestion: {question}"


def is_a_line(number) -> bool:
    return type(number) is int and 0 <= number < len(guide.TOPICS)


def known_lines(reply) -> tuple:
    given = reply.get("lines") if isinstance(reply, dict) else None
    numbers = given if isinstance(given, list) else []
    return tuple(dict.fromkeys(number for number in numbers if is_a_line(number)))[:MOST_LINES]


def text_of(reply) -> str:
    said = reply.get("answer") if isinstance(reply, dict) else None
    return said.strip() if isinstance(said, str) else ""


def answer_to(question: str, ask) -> Answer:
    lines = known_lines(ask(put(PICK, question), contents(), PICKED))
    if not lines:
        return Answer(question, NOT_IN_THE_HELP)
    return Answer(question, text_of(ask(put(ANSWER, question), articles(lines), ANSWERED)) or NOT_IN_THE_HELP, lines)


def path_in(ctx) -> str:
    return os.path.join(ctx.cache, FILE)


def remember(answer: Answer, ctx) -> None:
    with open(path_in(ctx), "w", encoding="utf-8") as handle:
        json.dump(answer._asdict(), handle, ensure_ascii=False)


def recalled(ctx) -> Answer | None:
    try:
        with open(path_in(ctx), encoding="utf-8") as handle:
            kept = json.load(handle)
        return Answer(kept["question"], kept["text"], known_lines(kept))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def offer(question: str) -> tuple:
    return (Head(OFFER, f"Ask the model: {question}", OFFER_NOTE, verb=ASK, arg=question),)


def offered(question: str, ctx) -> tuple:
    asked = question.strip()
    return offer(asked) if asked and callings.chat_of(ctx) else ()


def with_offer(rows: tuple, question: str, ctx) -> tuple:
    asking = offered(question, ctx)
    return tuple(row for row in rows if not (asking and row is guide.NO_HELP)) + asking


def rows(answer: Answer | None) -> tuple:
    if answer is None:
        return (guide.NO_HELP,)
    return tuple(guide.line(number, guide.TOPICS[number]) for number in answer.lines) or (NO_LINES,)


def paragraphs(text: str) -> list:
    return [part.strip() for part in text.splitlines() if part.strip()]


def panel(answer: Answer | None) -> list:
    if answer is None:
        return []
    said = [guide.label(f"he_p{number}", text, "labelColor", {"size": 12}) for number, text in enumerate(paragraphs(answer.text))]
    return [
        guide.label("he_title", answer.question, "labelColor", {"size": 15, "weight": "semibold"}),
        guide.label("he_note", ANSWER_NOTE, "secondaryLabelColor", {"size": 11}),
        *said,
        guide.label("he_hint", ANSWER_HINT, "controlAccentColor", {"size": 11}),
    ]
