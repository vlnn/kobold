from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, NamedTuple

from kobold import fanwiki, glossary, wikidata, wikipedia
from kobold.callings import guessed
from kobold.kinship import STEP_COST, paths_from, relation
from kobold.mentions import forms_of, is_inflected, lowercase_words, occurs, strangers
from kobold.shelf import normalize_title
from kobold.stardict import Article, write_dictionary

DIVIDER = "\n\n"
SHARED = "Several share this name, nearest first:"
FAR = 1000
DEPTH = 3
MOST_SHARING = 4
MOST_STRANGERS = 25
SHORTEST_PART = 4
MOST_CARRIERS = 3
BYNAME_WORDS = 2
LINKING = ("of", "the")
FEMALE = "female"
NARRATOR, CHARACTER, SUBJECT = "narrator", "character", "subject"
WIKIDATA, FILE, WIKIPEDIA, WIKI = "wikidata:", "file:", "wikipedia:", "wiki:"
AT_LEAST_FOR_GUESS, NAMES_TRIED, PAGES_NEEDED = 5, 12, 3
AT_LEAST_FOR_ENTRY, MOST_NAMES = 3, 150
GLOSSARIES = (".epub", ".fb2", ".html", ".htm", ".xhtml", ".tsv", ".txt", ".ifo")


@dataclass(frozen=True)
class Reading:
    id: str
    title: str
    authors: str
    language: str
    text: str
    series: str = ""


@dataclass(frozen=True)
class Subject:
    key: str
    title: str
    text: str
    terms: tuple
    near: int = FAR


class Cast(NamedTuple):
    people: dict
    root: str = ""


class Source(NamedTuple):
    key: str
    title: str
    note: str
    default: bool = True


class Built(NamedTuple):
    subjects: list
    guesses: dict | None
    sources: list
    found: dict


class Lookups(NamedTuple):
    works: Callable = wikidata.fetch_works
    cast: Callable = wikidata.fetch_cast
    family: Callable = wikidata.fetch_family
    ask: Callable | None = None
    articles: Callable | None = None
    linked: Callable | None = None
    site: Callable | None = None
    intros: Callable | None = None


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


def quiet(_message: str) -> None:
    return None


def search_orders(languages: tuple) -> list:
    return [languages[turn:] + languages[:turn] for turn in range(len(languages))]


def works_titled(reading: Reading, lookups: Lookups, languages: tuple) -> list:
    # each language order is another question to Wikidata, asked only until one of the works is the author's
    known: dict = {}
    for order in search_orders(languages):
        known.update({work.id: work for work in lookups.works(reading.title, order) if work.id not in known})
        if chosen_work(list(known.values()), reading.authors):
            break
    return list(known.values())


def work_source(work, chosen) -> Source:
    by = ", ".join(work.authors) or "author unknown"
    return Source(f"{WIKIDATA}{work.id}", f"Wikidata · {by}", f"the cast of {work.id}, and its narrator's family", work == chosen)


def page_source(language: str, title: str, default: bool) -> Source:
    return Source(
        f"{WIKIPEDIA}{language}:{title}", f"Wikipedia ({language}) · {title}", "what each page its article links to is, in a line", default
    )


def page_sources(works: list, chosen, lookups: Lookups, languages: tuple, say: Callable) -> list:
    if not (works and lookups.articles):
        return []
    try:
        found = lookups.articles([work.id for work in works], languages)
    except (OSError, ValueError, KeyError) as error:
        say(f"Wikipedia's articles could not be found: {error}")
        return []
    return [page_source(language, title, work == chosen) for work in works for language, title in found.get(work.id, ())]


def work_sources(reading: Reading, lookups: Lookups, languages: tuple, say: Callable) -> list:
    try:
        works = works_titled(reading, lookups, languages)
    except (OSError, ValueError, KeyError) as error:
        say(f"Wikidata could not be asked: {error}")
        return []
    chosen = chosen_work(works, reading.authors)
    if chosen is None:
        say(f"Wikidata has no work titled {reading.title!r} by {reading.authors or 'an unknown author'}")
    return [work_source(work, chosen) for work in works] + page_sources(works, chosen, lookups, languages, say)


def file_sources(reading: Reading, folder: str) -> list:
    return [Source(f"{FILE}{path.name}", path.name, "from your companions folder") for path in glossaries_for(reading, folder)]


def wiki_source(api: str, name: str) -> Source:
    return Source(f"{WIKI}{api}", f"{name} · fan wiki", "the first sentence of each page the book names · may give the plot away", False)


def pointed_at(reading: Reading, folder: str) -> list:
    addresses = (fanwiki.address_in(shortcut) for shortcut in named_after(reading, folder, fanwiki.SHORTCUTS))
    return [api for address in addresses for api in fanwiki.apis_at(address)]


def unexplained(reading: Reading, known: set, at_least: int, at_most: int) -> list:
    return [name for name, _ in strangers(reading.text, known, at_least, at_most)]


def knows_the_book(api: str, reading: Reading, lookups: Lookups) -> bool:
    # a wiki guessed from the title is the book's only if it has pages for the names the book is full of
    names = unexplained(reading, set(), AT_LEAST_FOR_GUESS, NAMES_TRIED)
    return len(names) >= PAGES_NEEDED and len(lookups.intros(api, names)) >= PAGES_NEEDED


def wikis_for(reading: Reading, lookups: Lookups, folder: str) -> dict:
    pointed = {api: lookups.site(api) for api in pointed_at(reading, folder)}
    guessed = {api: lookups.site(api) for api in fanwiki.guesses_for(reading.series, reading.title) if api not in pointed}
    known = {api: name for api, name in guessed.items() if name and knows_the_book(api, reading, lookups)}
    return {api: name for api, name in {**pointed, **known}.items() if name}


def wiki_sources(reading: Reading, lookups: Lookups, folder: str, say: Callable) -> list:
    if not (lookups.site and lookups.intros):
        return []
    try:
        return [wiki_source(api, name) for api, name in wikis_for(reading, lookups, folder).items()]
    except (OSError, ValueError, KeyError) as error:
        say(f"fan wikis could not be asked: {error}")
        return []


def offered(reading: Reading, lookups: Lookups, folder: str = "", say: Callable = quiet) -> list:
    looked = work_sources(reading, lookups, wikidata.languages_for(reading.language), say)
    return looked + wiki_sources(reading, lookups, folder, say) + file_sources(reading, folder)


def counted(entries: int) -> str:
    return "1 entry" if entries == 1 else f"{entries} entries"


def is_on(source: Source, choices: dict) -> bool:
    return bool(choices.get(source.key, source.default))


def cast_of(work: str, lookups: Lookups, languages: tuple, say: Callable) -> Cast:
    cast = lookups.cast(work, languages)
    root = narrator_of(cast)
    family = lookups.family(root, DEPTH, languages) if root else {}
    say(f"Wikidata work {work}: {len(cast)} listed, narrator {cast[root].name if root else 'none'}, {len(family)} relatives")
    return Cast(with_roles(family, cast), root)


def looked_up(work: str, reading: Reading, lookups: Lookups, say: Callable) -> Cast:
    try:
        return cast_of(work, lookups, wikidata.languages_for(reading.language), say)
    except (OSError, ValueError, KeyError) as error:
        say(f"Wikidata could not be asked: {error}")
        return Cast({})


def whole_names(people: dict) -> set:
    return {name for person in people.values() for name in (person.name, *person.aliases)}


def named_in(cast: Cast, reading: Reading, language: str) -> int:
    inflected = is_inflected(language)
    return sum(occurs(wikidata.spoken(person, language).name, reading.text, inflected) for person in cast.people.values())


def language_of_the_text(cast: Cast, reading: Reading) -> str:
    offered = wikidata.languages_for(reading.language)
    return max(offered, key=lambda language: named_in(cast, reading, language))


def in_the_texts_language(cast: Cast, reading: Reading, say: Callable) -> tuple:
    language = language_of_the_text(cast, reading) if cast.people else reading.language
    if language != wikidata.languages_for(reading.language)[0]:
        say(f"the file gives its language as {reading.language!r}, but the names in the text are {language!r}")
    people = {identifier: wikidata.spoken(person, language) for identifier, person in cast.people.items()}
    return Cast(people, cast.root), replace(reading, language=language)


def is_a_part(word: str, before: str) -> bool:
    # "Julia of Mauretania" is not called Mauretania, nor "Agrippina the Elder" Elder
    return len(word) >= SHORTEST_PART and word[0].isupper() and before not in LINKING


def words_of(name: str) -> list:
    words = name.split()
    return [word for before, word in zip(["", *words], words) if is_a_part(word, before)] if len(words) > 1 else []


def bynames(person) -> list:
    return [alias for alias in person.aliases if len(alias.split()) == BYNAME_WORDS]


def parts_of(person, taken: set) -> list:
    # a place or a period has no name to be called by for short
    spoken = (person.name, *bynames(person)) if person.human else ()
    return [word for name in spoken for word in words_of(name) if word not in taken]


def crowded_parts(people: dict, taken: set) -> set:
    carried = Counter(part for person in people.values() for part in set(parts_of(person, taken)))
    return {part for part, carriers in carried.items() if carriers > MOST_CARRIERS}


def not_for_short(people: dict) -> set:
    taken = whole_names(people)
    return taken | crowded_parts(people, taken)


def names_of(person, taken: set) -> tuple:
    return tuple(dict.fromkeys((person.name, *person.aliases, *parts_of(person, taken))))


def year(born: int) -> str:
    return f"{1 - born} BC" if born <= 0 else f"AD {born}"


def title_line(person) -> str:
    born = f", born {year(person.born)}" if person.born is not None else ""
    return f"{person.name}{born}"


def called_line(person, found: list, guesses: list) -> str:
    sure = [name for name in found if name != person.name and name in person.aliases]
    unsure = [f"{name} (guessed)" for name in guesses]
    return f"In the book: {', '.join(sure + unsure)}" if sure or unsure else ""


def relation_line(person, cast: Cast, paths: dict) -> str:
    tie = relation(paths.get(person.id, ()), cast.people)
    return f"{cast.people[cast.root].name}'s {tie}" if tie else ""


def role_line(person, cast: Cast) -> str:
    return "Tells the story" if person.id == cast.root else ""


def about_line(person, paths: dict) -> str:
    return person.about if person.about and person.id not in paths else ""


def claiming(person, people: dict, mothers: bool) -> list:
    return [each.id for each in people.values() if person.id in each.children and (each.sex == FEMALE) == mothers]


def first_known(candidates, people: dict) -> list:
    return [each for each in candidates if each in people][:1]


def parents_of(person, people: dict) -> list:
    # Wikidata sometimes holds two disputed fathers: one of each is as much as a popup should assert
    father = first_known((*person.fathers, *claiming(person, people, mothers=False)), people)
    mother = first_known((*person.mothers, *claiming(person, people, mothers=True)), people)
    return father + mother


def parents_line(person, people: dict, paths: dict) -> str:
    parents = [people[each].name for each in parents_of(person, people)] if person.id in paths else []
    return f"Parents: {' and '.join(parents)}" if parents else ""


def block(person, cast: Cast, paths: dict, found: list, guesses: list) -> str:
    lines = [
        title_line(person),
        called_line(person, found, guesses),
        role_line(person, cast),
        relation_line(person, cast, paths),
        about_line(person, paths),
        parents_line(person, cast.people, paths),
    ]
    return "\n".join(filter(None, lines))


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
    terms = tuple(dict.fromkeys((person.name, *forms_in((*found, *guesses), reading))))
    return Subject(person.id, person.name, block(person, cast, paths, found, guesses), terms, nearness(person, paths))


def described(person, cast: Cast, paths: dict) -> str:
    return " — ".join(filter(None, [person.name, relation_line(person, cast, paths) or person.about]))


def known_names(cast: Cast) -> set:
    taken = not_for_short(cast.people)
    return {name for person in cast.people.values() for name in names_of(person, taken)}


def guesses_for(cast: Cast, paths: dict, reading: Reading, ask) -> dict:
    if not ask:
        return {}
    candidates = {person.id: described(person, cast, paths) for person in cast.people.values()}
    return guessed(candidates, strangers(reading.text, known_names(cast), at_most=MOST_STRANGERS), ask)


def asked_once(cast: Cast, paths: dict, reading: Reading, ask, say: Callable):
    try:
        guesses = guesses_for(cast, paths, reading, ask)
    except Exception as error:  # a model answers or fails in its own ways; the dictionary is made without it
        say(f"the chat model could not be asked: {error}")
        return None
    if ask:
        say(f"the chat model placed {len(guesses)} names")
    return guesses


def names_guessed_for(identifier: str, guesses: dict) -> list:
    return sorted(name for name, owner in guesses.items() if owner == identifier)


def people_subjects(cast: Cast, reading: Reading, guesses: dict) -> list:
    paths = paths_from(cast.root, cast.people) if cast.root else {}
    taken = not_for_short(cast.people)
    made = (person_subject(person, cast, paths, reading, names_guessed_for(person.id, guesses), taken) for person in cast.people.values())
    return [subject for subject in made if subject]


def belongs_to(path: Path, reading: Reading, suffixes: tuple = GLOSSARIES) -> bool:
    return path.suffix.lower() in suffixes and normalize_title(path.stem).startswith(normalize_title(reading.title))


def named_after(reading: Reading, folder: str, suffixes: tuple) -> list:
    found = Path(folder).expanduser() if folder else None
    return sorted(path for path in found.iterdir() if belongs_to(path, reading, suffixes)) if found and found.is_dir() else []


def glossaries_for(reading: Reading, folder: str) -> list:
    return named_after(reading, folder, GLOSSARIES)


def entry_subject(source: Path, term: str, body: str, reading: Reading):
    forms = forms_in((term,), reading)
    text = f"{term}\n{body}\n({source.stem})"
    return Subject(f"{source.name}:{term}", term, text, tuple(dict.fromkeys((term, *forms)))) if forms else None


def file_subjects(path: Path, reading: Reading) -> list:
    made = (entry_subject(path, term, body, reading) for term, body in glossary.entries_of(path))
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
    return Article(headword, DIVIDER.join(lead + [each.text for each in sharing[:MOST_SHARING]]), tuple(synonyms))


def articles(subjects: list) -> list:
    return [article(sharing, terms) for sharing, terms in terms_by_holders(holders(subjects)).values()]


def from_wikidata(work: str, reading: Reading, lookups: Lookups, remembered: dict | None, say: Callable) -> tuple:
    cast, spoken = in_the_texts_language(looked_up(work, reading, lookups, say), reading, say)
    paths = paths_from(cast.root, cast.people) if cast.root else {}
    guesses = remembered if remembered is not None else asked_once(cast, paths, spoken, lookups.ask, say)
    return people_subjects(cast, spoken, guesses or {}), guesses


def from_file(name: str, reading: Reading, folder: str) -> list:
    return file_subjects(Path(folder).expanduser() / name, reading)


def first_word(name: str) -> str:
    words = name.split()
    return words[0] if len(words) > 1 and len(words[0]) > SHORTEST_PART else ""


def called_in(name: str, reading: Reading, firsts: Counter) -> str:
    # "Athenodorus Cananites" is plain Athenodorus in a novel, when no other page starts so
    inflected = is_inflected(reading.language)
    if occurs(name, reading.text, inflected):
        return name
    first = first_word(name)
    return first if first and firsts[first] == 1 and occurs(first, reading.text, inflected) else ""


def page_subject(source: str, title: str, about: str, reading: Reading, firsts: Counter, shunned: set):
    name = wikipedia.plain(title)
    found = called_in(name, reading, firsts)
    if not found or found in shunned or found.lower() in shunned:
        return None
    return Subject(f"{source}:{title}", name, f"{name}\n{about}\n(Wikipedia)", tuple(dict.fromkeys((name, *forms_in((found,), reading)))))


def page_subjects(source: str, pages: list, reading: Reading, taken: set) -> list:
    firsts = Counter(first_word(wikipedia.plain(title)) for title, _ in pages)
    shunned = taken | lowercase_words(reading.text) | {reading.title}
    made = (page_subject(source, title, about, reading, firsts, shunned) for title, about in pages)
    return [subject for subject in made if subject]


def from_wikipedia(source: Source, reading: Reading, lookups: Lookups, taken: set, say: Callable) -> list:
    language, title = source.key[len(WIKIPEDIA) :].split(":", 1)
    try:
        pages = lookups.linked(language, title) if lookups.linked else []
    except (OSError, ValueError, KeyError) as error:
        say(f"Wikipedia could not be asked: {error}")
        return []
    return page_subjects(source.key, pages, reading, taken)


def wiki_subject(source: Source, page: str, sentence: str, names: list) -> Subject:
    site = source.title.rsplit(" · ", 1)[0]
    return Subject(f"{source.key}:{page}", page, f"{page}\n{sentence}\n({site})", tuple(dict.fromkeys((page, *names))))


def wiki_subjects(source: Source, found: dict) -> list:
    by_page: dict = {}
    for name, (page, wikitext) in found.items():
        by_page.setdefault(page, (fanwiki.first_sentence(wikitext), []))[1].append(name)
    return [wiki_subject(source, page, sentence, names) for page, (sentence, names) in by_page.items() if sentence]


def from_wiki(source: Source, reading: Reading, lookups: Lookups, taken: set, say: Callable) -> list:
    names = unexplained(reading, taken, AT_LEAST_FOR_ENTRY, MOST_NAMES)
    try:
        found = lookups.intros(source.key[len(WIKI) :], names) if lookups.intros and names else {}
    except (OSError, ValueError, KeyError) as error:
        say(f"{source.title} could not be asked: {error}")
        return []
    return wiki_subjects(source, found)


def is_page(source: Source) -> bool:
    return source.key.startswith(WIKIPEDIA)


def is_wiki(source: Source) -> bool:
    return source.key.startswith(WIKI)


def reading_order(source: Source) -> int:
    # each later kind explains only what the earlier left unexplained, and a fan wiki tells the most
    return 2 if is_wiki(source) else 1 if is_page(source) else 0


def terms_of(subjects: list) -> set:
    return {term for subject in subjects for term in subject.terms}


def built(reading: Reading, lookups: Lookups, folder: str = "", remembered=None, choices=None, say: Callable = quiet) -> Built:
    say(f"{len(reading.text)} characters of text, language given as {reading.language!r}")
    sources = offered(reading, lookups, folder, say)
    subjects, found, guesses = [], {}, remembered
    for source in sorted((each for each in sources if is_on(each, choices or {})), key=reading_order):
        if source.key.startswith(WIKIDATA):
            made, guesses = from_wikidata(source.key[len(WIKIDATA) :], reading, lookups, guesses, say)
        elif is_page(source):
            made = from_wikipedia(source, reading, lookups, terms_of(subjects), say)
        elif is_wiki(source):
            made = from_wiki(source, reading, lookups, terms_of(subjects), say)
        else:
            made = from_file(source.key[len(FILE) :], reading, folder)
        found[source.key] = len(made)
        subjects += made
        say(f"{source.title}: {counted(len(made))} found in the text")
    return Built(subjects, guesses, sources, found)


def subjects_for(reading: Reading, lookups: Lookups, folder: str = "", remembered: dict | None = None, say: Callable = quiet) -> tuple:
    made = built(reading, lookups, folder, remembered, None, say)
    return made.subjects, made.guesses


def terms_table(written: list) -> str:
    rows = [(term, each.headword) for each in written for term in (each.headword, *each.synonyms)]
    return "".join(f"{term}\t{headword}\n" for term, headword in sorted(rows))


def write_companion(reading: Reading, subjects: list, folder: Path) -> list:
    written = articles(subjects)
    write_dictionary(written, folder, reading.id, f"{reading.title} (kobold)")
    (folder / f"{reading.id}.terms.tsv").write_text(terms_table(written), encoding="utf-8")
    return written
