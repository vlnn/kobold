from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable

from kobold.model import Finding, Placed


def grouped(rows: Iterable[Placed], key: Callable[[Placed], str]) -> list[list[Placed]]:
    groups: dict[str, list[Placed]] = defaultdict(list)
    for row in rows:
        if k := key(row):
            groups[k].append(row)
    return [g for g in groups.values() if len(g) > 1]


def exact_duplicates(rows: list[Placed]) -> list[Finding]:
    return [
        Finding("exact_duplicate", f"{g[0].title} ×{len(g)}: identical files", [r.rel_path for r in g])
        for g in grouped(rows, lambda r: r.fingerprint)
    ]


def distinct_files(rows: list[Placed]) -> list[Placed]:
    seen: dict[str, Placed] = {}
    for row in rows:
        seen.setdefault(row.fingerprint or row.rel_path, row)
    return list(seen.values())


def title_duplicate(group: list[Placed]) -> Finding:
    return Finding("title_duplicate", f"{group[0].title}: {', '.join(r.format for r in group)}", [r.rel_path for r in group])


def title_duplicates(rows: list[Placed]) -> list[Finding]:
    complete = [r for r in rows if not r.partial]
    groups = (distinct_files(g) for g in grouped(complete, lambda r: r.norm_title))
    return [title_duplicate(g) for g in groups if len(g) > 1]


def ancestors(folder: str) -> list[str]:
    parts = [part for part in folder.split("/") if part not in ("", ".")]
    return ["/".join(parts[:depth]) for depth in range(len(parts), 0, -1)]


def all_folders(rows: Iterable[Placed]) -> set[str]:
    return {a for folder in {r.folder for r in rows} for a in ancestors(folder)}
