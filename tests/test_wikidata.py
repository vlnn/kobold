import json

import pytest

from kobold import wikidata
from kobold.wikidata import Person, Work, grouped, languages_for, people_from, works_from, year_of


def row(identifier: str, *facts: str) -> dict:
    return {"id": {"type": "literal", "value": identifier}, "facts": {"type": "literal", "value": "\t".join(facts)}}


def answer(*rows: dict) -> dict:
    return {"head": {"vars": ["id", "facts"]}, "results": {"bindings": list(rows)}}


CLAUDIUS = row(
    "Q1411",
    "kind=Q5",
    "sex=Q6581097",
    "father=Q156778",
    "mother=Q229836",
    "spouse=Q154732",
    "spouse=Q229871",
    "role=character",
    "role=narrator",
    "child=Q313115",
    "sibling=Q191039",
    "born=-0009-07-30T00:00:00Z",
    "about:en=fourth Roman emperor (41–54)",
    "name:en=Claudius",
    "alias:en=Tiberius Claudius Nero",
    "alias:en=Claudius I",
)


@pytest.mark.parametrize(
    ("language", "expected"), [("uk", ("uk", "en")), ("en", ("en",)), ("en-GB", ("en",)), ("", ("en",)), ("UK", ("uk", "en"))]
)
def test_a_book_is_asked_about_in_its_own_language_then_english(language, expected):
    assert languages_for(language) == expected, f"a book in {language!r} should prefer {expected}"


@pytest.mark.parametrize(
    ("stamp", "expected"),
    [("-0009-07-30T00:00:00Z", -9), ("0037-12-13T00:00:00Z", 37), ("http://www.wikidata.org/.well-known/genid/aaf2", None), ("", None)],
)
def test_a_year_is_read_from_a_wikidata_time(stamp, expected):
    assert year_of(stamp) == expected, f"{stamp!r} should give the year {expected}"


def test_facts_are_grouped_by_kind_and_empty_values_dropped():
    assert grouped("name:en=Livia\tspouse=Q1405\tspouse=\tfather=") == {"name:en": ["Livia"], "spouse": ["Q1405"]}, (
        "an unknown value comes as an empty string and should not become a link"
    )


def test_a_row_as_the_live_service_sends_it_becomes_a_person():
    expected = Person(
        id="Q1411",
        name="Claudius",
        sex="male",
        born=-9,
        fathers=("Q156778",),
        mothers=("Q229836",),
        spouses=("Q154732", "Q229871"),
        children=("Q313115",),
        siblings=("Q191039",),
        aliases=("Claudius I", "Tiberius Claudius Nero"),
        about="fourth Roman emperor (41–54)",
        roles=("character", "narrator"),
        human=True,
        tongues=(("en", "Claudius", ("Claudius I", "Tiberius Claudius Nero"), "fourth Roman emperor (41–54)"),),
    )
    assert people_from(answer(CLAUDIUS)) == {"Q1411": expected}, "every fact should land in its field"


@pytest.mark.parametrize(
    ("languages", "name", "about"),
    [(("uk", "en"), "Штірліц", "розвідник"), (("en",), "Stierlitz", "Soviet spy"), (("de", "en"), "Stierlitz", "Soviet spy")],
)
def test_names_come_in_the_first_language_that_has_them(languages, name, about):
    facts = ["name:uk=Штірліц", "name:en=Stierlitz", "about:uk=розвідник", "about:en=Soviet spy", "kind=Q15632617"]
    (person,) = people_from(answer(row("Q1", *facts)), languages).values()
    assert (person.name, person.about, person.human) == (name, about, False), f"{languages} should read {name!r}"


def test_a_row_without_a_name_is_skipped():
    assert people_from(answer(row("Q1", "sex=Q6581097"))) == {}, "a person with no name cannot be looked up"


def test_found_works_keep_the_search_order_and_their_authors():
    rows = [{"id": {"value": "Q135215"}, "authors": {"value": "Robert Graves"}}, {"id": {"value": "Q2"}, "authors": {"value": "A\tБ"}}]
    assert works_from(answer(*rows)) == [Work("Q135215", ("Robert Graves",)), Work("Q2", ("A", "Б"))], "the best match comes first"


@pytest.mark.parametrize("depth", [1, 2, 3])
def test_the_family_query_walks_as_many_links_as_asked(depth):
    assert wikidata.relatives("Q1411", depth).count(")?") == depth, f"depth {depth} should allow that many optional steps"


@pytest.mark.parametrize(
    "piece",
    [
        "wd:Q1411",
        "^wdt:P22",
        "AS %people",
        "INCLUDE %people",
        "wikibase:timePrecision ?precision FILTER(?precision >= 9)",
        "?p p:P22 ?claim . ?claim ps:P22 ?o FILTER NOT EXISTS { ?claim pq:P1039 ?how }",
        'FILTER(LANG(?o) IN ("uk", "en"))',
    ],
)
def test_the_family_query_holds_what_the_live_service_was_asked(piece):
    assert piece in wikidata.family_query("Q1411", 3, ("uk", "en")), f"the query should contain {piece!r}"


@pytest.mark.parametrize(
    "piece", ["VALUES ?link { wdt:P674 wdt:P2438 wdt:P921 } wd:Q135215 ?link ?p", '(wdt:P2438 "narrator")', 'BIND("role" AS ?k)']
)
def test_the_cast_query_asks_for_characters_narrators_and_subjects(piece):
    assert piece in wikidata.cast_query("Q135215"), f"the query should contain {piece!r}"


@pytest.mark.parametrize("piece", ['mwapi:search "I, \\"Claudius\\""', 'mwapi:language "uk"', "?work wdt:P50 ?writer", "ORDER BY ?order"])
def test_the_work_query_searches_by_title_and_wants_an_author(piece):
    assert piece in wikidata.works_query('I, "Claudius"', ("uk", "en")), f"the query should contain {piece!r}"


@pytest.mark.parametrize(
    ("fetch", "arguments", "query"),
    [
        (wikidata.fetch_family, ("Q1411", 2, ("en",)), wikidata.family_query("Q1411", 2, ("en",))),
        (wikidata.fetch_cast, ("Q135215", ("en",)), wikidata.cast_query("Q135215", ("en",))),
    ],
)
def test_fetching_asks_once_and_parses_the_answer(mocker, fetch, arguments, query):
    get = mocker.Mock(return_value=json.dumps(answer(CLAUDIUS)))
    people = fetch(*arguments, get=get)
    get.assert_called_once_with(wikidata.url_of(query))
    assert list(people) == ["Q1411"], "the fetched answer should be parsed into people"


def test_a_person_can_be_named_in_any_language_wikidata_gave():
    facts = ["name:uk=Штірліц", "name:en=Stierlitz", "alias:en=Max Otto von Stierlitz", "about:uk=розвідник", "about:en=Soviet spy"]
    (person,) = people_from(answer(row("Q1", *facts)), ("uk", "en")).values()
    english = wikidata.spoken(person, "en")
    assert (english.name, english.aliases, english.about) == ("Stierlitz", ("Max Otto von Stierlitz",), "Soviet spy"), "the English reading"
    assert wikidata.spoken(person, "de") == person, "a language Wikidata did not give leaves the person as read"
