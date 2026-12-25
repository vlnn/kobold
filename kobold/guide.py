from __future__ import annotations

from typing import NamedTuple

from hoard.items import Head

from kobold import actions

HELP = "help"
EXAMPLE = "example"
READ = "read"
PANE = "helppane"
ASKING = ("?", HELP)
NO_HELP = Head("none", "No help on that", "← goes back")
ACROSS = {"position": "centre", "stretch": "horizontal"}
EXAMPLES_HINT = "The rows are things to type, and what each does"


class Topic(NamedTuple):
    title: str
    note: str
    article: tuple = ()
    examples: tuple = ()


TOPICS = (
    Topic(
        "Type to find books",
        "every word must begin a word of the title, the authors, the series, the year, the format or a genre you set",
        (
            "The field only searches. Nothing changes until you press ↩ on a row.",
            "Every word must match, from its start, a word of the title, the authors, the series, the year, the format "
            "or a genre you set. Case and accents are ignored, and the order of the words does not matter.",
            "The list searches when you pause typing and shows the first 40 books. "
            "When more were found the footer says how many, so add a word.",
        ),
        (
            ("dhalgren", "one book"),
            ("delany epub", "everything by Delany, only the epubs"),
            ("delany 1975", "an author and a year"),
            ("sci-fi", "the books you tagged with a genre that has such a word"),
        ),
    ),
    Topic(
        "Home",
        "with nothing typed: what you are reading, then the books opened and added last, newest first",
        (
            "With nothing typed the list is home: 24 rows at most, each book once, each row saying why it is there.",
            "What you are reading comes first, eight books at most: the nook books KOReader has opened, the one read last on top. "
            "A book it marked finished leads them all, and its menu starts with Finish. An abandoned one is shown and left to you.",
            "Then one timeline, newest first: opened 2 h ago, added 3 d ago. Opened is what the last update found on the device, "
            "and the books you open from the window, which count at once. Added is when an update first saw the book.",
        ),
        (
            ("⌃[", "one step back from any list; in a search with the field empty that is home"),
            ("+nook", "every nook book, not only the eight on top"),
        ),
    ),
    Topic(
        "+nook  +vault  +library  +untagged",
        "narrow the search to a place, or to books without a genre; click a counter to do the same",
        (
            "A word that starts with + is a filter and can stand anywhere among the others. A place keeps the books that are there; "
            "+untagged keeps the books without a genre you set. +picked keeps the books last sent from the atlas with Open in kobold.",
            "A filter may be cut short while it names only one: +lib, +u.",
            "The header counts the books in each place and the books without a genre. "
            "A click on a counter types its filter, or takes it out again; a counter in use reads +nook 5.",
        ),
        (
            ("+nook", "what you are reading"),
            ("delany +library", "the Delany the library holds"),
            ("+nook +untagged", "nook books that cannot be finished yet"),
        ),
    ),
    Topic(
        "-nook  -vault  -library  -untagged",
        "leave a place out: +library -vault -nook is what the device lacks",
        (
            "A word that starts with - leaves out the books that are in that place, or with -untagged the books that have no genre.",
            "A book in several places is one row, so leaving places out is how to ask what is only somewhere else.",
        ),
        (
            ("heinlein +library -vault -nook", "the Heinlein the device lacks"),
            ("+vault -library", "vault books the library no longer holds"),
            ("-untagged", "every book that has a genre"),
        ),
    ),
    Topic(
        "What a row shows",
        "the cover framed in the colour of its place, the genre, where the book is, how far you have read · the side pane has the rest",
        (
            "The frame around the cover is green for the nook, orange for the vault, blue for the library. "
            "A book in several places is one row, shown at its nearest: nook, then vault, then library. "
            "The right side says where it is and where else: vault +library.",
            "Under the title come the genre, the authors, the series, the year and the format. The genre is the one you set, "
            "or else the one the book's vault folder gives it. A guess ends with a question mark, "
            "and a nook book with neither reads needs a genre.",
            "A nook book also says how far KOReader got: 73% with a bar under it, or finished or abandoned once you closed it that way. "
            "The progress is the one the last update saw.",
            "The side pane shows the selected book: its cover, a library → nook → vault strip lit where the book is, "
            "a ring of reading progress, whether its dictionary is in use, the path of the file, and every key the row answers.",
        ),
        (
            ("delany", "each Delany once, framed in the colour of its nearest place"),
            ("↑ ↓", "the side pane follows the selected row"),
        ),
    ),
    Topic(
        "↩ on a book",
        "a menu of what can be done with it: open, to the nook, finish, genre, fix, stamp, cover, dictionary, remove, more like it",
        (
            "↩ lists what can be done with the book, the usual thing first and selected, so ↩ ↩ does it. "
            "↑ ↓ pick another, typing narrows the entries, ← goes back. → is ↩, and so is a double-click.",
            "The entries, in their order: Open, To the nook, Finish, Series to the nook, Genre…, Fix its place and name, "
            "Stamp its genre into the file, "
            "Cover…, Dictionary…, Remove, More like it, Reveal in Finder, Quick Look, Copy its path, and last Every book found…, "
            "which is ⌘⇧↩.",
            "An entry is there only when it fits. To the nook is for a book that is not there; Finish and Dictionary… for a nook book; "
            "Fix for a vault book; Cover… for a book on the device; Stamp for an epub or fb2 on the device that has a genre; "
            "Remove for a device book the library still holds.",
            "What follows an action stays in the window. To the nook on a library book without a genre shows the genre picker; "
            "pick one, or press ←, and you are back in the search you came from. The footer says what was done.",
            "The keys of a book work in its menu too, on the book the menu belongs to: ⌘↩, ⌘⌥↩, ⌃↩, ⌘Y and ⌥⌘C. "
            "What an entry only opens, Genre…, Cover…, Dictionary… or More like it, steps back to the menu with ←.",
        ),
        (
            ("dhalgren ↩ ↩", "To the nook, when the book is in the library or the vault"),
            ("+nook ↩ ↩", "Open, for the first nook book"),
            ("+nook ↩ fin ↩", "Finish: typing narrows the menu to it"),
            ("dhalgren ↩ rev ↩", "Reveal in Finder"),
        ),
    ),
    Topic(
        "⌘⇧↩",
        "the same menu for every book the search found; so does the last row of a book's menu",
        (
            "⌘⇧↩ lists the actions for every book the search found, not only the 40 shown. Each entry says what it would take: "
            "To the nook · 12 of the 57 books found. The side pane pictures the books, nine covers at most.",
            "The entries: To the nook, Finish, Fix places and names, Stamp genres into the files, "
            "Find covers for those without a good one, Make their dictionaries, Remove, and then the genre entries: "
            "Accept N suggested genres, Tag all N without a genre…, Genre for all N… and, with a chat model, "
            "Ask about N books for a genre. An entry that would take no book is left out.",
            "It needs a search or a filter, so that nothing takes the whole library by accident. "
            "⇧↩ is a plain ↩: the field types both as a line break.",
            "One genre for all goes by the words alone. With a place filter or -untagged in the search, "
            "that entry only says why it is not offered.",
        ),
        (
            ("+nook ⌘⇧↩", "Finish · N, and the other actions for the nook books"),
            ("pohl ⌘⇧↩ for all ↩", "Genre for all N…: one genre for every Pohl"),
            ("heinlein +library -vault -nook ⌘⇧↩ ↩", "To the nook: copies them all"),
        ),
    ),
    Topic(
        "To the nook · Finish",
        "the nook holds what you are reading: a book comes in from the library or the vault, "
        "and is filed into the vault when you are through",
        (
            "To the nook copies a library book, or moves a vault book, into the nook under its canonical name. "
            "A book that is in both is moved out of the vault, and the library keeps its file.",
            "If the copied book has no genre, one kobold is at least 90% sure of is set by itself. Otherwise the genre picker follows, "
            "on the suggested genre, so ↩ takes it; ← there keeps the book untagged for now.",
            "Finish files a nook book into the vault under its genre and author, "
            "and writes the genre into an epub or fb2 when Stamp the genre on finish is on. "
            "A book without a genre gets one kobold is at least 90% sure of and is filed; otherwise it gets the picker instead. "
            "One without an author stays until it has one.",
            "For every book found, To the nook takes the books that are not there, and Finish files the nook books "
            "that have a genre and an author. The rest are listed as +nook +untagged, or handed to the picker when it is only one.",
        ),
        (
            ("dhalgren ↩ ↩", "To the nook: Dhalgren"),
            ("+nook ⌘⇧↩ fin ↩", "files every nook book that has a genre and an author"),
            ("undo ↩", "takes the last of these back"),
        ),
    ),
    Topic(
        "The library and the folders that feed it",
        "one folder holds your books · other folders, Downloads say, can feed it: every update moves their books in, under the author · "
        "it can keep a copy of every vault book too",
        (
            "The library is one folder, set as Library folder in the workflow's configuration. "
            "Kobold reads it and copies from it; a book there is never rewritten.",
            "Folders that feed the library names the folders where books arrive, Downloads say. Every update moves their books "
            "into the library, each into its author's folder under its canonical name, before it reads the places, "
            "so the list shows them where they now are.",
            "A book the library already holds goes to the Mac's Trash instead. A book without an author waits where it arrived, "
            "listed as a library book, until it has one. Unfinished downloads and files that are not books are left alone, "
            "and so are the library and the device when they lie inside such a folder.",
            "With Keep vault books in the library on, every update also copies into the library each vault book it lacks, "
            "filed the same way, so the library holds whatever the reader does. The vault keeps its files, "
            "and nook books are not copied until they are finished.",
            "What one update pulled and copied is one batch. Undo puts every file back where it arrived and takes the copies out, "
            "and those books are then left alone until their files are renamed or moved.",
        ),
        (
            ("upd ↩", "pulls what arrived, then reads every place again"),
            ("undo ↩", "Undo Pull into the library: the files go back, and stay"),
            ("+library", "the library, and what still waits in the folders that feed it"),
            ("+vault -library", "vault books the library lacks: none, once the vault is kept there"),
        ),
    ),
    Topic(
        "Genres",
        "the vault is laid out by genre: pick one with ⌘↩, accept the suggested ones, or give one to everything a search found",
        (
            "A genre is the first two folder levels of the vault, without their order prefixes: fiction/sci-fi. "
            "A vault book has the genre of its folder until you give it one, and a genre you set wins over the folder.",
            "The picker offers the genres found in the vault and the ones listed under Genres in the workflow's configuration, "
            "the suggested one first and selected. Type to narrow them or to name a new one; ← leaves without picking.",
            "Only genres you set are searchable. Each update suggests a genre for a book that has none, from what the file says "
            "it is, the folder it left and your earlier picks. A suggestion shows with a question mark, "
            "and ⌘⇧↩ offers to accept them all.",
            "Stamp its genre into the file writes the genre into an epub or fb2 on the device, where KOReader's genre menu reads it. "
            "A book in the library is never rewritten.",
        ),
        (
            ("dhalgren ⌘↩ sci ↩", "picks the genre that has sci in it"),
            ("+untagged ⌘⇧↩", "Tag all N without a genre…, or Accept N suggested genres"),
            ("pohl ⌘⇧↩ for all ↩", "Genre for all N…: one genre for every Pohl, tagged or not"),
            ("+vault ⌘⇧↩ stamp ↩", "Stamp genres into the files, for the vault books that have one"),
        ),
    ),
    Topic(
        "Fix · Remove · Tidy the device",
        "Fix moves a vault book to its home, Remove sets a device copy aside, tidy does both for the whole device · "
        "all of it goes to a trash that undo brings back from",
        (
            "Fix its place and name moves a vault book to genre / author / series under its canonical name. "
            "The nook is never touched: the books there are being read. A folder is one folder however its name is capitalised "
            "or accented: it keeps the spelling most of its books ask for, and one book alone never renames it.",
            "Remove sends the device copies of a book to the trash when the library still holds it, or when it is an unfinished "
            "download. The only copy of a book stays where it is. A book whose library folder is gone is forgotten instead.",
            "Type tidy, fix or trash for Tidy the device: one step a row with its reason, Apply N on top. "
            "↩ on a step runs that one alone, and typing narrows the steps. Every vault book goes to its home; "
            "of several copies of a title the best stays; identical copies and files that are not books go to the trash.",
            "The trash is a hidden folder on the device, so the reader stops listing what went there and undo can bring it back. "
            "Empty the trash, the last row of Tidy the device, is the one action that cannot be undone.",
        ),
        (
            ("tidy ↩", "what tidying would do, nothing moved yet"),
            ("delany +vault ⌘⇧↩ fix ↩", "Fix places and names, for the Delany in the vault"),
            ("+nook +library ⌘⇧↩ rem ↩", "Remove: the nook copies of books the library holds"),
        ),
    ),
    Topic(
        "Covers",
        "Cover… in a book's menu offers covers from Open Library, Wikipedia and your folder · for a whole search it fills in missing ones",
        (
            "Cover… lists the covers of the book's editions in Open Library, those in the book's own language first, each "
            "with its publisher, year and language. Then the pictures of the Wikipedia pages that title finds, "
            "the Ukrainian and Russian ones too for a Cyrillic title, and the newest pictures of the folder set as "
            "Your cover pictures. A Wikipedia picture may be a film poster: its row says which page it is from.",
            "Each row shows its picture and size, and ↩ puts it into the epub or fb2 on the reader in place of the cover it had. "
            "A pdf, djvu or mobi is not rewritten: its picture goes beside it as cover.jpg in the book's sidecar, "
            "where KOReader takes it for the cover. Undo puts everything back as it was.",
            "For every book of a search, Find covers for those without a good one looks only at books with no cover or a poor one: "
            "smaller than 300 pixels on its long side, or not book-shaped. It takes a picture only when Open Library's title "
            "and author agree with the book's, and leaves the rest to you. A pdf shows its first page, which cannot be judged, "
            "so pdfs are left to Cover….",
            "KOReader remembers covers it has shown: long-press the book in its file browser and refresh the cached book "
            "information to see the new one.",
        ),
        (
            ("dhalgren ↩ cov ↩", "the covers on offer, when Dhalgren is on the device"),
            ("+nook ⌘⇧↩ cov ↩", "Find covers for the nook books that lack a good one"),
        ),
    ),
    Topic(
        "Dictionary",
        "a nook book gets a who-is-who dictionary in KOReader, made from its own text · Dictionary… in the menu chooses its sources",
        (
            "When a book goes to the nook, kobold looks its people up on Wikidata and keeps the ones its text names. "
            "Long-press a name in KOReader and it says who that is, by kinship to the narrator when there is one. "
            "Make a dictionary for each nook book in the workflow's configuration turns this off.",
            "Dictionary… lists what the dictionary can be made from: each Wikidata work of the book's title, the author's own "
            "switched on; the Wikipedia article of each, which explains the people, places and things it links to; "
            "a fan wiki of the book's world, switched off because its first sentences may give the plot away; "
            "and each file of the Companion glossaries folder whose name starts with the book's title, "
            "a glossary or a StarDict dictionary you downloaded.",
            "↩ switches a source on or off, and the first row, Make the dictionary, makes it from those that are on. "
            "The choice is kept for the book, and after a build each source says how many entries it gave.",
            "The dictionary is kept in the book's sidecar and travels with it. The firstmention plugin in KOReader puts it to use, "
            "and the side pane says when it has.",
            "With Let the chat model guess names on, a chat model is asked which person an unexplained name means. "
            "It is off unless you turn it on: the guesses are marked as such and are often wrong.",
        ),
        (
            ("+nook ↩ dict ↩", "the sources for the first nook book's dictionary"),
            ("+nook ⌘⇧↩ dict ↩", "Make their dictionaries, for every nook book"),
        ),
    ),
    Topic(
        "More like it",
        "⌃↩ on a book lists the books that read most like it · like starts from the book KOReader opened last",
        (
            "⌃↩ on a book, or More like it in its menu, lists the books that read most like it, each with how close it is. "
            "↩ on one opens its menu, as in a search.",
            "Closeness goes by authors, series, genre, decade and shared words of the title, the description and the opening text. "
            "It is a likeness of words, not of meaning, and it needs no model.",
            "Type like or similar for More like the last book: the same list for the book KOReader opened last, or else the newest.",
        ),
        (
            ("dhalgren ⌃↩", "the neighbours of Dhalgren"),
            ("like ↩", "More like the last book"),
        ),
    ),
    Topic(
        "Series in the nook",
        "two books of a series share a folder there · Series to the nook brings the rest · Finish offers the next one",
        (
            "A book of a series comes to the nook like any other. When a second book of the series comes, the two share a folder "
            "named after the series, as they do in the vault, and the first one moves into it with its reading progress. "
            "Undo takes the folder apart again.",
            "Series to the nook, in the menu of any book of a series, brings every book of it that is not in the nook yet "
            "and can be reached. The entry says how many would come.",
            "Finish on a book of a series opens the menu of the next one by its number, when that book is not in the nook: "
            "↩ brings it, ← declines and returns to the search.",
            "A folder you made in the nook yourself is left alone. Its books are nook books, nothing moves them out, "
            "and a series joins the folder one of its books already lies in. A series folder goes when its last book is finished.",
        ),
        (
            ("towers ↩ ser ↩", "Series to the nook: every book of that series that is not there yet"),
            ("+nook ↩ fin ↩ ↩", "Finish, and ↩ in the menu that opens brings the next of its series"),
        ),
    ),
    Topic(
        "Stars",
        "Rate… in the menu of a book you have read, and after Finish: one to five stars, kept by kobold and copied to the reader",
        (
            "A book that was read can be given stars: one filed with Finish, one the reader calls finished, or one that has stars "
            "already. Rate… in its menu opens five rows, the best first; ↩ gives the book those stars, a digit typed picks the row, "
            "and No rating takes them away. Undo takes a rating back.",
            "Finish in a book's menu asks at once: the stars open with Not now on top, so ↩ again leaves the book unrated and "
            "Finish is still two keys. After the stars the next book of a series is offered, as it was after Finish. The setting "
            "Ask for stars on finish turns the question off.",
            "The stars are kobold's own and stand in the row of the book. Where the reader has opened the book they are also "
            "written beside it, so KOReader's book status page shows them; a book the reader never opened gets no file. Stars "
            "given on the reader are shown in the picker, the gallery and the atlas until kobold has its own, which then count.",
        ),
        (
            ("Rate…", "the stars for a book that was read"),
            ("+vault dune → rat ↩ 4 ↩", "four stars for a filed book"),
            ("Not now", "after Finish: leave the book without stars"),
        ),
    ),
    Topic(
        "Reading lists",
        "To a list… in a book's menu: a folder in the nook for the books that belong together, with / for a sublist",
        (
            "The nook can hold reading lists: Tarzan and superheroes beside Unreliable narrator books. A list is a folder in the "
            "nook and a sublist a folder inside it, so the reader shows the same lists as folders. A book is on one list at a time, "
            "and only you put it there: nothing is listed by itself.",
            "To a list… in a book's menu opens the lists there are. ↩ on one puts the book on it; typing a name that is no list yet "
            "offers New list, and a / in the name makes a sublist, as in Heroes / Comics. A book of the nook moves to the list with "
            "its reading progress; a book of the vault or the library comes to the nook straight onto it. Off the list, the first "
            "row for a listed book, lays it loose in the nook again. To one list… under ⌘⇧↩ does it for every book found.",
            "A row says list: and the name after the place. Two books of a series share their folder inside the list, and the "
            "next one brought with To the nook joins them there. Finish files a listed book in the vault like any other. A list "
            "goes when its last book leaves it, and Undo puts every book back where it was.",
        ),
        (
            ("To a list…", "pick a list for the book, or type the name of a new one"),
            ("Heroes / Comics", "a / in the name makes a sublist"),
            ("Off the list", "the book lies loose in the nook again"),
            ("To one list…", "under ⌘⇧↩: one list for every book found"),
        ),
    ),
    Topic(
        "Undoing",
        "every batch is one entry in the journal, and undo reverses the last one · only Empty the trash cannot be taken back",
        (
            "Whatever moves, copies or writes files is one batch in the journal, whether it took one book or every book found. "
            "Type undo and the first row names the last batch; ↩ reverses it.",
            "Undoing To the nook deletes the copy, and the library still has the book. A book that was moved goes back, "
            "with its KOReader sidecar. A genre, a stamp and a cover are taken back the same way.",
            "What went to the trash comes back from it. Empty the trash is the one action that cannot be undone.",
        ),
        (
            ("undo ↩", "reverses the last batch"),
            ("und", "the row that names the last batch, nothing undone yet"),
        ),
    ),
    Topic(
        "The index",
        "the list is the device as the last update found it · an update runs in the background, by itself when the index is old",
        (
            "Typing never reads the device, so the list answers at once even when the card is asleep. "
            "Between updates the rows say what the last update found; ↩ on a book reads the device as it is.",
            "Type update, refresh or index and ↩ Update the index to read every place again. It runs in the background: "
            "a thin bar under the field fills, with N of M checked beside it. "
            "A search typed when the index is more than ten minutes old starts an update by itself.",
            "A book removed on the reader stays in the list until the next update. ↩ on it finds the file gone, and its menu "
            "starts with To the nook, which brings it again from the library or the vault, or with Update the index "
            "when there is no other copy.",
            "Reading progress, new genre folders and suggested genres are all read at an update.",
        ),
        (
            ("upd ↩", "reads every place again, in the background"),
            ("+nook", "the nook as the last update found it"),
        ),
    ),
    Topic(
        "Inside the stats",
        "counts per place, and bars for what you are reading, books finished per month, genres and formats · type there to count a search",
        (
            "Type stats or statistics and ↩ Stats. The rows count the books in each place and say when each was last updated; "
            "the side pane draws the bars.",
            "Move to nook, vault or library and the bars narrow to that place. ⇥ on one of them types its filter.",
            "Type words or filters there and the list becomes the books found, while the bars count every one of them, "
            "not only the 40 listed. ↩ and ⌘⇧↩ work on them as in a search.",
        ),
        (
            ("sts ↩", "the stats, with bars in the side pane"),
            ("sts ↩ +vault delany", "the Delany in the vault, counted by genre and format"),
        ),
    ),
    Topic(
        "Spellings · Names · Models",
        "one spelling per writer and per genre · with a chat model server set, its unsure titles and authors, and which model answers",
        (
            "Type spellings, standard or std for Spellings: writers and genres spelled in ways that look like one. "
            "An update merges the safe ones by itself, such as case, word order and accents, and lists the rest here. "
            "↩ makes the offered spelling the standard, ⌘↩ picks another or keeps them apart, and Accept N takes them all.",
            "A writer spelled in two scripts is offered as a link: either name then finds every edition, and each book keeps its own.",
            "Names and Models are there once Chat model server is set in the workflow's configuration. "
            "Type name or names for the titles and authors the model is unsure of; ↩ accepts one. "
            "Type model or models for what the server serves; ↩ uses that model.",
            "Everything else works without a model, and the model never moves a file.",
        ),
        (
            ("spell ↩", "spellings of one writer or genre that look alike"),
            ("names ↩", "the model's unsure titles and authors"),
            ("models ↩", "what the chat model server serves"),
        ),
    ),
    Topic(
        "⌘↩ genre · ⌘⌥↩ reveal · ⌃↩ more like it",
        "straight to it, past the menu · ⌘Y Quick Look · ⌥⌘C copy the path",
        (
            "These keys act on the selected book without opening its menu, and inside a book's menu on that book. "
            "⌘↩ opens the genre picker, ⌘⌥↩ shows the file in Finder, ⌃↩ lists the books that read most like it.",
            "⌘Y shows the file in Quick Look and ⌥⌘C copies its path. The side pane names the keys the selected row answers.",
        ),
        (
            ("+untagged ⌘↩", "the genre picker for the first book without a genre"),
            ("dhalgren ⌃↩", "the neighbours of Dhalgren"),
            ("dhalgren ⌘Y", "a look inside without opening it"),
        ),
    ),
    Topic(
        "⇥ on a row",
        "puts it in the field: a book becomes a search for its title, an action opens, a place in the stats becomes its filter",
        (
            "⇥ takes the selected row into the field, and ⌃I does the same. A book becomes a search for its title, "
            "with the +filters already typed kept, which is a quick way to see its other copies and editions.",
            "On an action that opens a list ⇥ opens it, as ↩ does. In the stats, ⇥ on nook, vault or library types its filter. "
            "On any other row, and in a menu, it does nothing.",
        ),
        (
            ("delany ⇥", "the field becomes the title of the first Delany"),
            ("sta ⇥", "opens the stats"),
        ),
    ),
    Topic(
        "↑ ↓ · → ← · ⎋",
        "move through the list, ⌘↑ ⌘↓ jump to its ends · → is ↩ · ← ⌃[ ⌘. go one step back · ⎋ closes the window",
        (
            "↑ ↓ move through the list, and ⌘↑ ⌘↓ jump to its first and last row.",
            "→ enters like ↩: it opens the selected row's menu, and in a menu does the selected entry. "
            "← goes one step back, and ⌃[ and ⌘. do the same. The two arrows do not move the caret in the field; "
            "with ⌥ or ⌘ held they still do.",
            "One step back leads from a menu, a picker, a list, the help or an article to where it was opened, "
            "with the field as it was, and from what a menu entry opened to that menu. "
            "In the search ← does nothing, and ⌃[ and ⌘. close the window.",
            "⎋ closes the window from anywhere, and so does ⌘W.",
        ),
        (
            ("help ↩ ←", "the help, and back to an empty search"),
            ("dhalgren ↩ gen ↩ ←", "the genre picker, and back in the menu of Dhalgren"),
            ("⌘↓", "the last row of the list"),
        ),
    ),
    Topic(
        "update, undo, stats, tidy, spellings, names, models, like, random",
        "what needs no book: type one, even roughly, and it is the first row",
        (
            "These need no book. Type the name, even roughly (upd, sts, spell), and it is the first row, above the books the word finds. "
            "↩ runs it or opens its list. With a second word or a filter in the field it is an ordinary search again.",
            "Update the index and Undo run at once. Stats, Tidy the device, Spellings, Names, Models and More like the last book "
            "open a list; typing there narrows it, and ← goes back.",
            "Type random or rnd for Random books: ten to stumble upon.",
            "Each of them is also a row of this help, under the lines.",
        ),
        (
            ("upd ↩", "reads every place again, in the background"),
            ("sts ↩", "the stats, with bars in the side pane"),
            ("rnd ↩", "ten random books"),
        ),
    ),
    Topic(
        "Cover gallery",
        "type gallery or covers and ↩: every cover on one page in the browser",
        (
            "Cover gallery writes one page with the cover of every book kobold knows and opens it in the browser. "
            "On top are the books read most recently, then the ones given five stars on the reader, in the order they were read, "
            "then the whole library as a shelf has it: by the writer's surname, then by title.",
            "A read book has a ✓: one filed with Finish, or one KOReader calls complete. A nook book has …. A red dot says that "
            "there is a review: the stars and the note written on KOReader's book status page, shown when the pointer is over the cover, "
            "with the author, year and genre and links to the book at Open Library and Goodreads. A book without a cover gets a drawn one.",
            "The field on top filters the library by any word of a title, author, year or genre. The page is made anew each time "
            "and lies with its covers in the gallery folder of the workflow's data folder; reviews are read from the reader, "
            "so connect it first.",
        ),
        (
            ("gallery ↩", "make the page and open it in the browser"),
            ("covers ↩", "the same"),
        ),
    ),
    Topic(
        "Atlas",
        "type atlas or map and ↩: every book as a point of light on one map in the browser, alike books together",
        (
            "Atlas draws the whole library as a night sky and opens it in the browser. Every book is a point of light, and books that "
            "are alike lie together: the page places them by the same likeness More like it goes by, so a writer's books, a series "
            "or a subject gather into a clump with nothing marked by hand. A clump of one writer carries the surname, a mixed one "
            "the genre most of it shares; a book many others lean on shines larger.",
            "Drag to move and scroll to zoom; titles appear once few enough books are in sight. The pointer over a light shows the "
            "cover, author, year and genre and draws lines to the book's kin; a click keeps that book until a click elsewhere. "
            "Find a book dims everything that does not match. Genre, Age and Read colour the lights by genre, by the year "
            "written, or by read and being read.",
            "The height menu lifts the books off the map: each rises as high as its place among the others by the year written, the "
            "date it came, the size of its file, how far it is read, its stars, when it was last open or its number in its series, "
            "and the map tilts to show it. A post at the corner is marked with the values at its heights, and a book that does not "
            "say stays on the ground. Lifted, drag turns the map and ⇧-drag moves it; flat lays it down again. Place colours the "
            "lights by where the book is: nook, vault, or the library alone.",
            "The menu beside it lights some books and dims the rest: the ones whose kin agree on a genre that is not theirs, twins "
            "that are likely one work twice, the books read with a line through them in order, or the clumps where nothing was "
            "read. A click on a clump's name picks the clump, and ⌥ with a drag picks the lit books in a box. Open in kobold then "
            "opens this window on the lit books as the search +picked, where ⌘⇧↩ does one thing to them all.",
            "A kept book can go to the middle, with Around it or a double click: every other book lies as far out as it is unlike "
            "that one. Back to the map puts them back.",
            "▶ plays the library growing: the books come out in the order they were written, or in the order they came to the "
            "library. Gallery and Atlas are two pages of one folder and each leads to the other; both are made anew by either "
            "action. A book the index has no vector for yet is counted on top and left out: update the index.",
        ),
        (
            ("atlas ↩", "draw the map and open it in the browser"),
            ("map ↩", "the same"),
        ),
    ),
    Topic(
        "Demo library",
        "type demo or showcase and ↩: classics on a made-up reader that show every feature, with yours untouched",
        (
            "Demo library swaps your books for 25 classics on a made-up reader, so that everything kobold does "
            "can be tried or shown without a file of yours being read or moved. ↩ on the row again and your own books are back, "
            "as you left them.",
            "There is something for every feature: books being read, one of them finished and waiting for Finish, "
            "one with a suggested genre and one that needs a genre; library books the reader lacks; a series; "
            "a writer spelled four ways and one in two scripts for Spellings; a misfiled book, a weaker copy and junk for "
            "Tidy the device; a download filed into the library and one that waits without a name; and a batch to Undo.",
            "They are real books without their text: each has its title, author, year and subjects, a line about it and, for most, "
            "the cover of its Standard Ebooks edition. One has no cover, for the cover search to find. They live in the workflow's "
            "data folder with an index of their own, and are made anew each time, so whatever you do to them is gone when you go back.",
            "While the demo is on, the footer says demo library on its right.",
            "⌘L writes a caption, as Large Type does in Alfred: a sheet opens with a line to type, in large letters, what you are "
            "about to show. ↩ puts it in a band under the list, where it stays while you work and when the window is opened again; "
            "⌘L and an empty line takes it off, and so does leaving the demo. Outside the demo ⌘L only says where captions live.",
        ),
        (
            ("demo ↩", "into the demo library, or back to your own"),
            ("⌘L", "in the demo: write a caption for what you are showing, in large letters under the list"),
            ("wells +library -vault -nook", "in the demo: the Wells the reader lacks"),
            ("tidy ↩", "in the demo: five steps to try Apply and Undo on"),
        ),
    ),
    Topic(
        "help or ?",
        "this list: type to narrow it · ↩ on a line opens its article, with examples · "
        "? word in the search brings the lines on that word · with a chat model, ask it a question",
        (
            "Type help, keys or ? and ↩ Help. Every line here that is not an action has an article: "
            "a few paragraphs in the side pane and examples as rows. ↩ on the line opens it, and ← goes back to the same lines.",
            "Typing narrows the help to the lines that hold every word. Typing over an article searches the help again.",
            "In the search, ? and a word puts the help lines on that word above the books.",
            "With a chat model set, whatever you type here, or after ? in the search, can be put to it as a question: "
            "the row Ask the model: … comes after the lines that match. ↩ on it has the model pick the help lines that bear "
            "on the question and answer from their articles alone. The answer is in the side pane and the lines it used are the rows, "
            "so ↩ on one reads it in full and ← goes back to the answer.",
            "The model is only asked on ↩, never while you type, and the window waits for it. "
            "The answer is the model's reading of the help and may be wrong; the lines are there to check it.",
        ),
        (
            ("? ↩", "the help"),
            ("? genre", "the help lines that mention a genre, above the list"),
            ("help ↩ nook", "the help narrowed to the lines about the nook"),
            ("? how do I get a book onto the reader ↩", "Ask the model: the answer, and the help lines it came from"),
        ),
    ),
)


def line(number: int, topic: Topic) -> Head:
    return Head(f"{HELP}:{number}", topic.title, topic.note, verb=READ)


def lines() -> tuple:
    return tuple(line(number, topic) for number, topic in enumerate(TOPICS))


def explains(row: Head, words: list) -> bool:
    text = f"{row.title} {row.subtitle}".lower()
    return all(word in text for word in words)


def narrowed(rows: tuple, typed: str) -> tuple:
    words = typed.lower().split()
    return tuple(row for row in rows if explains(row, words))


def everything(ctx=None) -> tuple:
    return lines() + actions.every_row(ctx)


def rows(ctx=None, typed: str = "") -> tuple:
    return narrowed(everything(ctx), typed) or (NO_HELP,)


def asked_about(typed: str) -> str:
    first, _, rest = typed.strip().partition(" ")
    return rest.strip() if first.lower() in ASKING else ""


def about(typed: str, ctx=None) -> tuple:
    term = asked_about(typed)
    return narrowed(everything(ctx), term) if term else ()


def number_of(row: Head) -> int:
    return int(row.name.split(":")[1])


def topic_at(number: str) -> Topic | None:
    return TOPICS[int(number)] if number.isdigit() and int(number) < len(TOPICS) else None


def example_rows(topic: Topic | None) -> tuple:
    if topic is None:
        return (NO_HELP,)
    return tuple(Head(f"{EXAMPLE}:{number}", typed, does) for number, (typed, does) in enumerate(topic.examples))


def label(ident: str, text: str, colour: str, font: dict) -> dict:
    return {"id": ident, "type": "label", "text": text, "colour": colour, "font": font, "linebreak": "wordwrap", "constraints": ACROSS}


def panel(topic: Topic | None) -> list:
    if topic is None:
        return []
    paragraphs = [label(f"he_p{number}", text, "labelColor", {"size": 12}) for number, text in enumerate(topic.article)]
    return [
        label("he_title", topic.title, "labelColor", {"size": 15, "weight": "semibold"}),
        label("he_note", topic.note, "secondaryLabelColor", {"size": 11}),
        *paragraphs,
        label("he_hint", EXAMPLES_HINT, "controlAccentColor", {"size": 11}),
    ]
