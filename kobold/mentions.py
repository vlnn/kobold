from __future__ import annotations

import re
from collections import Counter

ENDINGS = r"\w{0,3}"
NAME = re.compile(r"(?<=[^\W\d_] )[^\W\d_a-zа-яґєії][^\W\d_]{3,}")
WORD = re.compile(r"[^\W\d_]+")
AROUND = 90


def is_inflected(language: str) -> bool:
    return language.strip().lower().split("-")[0] not in ("", "en")


def pattern_for(term: str, inflected: bool) -> re.Pattern:
    one_word = " " not in term
    return re.compile(rf"(?<!\w){re.escape(term)}{ENDINGS if inflected and one_word else ''}(?!\w)")


def forms_of(term: str, text: str, inflected: bool = False) -> tuple:
    return tuple(dict.fromkeys(pattern_for(term, inflected).findall(text)))


def occurs(term: str, text: str, inflected: bool = False) -> bool:
    return pattern_for(term, inflected).search(text) is not None


def lowercase_words(text: str) -> set:
    return {word for word in WORD.findall(text) if word.islower()}


def snippet(name: str, text: str) -> str:
    at = text.find(name)
    return text[max(0, at - AROUND) : at + len(name) + AROUND].strip()


def strangers(text: str, known, at_least: int = 5, at_most: int = 40) -> list:
    ordinary = lowercase_words(text)
    counted = Counter(name for name in NAME.findall(text) if name not in known and name.lower() not in ordinary)
    return [(name, snippet(name, text)) for name, count in counted.most_common(at_most) if count >= at_least]
