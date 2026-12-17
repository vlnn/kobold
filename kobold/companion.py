from __future__ import annotations

from dataclasses import dataclass, replace
from html import escape
from pathlib import Path
from typing import Callable, NamedTuple

from kobold import glossary, wikidata
from kobold.callings import guessed
from kobold.kinship import STEP_COST, paths_from, relation
from kobold.mentions import forms_of, is_inflected, occurs, strangers
from kobold.shelf import normalize_title
from kobold.stardict import Article, write_dictionary

DIVIDER = "<hr>"
SHARED = "<i>Several share this name, nearest first:</i>"
FAR = 1000
DEPTH = 3
MOST_SHARING = 4
SHORTEST_PART = 4
NARRATOR, CHARACTER, SUBJECT = "narrator", "character", "subject"
GLOSSARIES = (".epub", ".fb2", ".html", ".htm", ".xhtml", ".tsv", ".txt")


@dataclass(frozen=True)
class Reading:
    id: str
    title: str
    authors: str
    language: str
    text: str


@dataclass(frozen=True)
class Subject:
    key: str
    title: str
    html: str
    terms: tuple
    near: int = FAR


class Cast(NamedTuple):
    people: dict
    root: str = ""


class Lookups(NamedTuple):
    works: Callable = wikidata.fetch_works
    cast: Callable = wikidata.fetch_cast
    family: Callable = wikidata.fetch_family
    ask: Callable | None = None


def name_words(text: str) -> set:
    return {word for word in normalize_title(text).split() if len(word) > 2}


def chosen_work(works: list, authors: str):
    wanted = name_words(authors)
    return next((work for work in works if wanted & name_words(" ".join(work.authors))), None)


def tells_the_story(person) -> bool:
    return NARRATOR in person.roles and (CHARACTER in person.roles or SUBJECT in person.roles)


def narrator_of(cast: dict) -> str:
    return next((person.id for person in cast.values() if tells_the_story(person) and person.human), "")


def with_roles(family: dict, cast: dict) -> dict:
    kept = {
        identifier: replace(person, roles=cast[identifier].roles) if identifier in cast else person for identifier, person in family.items()
    }
    return {**cast, **kept}


def detected(reading: Reading, lookups: Lookups) -> Cast:
    languages = wikidata.languages_for(reading.language)
    work = chosen_work(lookups.works(reading.title, languages), reading.authors)
    if work is None:
        return Cast({})
    cast = lookups.cast(work.id, languages)
    root = narrator_of(cast)
    family = lookups.family(root, DEPTH, languages) if root else {}
    return Cast(with_roles(family, cast), root)


def whole_names(people: dict) -> set:
    return {name for person in people.values() for name in (person.name, *person.aliases)}


def parts_of(name: str, taken: set) -> list:
    words = name.split()
    return [word for word in words if len(words) > 1 and len(word) >= SHORTEST_PART and word[0].isupper() and word not in taken]


def names_of(person, taken: set) -> tuple:
    return tuple(dict.fromkeys((person.name, *person.aliases, *parts_of(person.name, taken))))


def year(born: int) -> str:
    return f"{1 - born} BC" if born <= 0 else f"AD {born}"


def title_line(person) -> str:
    born = f", born {year(person.born)}" if person.born is not None else ""
    return f"<b>{escape(person.name)}</b>{born}"


def called_line(person, found: list, guesses: list) -> str:
    sure = [name for name in found if name != person.name and name in person.aliases]
    unsure = [f"{name} (guessed)" for name in guesses]
    return f"In the book: {escape(', '.join(sure + unsure))}" if sure or unsure else ""


def relation_line(person, cast: Cast, paths: dict) -> str:
    tie = relation(paths.get(person.id, ()), cast.people)
    return f"{escape(cast.people[cast.root].name)}'s {tie}" if tie else ""


def role_line(person, cast: Cast) -> str:
    return "Tells the story" if person.id == cast.root else ""


def about_line(person, paths: dict) -> str:
    return escape(person.about) if person.about and person.id not in paths else ""


def parents_of(person, people: dict) -> list:
    claiming = [each.id for each in people.values() if person.id in each.children]
    return [each for each in dict.fromkeys((*person.fathers, *person.mothers, *claiming)) if each in people]


def parents_line(person, people: dict, paths: dict) -> str:
    parents = [people[each].name for each in parents_of(person, people)] if person.id in paths else []
    return f"Parents: {escape(' and '.join(parents))}" if parents else ""


def block(person, cast: Cast, paths: dict, found: list, guesses: list) -> str:
    lines = [
        title_line(person),
        called_line(person, found, guesses),
        role_line(person, cast),
        relation_line(person, cast, paths),
        about_line(person, paths),
        parents_line(person, cast.people, paths),
    ]
    return "<br>".join(filter(None, lines))


def distance(path: tuple) -> int:
    return sum(STEP_COST[step] for step, _ in path)


def nearness(person, paths: dict) -> int:
    return distance(paths[person.id]) if person.id in paths else FAR


def forms_in(names, reading: Reading) -> tuple:
    inflected = is_inflected(reading.language)
    return tuple(dict.fromkeys(form for name in names for form in forms_of(name, reading.text, inflected)))


def person_subject(person, cast: Cast, paths: dict, reading: Reading, guesses: list, taken: set):
    found = [name for name in names_of(person, taken) if occurs(name, reading.text, is_inflected(reading.language))]
    if not (found or guesses):
        return None
    html = block(person, cast, paths, found, guesses)
    terms = tuple(dict.fromkeys((person.name, *forms_in((*found, *guesses), reading))))
    return Subject(person.id, person.name, html, terms, nearness(person, paths))


def described(person, cast: Cast, paths: dict) -> str:
    return " — ".join(filter(None, [person.name, relation_line(person, cast, paths), person.about]))


def known_names(cast: Cast) -> set:
    taken = whole_names(cast.people)
    return {name for person in cast.people.values() for name in names_of(person, taken)}


def guesses_for(cast: Cast, paths: dict, reading: Reading, ask) -> dict:
    if not ask:
        return {}
    candidates = {person.id: described(person, cast, paths) for person in cast.people.values()}
    return guessed(candidates, strangers(reading.text, known_names(cast)), ask)


def names_guessed_for(identifier: str, guesses: dict) -> list:
    return sorted(name for name, owner in guesses.items() if owner == identifier)


def people_subjects(cast: Cast, reading: Reading, guesses: dict) -> list:
    paths = paths_from(cast.root, cast.people) if cast.root else {}
    taken = whole_names(cast.people)
    made = (person_subject(person, cast, paths, reading, names_guessed_for(person.id, guesses), taken) for person in cast.people.values())
    return [subject for subject in made if subject]


def belongs_to(path: Path, reading: Reading) -> bool:
    return path.suffix.lower() in GLOSSARIES and normalize_title(path.stem).startswith(normalize_title(reading.title))


def glossaries_for(reading: Reading, folder: str) -> list:
    found = Path(folder).expanduser() if folder else None
    return sorted(path for path in found.iterdir() if belongs_to(path, reading)) if found and found.is_dir() else []


def entry_subject(source: Path, term: str, body: str, reading: Reading):
    forms = forms_in((term,), reading)
    html = f"<b>{escape(term)}</b><br>{escape(body)}<br><i>{escape(source.stem)}</i>"
    return Subject(f"{source.name}:{term}", term, html, tuple(dict.fromkeys((term, *forms)))) if forms else None


def glossary_subjects(reading: Reading, folder: str) -> list:
    made = (
        entry_subject(path, term, body, reading) for path in glossaries_for(reading, folder) for term, body in glossary.entries_of(path)
    )
    return [subject for subject in made if subject]


def holders(subjects: list) -> dict:
    held: dict = {}
    for subject in subjects:
        for term in subject.terms:
            held.setdefault(term, {})[subject.key] = subject
    return {term: tuple(sorted(sharing.values(), key=lambda each: (each.near, each.title, each.key))) for term, sharing in held.items()}


def terms_by_holders(held: dict) -> dict:
    grouped: dict = {}
    for term in sorted(held):
        grouped.setdefault(tuple(each.key for each in held[term]), (held[term], []))[1].append(term)
    return grouped


def headword_first(terms: list, sharing: tuple) -> list:
    return sorted(terms, key=lambda term: (term != sharing[0].title, term))


def article(sharing: tuple, terms: list) -> Article:
    lead = [SHARED] if len(sharing) > 1 else []
    headword, *synonyms = headword_first(terms, sharing)
    return Article(headword, DIVIDER.join(lead + [each.html for each in sharing[:MOST_SHARING]]), tuple(synonyms))


def articles(subjects: list) -> list:
    return [article(sharing, terms) for sharing, terms in terms_by_holders(holders(subjects)).values()]


def subjects_for(reading: Reading, lookups: Lookups, folder: str = "", remembered: dict | None = None) -> tuple:
    cast = detected(reading, lookups)
    paths = paths_from(cast.root, cast.people) if cast.root else {}
    guesses = remembered if remembered is not None else guesses_for(cast, paths, reading, lookups.ask)
    return people_subjects(cast, reading, guesses) + glossary_subjects(reading, folder), guesses


def terms_table(written: list) -> str:
    rows = [(term, each.headword) for each in written for term in (each.headword, *each.synonyms)]
    return "".join(f"{term}\t{headword}\n" for term, headword in sorted(rows))


def write_companion(reading: Reading, subjects: list, folder: Path) -> list:
    written = articles(subjects)
    write_dictionary(written, folder, reading.id, f"{reading.title} (kobold)")
    (folder / f"{reading.id}.terms.tsv").write_text(terms_table(written), encoding="utf-8")
    (folder / f"{reading.id}.books.txt").write_text(f"{reading.title}\n", encoding="utf-8")
    return written
