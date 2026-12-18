from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace

ENDPOINT = "https://query.wikidata.org/sparql"
AGENT = "kobold (https://github.com/vlnn/kobold)"
LINKS = {"father": "P22", "mother": "P25", "spouse": "P26", "child": "P40", "sibling": "P3373"}
ROLES = {"character": "P674", "narrator": "P2438", "subject": "P921"}
SEXES = {"Q6581097": "male", "Q6581072": "female"}
KINSHIP_NOTE = "P1039"
HUMAN = "Q5"
ENGLISH = "en"
ENGLISH_WIKIPEDIA = "<https://en.wikipedia.org/>"
YEAR_OR_FINER = "FILTER(?precision >= 9)"
YEAR = re.compile(r"^(-?\d+)-")
SPOKEN = ("name", "alias", "about")
SPOKEN_AS = {"name": "rdfs:label", "alias": "skos:altLabel", "about": "schema:description"}


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    sex: str = ""
    born: int | None = None
    fathers: tuple = ()
    mothers: tuple = ()
    spouses: tuple = ()
    children: tuple = ()
    siblings: tuple = ()
    aliases: tuple = ()
    about: str = ""
    roles: tuple = ()
    human: bool = False
    tongues: tuple = ()


@dataclass(frozen=True)
class Work:
    id: str
    authors: tuple = ()


def languages_for(language: str) -> tuple:
    short = language.strip().lower().split("-")[0]
    return tuple(dict.fromkeys(each for each in (short, ENGLISH) if each))


def quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def any_link() -> str:
    properties = [f"wdt:{code}" for code in LINKS.values()]
    return "|".join(properties + [f"^{each}" for each in properties])


def path_within(depth: int) -> str:
    return "/".join(f"({any_link()})?" for _ in range(depth))


def relatives(root: str, depth: int) -> str:
    return (
        f"SELECT DISTINCT ?p WHERE {{ wd:{root} {path_within(depth)} ?p . ?p wdt:P31 wd:{HUMAN} . "
        f"?article schema:about ?p ; schema:isPartOf {ENGLISH_WIKIPEDIA} }}"
    )


def role_links() -> str:
    return " ".join(f"wdt:{code}" for code in ROLES.values())


def cast(work: str) -> str:
    return f"SELECT DISTINCT ?p WHERE {{ VALUES ?link {{ {role_links()} }} wd:{work} ?link ?p }}"


def fact(kind: str, pattern: str, value: str) -> str:
    return f"{{ INCLUDE %people . {pattern} BIND({kind} AS ?k) BIND({value} AS ?v) }}"


def id_fact(kind: str, code: str) -> str:
    return fact(quoted(kind), f"?p wdt:{code} ?o", 'STRAFTER(STR(?o), "entity/")')


def link_fact(kind: str, code: str) -> str:
    by_birth = f"?p p:{code} ?claim . ?claim ps:{code} ?o FILTER NOT EXISTS {{ ?claim pq:{KINSHIP_NOTE} ?how }}"
    return fact(quoted(kind), by_birth, 'STRAFTER(STR(?o), "entity/")')


def spoken_fact(kind: str, languages: tuple) -> str:
    wanted = ", ".join(quoted(each) for each in languages)
    return fact(f'CONCAT("{kind}:", LANG(?o))', f"?p {SPOKEN_AS[kind]} ?o FILTER(LANG(?o) IN ({wanted}))", "STR(?o)")


def born_fact() -> str:
    dated = f"?p wdt:P569 ?o ; p:P569/psv:P569 ?date . ?date wikibase:timeValue ?o ; wikibase:timePrecision ?precision {YEAR_OR_FINER}"
    return fact(quoted("born"), dated, "STR(?o)")


def role_fact(work: str) -> str:
    pairs = " ".join(f"(wdt:{code} {quoted(role)})" for role, code in ROLES.items())
    return fact(quoted("role"), f"VALUES (?link ?o) {{ {pairs} }} wd:{work} ?link ?p", "?o")


def facts(languages: tuple, work: str = "") -> str:
    spoken = [spoken_fact(kind, languages) for kind in SPOKEN]
    own = [id_fact("sex", "P21"), id_fact("kind", "P31"), born_fact()]
    links = [link_fact(kind, code) for kind, code in LINKS.items()]
    return " UNION ".join(spoken + own + links + ([role_fact(work)] if work else []))


def people_query(selection: str, languages: tuple, work: str = "") -> str:
    return (
        'SELECT (STRAFTER(STR(?p), "entity/") AS ?id) '
        '(GROUP_CONCAT(DISTINCT CONCAT(?k, "=", ?v); separator="\\t") AS ?facts) '
        f"WITH {{ {selection} }} AS %people WHERE {{ {facts(languages, work)} }} GROUP BY ?p"
    )


def family_query(root: str, depth: int, languages: tuple = (ENGLISH,)) -> str:
    return people_query(relatives(root, depth), languages)


def cast_query(work: str, languages: tuple = (ENGLISH,)) -> str:
    return people_query(cast(work), languages, work)


def works_query(title: str, languages: tuple = (ENGLISH,)) -> str:
    wanted = ", ".join(quoted(each) for each in languages)
    search = (
        'SERVICE wikibase:mwapi { bd:serviceParam wikibase:api "EntitySearch" ; wikibase:endpoint "www.wikidata.org" ; '
        f"mwapi:search {quoted(title)} ; mwapi:language {quoted(languages[0])} . "
        "?work wikibase:apiOutputItem mwapi:item ; wikibase:apiOrdinal ?rank }"
    )
    return (
        'SELECT (STRAFTER(STR(?work), "entity/") AS ?id) (MIN(?rank) AS ?order) '
        '(GROUP_CONCAT(DISTINCT STR(?author); separator="\\t") AS ?authors) '
        f"WHERE {{ {search} ?work wdt:P50 ?writer . ?writer rdfs:label ?author FILTER(LANG(?author) IN ({wanted})) }} "
        "GROUP BY ?work ORDER BY ?order"
    )


def url_of(query: str) -> str:
    return f"{ENDPOINT}?{urllib.parse.urlencode({'format': 'json', 'query': query})}"


def year_of(stamp: str) -> int | None:
    found = YEAR.match(stamp)
    return int(found.group(1)) if found else None


def grouped(facts_text: str) -> dict:
    known: dict = {}
    for pair in facts_text.split("\t"):
        kind, _, value = pair.partition("=")
        if value:
            known.setdefault(kind, []).append(value)
    return known


def first(values: list) -> str:
    return sorted(values)[0] if values else ""


def earliest_year(stamps: list) -> int | None:
    years = [year for year in map(year_of, stamps) if year is not None]
    return min(years) if years else None


def said(known: dict, kind: str, languages: tuple) -> list:
    return next((sorted(known[f"{kind}:{each}"]) for each in languages if known.get(f"{kind}:{each}")), [])


def ids(known: dict, kind: str) -> tuple:
    return tuple(sorted(known.get(kind, [])))


def tongue(known: dict, language: str) -> tuple:
    return (
        language,
        first(known[f"name:{language}"]),
        tuple(sorted(known.get(f"alias:{language}", []))),
        first(known.get(f"about:{language}", [])),
    )


def tongues_of(known: dict, languages: tuple) -> tuple:
    return tuple(tongue(known, language) for language in languages if known.get(f"name:{language}"))


def spoken(person: Person, language: str) -> Person:
    told = next((each for each in person.tongues if each[0] == language), None)
    return replace(person, name=told[1], aliases=told[2], about=told[3]) if told else person


def person_from(identifier: str, known: dict, languages: tuple) -> Person:
    names = said(known, "name", languages)
    return Person(
        id=identifier,
        name=first(names),
        sex=SEXES.get(first(known.get("sex", [])), ""),
        born=earliest_year(known.get("born", [])),
        fathers=ids(known, "father"),
        mothers=ids(known, "mother"),
        spouses=ids(known, "spouse"),
        children=ids(known, "child"),
        siblings=ids(known, "sibling"),
        aliases=tuple(said(known, "alias", languages)),
        about=first(said(known, "about", languages)),
        roles=ids(known, "role"),
        human=HUMAN in known.get("kind", []),
        tongues=tongues_of(known, languages),
    )


def rows_of(response: dict) -> list:
    return response["results"]["bindings"]


def people_from(response: dict, languages: tuple = (ENGLISH,)) -> dict:
    found = [person_from(row["id"]["value"], grouped(row["facts"]["value"]), languages) for row in rows_of(response)]
    return {person.id: person for person in found if person.name}


def works_from(response: dict) -> list:
    return [Work(row["id"]["value"], tuple(row["authors"]["value"].split("\t"))) for row in rows_of(response)]


def http_get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return answer.read().decode("utf-8")


def asked(query: str, get=http_get) -> dict:
    return json.loads(get(url_of(query)))


def fetch_family(root: str, depth: int, languages: tuple = (ENGLISH,), get=http_get) -> dict:
    return people_from(asked(family_query(root, depth, languages), get), languages)


def fetch_cast(work: str, languages: tuple = (ENGLISH,), get=http_get) -> dict:
    return people_from(asked(cast_query(work, languages), get), languages)


def fetch_works(title: str, languages: tuple = (ENGLISH,), get=http_get) -> list:
    return works_from(asked(works_query(title, languages), get))
