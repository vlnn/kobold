import pytest

from kobold.kinship import paths_from, relation
from kobold.wikidata import Person

FAMILY = [
    Person("claudius", "Claudius", "male", fathers=("drusus",), mothers=("antonia",), spouses=("messalina", "agrippinilla")),
    Person("drusus", "Drusus", "male", mothers=("livia",), siblings=("tiberius",)),
    Person("antonia", "Antonia", "female", fathers=("antony",), mothers=("octavia",)),
    Person("livia", "Livia", "female", spouses=("augustus",)),
    Person("tiberius", "Tiberius", "male", mothers=("livia",), children=("castor",)),
    Person("castor", "Castor", "male"),
    Person("germanicus", "Germanicus", "male", fathers=("drusus",), spouses=("agrippina",)),
    Person("livilla", "Livilla", "female", fathers=("drusus",), mothers=("antonia",)),
    Person("agrippina", "Agrippina", "female", mothers=("julia",), fathers=("agrippa",)),
    Person("agrippinilla", "Agrippinilla", "female", fathers=("germanicus",), mothers=("agrippina",)),
    Person("caligula", "Caligula", "male", fathers=("germanicus",)),
    Person("gemellus", "Gemellus", "male", fathers=("castor",)),
    Person("octavia", "Octavia", "female", siblings=("augustus",)),
    Person("antony", "Antony", "male"),
    Person("augustus", "Augustus", "male", children=("julia",)),
    Person("julia", "Julia", "female"),
    Person("postumus", "Postumus", "male", mothers=("julia",)),
    Person("agrippa", "Agrippa", "male"),
    Person("messalina", "Messalina", "female", fathers=("barbatus",)),
    Person("barbatus", "Barbatus", "male"),
    Person("britannicus", "Britannicus", "male", fathers=("claudius",), mothers=("messalina",)),
    Person("stranger", "Stranger", ""),
]
PEOPLE = {person.id: person for person in FAMILY}
PATHS = paths_from("claudius", PEOPLE)


@pytest.mark.parametrize(
    ("who", "expected"),
    [
        ("claudius", ""),
        ("drusus", "father"),
        ("antonia", "mother"),
        ("livilla", "sister"),
        ("germanicus", "brother"),
        ("britannicus", "son"),
        ("messalina", "wife"),
        ("livia", "paternal grandmother"),
        ("antony", "maternal grandfather"),
        ("tiberius", "paternal uncle"),
        ("augustus", "maternal great-uncle"),
        ("caligula", "nephew"),
        ("castor", "paternal cousin"),
        ("gemellus", "paternal first cousin once removed"),
        ("julia", "maternal first cousin once removed"),
        ("postumus", "maternal second cousin"),
        ("barbatus", "father-in-law"),
    ],
)
def test_a_relative_is_named_from_the_roots_point_of_view(who, expected):
    assert relation(PATHS[who], PEOPLE) == expected, f"{who} should be Claudius's {expected or 'self'}"


def test_a_blood_tie_is_preferred_to_a_later_marriage():
    assert relation(PATHS["agrippinilla"], PEOPLE) == "niece", "a niece who is also a wife should be named by blood"


def test_a_close_tie_by_marriage_beats_a_distant_blood_tie():
    assert relation(PATHS["agrippina"], PEOPLE) == "sister-in-law", "a brother's wife should not be named as a remote cousin"


def test_an_unnamed_tie_is_spelled_out_step_by_step():
    assert relation(PATHS["agrippa"], PEOPLE) == "brother's wife's father", "a tie with no common name should list its steps"


def test_children_of_one_parent_are_siblings_without_being_told():
    assert PATHS["germanicus"] == (("sibling", "germanicus"),), "sharing a father should be enough to be a brother"


def test_someone_unconnected_has_no_path():
    assert "stranger" not in PATHS, "a person with no ties should not be reached"


def test_links_to_people_outside_the_set_are_ignored():
    lonely = {"a": Person("a", "A", "male", fathers=("missing",))}
    assert paths_from("a", lonely) == {"a": ()}, "an unknown father should not break the walk"
