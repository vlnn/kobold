import gzip

import pytest

from kobold.stardict import Article, read_dictionary, stardict_order, write_dictionary
from tests import stardict_reader

LIVIA = Article("Livia", "Livia grandmother", ("Livia Drusilla",))
DRUSUS = Article("Drusus", "Drusus father")
AUGUSTUS = Article("augustus", "Augustus great-uncle", ("Octavian", "Livia"))


@pytest.fixture
def written(tmp_path):
    write_dictionary([LIVIA, DRUSUS, AUGUSTUS], tmp_path, "claudius", "Claudius family")
    return tmp_path


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (["b", "A", "a"], ["A", "a", "b"]),
        (["Livia", "augustus", "Drusus"], ["augustus", "Drusus", "Livia"]),
        (["Юлія", "Zeta", "alpha"], ["alpha", "Zeta", "Юлія"]),
    ],
)
def test_words_are_ordered_as_stardict_compares_them(words, expected):
    assert sorted(words, key=stardict_order) == expected, f"{words} should sort ignoring ASCII case, then by bytes"


def test_the_index_lists_headwords_in_stardict_order(written):
    assert stardict_reader.headwords(written, "claudius") == ["augustus", "Drusus", "Livia"], "the index should be sorted for binary search"


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("Livia", LIVIA.text),
        ("Drusus", DRUSUS.text),
        ("augustus", AUGUSTUS.text),
        ("Livia Drusilla", LIVIA.text),
        ("Octavian", AUGUSTUS.text),
    ],
)
def test_a_headword_or_synonym_reads_back_its_article(written, word, expected):
    assert stardict_reader.lookup(written, "claudius")[word] == expected, f"{word!r} should lead to its own article"


def test_a_synonym_that_is_a_headword_elsewhere_is_left_out(written):
    assert stardict_reader.info(written, "claudius")["synwordcount"] == "2", "a headword should not also be a synonym of another article"


def test_the_info_file_describes_what_was_written(written):
    described = stardict_reader.info(written, "claudius")
    index_size = (written / "claudius.idx").stat().st_size
    expected = {
        "version": "2.4.2",
        "bookname": "Claudius family",
        "wordcount": "3",
        "idxfilesize": str(index_size),
        "sametypesequence": "m",
    }
    assert {key: described[key] for key in expected} == expected, "the .ifo should match the files beside it"


def test_definitions_keep_non_ascii_text(tmp_path):
    write_dictionary([Article("Штірліц", "Штірліц розвідник")], tmp_path, "spring", "Spring")
    assert stardict_reader.lookup(tmp_path, "spring")["Штірліц"] == "Штірліц розвідник", "sizes should be counted in bytes, not characters"


def test_a_dictionary_without_synonyms_has_no_synonym_file(tmp_path):
    write_dictionary([DRUSUS], tmp_path, "plain", "Plain")
    assert not (tmp_path / "plain.syn").exists(), "an empty synonym file is one more thing a reader could trip on"
    assert "synwordcount" not in stardict_reader.info(tmp_path, "plain"), "and the info file should not promise one"


def test_a_written_dictionary_reads_back(tmp_path):
    write_dictionary([Article("Arrakis", "A desert planet.", ("Dune",)), Article("Shai-Hulud", "The sandworm.")], tmp_path, "dune", "Dune")
    assert read_dictionary(tmp_path / "dune.ifo") == [("Arrakis", "A desert planet."), ("Shai-Hulud", "The sandworm.")], (
        "each headword with its text, in the dictionary's order"
    )


def test_a_compressed_dictionary_reads_too(tmp_path):
    write_dictionary([Article("Arrakis", "A desert planet.")], tmp_path, "dune", "Dune")
    (tmp_path / "dune.dict.dz").write_bytes(gzip.compress((tmp_path / "dune.dict").read_bytes()))
    (tmp_path / "dune.dict").unlink()
    assert read_dictionary(tmp_path / "dune.ifo") == [("Arrakis", "A desert planet.")], "downloaded dictionaries usually come as .dict.dz"


def test_markup_is_taken_out_of_an_html_dictionary(tmp_path):
    write_dictionary([Article("Arrakis", "<b>Arrakis</b> &mdash; a <i>desert</i> planet.")], tmp_path, "dune", "Dune")
    ifo = tmp_path / "dune.ifo"
    ifo.write_text(ifo.read_text(encoding="utf-8").replace("sametypesequence=m", "sametypesequence=h"), encoding="utf-8")
    assert read_dictionary(ifo) == [("Arrakis", "Arrakis — a desert planet.")], "kobold's popups are plain text"


@pytest.mark.parametrize(
    ("line", "why"), [("sametypesequence=mh", "two fields an entry"), ("sametypesequence=W", "sound"), ("", "types told entry by entry")]
)
def test_a_dictionary_that_is_not_plain_text_is_refused(tmp_path, line, why):
    write_dictionary([Article("Arrakis", "A desert planet.")], tmp_path, "dune", "Dune")
    ifo = tmp_path / "dune.ifo"
    ifo.write_text(ifo.read_text(encoding="utf-8").replace("sametypesequence=m", line), encoding="utf-8")
    with pytest.raises(ValueError):
        read_dictionary(ifo)
