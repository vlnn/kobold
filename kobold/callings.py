from __future__ import annotations

import json

from hoard.alfred.chat import request

from kobold import index

QUESTION = "For each name, give the id of the person it means in this book. Leave the id empty when the evidence does not settle it."
INSTRUCTIONS = "Answer only from the evidence, as JSON matching the schema."
SCHEMA = {
    "type": "object",
    "properties": {
        "names": {
            "type": "array",
            "items": {"type": "object", "properties": {"name": {"type": "string"}, "id": {"type": "string"}}, "required": ["name", "id"]},
        }
    },
    "required": ["names"],
}
MODEL = "SELECT value FROM meta WHERE key = 'model_chat'"
OPENAI_PREFIX = "/v1"


def evidence(candidates: dict, strangers: list) -> str:
    people = "\n".join(f"{identifier}: {described}" for identifier, described in candidates.items())
    names = "\n".join(f"{name}: …{around}…" for name, around in strangers)
    return f"People:\n{people}\n\nNames:\n{names}"


def accepted(answer, candidates: dict, strangers: list) -> dict:
    asked = {name for name, _ in strangers}
    pairs = answer.get("names", []) if isinstance(answer, dict) else []
    usable = (pair for pair in pairs if isinstance(pair, dict))
    return {pair.get("name"): pair.get("id") for pair in usable if pair.get("name") in asked and pair.get("id") in candidates}


def guessed(candidates: dict, strangers: list, ask) -> dict:
    if not (ask and candidates and strangers):
        return {}
    return accepted(ask(QUESTION, evidence(candidates, strangers), SCHEMA), candidates, strangers)


def payload(model: str, question: str, shown: str, schema: dict) -> dict:
    return {
        "model": model,
        "temperature": 0,
        "messages": [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": f"{question}\n\nEvidence:\n{shown}"}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}},
    }


def content_of(reply: dict) -> str:
    return reply["choices"][0]["message"]["content"]


def server_url(ctx) -> str:
    url = ctx.setting("hoard_chat_url").strip().rstrip("/")
    return url[: -len(OPENAI_PREFIX)] if url.endswith(OPENAI_PREFIX) else url


def chosen_model(ctx) -> str:
    rows = index.rows(ctx, MODEL)
    return rows[0][0] or "" if rows else ""


def chat_of(ctx):
    url, model, key = server_url(ctx), chosen_model(ctx), ctx.setting("hoard_chat_key").strip()
    if not (url and model):
        return None

    def ask(question: str, shown: str, schema: dict):
        reply = request(f"{url}/v1/chat/completions", payload(model, question, shown, schema), key=key)
        return json.loads(content_of(reply))

    return ask
