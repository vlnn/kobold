import math
from pathlib import Path

import pytest
from hoard.contract import Context, Entity, Found
from hoard.testing import make_epub

from kobold import contents, likeness
from kobold.contents import Contents
from kobold.metadata import read_book

NO_LINKS = Context(data="", cache="")
LINKED = NO_LINKS._replace(links={"authors": {"Zelazny, Roger": "Желязни, Роджер", "Желязни, Роджер": "Zelazny, Roger"}})


def found(title, authors="", series="", year="", tags=(), sightings=()):
    return Found(Entity(title.lower(), title, (authors, series, year, "EPUB 1.0 MB")), sightings, tags)


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def similarity(one, other, ctx=NO_LINKS):
    return cosine(likeness.vector(one, ctx), likeness.vector(other, ctx))


def said_by(path):
    return contents.of(read_book(path, path.parent))


def test_every_vector_has_the_same_length():
    sizes = {len(likeness.vector(f, NO_LINKS)) for f in (found("Dhalgren"), found("Ubik", "Philip K. Dick", "", "1969", ("sci-fi",)))}
    assert sizes == {likeness.DIMENSIONS}, "vectors of any book should be comparable, so all the same length"


def test_a_feature_lands_in_the_same_bucket_in_every_process():
    assert likeness.bucket("author:delany") == likeness.bucket("author:delany") and likeness.bucket("x") == (
        2363233923 % likeness.DIMENSIONS
    ), "buckets should come from a stable hash, not Python's per-process salted hash()"


@pytest.mark.parametrize(
    "seed, near, far, why",
    [
        (found("Dhalgren", "Samuel R. Delany"), found("Nova", "Samuel R. Delany"), found("Ubik", "Philip K. Dick"), "same author"),
        (
            found("Dune", "Frank Herbert", "Dune #1"),
            found("Messiah", "Brian Herbert", "Dune #2"),
            found("Emma", "Jane Austen"),
            "same series",
        ),
        (
            found("Alpha", "A. One", tags=("sci-fi",)),
            found("Beta", "B. Two", tags=("sci-fi",)),
            found("Gamma", "C. Three", tags=("poetry",)),
            "same genre tag",
        ),
        (
            found("Alpha", "A. One", year="1975"),
            found("Beta", "B. Two", year="1978"),
            found("Gamma", "C. Three", year="1847"),
            "same decade",
        ),
    ],
)
def test_books_sharing_a_trait_are_closer_than_books_that_do_not(seed, near, far, why):
    assert similarity(seed, near) > similarity(seed, far), f"books with the {why} should be closer than unrelated ones"


def test_inflected_cyrillic_descriptions_match_by_character_grams(tmp_path):
    seed = make_epub(tmp_path / "a.epub", title="Перша", authors=("А",), chapters=("Космічний корабель летить до далекої зорі.",))
    near = make_epub(tmp_path / "b.epub", title="Друга", authors=("Б",), chapters=("Космічного корабля екіпаж шукав далеких зір.",))
    far = make_epub(tmp_path / "c.epub", title="Третя", authors=("В",), chapters=("Бабуся пекла пиріжки з вишнями в селі.",))
    books = ((seed, "Перша", "А"), (near, "Друга", "Б"), (far, "Третя", "В"))
    one, close, apart = (likeness.vector_of(found(title, author), said_by(Path(path)), NO_LINKS) for path, title, author in books)
    assert cosine(one, close) > cosine(one, apart), "different forms of the same Ukrainian words should still bring two books together"


def test_a_book_the_index_says_nothing_about_still_gets_its_metadata_vector():
    book = found("Nova", "Samuel R. Delany", "", "1968", ("sci-fi",))
    assert likeness.vector(book, NO_LINKS) == likeness.vector_of(book, Contents(), NO_LINKS), (
        "without contents the vector should be title, authors, series, year and tags, not a failure"
    )


@pytest.mark.parametrize(
    "said",
    [Contents(("Space opera",), "", ""), Contents((), "A captain chases a star.", ""), Contents((), "", "Lorq Von Ray chases a star.")],
)
def test_what_a_book_says_changes_its_vector(said):
    nova = found("Nova", "Samuel R. Delany")
    assert likeness.vector_of(nova, said, NO_LINKS) != likeness.vector_of(nova, Contents(), NO_LINKS), f"{said} should add to the metadata"


def test_a_linked_author_pulls_a_translation_towards_its_original():
    original, translation = found("Lord of Light", "Zelazny, Roger", year="1967"), found("Князь Света", "Желязни, Роджер", year="1971")
    stranger = found("Ringworld", "Niven, Larry", year="1970")
    assert similarity(original, translation, LINKED) > similarity(original, stranger, LINKED), "the link should count as a shared author"
    assert similarity(original, translation, NO_LINKS) <= similarity(original, stranger, NO_LINKS), "without it the scripts share nothing"


def dense_reference(sections: dict) -> list:
    total = [0.0] * likeness.DIMENSIONS
    for name, features in sections.items():
        section = [0.0] * likeness.DIMENSIONS
        for feature in dict.fromkeys(features):
            section[likeness.bucket(feature)] += likeness.direction(feature) * (1 + math.log(features.count(feature)))
        norm = math.sqrt(sum(x * x for x in section))
        for i, x in enumerate(section):
            total[i] += likeness.WEIGHTS[name] * (x / norm if norm else x)
    return total


@pytest.mark.parametrize(
    "sections",
    [
        {"authors": ["author:delany samuel"], "title": ["title:nova"], "decade": ["decade:196"]},
        {"text": likeness.text_features("Lorq Von Ray chases a star, a star, a star across the Pleiades"), "tags": []},
        {"subjects": likeness.text_features("космічний корабель корабля"), "description": likeness.text_features("space space opera")},
        {},
    ],
)
def test_a_vector_built_from_its_few_features_is_the_one_built_the_long_way(sections):
    assert likeness.weighted_sum(sections) == dense_reference(sections), (
        "skipping the empty buckets is a shortcut, so the vectors already in the index must stay comparable"
    )
