import zipfile

import pytest

from kobold import glossary

LIST = (
    "<dl><dt>Will</dt><dd>The drive ceded by those below to those above in the Hierarchy.</dd>"
    "<dt>Octavus</dt><dd>The lowest rank.</dd></dl>"
)
BOLD = (
    "<p><b>Catenan Republic</b> — the state that rules most of the known world.</p>"
    "<p><strong>Vis:</strong> the narrator, an orphan.</p><p>Plain text.</p>"
)
WIKI = (
    "<h1>Glossary</h1><h2>Introduction</h2><p>This companion lists the terms.</p>"
    "<h2>Sextus</h2><p>The sixth rank of the pyramid. More text.</p>"
)


@pytest.mark.parametrize(
    ("markup", "expected"),
    [
        (LIST, [("Will", "The drive ceded by those below to those above in the Hierarchy."), ("Octavus", "The lowest rank.")]),
        (BOLD, [("Catenan Republic", "the state that rules most of the known world"), ("Vis", "the narrator, an orphan")]),
        (WIKI, [("Sextus", "The sixth rank of the pyramid. More text.")]),
        ("<p>Just prose, with <b>emphasis</b> inside it.</p>", []),
        ("<p><b>A whole sentence set in bold type that is far too long to be a term anyone looks up.</b> And more.</p>", []),
    ],
)
def test_entries_are_found_in_the_shapes_glossaries_take(markup, expected):
    assert glossary.entries_in(markup) == expected, "definition lists, bold-led paragraphs and headed sections are entries"


def test_headings_are_only_entries_when_nothing_clearer_is_there():
    assert glossary.entries_in(LIST + WIKI) == glossary.entries_in(LIST), "chapter headings beside a real list are not terms"


def test_a_long_definition_is_cut_at_a_sentence():
    body = "First sentence. " * 60
    ((_, shown),) = glossary.entries_in(f"<dl><dt>Term</dt><dd>{body}</dd></dl>")
    assert len(shown) <= glossary.BODY_LENGTH and shown.endswith("sentence."), "a popup should hold whole sentences"


def test_a_companion_epub_gives_its_entries_once(tmp_path):
    path = tmp_path / "companion.epub"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("a.xhtml", LIST)
        archive.writestr("b.xhtml", LIST + BOLD)
    assert [term for term, _ in glossary.entries_of(path)] == ["Will", "Octavus", "Catenan Republic", "Vis"], (
        "a term defined twice keeps its first definition"
    )


def test_a_tab_separated_file_is_a_glossary_too(tmp_path):
    path = tmp_path / "notes.tsv"
    path.write_text("Will\tCeded drive\n\nno tab here\nOctavus\tLowest rank\n", encoding="utf-8")
    assert glossary.entries_of(path) == [("Will", "Ceded drive"), ("Octavus", "Lowest rank")], "term, tab, definition"
