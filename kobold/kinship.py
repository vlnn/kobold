from __future__ import annotations

import heapq
from itertools import permutations

STEP_COST = {"parent": 1, "sibling": 1, "child": 1, "spouse": 3}
STEP_WORDS = {
    "parent": {"male": "father", "female": "mother", "": "parent"},
    "child": {"male": "son", "female": "daughter", "": "child"},
    "sibling": {"male": "brother", "female": "sister", "": "sibling"},
    "spouse": {"male": "husband", "female": "wife", "": "spouse"},
}
NAMED = {
    ("parent", "parent"): {"male": "grandfather", "female": "grandmother", "": "grandparent"},
    ("parent", "parent", "parent"): {"male": "great-grandfather", "female": "great-grandmother", "": "great-grandparent"},
    ("child", "child"): {"male": "grandson", "female": "granddaughter", "": "grandchild"},
    ("child", "child", "child"): {"male": "great-grandson", "female": "great-granddaughter", "": "great-grandchild"},
    ("parent", "sibling"): {"male": "uncle", "female": "aunt", "": "parent's sibling"},
    ("parent", "parent", "sibling"): {"male": "great-uncle", "female": "great-aunt", "": "grandparent's sibling"},
    ("sibling", "child"): {"male": "nephew", "female": "niece", "": "sibling's child"},
    ("sibling", "child", "child"): {"male": "great-nephew", "female": "great-niece", "": "sibling's grandchild"},
    ("parent", "sibling", "child"): {"male": "cousin", "female": "cousin", "": "cousin"},
    ("parent", "parent", "sibling", "child"): dict.fromkeys(("male", "female", ""), "first cousin once removed"),
    ("parent", "sibling", "child", "child"): dict.fromkeys(("male", "female", ""), "first cousin once removed"),
    ("parent", "parent", "sibling", "child", "child"): dict.fromkeys(("male", "female", ""), "second cousin"),
    ("spouse", "parent"): {"male": "father-in-law", "female": "mother-in-law", "": "parent-in-law"},
    ("spouse", "sibling"): {"male": "brother-in-law", "female": "sister-in-law", "": "sibling-in-law"},
    ("sibling", "spouse"): {"male": "brother-in-law", "female": "sister-in-law", "": "sibling-in-law"},
    ("child", "spouse"): {"male": "son-in-law", "female": "daughter-in-law", "": "child-in-law"},
    ("spouse", "child"): {"male": "stepson", "female": "stepdaughter", "": "stepchild"},
    ("parent", "spouse"): {"male": "stepfather", "female": "stepmother", "": "step-parent"},
}
DETOURS = {
    ("child", "parent"),
    ("parent", "child"),
    ("sibling", "sibling"),
    ("child", "sibling"),
    ("sibling", "parent"),
    ("spouse", "spouse"),
}
SIDES = {"male": "paternal", "female": "maternal"}
UNSIDED = {("parent", "spouse")}


def known(people: dict, ids) -> list:
    return [each for each in ids if each in people]


def stated_links(people: dict) -> set:
    links = set()
    for person in people.values():
        for parent in known(people, person.fathers + person.mothers):
            links |= {(person.id, "parent", parent), (parent, "child", person.id)}
        for child in known(people, person.children):
            links |= {(person.id, "child", child), (child, "parent", person.id)}
        for kind, others in (("spouse", person.spouses), ("sibling", person.siblings)):
            for other in known(people, others):
                links |= {(person.id, kind, other), (other, kind, person.id)}
    return links


def shared_parent_links(links: set) -> set:
    children: dict = {}
    for source, step, target in links:
        if step == "child":
            children.setdefault(source, set()).add(target)
    return {(one, "sibling", other) for brood in children.values() for one, other in permutations(sorted(brood), 2)}


def neighbours(people: dict) -> dict:
    stated = stated_links(people)
    near: dict = {identifier: [] for identifier in people}
    for source, step, target in sorted(stated | shared_parent_links(stated)):
        near[source].append((step, target))
    return near


def follows(before: str, step: str) -> bool:
    return (before, step) not in DETOURS


def paths_from(root: str, people: dict) -> dict:
    near = neighbours(people)
    visited, settled = set(), {}
    queue = [(0, (), root, "")]
    while queue:
        cost, path, here, arrived_by = heapq.heappop(queue)
        if (here, arrived_by) in visited:
            continue
        visited.add((here, arrived_by))
        settled.setdefault(here, path)
        for step, there in near.get(here, []):
            if follows(arrived_by, step) and (there, step) not in visited:
                heapq.heappush(queue, (cost + STEP_COST[step], path + ((step, there),), there, step))
    return settled


def sex_of(people: dict, identifier: str) -> str:
    return people[identifier].sex


def side(path: tuple, people: dict) -> str:
    steps = tuple(step for step, _ in path)
    sided = len(path) > 1 and steps[0] == "parent" and steps not in UNSIDED
    return SIDES.get(sex_of(people, path[0][1]), "") if sided else ""


def chained(path: tuple, people: dict) -> str:
    return "'s ".join(STEP_WORDS[step][sex_of(people, target)] for step, target in path)


def named(path: tuple, people: dict) -> str:
    steps = tuple(step for step, _ in path)
    words = STEP_WORDS[steps[0]] if len(steps) == 1 else NAMED.get(steps)
    return words[sex_of(people, path[-1][1])] if words else ""


def relation(path: tuple, people: dict) -> str:
    if not path:
        return ""
    plain = named(path, people)
    return " ".join(filter(None, [side(path, people), plain])) if plain else chained(path, people)
