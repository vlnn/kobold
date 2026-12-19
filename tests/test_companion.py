import pytest

from kobold import companion
from kobold.companion import Lookups, Reading
from kobold.wikidata import Person, Work
from tests import stardict_reader

TEXT = (
    "I, Tiberius Claudius Drusus Nero Germanicus, was a sickly child. My grandmother Livia ruled us all. "
    "My father Drusus died young, and my brother Germanicus was the best of us. "
    + "Then Castor struck Postumus. " * 6
    + "Livia's law held. The Will of Rome was strong, and Octavus by Octavus we climbed."
)
CAST = {
    "c": Person("c", "Claudius", "male", -9, fathers=("d",), about="fourth Roman emperor", roles=("character", "narrator"), human=True),
    "l": Person(
        "l",
        "Livia",
        "female",
        -58,
        aliases=("Livia Drusilla", "Julia Augusta"),
        about="first Roman empress",
        roles=("character",),
        human=True,
    ),
    "e": Person("e", "Roman Empire", about="period of Ancient Rome", roles=("subject",)),
}
FAMILY = {
    "c": Person("c", "Claudius", "male", -9, fathers=("d",), human=True),
    "d": Person("d", "Nero Claudius Drusus", "male", -37, mothers=("l",), human=True),
    "l": Person("l", "Livia", "female", -58, aliases=("Livia Drusilla",), human=True),
    "g": Person("g", "Germanicus", "male", -14, fathers=("d",), human=True),
    "t": Person("t", "Tiberius", "male", -41, mothers=("l",), children=("k",), human=True),
    "k": Person("k", "Drusus Julius Caesar", "male", -12, human=True),
    "p": Person("p", "Agrippa Postumus", "male", -11, human=True),
    "x": Person("x", "Sporus", "male", human=True),
}


def reading(text=TEXT, language="en", title="I, Claudius", authors="Graves, Robert") -> Reading:
    return Reading("f00", title, authors, language, text)


def lookups(ask=None, works=None) -> Lookups:
    found = [Work("Q9", ("John Mortimer",)), Work("Q135215", ("Robert Graves",))] if works is None else works
    return Lookups(works=lambda *_: found, cast=lambda *_: CAST, family=lambda *_: FAMILY, ask=ask)


def by_headword(subjects) -> dict:
    return {each.headword: each for each in companion.articles(subjects)}


@pytest.fixture
def explained():
    subjects, _ = companion.subjects_for(reading(), lookups())
    return by_headword(subjects)


@pytest.mark.parametrize(
    ("authors", "expected"),
    [("Graves, Robert", "Q135215"), ("Robert Graves", "Q135215"), ("Mortimer, John", "Q9"), ("Semenov", None), ("", None)],
)
def test_a_work_is_chosen_by_a_shared_author_name(authors, expected):
    works = [Work("Q9", ("John Mortimer",)), Work("Q135215", ("Robert Graves", "Роберт Грейвс"))]
    chosen = companion.chosen_work(works, authors)
    assert (chosen.id if chosen else None) == expected, f"{authors!r} should pick {expected}"


@pytest.mark.parametrize(
    ("roles", "human", "found"),
    [(("character", "narrator"), True, "c"), (("narrator",), True, ""), (("character",), True, ""), (("character", "narrator"), False, "")],
)
def test_the_root_is_a_narrator_who_is_also_in_the_story(roles, human, found):
    cast = {"c": Person("c", "Claudius", roles=roles, human=human)}
    assert companion.narrator_of(cast) == found, "an audiobook reader narrates too, but is not a character"


def test_a_book_wikidata_does_not_know_has_nobody_to_explain():
    assert companion.built(reading(), lookups(works=[])).subjects == [], "nothing found means nobody to explain"


def test_the_family_of_the_narrator_joins_the_listed_cast():
    cast = companion.cast_of("Q135215", lookups(), ("en",), companion.quiet)
    assert cast.root == "c" and set(cast.people) == set(FAMILY) | {"e"}, "the family walk and the work's own list are one cast"
    assert cast.people["l"].roles == ("character",), "a relative who is also listed keeps the role"


@pytest.mark.parametrize(
    ("headword", "expected"),
    [
        ("Claudius", "Claudius, born 10 BC\nTells the story\nParents: Nero Claudius Drusus"),
        ("Livia", "Livia, born 59 BC\nClaudius's paternal grandmother"),
        ("Germanicus", "Germanicus, born 15 BC\nClaudius's brother\nParents: Nero Claudius Drusus"),
    ],
)
def test_a_relative_is_described_by_kinship_and_not_by_what_became_of_them(explained, headword, expected):
    assert explained[headword].text == expected, f"{headword} should be told from the narrator's side, without the description"


def test_a_name_part_shared_by_several_lists_them_nearest_first(explained):
    assert explained["Drusus"].text == (
        "Several share this name, nearest first:"
        "\n\nNero Claudius Drusus, born 38 BC\nClaudius's father\nParents: Livia"
        "\n\nDrusus Julius Caesar, born 13 BC\nClaudius's paternal cousin\nParents: Tiberius"
    ), "the father comes before the cousin under the name both carry"


def test_someone_the_book_never_names_gets_no_article(explained):
    assert "Sporus" not in explained and "Roman Empire" not in explained, "only names found in the text are explained"


def test_only_forms_found_in_the_text_are_lookup_words(explained):
    assert explained["Livia"].synonyms == (), "an alias the book never uses is not a lookup word"


def test_no_more_than_four_share_an_article():
    crowd = [companion.Subject(str(n), f"Julia {n}", f"Julia {n}", ("Julia",), near=n) for n in range(6)]
    assert by_headword(crowd)["Julia"].text.count("Julia ") == companion.MOST_SHARING, "a popup lists the nearest few"


def test_someone_outside_the_family_is_described_by_wikidata():
    stranger = Person("s", "Штірліц", "male", about="радянський розвідник", roles=("character",))
    looked = Lookups(works=lambda *_: [Work("Q1", ("Юліан Семенов",))], cast=lambda *_: {"s": stranger}, family=lambda *_: {})
    book = reading("Мюллер дивився на Штірліца. Штірліцу це не подобалося.", "uk", "Сімнадцять спалахів весни", "Юліан Семенов")
    subjects, _ = companion.subjects_for(book, looked)
    (article,) = companion.articles(subjects)
    assert article.text == "Штірліц\nрадянський розвідник", "with no narrator to relate to, the description is what there is"
    assert (article.headword, article.synonyms) == ("Штірліц", ("Штірліца", "Штірліцу")), (
        "the forms the name takes in the text all lead to it"
    )


def test_the_model_is_asked_about_names_nobody_claims(mocker):
    ask = mocker.Mock(return_value={"names": [{"name": "Castor", "id": "k"}, {"name": "Postumus", "id": "p"}]})
    subjects, guesses = companion.subjects_for(reading(), lookups(ask))
    shown = ask.call_args.args[1]
    asked_about = [line.split(":")[0] for line in shown.split("Names:\n")[1].splitlines()]
    assert asked_about == ["Castor"], "Postumus is part of a known name, Castor is a stranger"
    assert guesses == {"Castor": "k"}, "only an answer about an asked name is kept"
    castor = by_headword(subjects)["Drusus Julius Caesar"]
    assert castor.synonyms == ("Castor",) and "In the book: Castor (guessed)" in castor.text, (
        "a guessed name leads to its person and is shown as a guess"
    )


def test_remembered_guesses_are_used_without_asking_again(mocker):
    ask = mocker.Mock()
    subjects, guesses = companion.subjects_for(reading(), lookups(ask), remembered={"Castor": "k"})
    ask.assert_not_called()
    assert guesses == {"Castor": "k"} and by_headword(subjects)["Drusus Julius Caesar"].synonyms == ("Castor",), (
        "what the model said once is kept"
    )


@pytest.mark.parametrize(
    ("name", "belongs"),
    [("I, Claudius - who is who.epub", True), ("i claudius.tsv", True), ("I, Claudius.pdf", False), ("Claudius the God.epub", False)],
)
def test_a_glossary_belongs_to_the_book_its_name_starts_with(tmp_path, name, belongs):
    assert companion.belongs_to(tmp_path / name, reading()) == belongs, (
        f"{name} should {'be' if belongs else 'not be'} read for I, Claudius"
    )


def test_glossary_entries_the_book_uses_become_articles(tmp_path):
    (tmp_path / "I, Claudius - terms.tsv").write_text("Octavus\tThe lowest rank.\nSextus\tNever mentioned.\n", encoding="utf-8")
    (tmp_path / "Other book.tsv").write_text("Will\tNot for this book.\n", encoding="utf-8")
    subjects, _ = companion.subjects_for(reading(), lookups(works=[]), str(tmp_path))
    assert {each.headword: each.text for each in companion.articles(subjects)} == {
        "Octavus": "Octavus\nThe lowest rank.\n(I, Claudius - terms)"
    }, "only this book's glossary, and only the terms its text holds"


def test_a_missing_glossary_folder_is_no_trouble():
    assert companion.file_sources(reading(), "/nowhere/at/all") == [], "the folder is optional"


def test_the_written_dictionary_answers_and_lists_its_terms(tmp_path):
    subjects, _ = companion.subjects_for(reading(), lookups())
    companion.write_companion(reading(), subjects, tmp_path)
    found = stardict_reader.lookup(tmp_path, "f00")
    rows = [line.split("\t") for line in (tmp_path / "f00.terms.tsv").read_text(encoding="utf-8").splitlines()]
    assert "Claudius's brother" in found["Germanicus"], "the dictionary is named after the book's id and answers"
    assert {term for term, _ in rows} == set(found), "the plugin marks exactly the words the dictionary answers"
    assert stardict_reader.info(tmp_path, "f00")["bookname"] == "I, Claudius (kobold)", "KOReader shows whose dictionary it is"


def test_a_title_is_searched_in_each_language_until_a_work_fits():
    asked = []

    def works(title, languages):
        asked.append(languages)
        return [Work("Q135215", ("Robert Graves",))] if languages[0] == "en" else []

    looked = Lookups(works=works, cast=lambda *_: CAST, family=lambda *_: FAMILY)
    found = companion.built(reading(language="ru"), looked).found
    assert asked == [("ru", "en"), ("en", "ru")] and found["wikidata:Q135215"], (
        "a file that names the wrong language should still find its book"
    )


def test_the_model_is_asked_about_people_by_name_and_kinship_only(mocker):
    ask = mocker.Mock(return_value={"names": []})
    companion.subjects_for(reading(), lookups(ask))
    shown = ask.call_args.args[1]
    assert "l: Livia — Claudius's paternal grandmother" in shown and "first Roman empress" not in shown, (
        "a short line per person keeps the question small"
    )


def bilingual(identifier: str, russian: str, english: str, **facts) -> Person:
    tongues = (("ru", russian, (), "по-русски"), ("en", english, (), "in English"))
    return Person(identifier, russian, about="по-русски", tongues=tongues, **facts)


RUSSIAN_LABELS = {
    "c": bilingual("c", "Клавдий", "Claudius", roles=("character", "narrator"), human=True, mothers=("l",)),
    "l": bilingual("l", "Ливия", "Livia", sex="female", human=True),
    "g": bilingual("g", "Германик", "Germanicus", sex="male", human=True, mothers=("l",)),
}


def mislabelled(language: str, text: str = TEXT):
    looked = Lookups(
        works=lambda *_: [Work("Q135215", ("Robert Graves",))], cast=lambda *_: RUSSIAN_LABELS, family=lambda *_: RUSSIAN_LABELS
    )
    said = []
    subjects, _ = companion.subjects_for(reading(text, language), looked, say=said.append)
    return by_headword(subjects), said


def test_an_english_text_in_a_file_marked_russian_gets_english_names():
    explained, said = mislabelled("ru")
    assert set(explained) == {"Claudius", "Livia", "Germanicus"}, "the names are taken in the language the text is written in"
    assert explained["Livia"].text == "Livia\nClaudius's mother", "and the article speaks that language too"
    assert "the file gives its language as 'ru', but the names in the text are 'en'" in said, "the log says what was noticed"


def test_a_russian_text_keeps_its_russian_names():
    explained, said = mislabelled("ru", "Клавдий писал. Ливия правила. Германик воевал, и Германика любили.")
    assert explained["Германик"].synonyms == ("Германика",), "the declared language is right here, endings and all"
    assert not any("but the names" in line for line in said), "nothing to remark on"


def test_the_log_opens_with_what_was_read():
    _, said = mislabelled("ru")
    assert said[0] == f"{len(TEXT)} characters of text, language given as 'ru'", "how much text and which language the file claims"


def told(people: dict, text: str) -> dict:
    looked = Lookups(works=lambda *_: [Work("Q1", ("Robert Graves",))], cast=lambda *_: people, family=lambda *_: people)
    subjects, _ = companion.subjects_for(reading(text), looked)
    return by_headword(subjects)


def person(key: str, name: str, **known) -> Person:
    return Person(key, name, known.pop("sex", "male"), human=known.pop("human", True), **known)


NARRATOR = Person("c", "Claudius", "male", -9, roles=("character", "narrator"), human=True)


def test_a_place_or_a_period_is_not_called_by_a_word_of_its_name():
    people = {"c": NARRATOR, "e": Person("e", "Roman Empire", about="period of Ancient Rome", roles=("subject",))}
    explained = told(people, "Claudius was a Roman. The Roman Empire was wide, and the Empire was old.")
    assert explained["Roman Empire"].synonyms == (), "every Roman in the book should not lead to the Empire"


@pytest.mark.parametrize(("name", "word"), [("Julia of Mauretania", "Mauretania"), ("Agrippina the Elder", "Elder")])
def test_what_follows_of_or_the_is_not_a_name(name, word):
    explained = told({"c": NARRATOR, "j": person("j", name, sex="female")}, f"Claudius met {name}. {word} was far away, said {word}.")
    assert word not in {term for each in explained.values() for term in (each.headword, *each.synonyms)}, (
        f"{word} alone should explain nobody"
    )


def test_a_word_too_many_carry_is_nobodys_name_for_short():
    crowd = {str(n): person(str(n), f"Marcus Number{n}") for n in range(4)}
    explained = told({"c": NARRATOR, **crowd}, "Claudius knew Marcus Number0 well. Marcus came, Marcus went.")
    assert "Marcus" not in explained, "a first name four men share says nothing about which one is meant"
    assert "Marcus Number0" in explained, "the man named in full is still explained"


def test_up_to_three_may_share_a_word():
    trio = {str(n): person(str(n), f"Drusus Number{n}") for n in range(3)}
    explained = told({"c": NARRATOR, **trio}, "Claudius saw Drusus. Drusus was there.")
    assert explained["Drusus"].text.startswith(companion.SHARED), "a name a few share lists them"


def test_a_two_word_byname_lends_its_words_too():
    people = {
        "c": NARRATOR,
        "l": person("l", "Livia", sex="female", aliases=("Livia Augusta",), children=("c",)),
        "a": person("a", "Claudia Augusta", sex="female"),
    }
    explained = told(people, "Claudius feared Augusta. Augusta ruled, and Livia Augusta knew it.")
    assert explained["Augusta"].text.split("\n\n")[1].startswith("Livia"), "Augusta is first of all the grandmother the book calls so"


def test_a_long_formal_name_lends_none():
    people = {"c": person("c", "Claudius", aliases=("Tiberius Claudius Drusus Nero Germanicus",), roles=("character", "narrator"))}
    explained = told(people, "I, Tiberius Claudius Drusus Nero Germanicus, saw Drusus fall.")
    assert "Drusus" not in explained, "the narrator is not every Drusus in the book"


def test_one_father_and_one_mother_at_most():
    people = {
        "c": NARRATOR,
        "p": person("p", "Claudia Pulchra", sex="female", fathers=("f1", "f2"), mothers=("m",)),
        "f1": person("f1", "Publius Claudius Pulcher", children=("p",)),
        "f2": person("f2", "Marcus Valerius Messalla Appianus", children=("p",)),
        "m": person("m", "Claudia Marcella Minor", sex="female", children=("p", "c")),
    }
    explained = told(people, "Claudius knew Claudia Pulchra.")
    assert "Parents: Publius Claudius Pulcher and Claudia Marcella Minor" in explained["Claudia Pulchra"].text, (
        "two disputed fathers should not both be asserted"
    )


def test_a_parent_known_only_from_their_side_is_still_named():
    people = {
        "c": person("c", "Claudius", roles=("character", "narrator"), mothers=("a",)),
        "a": person("a", "Antonia Minor", sex="female", children=("c", "g")),
        "g": person("g", "Germanicus"),
    }
    explained = told(people, "Claudius loved Germanicus.")
    assert "Parents: Antonia Minor" in explained["Germanicus"].text, "a mother who lists the child is the child's mother"


MORTIMER, GRAVES = "wikidata:Q9", "wikidata:Q135215"


def test_every_work_of_that_title_and_every_companion_file_is_a_source(tmp_path):
    (tmp_path / "I, Claudius - notes.tsv").write_text("Livia\tWife of Augustus.\n", encoding="utf-8")
    (tmp_path / "Dune.tsv").write_text("Arrakis\tA desert.\n", encoding="utf-8")
    sources = companion.offered(reading(), lookups(), str(tmp_path))
    assert [(source.key, source.title, source.default) for source in sources] == [
        (MORTIMER, "Wikidata · John Mortimer", False),
        (GRAVES, "Wikidata · Robert Graves", True),
        ("file:I, Claudius - notes.tsv", "I, Claudius - notes.tsv", True),
    ], "the author's own work and your files start on; another author's work of the same title is offered, off"


def test_a_work_without_authors_says_so():
    (source,) = companion.offered(reading(), lookups(works=[Work("Q7")]))
    assert (source.title, source.default) == ("Wikidata · author unknown", False), "it cannot be taken for the author's"


def test_what_each_source_found_is_counted(tmp_path):
    (tmp_path / "I, Claudius - notes.tsv").write_text("Castor\tA nickname.\nNobody\tNot in the book.\n", encoding="utf-8")
    made = companion.built(reading(), lookups(), str(tmp_path))
    assert set(made.found) == {GRAVES, "file:I, Claudius - notes.tsv"}, "only sources that are on are tried"
    assert made.found[GRAVES] > 1 and made.found["file:I, Claudius - notes.tsv"] == 1, "and only what the text names counts"


def test_a_source_switched_off_is_left_out(tmp_path):
    (tmp_path / "I, Claudius - notes.tsv").write_text("Castor\tA nickname.\n", encoding="utf-8")
    made = companion.built(reading(), lookups(), str(tmp_path), choices={GRAVES: False})
    assert [subject.title for subject in made.subjects] == ["Castor"] and GRAVES not in made.found, "your choice outweighs the default"


def test_a_source_switched_on_is_used_though_it_starts_off():
    asked = []

    def cast(work, languages):
        asked.append(work)
        return CAST

    looked = Lookups(works=lambda *_: [Work("Q9", ("John Mortimer",))], cast=cast, family=lambda *_: FAMILY)
    made = companion.built(reading(), looked, choices={MORTIMER: True})
    assert asked == ["Q9"] and made.found[MORTIMER], "the other work is read when you say it is the book"


def test_wikidata_being_away_leaves_the_files(tmp_path):
    def away(*_):
        raise OSError("timed out")

    (tmp_path / "I, Claudius - notes.tsv").write_text("Castor\tA nickname.\n", encoding="utf-8")
    made = companion.built(reading(), Lookups(works=away, cast=away, family=away), str(tmp_path))
    assert [source.key for source in made.sources] == ["file:I, Claudius - notes.tsv"] and len(made.subjects) == 1, (
        "your own file is still a source"
    )


PAGES = [
    ("Athenodorus Cananites", "Greek Stoic philosopher"),
    ("Capri", "Island in the Tyrrhenian Sea, Italy"),
    ("Clemens (impostor)", "Roman slave and imposter"),
    ("Livia", "Roman empress from 27 BC to AD 14"),
    ("Autobiography", "Self-written biography"),
    ("Charles Laughton", "British actor"),
    ("I, Claudius", "1934 novel by Robert Graves"),
    ("Drusus the Elder", "Roman general"),
    ("Drusus Caesar", "Son of Germanicus"),
]
WIKI_TEXT = (
    "I, Claudius, write my autobiography. Livia sent Athenodorus to teach me. Clemens was taken on Capri. "
    "My father Drusus was dead. I, Claudius, went on."
)
ARTICLE = "wikipedia:en:I, Claudius"


def with_wikipedia(pages=PAGES, articles=None) -> Lookups:
    found = {"Q135215": [("en", "I, Claudius")]} if articles is None else articles
    return lookups()._replace(articles=lambda works, languages: found, linked=lambda language, title: pages)


def test_the_article_of_the_authors_work_is_a_source():
    sources = companion.offered(reading(), with_wikipedia())
    assert [(source.key, source.title, source.default) for source in sources][-1] == (ARTICLE, "Wikipedia (en) · I, Claudius", True), (
        "it follows the works and starts on with the author's own"
    )


def test_the_article_of_another_authors_work_starts_off():
    sources = companion.offered(reading(), with_wikipedia(articles={"Q9": [("en", "I, Claudius (play)")]}))
    assert [(source.key, source.default) for source in sources][-1] == ("wikipedia:en:I, Claudius (play)", False), (
        "it is offered with the work it belongs to"
    )


def test_wikipedia_explains_what_the_other_sources_do_not():
    made = companion.built(reading(WIKI_TEXT), with_wikipedia())
    by_title = {subject.title: subject for subject in made.subjects if subject.key.startswith(ARTICLE)}
    assert sorted(by_title) == ["Athenodorus Cananites", "Capri", "Clemens"], "pages the text names, and nobody Wikidata already explains"
    assert by_title["Capri"].text == "Capri\nIsland in the Tyrrhenian Sea, Italy\n(Wikipedia)", "the page's own line, and where it is from"
    assert made.found[ARTICLE] == 3, "and they are counted for the source"


@pytest.mark.parametrize(
    ("title", "why"),
    [
        ("Livia", "Wikidata's kinship line is kept free of what became of her"),
        ("Autobiography", "the word is an ordinary one in the book"),
        ("Charles Laughton", "the book never names him"),
        ("I, Claudius", "it is the book itself"),
        ("Drusus the Elder", "two pages start with Drusus, so the bare name is neither's"),
    ],
)
def test_a_page_is_passed_over_when(title, why):
    made = companion.built(reading(WIKI_TEXT), with_wikipedia())
    assert title not in {subject.title for subject in made.subjects if subject.key.startswith(ARTICLE)}, f"{title} is left out: {why}"


def test_a_person_is_found_by_the_first_of_their_names():
    made = companion.built(reading(WIKI_TEXT), with_wikipedia())
    athenodorus = next(subject for subject in made.subjects if subject.title == "Athenodorus Cananites")
    assert athenodorus.terms == ("Athenodorus Cananites", "Athenodorus"), "the novel's plain Athenodorus leads to the page"


def test_wikipedia_being_away_costs_only_its_own_entries():
    def away(*_):
        raise OSError("timed out")

    made = companion.built(reading(WIKI_TEXT), with_wikipedia()._replace(linked=away))
    assert made.found[ARTICLE] == 0 and made.found["wikidata:Q135215"] > 0, "the people of Wikidata are still explained"


def test_without_wikipedia_lookups_no_article_is_offered():
    assert not [source for source in companion.offered(reading(), lookups()) if source.key.startswith("wikipedia:")], (
        "a build that cannot ask Wikipedia does not list it"
    )


DUNE_TEXT = (
    "Paul came to Arrakis. Paul feared the Sardaukar on Arrakis, and Jessica feared for Paul. "
    "The Sardaukar landed. Jessica watched Arrakis burn while Paul and Jessica fled the Sardaukar. "
    "Stilgar met them once. Paul looked at Arrakis; Jessica looked at the Sardaukar. Paul again, Arrakis again, Jessica again. "
    "Then Stilgar led Paul away, and Stilgar hid Jessica from the Sardaukar. "
) * 4
DUNE_API = "https://dune.fandom.com/api.php"
DUNE_PAGES = {
    "Paul": ("Paul Atreides", "Paul Atreides was the son of Duke Leto."),
    "Arrakis": ("Arrakis", "Arrakis was a harsh desert planet. It had worms."),
    "Sardaukar": ("Sardaukar", "The Sardaukar were soldier-fanatics."),
    "Stilgar": ("Stilgar", "{{Disambig}}\nStilgar may refer to:"),
}


def dune(**told) -> Reading:
    return Reading("d1", "Dune", "Frank Herbert", "en", DUNE_TEXT, **told)


def with_wikis(sites: dict, pages: dict = DUNE_PAGES) -> Lookups:
    def intros(api, names):
        return {name: pages[name] for name in names if name in pages} if sites.get(api) else {}

    return Lookups(works=lambda *_: [], cast=lambda *_: {}, family=lambda *_: {}, site=lambda api: sites.get(api, ""), intros=intros)


def wiki_keys(sources: list) -> list:
    return [(source.key, source.title, source.default) for source in sources if source.key.startswith("wiki:")]


def test_a_wiki_guessed_from_the_title_is_offered_when_it_knows_the_books_names():
    sources = companion.offered(dune(), with_wikis({DUNE_API: "Dune Wiki"}))
    assert wiki_keys(sources) == [(f"wiki:{DUNE_API}", "Dune Wiki · fan wiki", False)], (
        "offered, and off until you say so: it may spoil the plot"
    )


def test_the_series_is_tried_before_the_title():
    asked = []
    looked = with_wikis({})._replace(site=lambda api: asked.append(api) or "")
    companion.offered(Reading("e1", "The Eye of the World", "Robert Jordan", "en", DUNE_TEXT, "The Wheel of Time"), looked)
    assert asked == ["https://wheeloftime.fandom.com/api.php", "https://eyeoftheworld.fandom.com/api.php"], "a wiki is usually the series's"


def test_a_wiki_of_that_name_about_something_else_is_not_offered():
    sources = companion.offered(dune(), with_wikis({DUNE_API: "Sand Dunes Wiki"}, pages={"Paul": ("Paul", "A dune in Namibia.")}))
    assert wiki_keys(sources) == [], "one page in common is a coincidence, not the book's wiki"


def test_without_the_books_text_nothing_is_guessed():
    sources = companion.offered(Reading("d1", "Dune", "Frank Herbert", "en", ""), with_wikis({DUNE_API: "Dune Wiki"}))
    assert wiki_keys(sources) == [], "a guess that cannot be proved is not made"


def test_a_shortcut_named_after_the_book_points_at_its_wiki(tmp_path):
    (tmp_path / "Dune - wiki.url").write_text("[InternetShortcut]\nURL=https://tolkiengateway.net/wiki/Main_Page\n", encoding="utf-8")
    looked = with_wikis({"https://tolkiengateway.net/w/api.php": "Tolkien Gateway"})
    sources = companion.offered(Reading("d1", "Dune", "Frank Herbert", "en", ""), looked, str(tmp_path))
    assert wiki_keys(sources) == [("wiki:https://tolkiengateway.net/w/api.php", "Tolkien Gateway · fan wiki", False)], (
        "what you point at is taken at your word, wherever its api lives, and needs no proof"
    )
    assert not [source for source in sources if source.key.startswith("file:")], "the shortcut itself is not a glossary"


def test_a_wiki_explains_the_names_nothing_else_has():
    key = f"wiki:{DUNE_API}"
    made = companion.built(dune(), with_wikis({DUNE_API: "Dune Wiki"}), choices={key: True})
    explained = {subject.title: subject for subject in made.subjects}
    assert sorted(explained) == ["Arrakis", "Paul Atreides", "Sardaukar"], (
        "a page for each name; one that only points elsewhere is left out"
    )
    assert explained["Arrakis"].text == "Arrakis\nArrakis was a harsh desert planet.\n(Dune Wiki)", "its first sentence, and whose it is"
    assert explained["Paul Atreides"].terms == ("Paul Atreides", "Paul"), "the name the book uses leads to the page it redirects to"
    assert made.found[key] == 3, "and the source is counted"


def test_a_wiki_is_not_read_unless_switched_on():
    made = companion.built(dune(), with_wikis({DUNE_API: "Dune Wiki"}))
    assert made.subjects == [] and f"wiki:{DUNE_API}" not in made.found, "it starts off"


def test_a_wiki_leaves_alone_what_a_companion_file_explains(tmp_path):
    (tmp_path / "Dune.tsv").write_text("Arrakis\tThe desert planet, in my own words.\n", encoding="utf-8")
    made = companion.built(dune(), with_wikis({DUNE_API: "Dune Wiki"}), str(tmp_path), choices={f"wiki:{DUNE_API}": True})
    texts = [subject.text for subject in made.subjects if subject.title == "Arrakis"]
    assert len(texts) == 1 and texts[0].startswith("Arrakis\nThe desert planet, in my own words."), (
        "your own entry is the only one for that word"
    )


def test_a_wiki_that_cannot_be_reached_costs_only_its_own_entries(tmp_path):
    def away(*_):
        raise OSError("timed out")

    (tmp_path / "Dune.tsv").write_text("Arrakis\tThe desert planet.\n", encoding="utf-8")
    looked = with_wikis({DUNE_API: "Dune Wiki"})
    sources = companion.offered(dune(), looked, str(tmp_path))
    made = companion.built(dune(), looked._replace(intros=away), str(tmp_path), choices={f"wiki:{DUNE_API}": True})
    assert wiki_keys(sources) and [subject.title for subject in made.subjects] == ["Arrakis"], "the file's entry is still made"
