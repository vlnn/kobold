from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from typing import Callable

from hoard import api, cli
from hoard.alfred.chat import ModelError
from hoard.items import Head, Item, Items

from kobold import (
    KIND,
    absent,
    actions,
    asking,
    callings,
    caption,
    cells,
    coverpick,
    covers,
    dashboard,
    demo,
    gallery,
    guide,
    home,
    latest,
    listpick,
    lists,
    menus,
    mosaic,
    opened,
    ratepick,
    ratings,
    scope,
    selection,
    series,
    settling,
    showcase,
    sourcepick,
    views,
)
from kobold.facts import WINDOW_KIND, unpacked
from kobold.menus import ALL, COPY, COVER, EVERY, EXPLAIN, FIX, LOOK, ONE, OPENING, PICK, SERIES
from kobold.pane import pane_of
from kobold.query import FILTERS, UNTAGGED, Query, filters_of, is_bare, is_narrowed, parsed, signs, toggled, words_of
from kobold.views import Spot

MODULE = "kobold"
BEAT = 1
GRACE = 5
SEARCH = "search"
ACCENT = "controlAccentColor"
ALARM = "systemRedColor"
DEFAULT = "default"
UPDATE = "update"
OPEN = "open"
HANDED_OVER = (OPEN, "reveal")
HEAD = "head:"
BOOK_PANE = "bookpane"
STATS_PANE = "statspane"
PANES = (BOOK_PANE, STATS_PANE, mosaic.PANE, guide.PANE)
NONE = "none"
BATCH = "batch"
FOUND = re.compile(r"(\d+)$")
NEEDS_A_SEARCH = "⌘⇧↩ takes every book of a search: type one, or a +filter, first"
NO_BOOKS = "No books found"
COPIED = "Copied the path"
NOT_ASKED = "The chat model could not be asked: {}"
NO_MODEL = "no chat model is set"
GARBLED = (ModelError, ValueError, KeyError, IndexError, TypeError)
COUNTED = re.compile(r"(\d+) of (\d+)")
SAID = "labelColor"
TYPED_KEYS = "\n\r\t"
TAB = "\t"
ASKED_BY_A_KEY = ("act", "menu", "typed")
OPENERS = {"tag": PICK, "like": "like", views.COVER: COVER, views.SOURCES: EXPLAIN}
FOR_ONE = "Actions for: {}"
FOR_EVERY = "Actions for every book found · {}"
BRING = "to_nook"
DONE = "done"
NOTHING_DONE = "nothing to do"
NEXT = "next in {}"
TAG = "tag"
ASKING_FOR_A_GENRE = (BRING, DONE, lists.TO_LIST)
NOTHING = "Nothing"
GENRES_SET = "{} genres set"
CAPTIONS_ARE_FOR_THE_DEMO = "Captions belong to the demo library: type demo and ↩"
CAPTION_SHOWN = "Caption shown · ⌘L changes it"
CAPTION_OFF = "Caption taken off"
NO_GALLERY = "No books to show yet: update the index first"
EVERY_BOOK_FOUND = "every book found"


def is_total(row) -> bool:
    return isinstance(row, Head) and row.name == BATCH and row.arg.startswith(f"{BATCH}:{selection.WORD}")


def is_none(row) -> bool:
    return isinstance(row, Head) and row.name == NONE


def no_match(typed: str) -> Head:
    return Head(NONE, f"No match for {typed.strip()}")


def with_actions(items: Items, typed: str, query: Query, ctx) -> Items:
    offered = () if is_narrowed(query) else actions.rows(query.words, ctx)
    jobs = tuple(row for row in items.rows if cells.is_job(row))
    rest = tuple(no_match(typed) if is_none(row) else row for row in items.rows if not cells.is_job(row))
    return Items(jobs + offered + tuple(row for row in rest if not (offered and is_none(row))), rerun=items.rerun)


def searched(typed: str, ctx, module: str | None) -> Items:
    query = parsed(typed)
    at_home = home.listed(ctx, module) if is_bare(query) else None
    return at_home or with_actions(api.filter(selection.kind_for(query, ctx=ctx), selection.asked(query), ctx, module), typed, query, ctx)


def with_help(items: Items, explained: tuple) -> Items:
    rest = tuple(row for row in items.rows if not (explained and is_none(row)))
    return Items(explained + rest, rerun=items.rerun)


def explained(typed: str, ctx) -> tuple:
    return guide.about(typed, ctx) + asking.offered(guide.asked_about(typed), api.settings(KIND, ctx))


def found(typed: str, ctx=None, module: str | None = None) -> Items:
    return with_help(searched(typed, ctx, module), explained(typed, ctx))


def help_rows(typed: str, ctx) -> tuple:
    return asking.with_offer(guide.rows(ctx, typed), typed, api.settings(KIND, ctx))


def answer_given(ctx):
    return asking.recalled(api.settings(KIND, ctx))


def topic_of(view: str):
    return guide.topic_at(views.article_number(view))


def books_found(typed: str, ctx=None, module: str | None = None) -> Items:
    query = parsed(typed)
    items = api.filter(selection.kind_for(query, ctx=ctx), selection.asked(query), ctx, module)
    return Items(tuple(no_match(typed) if is_none(row) else row for row in items.rows), rerun=items.rerun)


def listed(typed: str, view: str = views.SEARCH, ctx=None, module: str | None = None) -> Items:
    if view == views.HELP:
        return Items(help_rows(typed, ctx))
    if views.is_answer(view):
        return Items(asking.rows(answer_given(ctx)))
    if views.is_article(view):
        return Items(guide.example_rows(topic_of(view)))
    if narrows_stats(Spot(typed, view)):
        return books_found(typed, ctx, module)
    if views.is_menu(view):
        return Items(menus.entries(offered_by(view, ctx), typed))
    if views.is_cover(view):
        return Items(menus.narrowed(covers_offered(views.book_of(view), ctx), typed))
    if views.is_sources(view):
        return Items(menus.narrowed(sources_offered(views.book_of(view), ctx), typed))
    if lists.is_view(view):
        return Items(lists_offered(view, typed, ctx))
    if ratings.is_view(view):
        return Items(ratepick.narrowed(stars_offered(view, ctx), typed))
    if view:
        return api.filter(WINDOW_KIND, views.asked(view, typed), ctx, module)
    return found(typed, ctx, module)


def facts_of(row) -> dict:
    return unpacked(row.subtitle)[1] if isinstance(row, Item) else {}


def genre_heads(query: Query, ctx) -> list:
    return menus.genre_heads(api.filter(KIND, f"tag {query.words}".strip(), ctx).rows)


def told_of(book: Item) -> tuple:
    return book.id, book.title, facts_of(book).get("authors", ""), book.locator


def sources_offered(book_id: str, ctx) -> tuple:
    book = selection.book(book_id, ctx)
    return sourcepick.rows(*told_of(book), api.settings(KIND, ctx)) if book else (menus.GONE,)


def covers_offered(book_id: str, ctx) -> tuple:
    book = selection.book(book_id, ctx)
    if book is None:
        return (menus.GONE,)
    return coverpick.rows(book.id, book.title, facts_of(book).get("authors", ""), book.locator, api.settings(KIND, ctx))


def found_by_id(book: str, ctx):
    return next(iter(selection.gathered(Query(), ctx, keep=selection.only(book))), None)


def lists_offered(view: str, typed: str, ctx) -> tuple:
    whole = api.context(KIND, ctx)
    if views.takes_all(view):
        return listpick.rows(typed, lists.NO_LIST, EVERY_BOOK_FOUND, whole)
    found = found_by_id(views.book_of(view), ctx)
    if found is None:
        return (menus.GONE,)
    return listpick.rows(typed, lists.of_found(found, whole), found.entity.title, whole)


def stars_offered(view: str, ctx) -> tuple:
    found = found_by_id(views.book_of(view), ctx)
    if found is None:
        return (menus.GONE,)
    return ratepick.rows(ratings.of(found.entity.id, api.settings(KIND, ctx)), ratings.on_reader(found), ratings.is_after_finish(view))


def offered_for_all(query: Query, ctx) -> tuple:
    return menus.for_all(query, selection.census(query, ctx), genre_heads(query, ctx))


def series_coming(book: Item, ctx) -> tuple:
    return tuple(series.to_bring(api.settings(KIND, ctx), book.id)) if facts_of(book).get("series") else ()


def offered_for(book, lead: str, ctx) -> tuple:
    if book is None:
        return (menus.GONE,)
    if absent.is_marked(lead):
        return menus.for_removed(book, absent.unmarked(lead))
    return menus.for_book(book._replace(verb=lead or book.verb), facts_of(book), series_coming(book, ctx))


def offered_by(view: str, ctx) -> tuple:
    if views.takes_all(view):
        return offered_for_all(parsed(views.searched(view)), ctx)
    return offered_for(selection.book(views.book_of(view), ctx), views.lead_of(view), ctx)


def shown_rows(items: Items) -> list:
    return [row for row in items.rows if not cells.is_job(row) and not is_total(row)]


def paired(items: Items) -> list:
    kept = shown_rows(items)
    return list(zip(cells.rows_of(kept), kept))


def total_of(items: Items) -> int:
    counted = next((FOUND.search(row.title) for row in items.rows if is_total(row)), None)
    return int(counted.group(1)) if counted else 0


def more_than_shown(items: Items) -> str:
    total, shown = total_of(items), sum(isinstance(row, Item) for row in items.rows)
    return f"{total} found · the first {shown} shown" if total > shown else ""


def fingerprint(shown: list) -> str:
    return hashlib.blake2b(json.dumps(shown, sort_keys=True).encode(), digest_size=8).hexdigest()


def job_head(items: Items) -> Head | None:
    return next((row for row in items.rows if cells.is_job(row)), None)


def is_working(items: Items) -> bool:
    return items.rerun is not None or job_head(items) is not None


def ratio(head: Head) -> float:
    counted = COUNTED.search(head.subtitle)
    done, total = (int(counted.group(1)), int(counted.group(2))) if counted else (0, 0)
    return min(done / total, 1.0) if total else 0.0


def job_of(items: Items) -> dict:
    head = job_head(items)
    if head is None:
        return {"job": {"progress": 0.0, "colour": cells.CLEAR, "background": cells.CLEAR}, "jobtext": {"text": ""}}
    return {
        "job": {"progress": ratio(head), "colour": ACCENT, "background": cells.TRACK},
        "jobtext": {"text": cells.joined(head.title, head.subtitle)},
    }


def moment(watch: str) -> int:
    return int(watch) if watch.isdigit() else 0


def pulse_for(items: Items, watch: str, now: float) -> dict:
    return {"interval": BEAT if is_working(items) or now < moment(watch) else 0}


def beating(items: Items) -> dict:
    return {"pulse": {"interval": BEAT}} if is_working(items) else {}


def opened_index(ctx):
    return api.open_database(KIND, api.settings(KIND, ctx))


def counts(con) -> dict:
    return {**dashboard.shelf_counts(con), UNTAGGED: dashboard.untagged_count(con)}


def counters(con, marks: dict) -> dict:
    counted = counts(con)
    return {f"n_{name}": {"text": f"{marks.get(name, '')}{name} {counted[name]}"} for name in FILTERS}


def is_stats(view: str) -> bool:
    return views.name_of(view) == views.STATS


def narrows_stats(spot: Spot) -> bool:
    return is_stats(spot.view) and bool(spot.typed.strip())


def takes_filters(view: str) -> bool:
    return not view or is_stats(view)


def is_for_all(view: str) -> bool:
    return views.is_menu(view) and views.takes_all(view)


def pane_for(view: str) -> str:
    if is_stats(view):
        return STATS_PANE
    if views.is_article(view) or views.is_answer(view):
        return guide.PANE
    return mosaic.PANE if is_for_all(view) else BOOK_PANE


def whole_stats(con, ctx) -> dict:
    settings = api.settings(KIND, ctx)
    return {scope.view(name): {"components": dashboard.panel(con, settings, name)} for name in scope.SCOPES}


def found_stats(con, ctx, typed: str) -> dict:
    founds = selection.gathered(parsed(typed), ctx)
    return {scope.view(scope.OVERVIEW): {"components": dashboard.found_panel(founds, con, api.settings(KIND, ctx))}}


def stats_panels(con, ctx, spot: Spot) -> dict:
    return found_stats(con, ctx, spot.typed) if narrows_stats(spot) else whole_stats(con, ctx)


def covers_of(query: Query, ctx) -> tuple:
    items = api.filter(selection.kind_for(query, ctx=ctx), selection.asked(query), ctx)
    icons = [row.icon for row in items.rows if isinstance(row, Item)]
    return icons, max(total_of(items), len(icons))


def mosaic_panel(view: str, ctx) -> dict:
    return {mosaic.PANE: {"components": mosaic.panel(*covers_of(parsed(views.searched(view)), ctx))}}


def article_panel(view: str, ctx) -> dict:
    shown = asking.panel(answer_given(ctx)) if views.is_answer(view) else guide.panel(topic_of(view))
    return {guide.PANE: {"components": shown}}


def panes(con, ctx, spot: Spot) -> dict:
    shown = pane_for(spot.view)
    fillers = {
        STATS_PANE: lambda: stats_panels(con, ctx, spot),
        mosaic.PANE: lambda: mosaic_panel(spot.view, ctx),
        guide.PANE: lambda: article_panel(spot.view, ctx),
    }
    filled = fillers.get(shown, dict)()
    return merged({pane: {"hidden": pane != shown} for pane in PANES}, filled)


def lays_out(view: str) -> bool:
    return pane_for(view) != BOOK_PANE


def marks(spot: Spot) -> dict:
    return signs(spot.typed) if takes_filters(spot.view) else {}


def surroundings(ctx, spot: Spot) -> dict:
    con = opened_index(ctx)
    try:
        return {**counters(con, marks(spot)), **panes(con, ctx, spot)}
    finally:
        con.close()


def merged(*updates: dict) -> dict:
    ids: dict = {}
    for update in updates:
        for component, properties in update.items():
            ids.setdefault(component, {}).update(properties)
    return ids


def selected(shown: list, picked: str) -> dict | None:
    return next((row for row in shown if row["uid"] == picked), shown[0] if shown else None)


def list_update(shown: list, picked: str) -> dict:
    row = selected(shown, picked)
    return {"books": {"data": {"src": shown}, "select": row["uid"] if row else ""}, **pane_of(row)}


def uid_of(row: dict | None) -> str:
    return row["uid"] if row else ""


def leading_uid(pairs: list, typed: str) -> str:
    lead = settling.leading([row for _, row in pairs], typed)
    return next((cell["uid"] for cell, row in pairs if row is lead), "") if lead else ""


def redrawn(items: Items, spot: Spot, picked: str, ctx) -> dict:
    pairs = paired(items)
    shown = [row for row, _ in pairs]
    picked = picked or leading_uid(pairs, spot.typed)
    return {
        "variables": {"typed": spot.typed, "view": spot.view, "seen": fingerprint(shown), "picked": uid_of(selected(shown, picked))},
        "update": {"ids": merged(list_update(shown, picked), job_of(items), surroundings(ctx, spot)), "relayout": lays_out(spot.view)},
    }


def quiet(text: str = "") -> dict:
    return {"text": text, "colour": cells.QUIET}


def said(text: str = "") -> dict:
    return {"text": text, "colour": SAID}


def hinted(view: str) -> dict:
    return {"hint": {"text": views.hint(view)}}


def is_keyed(text: str) -> bool:
    return any(key in text for key in TYPED_KEYS)


def unkeyed(text: str) -> str:
    return "".join(character for character in text if character not in TYPED_KEYS)


def book_of_menu(view: str, ctx):
    return None if views.takes_all(view) else selection.book(views.book_of(view), ctx)


def menu_heading(view: str, ctx) -> str:
    if views.takes_all(view):
        return FOR_EVERY.format(views.searched(view))
    book = book_of_menu(view, ctx)
    return FOR_ONE.format(book.title) if book else ""


def heading(view: str, ctx) -> str:
    return menu_heading(view, ctx) if views.is_menu(view) else ""


def search(typed: str = "", view: str = views.SEARCH, ctx=None, module: str | None = None, picked: str = "") -> dict:
    if is_keyed(typed):
        return {}
    spot = Spot(typed, views.kept(view, typed))
    items = listed(spot.typed, spot.view, ctx, module)
    # only a tick stops the pulse: a search cannot tell that a job was started a moment ago
    document = {**redrawn(items, spot, picked, ctx), **beating(items)}
    left = {} if spot.view == view else hinted(spot.view)
    document["update"]["ids"].update(status=quiet(heading(spot.view, ctx) or more_than_shown(items) or demo.sign()), **left)
    return document


def ticked(items: Items, spot: Spot, picked: str, seen: str, ctx) -> dict:
    if fingerprint([row for row, _ in paired(items)]) == seen:
        return {"update": {"ids": job_of(items)}}
    return redrawn(items, spot, picked, ctx)


def tick(
    typed: str = "",
    picked: str = "",
    seen: str = "",
    watch: str = "",
    view: str = views.SEARCH,
    ctx=None,
    module: str | None = None,
    now: float | None = None,
) -> dict:
    moment_now = time.time() if now is None else now
    job = job_alone(ctx, module) if views.reads_the_device(view) else None
    if job is not None:
        return {"update": {"ids": job_of(job)}, "pulse": pulse_for(job, watch, moment_now)}
    items = listed(typed, view, ctx, module)
    return {**ticked(items, Spot(typed, view), picked, seen, ctx), "pulse": pulse_for(items, watch, moment_now)}


def job_alone(ctx, module: str | None) -> Items | None:
    asked = api.filter(KIND, UPDATE, ctx, module)
    return asked if is_working(asked) else None


def is_head(uid: str) -> bool:
    return not uid or uid.startswith(HEAD)


def chosen(spot: Spot, uid: str, ctx):
    row = next((row for cell, row in paired(listed(spot.typed, spot.view, ctx)) if cell["uid"] == uid), None)
    return row or (None if is_head(uid) else selection.book(uid, ctx))


def verb_for(row, key: str) -> str | None:
    if key == DEFAULT:
        return row.verb
    mods = row.mods if isinstance(row, Item) else ()
    return next((mod.verb for mod in mods if mod.key == key), None)


def arg_for(row) -> str:
    return row.id if isinstance(row, Item) else row.arg or f"head:{row.name}"


def started(verb: str) -> str:
    return cli.start_job(MODULE, verb)


def acted(kind, verb: str, args: list, ctx) -> tuple:
    asked: list = []
    message = api.act(kind, verb, args, ctx, follow_up=asked.append)
    return message, (asked[0] if asked else None)


def carried_out(verb: str, arg: str, ctx) -> tuple:
    return (started(verb), None) if verb in cli.BACKGROUND else acted(KIND, verb, [arg], ctx)


def as_it_stands(verb: str | None, row, ctx) -> str | None:
    return absent.standing_in(verb, row, api.context(KIND, ctx)) if verb == OPEN else verb


def without_keyword(query: str) -> str:
    keyword = f"{KIND.keyword} "
    return query[len(keyword) :] if query.startswith(keyword) else query


def came_from(spot: Spot) -> tuple:
    return (spot.back, spot.backview) if views.is_picker(spot.view) else (spot.typed, spot.view)


def opened_from(spot: Spot, opens: bool) -> tuple:
    return views.behind(spot) if opens and views.is_menu(spot.view) else came_from(spot)


def led_to(spot: Spot, then: str, verb: str | None) -> Spot:
    view, typed = views.of_follow_up(without_keyword(then))
    return Spot(typed, view, *opened_from(spot, verb in OPENING)) if view else Spot(typed)


def search_behind(spot: Spot) -> Spot:
    menu = views.menu_behind(spot)
    return Spot(menu.back, menu.backview) if menu else Spot(spot.back, spot.backview)


def next_spot(spot: Spot, then: str | None, verb: str | None = None) -> Spot:
    if then:
        return led_to(spot, then, verb)
    return search_behind(spot) if views.is_picker(spot.view) else spot


def moved(spot: Spot, came: Spot, message: str, ctx, working: bool = False, picked: str = "") -> dict:
    document = search(spot.typed, spot.view, ctx, MODULE if ctx is None else None, picked)
    document["variables"].update(back=spot.back, backview=spot.backview)
    shown = document["update"]["ids"]
    shown.update(notice=said(message), **hinted(spot.view))
    if spot[:2] != came[:2]:
        shown["query"] = {"text": spot.typed}
    if working:
        document["pulse"] = {"interval": BEAT}
        document["variables"]["watch"] = str(int(time.time()) + GRACE)
    return document


def remembered(verb: str, row, ctx) -> None:
    if verb == OPEN and isinstance(row, Item):
        opened.note(row.id, api.settings(KIND, ctx))


def handed_over(verb: str, message: str) -> bool:
    return verb in HANDED_OVER and not message.startswith("Nothing")


def books_asked_about(then: str, ctx) -> list:
    view, typed = views.of_follow_up(without_keyword(then))
    if views.name_of(view) == TAG and views.is_picker(view):
        return [views.book_of(view)]
    if (view, typed) == (views.SEARCH, views.UNTAGGED_IN_NOOK):
        return [row.id for row in listed(typed, view, ctx, None).rows if isinstance(row, Item)]
    return []


# several books lead to the list of every untagged nook book: only the ones the action was for are settled
def asked_among(then: str | None, among, ctx) -> list:
    asked = books_asked_about(then, ctx) if then else []
    return asked if among is None else [book for book in asked if book in among]


def set_where_sure(books: list, ctx) -> dict:
    sure = {book: choice for book in books if (choice := settling.sure_choice(book, ctx))}
    return {book: acted(KIND, settling.SET_TAG, [choice.id], ctx)[0] for book, choice in sure.items()}


def genres_told(made: dict) -> str:
    return next(iter(made.values())) if len(made) == 1 else GENRES_SET.format(len(made))


def says_nothing(part: str) -> bool:
    return part.startswith(NOTHING) or part.endswith(NOTHING_DONE)


def joined(*said: str) -> str:
    return " · ".join(part for part in said if part and not says_nothing(part))


# a genre kobold is sure of is set, not asked about: the picker only opens for what is left.
# Finish was held back by the missing genre alone, so it is run again for the books that now have one
def carried_through(verb: str, outcome: tuple, among, ctx) -> tuple:
    message, then = outcome
    asked = asked_among(then, among, ctx) if verb in ASKING_FOR_A_GENRE else []
    made = set_where_sure(asked, ctx)
    if not made:
        return outcome
    if verb == DONE:
        filed, left = acted(KIND, DONE, list(made), ctx)
        return joined(message, genres_told(made), filed), left
    return joined(message, genres_told(made)), (then if len(made) < len(asked) else None)


def finished(verb: str, outcome: tuple, row, spot: Spot, ctx, among=None) -> dict:
    message, then = carried_through(verb, outcome, among, ctx)
    remembered(verb, row, ctx)
    if handed_over(verb, message):
        return {"finish": {}}
    return moved(next_spot(spot, then, verb), spot, message, ctx, working=verb in cli.BACKGROUND)


def copied(locator: str, spot: Spot, ctx) -> dict:
    return {**moved(next_spot(spot, None), spot, COPIED, ctx), "copy": {"type": "text", "src": locator}}


def for_one(verb: str, row: Item, ctx) -> tuple:
    if verb == FIX:
        return acted(selection.fixing(selection.only(row.id)), "apply", ["plan:"], ctx)
    return carried_out(verb, row.id, ctx)


def for_all(verb: str, arg: str, query: Query, ctx) -> tuple:
    if verb == FIX:
        return acted(selection.fixing(selection.matches(query, ctx)), "apply", [f"plan:{query.words.lower()}"], ctx)
    if verb in KIND.verbs:
        return acted(selection.acting_on(query, ctx), verb, [selection.batch(query)], ctx)
    return carried_out(verb, arg, ctx)


def previewed(row) -> None:
    locator = row.locator if isinstance(row, Item) else None
    if locator:
        subprocess.Popen(["qlmanage", "-p", locator], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def series_brought(book: Item, spot: Spot, ctx) -> dict:
    coming = [volume.id for volume in series_coming(book, ctx)]
    return finished(BRING, acted(KIND, BRING, coming, ctx), book, spot, ctx, frozenset(coming)) if coming else {}


def was_finished(verb: str, outcome: tuple) -> bool:
    message, then = outcome
    return verb == DONE and not then and not message.endswith(NOTHING_DONE)


def next_to_read(verb: str, outcome: tuple, book: Item, ctx):
    return series.following(api.settings(KIND, ctx), book.id) if was_finished(verb, outcome) else None


# a finished book of a series opens the menu of the next one, where ↩ brings it and ← declines
def next_offered(following, message: str, spot: Spot, ctx) -> dict:
    there, book = search_behind(spot), selection.book(following.id, ctx)
    if book is None:
        return {}
    return moved(Spot("", menu_of(book, ctx), there.typed, there.view), spot, joined(message, NEXT.format(following.name)), ctx)


def asks_for_stars(verb: str, outcome: tuple, ctx) -> bool:
    return was_finished(verb, outcome) and ratings.asks_on_done(api.settings(KIND, ctx))


# a book just finished is asked about before anything else; what follows a Finish follows the stars instead
def stars_asked(book: Item, message: str, spot: Spot, ctx) -> dict:
    there = search_behind(spot)
    return moved(Spot("", ratings.view_for(book.id, after_finish=True), there.typed, there.view), spot, joined(message, ratings.ASKED), ctx)


def given_stars(given: int, book: str, ctx) -> str:
    ratings.pick(given, api.settings(KIND, ctx))
    return ratings.said(acted(KIND, ratings.RATE, [book], ctx)[0], given)


def stars_picked(row: Head, spot: Spot, ctx) -> dict:
    book = views.book_of(spot.view)
    message = "" if row.arg == ratepick.SKIP else given_stars(int(row.arg), book, ctx)
    following = series.following(api.settings(KIND, ctx), book) if ratings.is_after_finish(spot.view) else None
    return (next_offered(following, message, spot, ctx) if following else {}) or finished(ratings.RATE, (message, None), None, spot, ctx)


def done_to_book(verb: str, spot: Spot, ctx) -> dict:
    book = selection.book(views.book_of(spot.view), ctx)
    if book is None:
        return {}
    if verb == SERIES:
        return series_brought(book, spot, ctx)
    if verb == COPY:
        return copied(book.locator or "", spot, ctx)
    if verb == lists.TO_LIST:
        return opened_menu(lists.view_for(book.id), spot, ctx)
    if verb == ratings.RATE:
        return opened_menu(ratings.view_for(book.id), spot, ctx)
    if verb == COVER:
        return opened_menu(views.cover_for(book.id), spot, ctx)
    if verb == EXPLAIN:
        return opened_menu(views.sources_for(book.id), spot, ctx)
    if verb == LOOK:
        previewed(book)
        return moved(next_spot(spot, None), spot, "", ctx)
    verb = as_it_stands(verb, book, ctx)
    outcome = carried_through(verb, for_one(verb, book, ctx), None, ctx)
    if asks_for_stars(verb, outcome, ctx):
        return stars_asked(book, outcome[0], spot, ctx)
    following = next_to_read(verb, outcome, book, ctx)
    return (next_offered(following, outcome[0], spot, ctx) if following else {}) or finished(verb, outcome, book, spot, ctx)


def ids_found(query: Query, ctx) -> frozenset:
    return frozenset(found.entity.id for found in selection.gathered(query, ctx))


def picked(entry: Head, spot: Spot, ctx) -> dict:
    if not entry.verb:
        return {}
    if entry.verb == EVERY:
        return menu_for_all(search_behind(spot), ctx)
    if views.takes_all(spot.view) and entry.verb == lists.TO_LIST:
        return opened_menu(lists.view_for_all(views.searched(spot.view)), spot, ctx)
    if views.takes_all(spot.view):
        query = parsed(views.searched(spot.view))
        among = ids_found(query, ctx) if entry.verb in ASKING_FOR_A_GENRE else None
        return finished(entry.verb, for_all(entry.verb, entry.arg, query, ctx), None, spot, ctx, among)
    return done_to_book(entry.verb, spot, ctx)


def source_picked(row: Head, spot: Spot, ctx) -> dict:
    book = selection.book(views.book_of(spot.view), ctx)
    if book is None or row.name == sourcepick.NOTHING.name:
        return {}
    if row.name == sourcepick.BUILD:
        return finished(EXPLAIN, acted(KIND, EXPLAIN, [book.id], ctx), None, spot, ctx)
    return moved(spot, spot, sourcepick.switched(book.id, row.name, *told_of(book)[1:], api.settings(KIND, ctx)), ctx)


def listed_on(name: str, view: str, ctx) -> tuple:
    lists.pick(name, api.context(KIND, ctx))
    if views.takes_all(view):
        return for_all(lists.TO_LIST, "", parsed(views.searched(view)), ctx)
    return acted(KIND, lists.TO_LIST, [views.book_of(view)], ctx)


def listed_among(view: str, ctx) -> frozenset:
    return ids_found(parsed(views.searched(view)), ctx) if views.takes_all(view) else frozenset([views.book_of(view)])


def list_picked(row: Head, spot: Spot, ctx) -> dict:
    among = listed_among(spot.view, ctx)
    message, then = listed_on(row.arg, spot.view, ctx)
    return finished(lists.TO_LIST, (lists.said(message, row.arg), then), None, spot, ctx, among)


def cover_picked(row: Item, spot: Spot, ctx) -> dict:
    book = views.book_of(spot.view)
    covers.pick(book, row.icon or "", api.settings(KIND, ctx))
    return finished(COVER, acted(KIND, COVER, [book], ctx), None, spot, ctx)


def read(row: Head, spot: Spot, ctx) -> dict:
    return moved(Spot("", views.article(guide.number_of(row)), *came_from(spot)), spot, "", ctx)


def answered_by(ask, question: str):
    if ask is None:
        raise ModelError(NO_MODEL)
    return asking.answer_to(question, ask)


def ask_the_help(row: Head, spot: Spot, ctx) -> dict:
    settings = api.settings(KIND, ctx)
    try:
        answer = answered_by(callings.chat_of(settings), row.arg)
    except GARBLED as error:
        return told(NOT_ASKED.format(error))
    asking.remember(answer, settings)
    return moved(Spot("", views.ANSWER, *came_from(spot)), spot, "", ctx)


def switched(spot: Spot, ctx) -> dict:
    return {**moved(Spot(), spot, showcase.switch(), ctx), **caption.shown("")}


# the browser takes over, as an opened book does
def gallery_shown(which: str, ctx) -> dict:
    return {"finish": {}} if gallery.show(api.context(KIND, ctx), which) else told(NO_GALLERY)


def caption_asked() -> dict:
    return caption.asking(caption.kept()) if demo.is_redirected(os.environ) else told(CAPTIONS_ARE_FOR_THE_DEMO)


# a recorder writes the caption itself and presses ⌥⌘L: the band changes with nothing typed and the footer left as it was
def caption_kept() -> dict:
    return caption.shown(caption.kept()) if demo.is_redirected(os.environ) else {}


def captioned(text: str = "") -> dict:
    if not demo.is_redirected(os.environ):
        return {**told(CAPTIONS_ARE_FOR_THE_DEMO), **caption.closing()}
    said = caption.keep(text)
    return {**told(CAPTION_SHOWN if said else CAPTION_OFF), **caption.shown(said), **caption.closing()}


def act(
    key: str = DEFAULT, typed: str = "", uid: str = "", view: str = views.SEARCH, back: str = "", backview: str = views.SEARCH, ctx=None
) -> dict:
    spot = Spot(typed, view, back, backview)
    if views.is_menu(view) and key != DEFAULT:
        return keyed_in_menu(key, spot, ctx)
    row = chosen(spot, uid, ctx)
    if views.is_menu(view):
        return picked(row, spot, ctx) if isinstance(row, Head) else {}
    if views.is_cover(view):
        return cover_picked(row, spot, ctx) if isinstance(row, Item) and key == DEFAULT else {}
    if views.is_sources(view):
        return source_picked(row, spot, ctx) if isinstance(row, Head) and key == DEFAULT else {}
    if lists.is_view(view):
        return list_picked(row, spot, ctx) if isinstance(row, Head) and row.verb == lists.TO_LIST and key == DEFAULT else {}
    if ratings.is_view(view):
        return stars_picked(row, spot, ctx) if isinstance(row, Head) and row.verb == ratings.RATE and key == DEFAULT else {}
    if isinstance(row, Head) and row.verb == guide.READ:
        return read(row, spot, ctx) if key == DEFAULT else {}
    if isinstance(row, Head) and row.verb == asking.ASK:
        return ask_the_help(row, spot, ctx) if key == DEFAULT else {}
    if isinstance(row, Head) and row.verb == showcase.SWITCH:
        return switched(spot, ctx) if key == DEFAULT else {}
    if isinstance(row, Head) and row.verb in gallery.PAGES:
        return gallery_shown(row.verb, ctx) if key == DEFAULT else {}
    if isinstance(row, Head) and row.complete and key == DEFAULT:
        return moved(Spot(view=row.complete), spot, "", ctx)
    verb = as_it_stands(verb_for(row, key), row, ctx) if row else None
    if not verb:
        return {}
    return finished(verb, carried_out(verb, arg_for(row), ctx), row, spot, ctx)


def offers(view: str, verb: str, ctx) -> bool:
    return any(entry.verb == verb for entry in offered_by(view, ctx))


# a key of a book acts on the book whose menu is open, when that menu has the entry
def keyed_in_menu(key: str, spot: Spot, ctx) -> dict:
    book = book_of_menu(spot.view, ctx)
    verb = verb_for(book, key) if book else None
    return done_to_book(verb, spot, ctx) if verb and offers(spot.view, verb, ctx) else {}


def told(text: str) -> dict:
    return {"update": {"ids": {"notice": said(text)}}}


def opened_menu(view: str, spot: Spot, ctx) -> dict:
    return moved(Spot("", view, *opened_from(spot, opens=True)), spot, "", ctx)


def menu_of(book: Item, ctx) -> str:
    return views.menu_for(book.id, absent.marked(as_it_stands(book.verb, book, ctx), book.verb))


def menu_for_all(spot: Spot, ctx) -> dict:
    query = parsed(spot.typed)
    if not takes_filters(spot.view) or is_bare(query):
        return told(NEEDS_A_SEARCH)
    if not selection.census(query, ctx)[selection.BOOKS]:
        return told(NO_BOOKS)
    return opened_menu(views.menu_for_all(spot.typed), spot, ctx)


def menu(
    scope: str = ONE, typed: str = "", uid: str = "", view: str = views.SEARCH, back: str = "", backview: str = views.SEARCH, ctx=None
) -> dict:
    spot = Spot(typed, view, back, backview)
    if scope == ALL:
        return menu_for_all(spot, ctx)
    row = chosen(spot, uid, ctx)
    return opened_menu(menu_of(row, ctx), spot, ctx) if facts_of(row) else act(DEFAULT, typed, uid, view, back, backview, ctx)


def rewrites_the_field(document: dict) -> bool:
    return "finish" in document or "text" in document.get("update", {}).get("ids", {}).get("query", {})


def with_the_line(document: dict, line: str) -> dict:
    if not rewrites_the_field(document):
        document.setdefault("update", {}).setdefault("ids", {}).setdefault("query", {})["text"] = line
    return document


def first_uid(spot: Spot, ctx) -> str:
    return uid_of(next((cell for cell, _ in paired(listed(spot.typed, spot.view, ctx))), None))


def is_ahead(line: str, shown: str | None) -> bool:
    return shown is not None and shown.strip() != line.strip()


# a key pressed before the list caught up with the line is meant for what the line finds first, not for the row still selected
def row_under(spot: Spot, uid: str, shown: str | None, ctx) -> str:
    return first_uid(spot, ctx) if is_ahead(spot.typed, shown) else uid


# the field is a text area: ↩ and ⇥ reach it as characters, and neither stays there
def keyed(
    text: str = "",
    uid: str = "",
    view: str = views.SEARCH,
    back: str = "",
    backview: str = views.SEARCH,
    ctx=None,
    shown: str | None = None,
) -> dict:
    line = unkeyed(text)
    spot = Spot(line, views.kept(view, line), back, backview)
    row = row_under(spot, uid, shown, ctx)
    document = expand(line, row, spot.view, ctx) if TAB in text else menu(ONE, line, row, spot.view, back, backview, ctx)
    return with_the_line(document, line)


# a text the field holds before it has the focus comes up selected, so the line is put in once the window has opened
def captioned_still() -> dict:
    said = caption.kept() if demo.is_redirected(os.environ) else ""
    return caption.shown(said) if said else {}


def launched(typed: str = "") -> dict:
    put_in = {"update": {"ids": {"query": {"text": typed}}}} if typed else {}
    return {**put_in, **captioned_still()}


def in_hand(spot: Spot, uid: str, ctx):
    return book_of_menu(spot.view, ctx) if views.is_menu(spot.view) else chosen(spot, uid, ctx)


def look(typed: str = "", uid: str = "", view: str = views.SEARCH, ctx=None) -> dict:
    previewed(in_hand(Spot(typed, view), uid, ctx))
    return {}


def copy(typed: str = "", uid: str = "", view: str = views.SEARCH, ctx=None) -> dict:
    row = in_hand(Spot(typed, view), uid, ctx)
    locator = row.locator if isinstance(row, Item) else None
    return {**told(COPIED), "copy": {"type": "text", "src": locator}} if locator else {}


def searches_books(view: str) -> bool:
    return is_stats(view) or not views.narrows(view)


def of_book(book: Item, spot: Spot) -> Spot:
    asked = " ".join(part for part in (words_of(book.title), filters_of(spot.typed)) if part)
    return Spot(f"{asked} ", spot.view if is_stats(spot.view) else views.SEARCH)


def of_place(uid: str) -> Spot | None:
    place = scope.scope_of(uid)
    return Spot(f"+{place} ", views.STATS) if place in scope.PLACES else None


def expanded(row, uid: str, spot: Spot) -> Spot | None:
    if isinstance(row, Item):
        return of_book(row, spot) if searches_books(spot.view) else None
    if isinstance(row, Head) and row.complete:
        return Spot(view=row.complete)
    return of_place(uid) if is_stats(spot.view) else None


def expand(typed: str = "", uid: str = "", view: str = views.SEARCH, ctx=None) -> dict:
    spot = Spot(typed, view)
    there = expanded(chosen(spot, uid, ctx), uid, spot)
    return moved(there, spot, "", ctx) if there else {}


def toggle(name: str = "", typed: str = "", view: str = views.SEARCH, ctx=None) -> dict:
    narrowed = toggled(typed, name) if name in FILTERS else typed
    stays = view if is_stats(view) else views.SEARCH
    return moved(Spot(f"{narrowed} " if narrowed else "", stays), Spot(typed, "?"), "", ctx)


def left_for(view: str, back: str, backview: str) -> Spot:
    return views.menu_behind(Spot("", view, back, backview)) or Spot(back, backview)


def entry_that_opened(view: str, menu: str, ctx) -> str:
    verb = OPENERS.get(views.name_of(view))
    return uid_of(next((cell for cell, row in paired(listed("", menu, ctx)) if row.verb == verb), None))


# a step back stands where it started: on the book whose menu is left, or on the menu entry that opened what is left
def stood_on(view: str, there: Spot, ctx) -> str:
    if views.is_menu(there.view):
        return "" if views.takes_all(there.view) else entry_that_opened(view, there.view, ctx)
    return views.book_of(view) if views.is_menu(view) and not views.takes_all(view) else ""


def stepped_back(view: str, back: str, backview: str, ctx) -> dict:
    there = left_for(view, back, backview)
    return moved(there, Spot(view=view), "", ctx, picked=stood_on(view, there, ctx))


def leave(view: str = views.SEARCH, back: str = "", backview: str = views.SEARCH, ctx=None) -> dict:
    return stepped_back(view, back, backview, ctx) if view else {"finish": {}}


def arrow_back(view: str = views.SEARCH, back: str = "", backview: str = views.SEARCH, ctx=None) -> dict:
    return leave(view, back, backview, ctx) if view else {}


def failed(error: Exception) -> dict:
    text = f"{type(error).__name__}: {error}"
    return {"update": {"ids": {"notice": {"text": text, "colour": ALARM}}}, "sound": {"src": "Basso"}}


def answered(work: Callable[[], dict]) -> dict:
    try:
        return work()
    except Exception as error:  # noqa: BLE001  Alfred drops a crashed script's output; the footer is where the reader looks
        print(f"kobold window: {error!r}", file=sys.stderr)
        return failed(error)


MODES = {
    "search": lambda *args: search(*args[:2], module=MODULE),
    "tick": lambda *args: tick(*args[:5], module=MODULE),
    "act": lambda *args: act(*args[:6]),
    "menu": lambda *args: menu(*args[:6]),
    "typed": lambda *args: keyed(*args[:5], shown=args[5] if len(args) > 5 else None),
    "opened": lambda *args: launched(*args[:1]),
    "look": lambda *args: look(*args[:3]),
    "copy": lambda *args: copy(*args[:3]),
    "toggle": lambda *args: toggle(*args[:3]),
    "expand": lambda *args: expand(*args[:3]),
    "leave": lambda *args: leave(*args[:3]),
    "arrow-back": lambda *args: arrow_back(*args[:3]),
    "caption": lambda *args: caption_asked(),
    "captioned": lambda *args: captioned(*args[:1]),
    "caption-kept": lambda *args: caption_kept(),
}


def unknown(*args) -> dict:
    raise ValueError(
        "usage: window search|tick|act|menu|typed|opened|look|copy|toggle|expand|leave|arrow-back|caption|captioned|caption-kept …"
    )


def newest_only(work: Callable[[], dict]) -> dict:
    folder = api.settings(KIND, None).cache
    token = latest.claim(folder)
    answer = work()
    return answer if latest.holds(token, folder) else {}


# a key writes "Working…" before the script answers: an answer with nothing to say takes that off again
def settled(name: str, document: dict) -> dict:
    if name in ASKED_BY_A_KEY and "finish" not in document:
        document.setdefault("update", {}).setdefault("ids", {}).setdefault("notice", said())
    return document


def shows_another_list(document: dict) -> bool:
    return "variables" in document and "text" in document["update"]["ids"].get("query", {})


# a search that was on its way when a key showed another list would draw the old one over it
def outrunning(name: str, document: dict) -> dict:
    if name != SEARCH and shows_another_list(document):
        latest.claim(api.settings(KIND, None).cache)
    return document


# the field has no placeholder of its own: a label behind it stands in, and gives way to a line
def with_hint(document: dict) -> dict:
    shown = document.get("update", {}).get("ids", {})
    line = shown.get("query", {}).get("text")
    if line is not None:
        shown.setdefault("hint", {})["hidden"] = bool(line)
    return document


def run(name: str, args: list) -> dict:
    mode = MODES.get(name, unknown)
    answer = newest_only(lambda: mode(*args)) if name == SEARCH else mode(*args)
    return with_hint(outrunning(name, settled(name, answer)))


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    print(json.dumps(answered(lambda: run(argv[0] if argv else "", argv[1:])), ensure_ascii=False))
