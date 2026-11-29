from __future__ import annotations

import math
import re
import zlib
from collections import Counter

from kobold import contents
from kobold.contents import Contents

DIMENSIONS = 1024
GRAMS = (3, 4, 5)
WORD = re.compile(r"[^\W\d_]{2,}")
WEIGHTS = {
    "authors": 3.0,
    "series": 3.0,
    "tags": 2.0,
    "subjects": 2.0,
    "description": 1.5,
    "title": 1.0,
    "text": 0.75,
    "decade": 0.5,
}


def bucket(feature: str) -> int:
    return zlib.crc32(feature.encode()) % DIMENSIONS


def direction(feature: str) -> float:
    return -1.0 if zlib.crc32(feature.encode()) >> 31 else 1.0


def words(text: str) -> list[str]:
    return WORD.findall(text.casefold())


def grams(word: str) -> list[str]:
    padded = f" {word} "
    return [padded[i : i + n] for n in GRAMS for i in range(len(padded) - n + 1)]


def text_features(text: str) -> list[str]:
    return [gram for word in words(text) for gram in grams(word)]


def labelled(prefix: str, names: list[str]) -> list[str]:
    return [f"{prefix}:{' '.join(words(name))}" for name in names if words(name)]


def series_name(label: str) -> str:
    name, _, _ = label.rpartition(" #")
    return name or label


def decade(year: str) -> list[str]:
    return [f"decade:{year[:3]}"] if year[:4].isdigit() else []


def author_names(authors: str, ctx) -> list[str]:
    names = [name.strip() for name in authors.split(";") if name.strip()]
    return names + [partner for name in names if (partner := ctx.linked("authors", name))]


def metadata_sections(found, ctx) -> dict[str, list[str]]:
    authors, series, year, _ = found.entity.fields
    return {
        "authors": labelled("author", author_names(authors, ctx)),
        "series": labelled("series", [series_name(series)] if series else []),
        "tags": labelled("tag", list(found.tags)),
        "title": labelled("title", words(found.entity.title)),
        "decade": decade(year),
    }


def text_sections(said: Contents) -> dict[str, list[str]]:
    return {
        "subjects": text_features(" ".join(said.subjects)),
        "description": text_features(said.description),
        "text": text_features(said.sample),
    }


def placed(feature: str) -> tuple[int, float]:
    crc = zlib.crc32(feature.encode())
    return crc % DIMENSIONS, -1.0 if crc >> 31 else 1.0


def section_vector(features: list[str]) -> dict[int, float]:
    vector: dict[int, float] = {}
    for feature, count in Counter(features).items():
        at, sign = placed(feature)
        vector[at] = vector.get(at, 0.0) + sign * (1 + math.log(count))
    return vector


def unit(vector: dict[int, float]) -> dict[int, float]:
    # summed in bucket order, as the dense vectors already in the index were
    norm = math.sqrt(sum(vector[at] * vector[at] for at in sorted(vector)))
    return {at: x / norm for at, x in vector.items()} if norm else vector


def weighted_sum(sections: dict[str, list[str]]) -> list[float]:
    total = [0.0] * DIMENSIONS
    for name, features in sections.items():
        for at, x in unit(section_vector(features)).items():
            total[at] += WEIGHTS[name] * x
    return total


def vector_of(found, said: Contents, ctx) -> list[float]:
    return weighted_sum({**metadata_sections(found, ctx), **text_sections(said)})


def vector(found, ctx) -> list[float]:
    return vector_of(found, contents.stored(found.entity.id, ctx), ctx)
