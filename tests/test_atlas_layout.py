import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

LAYOUT = Path(__file__).parent.parent / "kobold" / "atlas_layout.js"
BITS = 128
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="the layout runs in the browser: node stands in for it")


def asked(script: str, given) -> object:
    program = f"const atlas = require({json.dumps(str(LAYOUT))}); const given = {json.dumps(given)}; console.log(JSON.stringify({script}));"
    return json.loads(subprocess.run(["node", "-e", program], capture_output=True, text=True, check=True).stdout)


def hexed(bits: int) -> str:
    return f"{bits:032x}"


def near(base: int, flips: int, rng: random.Random) -> int:
    for bit in rng.sample(range(BITS), flips):
        base ^= 1 << bit
    return base


def two_clusters(each: int = 20) -> list:
    rng = random.Random(1)
    one, other = rng.getrandbits(BITS), rng.getrandbits(BITS)
    return [hexed(near(base, 6, rng)) for base in (one, other) for _ in range(each)]


def with_links(result: str, hexes: str = "given", k: int = 5) -> str:
    links = f"const sigs = atlas.signed({hexes}), count = {hexes}.length, links = atlas.nearest(sigs, count, {k})"
    return f"(() => {{ {links}, pulls = atlas.closeness(sigs, links, count, {k}); return {result}; }})()"


def laid_out(signatures: list) -> list:
    flat = asked(with_links("Array.from(atlas.laidOut(count, links, pulls, 5, {seed: 7}))"), signatures)
    return list(zip(flat[::2], flat[1::2]))


def centre(points: list) -> tuple:
    return sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)


def distance(one: tuple, other: tuple) -> float:
    return ((one[0] - other[0]) ** 2 + (one[1] - other[1]) ** 2) ** 0.5


def spread(points: list) -> float:
    middle = centre(points)
    return max(distance(point, middle) for point in points)


@pytest.mark.parametrize(
    ("one", "other", "bits", "why"),
    [
        (0, 0, 0, "a signature is no bits from itself"),
        (0, 1, 1, "one bit is one apart"),
        (0, (1 << BITS) - 1, BITS, "every bit of the 128 is counted"),
        (0xF0, 0x0F << 96, 8, "bits in different words add up"),
    ],
)
def test_signatures_are_so_many_bits_apart(one, other, bits, why):
    assert asked("atlas.apart(atlas.signed(given), 0, 1)", [hexed(one), hexed(other)]) == bits, why


def test_the_nearest_are_the_fewest_bits_apart():
    signatures = [hexed(0b0000), hexed(0b0001), hexed(0b0111), hexed((1 << 100) - 1)]
    found = asked("Array.from(atlas.nearest(atlas.signed(given), given.length, 2))", signatures)
    assert found == [1, 2, 0, 2, 1, 0, 2, 1], "each book's two nearest, the nearer first"


@pytest.mark.parametrize(
    ("bits", "weight", "why"),
    [
        (0, 1, "the same signature is as close as can be"),
        (64, 0, "half the bits differ between books that have nothing in common"),
        (100, 0, "and more than half is no closer than nothing"),
    ],
)
def test_closeness_falls_from_one_to_nothing(bits, weight, why):
    signatures = [hexed(0), hexed((1 << bits) - 1), hexed(0)]
    script = "(() => { const sigs = atlas.signed(given); return Array.from(atlas.closeness(sigs, new Int32Array([1, 0, 0]), 3, 1)); })()"
    assert asked(script, signatures)[0] == pytest.approx(weight, abs=1e-6), why


def test_a_nearer_book_pulls_harder():
    signatures = [hexed(0), hexed(0b1), hexed((1 << 40) - 1)]
    near, far = asked(with_links("Array.from(pulls)", k=2), signatures)[:2]
    assert near == pytest.approx(1, abs=0.01) and 0 < far < 0.2, "closeness should fall fast, so that kin outweighs chance"


def test_chance_neighbours_are_no_clump():
    rng = random.Random(4)
    signatures = [hexed(rng.getrandbits(BITS)) for _ in range(30)]
    assert asked(with_links("atlas.clumps(links, pulls, count, 5)"), signatures) == [], (
        "books with nothing in common should not be tied by being each other's nearest"
    )


def test_books_unlike_any_other_stay_out_of_the_clumps():
    rng = random.Random(3)
    loners = [hexed(rng.getrandbits(BITS)) for _ in range(6)]
    points = laid_out(two_clusters() + loners)
    one, other = points[:20], points[20:40]
    assert distance(centre(one), centre(other)) > 2 * max(spread(one), spread(other)), "the two kinds should still gather apart"
    assert all(
        min(distance(point, centre(one)), distance(point, centre(other))) > max(spread(one), spread(other)) for point in points[40:]
    ), "a book with no kin should not be drawn into a clump by its chance neighbours"


def test_two_kinds_of_books_make_two_clumps_apart():
    points = laid_out(two_clusters())
    one, other = points[:20], points[20:]
    assert distance(centre(one), centre(other)) > 2 * max(spread(one), spread(other)), (
        "books that are alike should gather, away from the others"
    )


def test_the_map_is_the_same_each_time_and_fits_the_sky():
    signatures = two_clusters()
    assert laid_out(signatures) == laid_out(signatures), "the same library should draw the same map"
    assert max(max(abs(x), abs(y)) for x, y in laid_out(signatures)) == pytest.approx(1), (
        "scaled so that the farthest book touches the edge"
    )


def test_clumps_are_found_and_named():
    stars = [{"w": "Verne", "g": "fiction/sci-fi"}] * 20 + [{"w": f"Writer {n}", "g": "fiction/classics"} for n in range(20)]
    named = "atlas.clumps(links, pulls, count, 5).map(members => [members.length, atlas.called(members, given.stars)])"
    assert sorted(asked(with_links(named, hexes="given.s"), {"s": two_clusters(), "stars": stars})) == [
        [20, "Verne"],
        [20, "fiction/classics"],
    ], "a clump of one writer is named after the writer, a mixed one after its genre"


@pytest.mark.parametrize(("count", "why"), [(0, "an empty library draws nothing"), (1, "one book has no neighbour to be laid out by")])
def test_a_library_too_small_to_lay_out_does_not_fail(count, why):
    signatures = [hexed(n) for n in range(count)]
    assert len(laid_out(signatures)) == count, why


GROUND = -1.25


def heights(values: list) -> list:
    return asked("Array.from(atlas.heights(given))", values)


@pytest.mark.parametrize(
    ("values", "expected", "why"),
    [
        ([1900, 1950, 2000], [-1, 0, 1], "the least is lowest, the most highest, the rest between by rank"),
        ([2000, 1900, 1950], [1, -1, 0], "whatever order the books come in"),
        ([400, 1950, 1960, 1970, 2000], [-1, -0.5, 0, 0.5, 1], "one book far off does not press the others together"),
        ([1900, 1950, 1950, 2000], [-1, 0, 0, 1], "books of one value stand at one height"),
        ([1900, 0, 2000], [-1, GROUND, 1], "a book that does not say stays on the ground, under the lowest"),
        ([1950], [0], "one book has no range to stand in"),
        ([1950, 1950], [0, 0], "nor have books that all say the same"),
        ([0, 0], [GROUND, GROUND], "and where none says, all lie on the ground"),
        ([], [], "an empty library has no heights"),
    ],
)
def test_a_book_stands_as_high_as_its_place_in_the_range(values, expected, why):
    assert heights(values) == pytest.approx(expected), why


@pytest.mark.parametrize(
    ("values", "expected", "why"),
    [
        ([1900, 1920, 1950, 1980, 2000], [[-1, 1900], [0, 1950], [1, 2000]], "the post is marked at the bottom, the middle and the top"),
        ([1900, 0, 2000], [[-1, 1900], [1, 2000]], "a mark that would repeat another is left out, and the unknown mark nothing"),
        ([1950, 1950], [[0, 1950]], "one value is one mark, where its books stand"),
        ([0], [], "with nothing known there is nothing to mark"),
    ],
)
def test_the_post_is_marked_with_the_values_at_its_heights(values, expected, why):
    assert asked("atlas.marks(given, 3).map(mark => [mark.at, mark.value])", values) == expected, why


QUARTER = "Math.PI / 2"


@pytest.mark.parametrize(
    ("turn", "tilt", "expected", "why"),
    [
        ("0", "0", [1, 2, 3], "seen from above and unturned, the map lies as it was drawn and height comes towards the eye"),
        (QUARTER, "0", [-2, 1, 3], "a quarter turn swings the map round its middle"),
        ("0", QUARTER, [1, -3, 2], "seen from the side, height is up the screen and the map's near edge comes towards the eye"),
    ],
)
def test_a_point_is_turned_and_tilted(turn, tilt, expected, why):
    assert asked(f"atlas.turned(1, 2, 3, {turn}, {tilt})", None) == pytest.approx(expected), why


@pytest.mark.parametrize(("turn", "tilt"), [("0", "0"), ("0.7", "0"), ("0.7", "1.1"), ("-2", "0.4")])
def test_a_drag_across_the_screen_is_a_move_on_the_map(turn, tilt):
    there_and_back = (
        f"(() => {{ const [x, y] = atlas.unturned(0.3, -0.2, {turn}, {tilt}); return atlas.turned(x, y, 0, {turn}, {tilt}); }})()"
    )
    assert asked(there_and_back, None)[:2] == pytest.approx([0.3, -0.2]), (
        "the point under the pointer should follow it, however the map is turned"
    )


@pytest.mark.parametrize(
    ("towards", "size", "why"),
    [
        (0, 1, "what lies in the plane of the map is drawn at its own size"),
        (2, 2, "what is halfway to the eye is twice as large"),
        (-4, 0.5, "what is as far behind is half as large"),
        (4, 8, "and nothing is drawn behind the eye or without end"),
    ],
)
def test_nearer_is_larger(towards, size, why):
    assert asked(f"atlas.nearness({towards}, 4)", None) == pytest.approx(size), why


def test_a_book_of_another_genre_than_its_kin_is_odd():
    genres = ["sci-fi"] * 20 + ["classics"] * 20
    genres[3], genres[5], genres[25] = "classics", "", "sci-fi"
    odd = asked(with_links("atlas.oddOnes(links, pulls, count, 5, given.genres)", hexes="given.s"), {"s": two_clusters(), "genres": genres})
    assert {i: genre for i, genre in enumerate(odd) if genre} == {3: "sci-fi", 5: "sci-fi", 25: "classics"}, (
        "a misfiled book and one without a genre should be told what their kin are; the others nothing"
    )


def test_books_without_kin_are_not_odd():
    rng = random.Random(4)
    signatures = [hexed(rng.getrandbits(BITS)) for _ in range(30)]
    genres = ["sci-fi", "classics"] * 15
    assert not any(
        asked(with_links("atlas.oddOnes(links, pulls, count, 5, given.genres)", hexes="given.s"), {"s": signatures, "genres": genres})
    ), "chance neighbours say nothing of a book's genre"


@pytest.mark.parametrize(
    ("kin", "suggested", "why"),
    [
        (["sci-fi"] * 4 + ["classics"], "sci-fi", "four of five kin agree, and the book follows them"),
        (["sci-fi"] * 3 + ["classics"] * 2, "", "three of five is no agreement to go by"),
        (["sci-fi"] * 2 + [""] * 3, "", "kin without a genre do not vote for one"),
        (["history"] * 5, "", "a book of its kin's genre is not odd"),
    ],
)
def test_the_kin_have_to_agree(kin, suggested, why):
    script = "atlas.oddOnes(new Int32Array([1, 2, 3, 4, 5]), new Float64Array(5).fill(1), 1, 5, given)[0]"
    assert asked(script, ["history", *kin]) == suggested, why


def test_too_few_kin_say_nothing():
    script = "atlas.oddOnes(new Int32Array([1, 2, -1, -1, -1]), new Float64Array(5).fill(1), 1, 5, given)[0]"
    assert asked(script, ["history", "sci-fi", "sci-fi"]) == "", "two neighbours are not a clump to follow"


@pytest.mark.parametrize(
    ("signatures", "names", "pairs", "why"),
    [
        ([0, 0b1, (1 << 60) - 1], ["a", "b", "c"], [[0, 1]], "books a bit or two apart are twins whatever they are called, named once"),
        ([0, 0, 0], ["a", "b", "c"], [[0, 1], [0, 2], [1, 2]], "three of one signature are three pairs"),
        ([0, 0b111, (1 << 60) - 1], ["a", "b", "c"], [], "three bits is no longer within two"),
        (
            [0, (1 << 30) - 1, (1 << 60) - 1],
            ["verne journey", "verne journey", "c"],
            [[0, 1]],
            "a near book of the same name is a twin though its text differs",
        ),
        ([0, (1 << 30) - 1, (1 << 60) - 1], ["", "", "c"], [], "books without a name are not twins by it"),
        ([0], ["a"], [], "one book has no twin"),
    ],
)
def test_twins_are_books_nearly_the_same(signatures, names, pairs, why):
    hexes = [hexed(signature) for signature in signatures]
    links = "const sigs = atlas.signed(given.s), count = given.s.length, k = Math.min(2, count - 1)"
    found = asked(
        f"(() => {{ {links}; return atlas.twins(sigs, atlas.nearest(sigs, count, k), count, k, 2, given.names); }})()",
        {"s": hexes, "names": names},
    )
    assert sorted(found) == pairs, why


def test_ground_nobody_touched_is_the_clumps_without_a_read_book():
    groups, touched = [[0, 1], [2, 3], [4]], [False, True, False, False, False]
    assert asked("atlas.untouched(given.groups, given.touched)", {"groups": groups, "touched": touched}) == [[2, 3], [4]], (
        "a clump with one book read or being read is not unopened"
    )


def around(signatures: list, at: list, centre: int) -> list:
    flat = asked(
        f"Array.from(atlas.around(atlas.signed(given.s), Float64Array.from(given.at), given.s.length, {centre}))",
        {"s": [hexed(s) for s in signatures], "at": at},
    )
    return list(zip(flat[::2], flat[1::2]))


@pytest.mark.parametrize(
    ("signature", "where", "expected", "why"),
    [
        ((1 << 8) - 1, (1, 0), (0.125, 0), "a book 8 bits off lies near, in the direction it lies on the map"),
        ((1 << 64) - 1, (0, -3), (0, -1), "a book with nothing in common lies on the rim, however far it was"),
        ((1 << 128) - 1, (2, 0), (1.15, 0), "and no book lies far beyond it"),
        ((1 << 32) - 1, (0.5, 0.5), (0.5 * 0.5**0.5, 0.5 * 0.5**0.5), "half as unlike is halfway out"),
    ],
)
def test_round_a_chosen_book_the_others_lie_as_far_as_they_are_unlike_it(signature, where, expected, why):
    centre, other = around([0, signature], [5, 5, 5 + where[0], 5 + where[1]], 0)
    assert centre == (0, 0), "the chosen book is the middle"
    assert other == pytest.approx(expected), why


def test_a_book_on_the_very_spot_of_the_chosen_one_still_has_a_place():
    _, other = around([0, 0b1111], [1, 1, 1, 1], 0)
    assert other[0] ** 2 + other[1] ** 2 == pytest.approx((4 / 64) ** 2), "with no direction of its own it is given one, at its distance"
