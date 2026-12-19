import json
import plistlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from kobold import fanwiki

WIKITEXT = Path(__file__).parent / "wikitext"
ARRAKIS = (WIKITEXT / "arrakis.txt").read_text(encoding="utf-8")
GOM_JABBAR = (WIKITEXT / "gom_jabbar.txt").read_text(encoding="utf-8")
SIGNPOST = """{{DisambigPage}}
The word '''Muad'Dib''' has multiple meanings:

* Muad'Dib, the Fremen name for the [[Kangaroo mouse]]"""


@pytest.mark.parametrize(
    ("wikitext", "sentence"),
    [
        (
            ARRAKIS,
            'Arrakis, also known as "Dune", and later "Rakis" after the fall of God Emperor Leto Atreides II, '
            "was a harsh desert planet located on the far edge of the Old Imperium in the Canopus star system.",
        ),
        (GOM_JABBAR, 'The gom jabbar, also known as "the high handed enemy", was a handheld needle tipped with meta-cyanide poison.'),
        ("'''Paul''' was a duke's son.", "Paul was a duke's son."),
        ("* a list\n== Heading ==\n: indented\nSee [http://example.com the site] for more. And then.", "See the site for more."),
        ("{{Infobox}}\n", ""),
        ("", ""),
    ],
)
def test_the_first_sentence_of_a_page_is_read_out_of_its_markup(wikitext, sentence):
    assert fanwiki.first_sentence(wikitext) == sentence, "boxes, notes, pictures, links and pronunciation are not prose"


@pytest.mark.parametrize("wikitext", [SIGNPOST, "'''Paul''' may refer to:\n* [[Paul Atreides]]", "{{Disambig}}\nPaul was many."])
def test_a_page_that_only_points_elsewhere_explains_nothing(wikitext):
    assert fanwiki.first_sentence(wikitext) == "", "a list of meanings is not a meaning"


def test_a_very_long_sentence_is_cut_at_a_word():
    sentence = fanwiki.first_sentence("Paul " + "wandered on and " * 40 + "stopped.")
    assert len(sentence) <= fanwiki.LONGEST + 1 and sentence.endswith("…") and not sentence.endswith(" …"), "a popup is not a page"


@pytest.mark.parametrize(
    ("names", "guesses"),
    [
        (("Dune", "Dune"), ["https://dune.fandom.com/api.php"]),
        (
            ("The Wheel of Time", "The Eye of the World"),
            ["https://wheeloftime.fandom.com/api.php", "https://eyeoftheworld.fandom.com/api.php"],
        ),
        (("", "I, Claudius"), ["https://iclaudius.fandom.com/api.php"]),
        (("", "Сімнадцять спалахів весни"), []),
    ],
)
def test_a_wiki_is_guessed_from_the_series_and_the_title(names, guesses):
    assert fanwiki.guesses_for(*names) == guesses, f"{names} should be tried as {guesses}"


@pytest.mark.parametrize(
    ("address", "apis"),
    [
        ("https://dune.fandom.com/wiki/Arrakis", ["https://dune.fandom.com/api.php", "https://dune.fandom.com/w/api.php"]),
        ("tolkiengateway.net", ["https://tolkiengateway.net/api.php", "https://tolkiengateway.net/w/api.php"]),
        ("", []),
    ],
)
def test_an_address_gives_the_places_its_api_may_be(address, apis):
    assert fanwiki.apis_at(address) == apis, "wikis keep it at the root or under /w"


def test_a_shortcut_dragged_from_the_browser_holds_the_address(tmp_path):
    mac, other, empty = tmp_path / "Dune.webloc", tmp_path / "Dune.url", tmp_path / "Broken.webloc"
    mac.write_bytes(plistlib.dumps({"URL": "https://dune.fandom.com/wiki/Dune_Wiki"}))
    other.write_text("[InternetShortcut]\nURL=https://coppermind.net/wiki/Coppermind:Welcome\n", encoding="utf-8")
    empty.write_bytes(b"not a plist")
    assert fanwiki.address_in(mac) == "https://dune.fandom.com/wiki/Dune_Wiki", "a .webloc is a property list"
    assert fanwiki.address_in(other) == "https://coppermind.net/wiki/Coppermind:Welcome", "a .url names it in a line"
    assert fanwiki.address_in(empty) == "", "a broken shortcut is no address"


ANSWER = {
    "query": {
        "normalized": [{"from": "gom jabbar", "to": "Gom jabbar"}],
        "redirects": [{"from": "Dune (planet)", "to": "Arrakis"}],
        "pages": {
            "6": {"title": "Arrakis", "revisions": [{"slots": {"main": {"*": "'''Arrakis''' was a planet."}}}]},
            "1617": {"title": "Gom jabbar", "revisions": [{"*": "The '''gom jabbar''' was a needle."}]},
            "-1": {"title": "Nobody", "missing": ""},
        },
    }
}


def test_each_name_asked_gets_the_page_it_leads_to():
    found = fanwiki.intros_from(ANSWER, ["Arrakis", "Dune (planet)", "gom jabbar", "Nobody"])
    assert found == {
        "Arrakis": ("Arrakis", "'''Arrakis''' was a planet."),
        "Dune (planet)": ("Arrakis", "'''Arrakis''' was a planet."),
        "gom jabbar": ("Gom jabbar", "The '''gom jabbar''' was a needle."),
    }, "through respelling and redirects, in either shape of answer; a missing page is left out"


def test_many_names_are_asked_fifty_at_a_time():
    urls = []

    def get(url):
        urls.append(url)
        return json.dumps({"query": {"pages": {}}})

    fanwiki.fetch_intros("https://dune.fandom.com/api.php", [f"Name{n}" for n in range(120)], get=get)
    asked = [len(parse_qs(urlparse(url).query)["titles"][0].split("|")) for url in urls]
    assert asked == [50, 50, 20], "a wiki takes fifty titles in a question"


def test_a_site_says_its_name_or_nothing():
    def named(url):
        return json.dumps({"query": {"general": {"sitename": "Dune Wiki"}}})

    def broken(url):
        raise OSError("no such host")

    assert fanwiki.site_named("https://dune.fandom.com/api.php", get=named) == "Dune Wiki", "the wiki's own name"
    assert fanwiki.site_named("https://nowhere.fandom.com/api.php", get=broken) == "", "a guess that leads nowhere is no wiki"
    assert fanwiki.site_named("https://x.fandom.com/api.php", get=lambda url: "<html>not found</html>") == "", (
        "nor is a page that is not an api"
    )
