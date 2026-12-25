# kobold

*kobo + alfred.* A small creature that hoards ebooks in your directories in properly arranged gleamy stacks.

## The problem

Imagine you have a big library of ebooks, which in the real world means a folder with unstructured subfolders like `New folder` and `To read 2027`. Lots of `epubs`, `fb2`, `pdfs` inside. Every time you want to read a book you have to find it first, and you don't want to waste time, so you go and download it again, optionally pushing it into the same heap. Sometimes you decide to make it neat and structured, move files around for a couple of hours, understand how hard it is to categorize real stuff, and then leave it as is until next time. No problem, I was there.

## The idea

You do not sort the library. You keep three places and let the tool move books between them:

- the **library** — the one folder your books are kept in. Kobold reads it, and files into it what arrives in the folders you let feed it, Downloads say.
- the **vault** — the folder tree on your e-reader (or the folder that syncs with it): `genre / Author, Name / Series / Author - Title (Year).epub`. Kobold keeps it tidy.
- the **nook** — one folder on the e-reader with the handful of books you are reading right now. Nobody reads more than a few books at once; the nook is where they wait. Two books of one series share a folder there.

Everything else is search. Type `kb` in Alfred, see the books you opened and added last across all three places with their covers; press ↩ on one, pick **To the nook** from its menu, and it comes to the nook — copied from the library, or moved out of the vault. Read it. Then ↩ on it again, **Finish**, and it is filed into the vault under its genre and author.

## Cover gallery

Type `gallery` and ↩ **Cover gallery**: kobold writes one page with the cover of every book it knows and opens it in the browser.

- **Recently read**, newest first: the books filed with **Finish** and the ones KOReader calls complete.
- **Five stars, in the order I read them**: the books given five stars on KOReader's book status page.
- **Library**: every book once, as a shelf has it, by the writer's surname and then by title. The field on top filters it by any word of a title, author, year or genre.

A read book has a ✓ and a nook book a …. A red dot says there is a review, the stars and the note from the reader's book status page; it shows when the pointer is over the cover, with the author, year and genre and links that search Open Library and Goodreads for the book. A book without a cover gets a drawn one with its title and author.

The page is made anew each time, as `gallery/index.html` in the workflow's data folder with the covers beside it in `gallery/covers/`, so the folder can be copied or published as it is. Covers are the ones kobold already shows in its rows, at their own size. Reviews and KOReader's "complete" are read from the reader, so connect it first; without it the page still shows what **Finish** filed.

## Atlas

Type `atlas` and ↩ **Atlas**: the whole library as a night sky in the browser. Every book is a point of light, and books that are alike lie together, placed by the same likeness **More like it** goes by. A writer's books, a series or a subject gather into a clump without anything being marked by hand.

- A clump of one writer carries the surname, a mixed one the genre most of it shares. A book many others lean on shines larger.
- Drag to move, scroll to zoom; titles appear once few enough books are in sight.
- The pointer over a light shows the cover, author, year and genre and draws lines to the book's kin. A click keeps that book until a click elsewhere.
- **Find a book** dims everything that does not match.
- **Genre**, **Age**, **Read** and **Place** colour the lights by genre, by the year written, by read and being read, or by where the book is: nook, vault, or the library alone.
- The height menu lifts the books off the map: each rises as high as its place among the others by the year written, the date it came, the size of its file, how far it is read, its stars, when it was last open, or its number in its series, and the map tilts to show it. A post at the corner is marked with the values at its heights; a book that does not say stays on the ground. Lifted, drag turns the map and ⇧-drag moves it; **flat** lays it down again.
- The menu beside it lights some of the books and dims the rest. **odd genre among its kin**: books whose kin agree on a genre that is not theirs, a misfiled book or one with no genre yet; the card names the genre. **twins**: books that are likely one work twice, joined by a line: their text is nearly the same, or they are near each other with one writer and one title. **read, in order**: the books read, with a line from the first finished to the last, brighter towards the end. **unopened ground**: the clumps where nothing was read or is being read.
- A click on a clump's name picks the clump; ⌥ and a drag picks the lit books in a box. Whenever not every book is lit, a bar counts the lit ones, and **Open in kobold** opens the window on them as the search `+picked`, where ⌘⇧↩ does one thing to them all: put them on a list, bring them to the nook, give them a genre.
- A book that is kept can go to the middle: **Around it**, or a double click. Every other book then lies as far out as it is unlike that one, in the direction it lies on the map, with rings at even steps and the last where books have nothing in common with it. **Back to the map** puts them back.
- **▶** plays the library growing, in the order the books were written or the order they came to the library.

The atlas is `gallery/atlas.html`, beside the gallery's `index.html`: each page leads to the other, and either action writes both. The map is laid out in the browser when the page opens, about a second for a thousand books and a few for five thousand, and the same library always draws the same map. A book the index has no vector for yet is counted on top and left out until the next update.

A writer spelled several ways is several writers to the likeness, so *The Time Machine* by "Herbert George Wells" lies apart from the other Wells in the demo until **Spellings** makes them one.

## Demo

<a href="demos/00-overview.mp4"><img src="demos/00-overview.png" width="450" alt="kobold's window after tidying the device"></a><br>
<sub>▶ the whole loop: what the reader lacks goes to the nook, a finished book into the vault, the device tidied</sub>

Seven more short videos sit beside the sections they belong to: a still of the window, and a click plays it. They were filmed in the [demo library](#demo-library) by `make video`, which plays the scenarios in `demos/` against the real Alfred.

```
kb delany epub            →  Dhalgren   vault · Samuel R. Delany · 1975 · EPUB 1.2 MB   ↩ opens its menu
kb heinlein +library -vault -nook
                          →  every Heinlein the library has that the device lacks · ⌘⇧↩ · To the nook · N copies them
kb +nook                  →  the books you are reading · ↩ · Open
kb +nook ⌘⇧↩              →  Finish · 3 files every nook book with a genre and an author into the vault
kb +untagged              →  books without a genre · ⌘↩ on one opens the genre picker · ⌘⇧↩ gives them all one
kb pohl ⌘⇧↩               →  Genre for all N… picks one genre for every Pohl
kb tidy ↩                 →  Apply N · every vault book to its genre/author home, weaker formats and junk to the trash
kb spellings ↩            →  Delany, Samuel R. ← S. R. Delany · one spelling per writer and per genre
```

## Install (three minutes)

1. Grab `Kobold.alfredworkflow` from [Releases](https://github.com/vlnn/kobold/releases) (every push to `main` publishes a `latest` build, and a numbered one when the version in `pyproject.toml` is new) and double-click it. It needs Alfred 6 with the Powerpack: `kb` opens a window inside Alfred.
2. In the workflow's configuration set **Device root** to the folder that is, or syncs with, your e-reader, e.g. `~/Books/kobo` (a Syncthing folder) or `/Volumes/Transcend/kobo` (the card itself). Set **Library folder** to the one folder your books are kept in, `~/Books` say. If books arrive somewhere else, name those folders in **Folders that feed the library**, `~/Downloads`, paths separated by `:`; [one library folder](#one-library-folder) says what happens to them.
3. Type `kb update` and press ↩ on **Update the index**, the first row. The index is built in the background; `kb` shows *Updating the index… · N of M checked* until it is done. From then on the index refreshes itself: a `kb` typed more than ten minutes after the last update starts another in the background, so books that arrived since show up on their own.

Nothing to install: the workflow bundles `kobold` and [hoard](https://github.com/vlnn/hoard), the library it is built on, and runs on macOS's own `/usr/bin/python3` (3.9+), no dependencies.

If your device root is on a removable volume and `kb` says *Not reachable* while it is mounted, give Alfred access to **Removable Volumes** (System Settings → Privacy & Security → Files and Folders), then `kb update` again.

Typing never reads the device. A card that has gone to sleep takes seconds to answer, so between updates `kb` lists the device as the last update found it, and that update, running in the background, is what wakes the card. Pressing ↩ on a book reads the device as it is.

## The window

`kb` opens kobold's own window inside Alfred, and it stays open while you work: the search field on top, the list under it, the selected book on the right.

- **The field only searches.** No word is a command: `kb nook` looks for books called *nook*. What you do with the books you found is in a menu, on ↩.
- **A row** has the cover in a frame coloured by place — green for the nook, orange for the vault, blue for the library — the place on the right, and under it a bar of how far KOReader got in a nook book.
- **The side pane** shows the selected book: cover, title, author, genre, a `library → nook → vault` strip lit where the book is, a ring of reading progress, and every key that row answers with what it does: `↩ menu · To the nook`, `⌘⇧↩ menu for every book found`, `⌘↩ Pick a genre`, `⌃↩ More like this`, `⇥ into the field`. Beside a menu entry it says what ↩ does and that ← goes back. In the menu for every book found the pane is a mosaic of their covers, nine at most, with their count.
- **The header** counts the books in each place, and the books without a genre. Click a counter to narrow the search to it; a counter in use reads `+nook 5`. While the index updates, a thin bar under the search field fills, with *N of M checked* beside it.
- **The footer** says on its left what the last action did, where Alfred's notification used to. On its right it says whose actions a menu lists, and after a search that found more than the 40 rows shown, how many there are.
- **A follow-up stays in the window.** *To the nook* on a library book copies it and shows the genre picker in place; pick a genre, or press ←, and you are back in the search you came from.
- **A book removed on the reader comes back.** The list still shows it in the nook until the next update; ↩ on it finds the file gone, and its menu starts with **To the nook**, which copies it again from the library or the vault. For a book with no other copy the menu starts with **Update the index**.

**A bare `kb` is home**, 24 rows at most, each book once, each row saying why it is there.

- **What you are reading comes first**: the nook books KOReader has opened, the one you read last on top, then the furthest along. One it marked finished leads them all, and its menu starts with **Finish**. An abandoned one is shown and left to you.
- **Then one timeline, newest first**: `opened 2 h ago`, `added 3 d ago`. Opened means what the last update found on the device — when KOReader last wrote each nook book's sidecar, and its history where kobold can reach it — and the books you open from the window, which count at once. Added means when the update that first saw the book ran; for the books of the very first index, and for updates made before 0.13, it is the file's date.

The list searches when you pause typing. → and a double-click act as ↩ does.

`kbc` is the old list in Alfred's own results, kept for the day the window misbehaves. It still takes a command as its first word: `kbc nook`, `done`, `lib`, `remove`, `fix`, `stamp`, `tag`, `retag`, `name`, `std`, `like`, `rnd`, `stats`, `undo`, `update`, `model`.

## Search

<a href="demos/01-home-and-search.mp4"><img src="demos/01-home-and-search.png" width="450" alt="kobold's window listing the copies of Dracula as one row"></a><br>
<sub>▶ home, a search by words, filters by place</sub>

Every word you type must match, by prefix, the title, the authors, the series, the year, the format or a genre you set. Case and diacritics are ignored.

```
kb dhalgren              one book
kb delany                everything by Delany
kb delany epub           …only the epubs
kb delany 1975           author + year
kb                       home: what you are reading, then opened and added, newest first
```

A word that starts with `+` or `-` is a filter, anywhere among the others:

| Filter | Keeps |
| --- | --- |
| `+nook` `+vault` `+library` | books that are in that place |
| `-nook` `-vault` `-library` | books that are not |
| `+untagged` | books without a genre you set |
| `+picked` | the books last sent from the atlas with **Open in kobold** |
| `-untagged` | books with one |

```
kb +nook                          what you are reading
kb delany +library                the Delany the library holds
kb heinlein +library -vault -nook the Heinlein the device lacks
kb +nook +untagged                nook books that cannot be finished yet
```

A filter may be cut short while it names only one (`+lib`, `+u`), and a click on a header counter types or removes it for you.

A book that exists in several places is one row, shown at its nearest place: nook, then vault, then library. The subtitle starts with the book's genre, the one you set or else the one its vault folder gives it, then says where it is and where else it is: `fiction/sci-fi · vault +library · Samuel R. Delany · 1975 · EPUB 1.2 MB`. A nook book also says how far KOReader got, `nook · 73%` with a bar under it, or `finished` or `abandoned` once you closed it that way; the progress is the one the last update saw. The icon is the cover embedded in an epub or fb2. Lists show the first 40 matches, so add a word if what you want isn't there.

## The menu

<a href="demos/03-what-the-reader-lacks.mp4"><img src="demos/03-what-the-reader-lacks.png" width="450" alt="kobold's window listing the nook books that still wait for a genre"></a><br>
<sub>▶ one action for every book a search found</sub>

↩ on a book lists what can be done with it, in the window's own list as Alfred lists actions: the usual thing first and selected, so ↩ ↩ does it; ↑ ↓ and ↩ pick another, typing narrows the entries, ← goes back. ⌘⇧↩ lists the same for **every book the search found**, not only the 40 shown; so does **Every book found…**, the last entry of a book's own menu. An entry is there only when it fits.

| Entry | ↩ one book | ⌘⇧↩ all found |
| --- | --- | --- |
| **Open** | opens it | — |
| **To the nook** | copies it from the library, or moves it out of the vault | every book that is not in the nook |
| **Finish** | files a nook book into the vault, or asks its genre first; for a book of a series, the menu of the next one opens | every nook book that has a genre and an author |
| **Series to the nook** | every book of its series that is not in the nook yet | — |
| **To a list…** | the lists of the nook: ↩ puts the book on one, a typed name makes a new one | **To one list…**: one list for every book found |
| **Genre…** | the genre picker | **Tag all N without a genre…**, **Genre for all N…**, **Accept N suggested genres** |
| **Fix** | moves a vault book to its home under its canonical name | the same for every vault book found, copies of a title among them sorted out |
| **Stamp** | writes its genre into the epub or fb2 | every tagged device book |
| **Remove** | a device book the library still holds goes to the trash | every such book |
| **More like it** | its neighbours | — |
| **Reveal in Finder**, **Quick Look**, **Copy its path** | | — |

Each entry of the ⌘⇧↩ menu says what it would take: *To the nook · 12 of the 57 books found*. ⌘⇧↩ needs a search or a filter, so that nothing takes the whole library by accident. One genre for all is set from the words alone, so with a place filter in the search, or `-untagged`, that entry only says why it is not offered.

What an entry only opens (**Genre…**, **Cover…**, **Dictionary…**, **More like it**) steps back to the menu it was opened from; once something is done, the window is back in the search.

These keys skip the menu, and inside a book's menu they act on that book:

| Key | Does |
| --- | --- |
| ⌘↩ | set its genre (opens the genre picker) |
| ⌘⌥↩ | reveal it in Finder |
| ⌃↩ | books like it |
| ⌘Y | Quick Look |
| ⌥⌘C | copy its path |
| ⇥ or ⌃I | put the row in the field: a book becomes a search for its title, with the `+filters` already typed kept; an action row opens as with ↩; in the stats, `nook`, `vault` or `library` becomes its filter |
| → | the same as ↩: the menu of the selected row, and in a menu the selected entry |
| ← | one step back; in the search it does nothing. ← and → do not move the caret in the field; with ⌥ or ⌘ held they still do |
| ⌃[ or ⌘. | one step back: from a menu, a picker, a list or the help to where it was opened, and from what a menu entry opened to that menu; in the search, closes the window |
| ↑ ↓ | move through the list; ⌘↑ ⌘↓ jump to its ends |
| ⎋ or ⌘W | close the window from anywhere |

**Remove** only sets aside books the library still holds, and unfinished downloads; the only copy of a book stays on the device. Nothing is deleted until you say so: the trash is a hidden `.hoard-trash/` folder at the device root, which the Kobo and KOReader never list, and **Empty the trash** under **Tidy the device** is the one action that cannot be undone.

## What needs no book

Type the name of one of these, even roughly (`upd`, `sts`, `spell`), and it is the first row of the search, above the books the word finds. ↩ runs it or opens its list; typing in a list that cannot be narrowed goes back to searching.

| Type | Row | ↩ |
| --- | --- | --- |
| `update`, `refresh` | Update the index | reads every place again, in the background |
| `undo` | Undo *the last batch* | undoes it |
| `stats` | Stats | counts per place and when each was last read; the side pane draws bars for the shelves, what you are reading, books finished per month, genres and formats; move the cursor to `nook`, `vault` or `library` and the bars narrow to that place; type words or `+nook +vault +library +untagged` there and the list becomes the books found, the bars count every one of them, not only the 40 listed, and ↩ and ⌘⇧↩ work on them as in a search |
| `fix`, `tidy`, `trash` | Tidy the device | what tidying would do, one step per row, **Apply N** on top, **Empty the trash** below |
| `std`, `spellings` | Spellings | author and genre spellings that look like one; ↩ makes one the standard, **Accept N** takes them all |
| `name` | Names | the model's unsure titles and authors; ↩ accepts one |
| `model` | Models | what each model server serves; ↩ uses that model |
| `rnd`, `random` | Random books | ten of them |
| `gallery`, `covers` | Cover gallery | writes one page with every cover and opens it in the browser: recently read, five stars, the library |
| `atlas`, `map` | Atlas | draws every book as a point of light on one map in the browser, alike books together |
| `demo`, `showcase` | Demo library | swaps your books for 25 classics on a made-up reader that show every feature; ↩ on it again brings yours back |
| `help`, `?` | Help | the keys and filters, and all of the above as rows; type to narrow them, and ↩ on a line opens its article |

**Help** is a list like the others. Every line that is not an action has an article: ↩ on the line puts a few paragraphs in the side pane and examples of what to type in the list, and ← goes back to the same lines. Typing narrows the help to the lines that hold every word, and typing over an article searches the help again. In the search, `? genre` puts the help lines on that word above the books.

With a chat model set, the help also takes questions: type one in the help, or after `?` in the search, and ↩ on **Ask the model: …**, the row after the lines that match. The model picks the help lines that bear on the question and answers from their articles alone; the answer is in the side pane, the lines it used are the rows, and ↩ on one reads it in full. It is the model's reading of the help and may be wrong, so the lines are there to check it.

## Demo library

Type `demo` and ↩ **Demo library** to try kobold, or show it, without one of your files being read or moved. The window switches to 25 classics on a made-up reader, and the footer says *demo library* until you ↩ the same row again, which brings your own books back as you left them.

There is something for every feature: nook books part read, one finished and waiting for **Finish**, one with a suggested genre and one that needs a genre; library books the reader lacks (`wells +library -vault -nook`); a series; a writer spelled four ways and one in two scripts for **Spellings**; a misfiled book, a weaker copy and junk for **Tidy the device**; a download filed into the library and one that waits without a name; a finished book in the journal, so **Undo** and the stats have something to show.

**⌘L writes a caption**, as Large Type does in Alfred, for a recording or a talk: a sheet opens with one line to type in large letters, and ↩ puts it on a small dark plate under the list. It stays there while you work and when the window is opened again. ⌘L and an empty line takes it off, and so does leaving the demo; outside the demo ⌘L only says that captions belong to it.

They are real books without their text: Verne, Wells, Austen, Doyle, Франко, Шевченко and others, each with its title, author, year and subjects, a line about it and a cover. The English ones carry the subjects and the cover of their [Standard Ebooks](https://standardebooks.org) edition, which are in the public domain; one book has no cover, for **Find covers for those without a good one**. They are made anew each time in the workflow's data folder, with an index of their own, so nothing you do to them outlasts the demo.

## One library folder

The library is one folder. Kobold reads it and copies from it, and a book there is never rewritten.

Books seldom arrive there, though. **Folders that feed the library** names where they do, `~/Downloads` say, and every update, the one you ask for and the one `kb` starts by itself, moves their books into the library before it reads the places:

```
~/Downloads/babel-17.epub   →   ~/Books/Delany, Samuel R/Delany, Samuel R. - Babel-17 (1966).epub
```

- a book goes into its author's folder under its canonical name, the names the vault uses. One that would land on a different book of the same name gets a number;
- a book the library already holds, the same text, goes to the Mac's Trash instead;
- a book without an author waits where it arrived, listed as a library book, until **Names** or the model gives it one;
- unfinished downloads (`.part`), hidden files and files that are not books are left alone. Books are pulled from subfolders too, and a subfolder the pull emptied is removed;
- the library and the device are passed by when they lie inside a feeding folder, and a folder on the device feeds nothing.

What one update pulled is one batch in the journal: **Undo** puts every file back where it arrived, the trashed copies too. Undoing means *no*: those files are then left where they are until they are renamed or moved.

**Keep vault books in the library**, off unless you turn it on, makes the library hold whatever the reader does: every update also copies into the library each vault book it lacks, filed the same way. The vault keeps its files, nook books wait until they are finished, and a book without an author or an unfinished download is not copied. The copies belong to the same batch, so **Undo** takes them out again, and a vault book whose copy was undone is not copied again until its file is renamed or moved. A book new to the vault is copied by the update after the one that first sees it. The first update after you turn this on copies the whole vault, which takes a while from a card.

The pull writes into the library folder, so do not let folders feed a library another program keeps, Calibre's say: Calibre would not know the new files. With **Folders that feed the library** empty and **Keep vault books in the library** off, nothing is ever written into the library.

**Upgrading from 0.20:** **Library folders** used to take several folders. It is **Library folder** now and only the first one named is read; name the others under **Folders that feed the library** if their books should be moved in.

## Walkthrough 1: read a book

<a href="demos/02-read-a-book.mp4"><img src="demos/02-read-a-book.png" width="450" alt="kobold's window showing Pride and Prejudice in the vault"></a><br>
<sub>▶ a library book to the nook, then a finished one into the vault</sub>

```
kb dhalgren              Dhalgren   library · Samuel R. Delany · 1975 · EPUB 1.2 MB
   ↩ ↩                   To the nook: Dhalgren
kb +nook                 Dhalgren   nook +library · Samuel R. Delany · 1975 · EPUB 1.2 MB
```

The copy arrives in the nook under its canonical name, `Delany, Samuel R. - Dhalgren (1975).epub`; the library keeps its file. If the book has no genre yet and kobold is at least 90% sure of one, that genre is set and the footer says which. Otherwise the window shows the genre picker with the suggested genre selected, so ↩ takes it; ← keeps the book untagged for now. Read it on the device. When you are through:

```
kb +nook
   ↩ on Dhalgren · Finish    Finish: Dhalgren
```

and it is in `01_Fiction/02_Sci-Fi/Delany, Samuel R./`. A nook book without a genre reads *needs a genre* (or `fiction/sci-fi?` when kobold has a guess). **Finish** on one sets a genre kobold is at least 90% sure of and files the book; otherwise it opens the picker instead of moving it; ⌘⇧↩ · **Finish · N** on `+nook` files every book that has a genre and an author and hands the one without a genre to the picker, or lists several as `+nook +untagged`. A book without an author stays until **Names** or the model gives it one.

## Walkthrough 2: tidy the vault

<a href="demos/05-tidy-and-undo.mp4"><img src="demos/05-tidy-and-undo.png" width="450" alt="kobold's window listing the steps of the tidy plan"></a><br>
<sub>▶ the tidy plan, applied and undone</sub>

**Fix** in a book's menu moves that book to its home; ⌘⇧↩ · **Fix places and names** does it for the books a search found. For the whole device type `tidy` and ↩ **Tidy the device**: it lists what tidying would do, one row per step with its reason — `Delany, Samuel R - Dhalgren (1975).epub · relocate + rename · from dhalgren.epub` — under **Apply N**. ↩ on that row runs them all; ↩ on one row runs that step alone; words typed there narrow the list to matching books. The steps:

- every vault book with a genre and an author moves to its home, `genre / Author / Series / canonical name`. The nook is never touched: books there are being read. A card does not tell `ANDERSON, POUL` from `Anderson, Poul`, so two such spellings are one folder: it takes the spelling most of its books ask for, and a single book fixed or finished alone joins the folder as it stands;
- of several copies of a title the best stays (the nook copy, then complete, in a genre folder, epub > fb2 > mobi > azw3 > azw > pdf > djvu, newest, largest) and the rest go to `_dups/` inside the trash, mirroring their path;
- identical copies and files that are not books (`FSCK*`, `.zip`, `.txt`, empty folders) go to the trash, mirroring their path. Junk is only swept from **Tidy the device**, never from a book's menu. An empty genre folder is not junk: it stays when its last book goes to the nook, so **Finish** files the book back into `01_Fiction/03_Mystery` and not into a new `01_Fiction/mystery`, and one you made by hand waits for its first book. It goes when its last book is filed elsewhere or removed.

The trash is `.hoard-trash/` at the device root: hidden, so the Kobo and KOReader stop listing what went there at once, and still on the card, so **Undo** brings it back. When nothing is left to fix, **Tidy the device** shows **Empty the trash** with what it holds; that is the only step that cannot be undone. In Finder, ⌘⇧. shows hidden folders if you would rather look first. `uv run python -m hoard kobold plan` prints the steps from a terminal without moving anything.

"Identical" and "already on the device" mean the same text: for epubs the fingerprint is a hash of the book's text files only, so two copies with different covers or metadata still count as one book. Other formats are hashed whole.

Every batch, from a fix, a finish, an import, a removal or a genre, is one entry in the journal, and **Undo** (type `undo`) reverses the most recent one; undoing an import deletes the copy, the library still has the book. When a move finds a byte-identical file already at the destination, the redundant source is removed instead of moved; undo restores it from the kept copy. Folders left empty are pruned, and case-only and accent-only renames happen in place.

## Walkthrough 3: genres

<a href="demos/04-genres.mp4"><img src="demos/04-genres.png" width="450" alt="kobold's window showing a book tagged by hand"></a><br>
<sub>▶ suggested genres accepted at once, a search by genre, a genre picked by hand</sub>

Genres are how the vault is laid out: the first two folder levels with their order prefixes stripped (`01_Fiction/02_Sci-Fi_Fantasy/…` → `fiction/sci-fi_fantasy`). A vault book has the genre of its folder until you give it one.

The picker offers the genres found in the vault and the ones listed under **Genres** in the workflow configuration, one per line in the same `fiction/sci-fi` form. A new device has no genre folders yet, so list the genres you want there and the picker has them from the first book; folders appear as books are filed.

- ⌘↩ on any book row, or **Genre…** in its menu, opens the picker: the vault's genres, the suggested one first and selected if there is one. Type to narrow them, or to create a new genre, and the first match is selected; ← leaves without picking.
- `+untagged` lists books without a genre you set; ⌘⇧↩ · **Tag all N without a genre…** picks one genre for them.
- ⌘⇧↩ on any words · **Genre for all N…** gives every book the words match one genre, tagged or not, in a single undoable batch. Tagged the wrong genre to every Pohl? `kb pohl`, ⌘⇧↩, **Genre for all**, pick the right one.

Only genres you set are searchable; a folder genre is not, so `kb sci-fi` finds the books you tagged `fiction/sci-fi`.

### Suggested genres

Most books say what they are, in `dc:subject` lines or fb2 `<genre>` codes, and every update proposes a genre for each book that has none: `fiction/sci-fi?` on its row, first in the picker, and ⌘⇧↩ · **Accept N suggested genres** takes them all. Proposals come from the shelf a book left, from your own picks, and from a built-in table; **Finish** writes the genre into the file so KOReader's genre menu sees it. [docs/genres.md](docs/genres.md) has the rules and the percentages.

## A series in the nook

```
kb towers
   ↩ on Out of the Dead City · Series to the nook    To the nook: 3 books

Nook/
  Fall of the Towers/
    Delany, Samuel R. - Out of the Dead City (Fall of the Towers 01) (1963).epub
    Delany, Samuel R. - The Towers of Toron (Fall of the Towers 02) (1964).epub
    Delany, Samuel R. - City of a Thousand Suns (Fall of the Towers 03) (1965).epub
```

- One book of a series comes to the nook like any other. When a second one comes, the two share a folder named after the series, as in the vault; the first moves into it with its reading progress, and one **Undo** takes the folder apart again.
- **Series to the nook**, in the menu of any book of a series, brings every book of it that is not there yet; the entry says how many. Two files of one volume count once.
- **Finish** on a book of a series opens the menu of the next one by its number, when that is not in the nook: ↩ brings it, ← returns to the search.
- A finished book goes to its series folder in the vault while the rest of the series is still in the nook: the books being read count, as they do for **Tidy the device**.
- A series is one writer's: books of two writers that share a series name, *Collected Works* or a publisher's series, are not taken for one series.
- A folder you made in the nook yourself is left alone, and is a reading list like the ones below. Its books are nook books, nothing moves them out, and a series joins the folder one of its books already lies in. A series folder goes when its last book is finished.

## Stars for the books you have read

**Rate…** in a book's menu gives it one to five stars. It is offered for a book that was read: one filed with **Finish**, one the reader calls finished, or one that has stars already. ↩ on a row gives those stars, a digit typed picks the row, **No rating** takes them away, and **Undo** takes a rating back.

**Finish** in a book's menu asks at once: the stars open with **Not now** on top, so ↩ again leaves the book unrated and Finish is still two keys. After the stars the next book of a series is offered, as it was after Finish. *Ask for stars on finish* in the workflow's settings turns the question off.

The stars are kobold's own, kept in `ratings.json` in the workflow's data folder, and stand in the row of the book. Where the reader has opened the book they are also written into its sidecar, so KOReader's book status page shows them; the rest of that file is left as it is, and a book the reader never opened gets no file. Stars given on the reader are shown in the picker, the gallery and the atlas until kobold has its own, which then count. In the atlas **Stars** colours the lights by them, the height menu lifts by them, and **five stars** lights the books you loved.

## Reading lists in the nook

The nook is the to-read list; it can hold more of them. **Tarzan and superheroes** beside **Unreliable narrator books**: a list is a folder in the nook and a sublist a folder inside it, so the reader shows the same lists as folders. A book is on one list at a time, and only you put it there.

- **To a list…** in a book's menu opens the lists there are, each with its count. ↩ on one puts the book on it.
- Type a name that is no list yet and the first row is **New list**. A `/` in the name makes a sublist: `Tarzan and superheroes / Comics`.
- A nook book moves to the list with its reading progress. A book of the vault or the library comes to the nook straight onto the list, under its full name, and is asked for a genre as **To the nook** asks.
- **Off the list**, the first row for a listed book, lays it loose in the nook again.
- **To one list…** under ⌘⇧↩ does it for every book found.
- A row says `list: Tarzan and superheroes / Comics` after the genre.
- Two books of a series share their folder inside the list, and the next one brought with **To the nook** joins them there.
- **Finish** files a listed book in the vault like any other. A list goes when its last book leaves it; **Undo** puts every book back where it was.

## One name per writer, one name per genre

<a href="demos/06-spellings.mp4"><img src="demos/06-spellings.png" width="450" alt="kobold's window finding one writer under two scripts"></a><br>
<sub>▶ one spelling per writer, and a writer in two scripts</sub>

Libraries spell the same writer several ways (`Samuel R. Delany`, `Delany, Samuel R.`, `S. R. Delany`) and genres drift the same way. Every update finds such spellings, applies the safe merges on its own (case, order, accents, `ё`/`е`) and leaves the rest under **Spellings** for **Accept N**; a writer spelled in two scripts (`Zelazny, Roger ↔ Желязни, Роджер`) is offered as a link, so either name finds every edition while each book keeps its own. No model is needed. [docs/spellings.md](docs/spellings.md) says what merges, what waits, what links and what never does.

## Books like this

<a href="demos/07-more-like-it-and-stats.mp4"><img src="demos/07-more-like-it-and-stats.png" width="450" alt="kobold's window showing the stats of the library"></a><br>
<sub>▶ the neighbours of a book, and the stats</sub>

⌃↩ on a book, or **More like it** in its menu, lists the books that read most like it, by authors, series, genre, decade and shared vocabulary. No model is needed. [docs/likeness.md](docs/likeness.md).

## A local model, if you run one

Everything above works with no model. With llama.cpp's `llama-server` on the Mac, it can be asked for a genre (⌘⇧↩ on a search, **Ask about N books for a genre**) and, under **Names**, for a real title and author for a file named `7_815203.epub`. It can also answer a question about kobold from the help: `? how do I …` and ↩ on **Ask the model**. The model never moves a file. Set **Chat model server** in the workflow configuration; [docs/model.md](docs/model.md) has the settings, what the model sees, and how to run the server.

## KOReader users

Reading progress comes from each book's `.sdr` sidecar, and every move carries the sidecar along and rewrites KOReader's history, collections and bookmarks, so nothing is lost on `kb done` or undo. [docs/koreader.md](docs/koreader.md) says what has to live under the device root for that to work.

## Covers

**Cover…** in the menu of a book on the reader lists the covers of its editions in [Open Library](https://openlibrary.org), those in the book's own language first, twelve at most, and the pictures of the Wikipedia pages that title finds (Ukrainian and Russian ones too for a Cyrillic title), each with its picture, size and where it is from, and the newest pictures of the folder set as **Your cover pictures**. ↩ puts the picture into an epub or fb2 in place of the cover it had. A pdf, djvu or mobi is left as it is and gets the picture as `cover.jpg` in its `.sdr` sidecar, which KOReader shows as the book's cover; kobold shows it too. Undo puts everything back as it was. For every book of a search, **Find covers for those without a good one** looks only at books with no cover, or one under 300 pixels or not book-shaped, and takes a picture only when Open Library's title and author agree with the book's, preferring an edition in the book's language; pdfs are left to **Cover…**, since their first page cannot be judged. KOReader remembers covers it has shown: refresh the book's cached information in its file browser to see the new one.

## Dictionaries

A book that goes to the nook gets a who-is-who dictionary in KOReader: long-press a name and it says who that is, by kinship to the narrator when there is one. kobold makes it on the Mac from the book's own text, Wikidata, the Wikipedia article about the book, a fan wiki of its world if you switch one on, the chat model if you ask it to guess, and any companion glossary or downloaded dictionary you keep in a folder, and **Dictionary…** in the book's menu lets you choose among them; nothing about a book is stored in this repository. The dictionary travels in the book's `.sdr` sidecar, and a KOReader plugin installs it for that book and underlines each name where it is first mentioned. [docs/companion.md](docs/companion.md).

## Under the hood

How the vault tree is read (genre → author → series), where the index and the rules live, upgrading from 0.5, and the same commands from a terminal: [docs/internals.md](docs/internals.md).

## When something looks off

| You see | Do |
| --- | --- |
| *Index is empty* | ↩ on that row |
| *No folder set for nook* | set **Device root** in the workflow configuration |
| *Not reachable: …* | the folder is not there right now: mount the volume, or grant Alfred Removable Volumes access |
| *Updating the index… · counting files* | the update is listing the files it will read; the count follows |
| the device was unplugged, yet its books still say *nook* or *vault* | the rows are from the last update, and the next one notices: type `update` and ↩ its row, or wait for the one `kb` starts by itself once the index is ten minutes old |
| a book's progress or a new genre folder is missing | both are read at an update: type `update` and ↩ its row, or wait for the next |
| *Asking the model… · N of M asked* | the chat model is answering for every book it has not seen, one at a time; **Ask and embed on update** starts this after each update |
| *Embedding… · N of M embedded* | an update is working out **More like it** for new books; usually well under a minute |
| *Finish: nothing to do*, yet `+nook` is full | those books have no genre or no author yet: `+nook +untagged` lists them, ⌘↩ on one gives it a genre |
| *Remove: nothing to do* | **Remove** keeps the only copy of a book; import it into the library first, or delete by hand |
| *Chat server not reachable* | start `llama-server`, or fix **Chat model server**; type `model` and ↩ **Models** to see whether it answers |
| an update or a model pass seems to do nothing | read `worker.log` in the cache folder |
| anything else | `make doctor` in a checkout, or `python3 hoard.py doctor` in the installed workflow's folder |

## Development

```
uv run pytest
uv run ruff check && uv run ruff format --check
uv run --python 3.13 python -m hoard.build --check   → dist/kobold.alfredworkflow, the list alone, answering an empty query
make window                                           → dist/kobold-window.alfredworkflow, what is released: the list plus the window
make check-window                                     → the same, checked against the Alfred UI schema by workflow/checker
make link                                             → a workflow in Alfred symlinked to this checkout
make test-system                                      → the suite on /usr/bin/python3, as the workflow runs
make video                                            → demos/*.mp4, each scenario in demos/ filmed in the real Alfred
```

`make video` plays every `demos/*.demo` against the installed workflow, in a fresh [demo library](#demo-library), and films the window with macOS's own `screencapture` and leaves a video beside the scenario, with a `.png` of the last frame: an `.mp4` at half the recorded size when `ffmpeg` is installed, some thirty times lighter, and the `.mov` as recorded when it is not; `make video ONLY=03` films the scenarios whose name starts with `03`. Where the window's keyword was changed in Alfred, name it: `make video KEYWORD=kob`. A scenario is one step a line: `open`, `type words`, `key ⌘⇧↩ ↓ ↩`, `caption words`, `clear`, `wait 1.5`. The terminal needs Accessibility and Screen Recording in System Settings → Privacy & Security. Keep your hands off the keyboard while it runs: the keys go to whatever is in front. It does not start filming unless `kb` opened kobold's own window, and it stops pressing keys the moment Alfred's window is gone. `uv run python workflow/video.py demos --dry-run` prints what would be sent.

Two Pythons: the workflow *runs* on macOS's `/usr/bin/python3` (3.9), so the code and `uv run pytest` stay 3.9-clean and CI tests both ends. The *build* reads `workflow/plist.toml` with `tomllib` in hoard, which is 3.11+, so `make build` and `make check` need `uv run --python 3.13` and cannot run on the system Python. Lifting that is a `tomli` fallback in hoard, not here.

hoard is pinned to a tag in `pyproject.toml`. To work on both, keep a hoard checkout next to this one and add `--with-editable ../hoard` to any of the commands above, e.g. `uv run --with-editable ../hoard pytest`. To move to a newer hoard, change the tag and run `uv lock`.

The window is `workflow/kobold.alfredui/` (an Alfred UI bundle) and five modules that answer it; [docs/internals.md](docs/internals.md) says which. `workflow/assemble.py` adds it to hoard's bundle.

Every pull request gets a test build: CI comments on it with a link to `Kobold-pr<N>.<commit>.alfredworkflow`, rebuilt on each push and kept for 14 days. It installs over the released workflow, and its version reads `0.13.0+pr<N>.<commit>`.

`docs/history/` keeps the 0.5 design notes, from before hoard, for the reasoning; the README is the current interface.
