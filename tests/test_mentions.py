import pytest

from kobold.mentions import forms_of, is_inflected, occurs, strangers

ENGLISH = "Then Livia spoke. Livia's son Tiberius came; the Livian law was read. Postumus saw Castor."
UKRAINIAN = "Штірліц мовчав. Мюллер дивився на Штірліца, і Штірліцу це не подобалося. Штірліцівський спокій."


@pytest.mark.parametrize(
    ("language", "inflected"), [("en", False), ("en-GB", False), ("", False), ("uk", True), ("ru", True), ("UK", True)]
)
def test_only_english_is_taken_as_uninflected(language, inflected):
    assert is_inflected(language) == inflected, f"{language!r} should {'allow' if inflected else 'not allow'} word endings"


@pytest.mark.parametrize(
    ("term", "found"),
    [("Livia", True), ("Livi", False), ("Tiberius", True), ("tiberius", False), ("Castor", True), ("Livian", True), ("Nero", False)],
)
def test_a_name_occurs_only_as_a_whole_word_in_its_own_case(term, found):
    assert occurs(term, ENGLISH) == found, f"{term!r} should {'be' if found else 'not be'} found"


def test_an_inflected_language_gathers_the_forms_a_name_takes():
    assert forms_of("Штірліц", UKRAINIAN, inflected=True) == ("Штірліц", "Штірліца", "Штірліцу"), (
        "endings of up to three letters are the same name"
    )


def test_without_inflection_only_the_name_itself_is_a_form():
    assert forms_of("Livia", ENGLISH) == ("Livia",), "English names take no endings but the possessive, which KOReader strips"


def test_a_name_of_several_words_is_matched_as_written():
    assert forms_of("Генріх Мюллер", "Прийшов Генріх Мюллер. Генріха Мюллера не було.", inflected=True) == ("Генріх Мюллер",), (
        "each word would bend on its own"
    )


def test_strangers_are_frequent_capitalised_words_nobody_explains():
    text = "He met Castor again. " * 6 + "The old Roman way. " * 6 + "Why did Livia go? " * 6 + "A roman road and a Roman wall. "
    found = strangers(text, known={"Livia"}, at_least=5)
    assert [name for name, _ in found] == ["Castor"], "known names, sentence openers and words also written small are not strangers"
    assert "met Castor again" in found[0][1], "each stranger comes with a piece of the text around it"


def test_a_rare_name_is_not_worth_asking_about():
    assert strangers("He met Castor once. " * 2, known=set(), at_least=5) == [], "a name seen twice is left alone"
