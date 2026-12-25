# Under the hood

How kobold reads a device, where its files live, and the same commands from a terminal.

## How it reads your folders

The vault tree is what the e-reader shows, so the tool keeps it meaning exactly one thing: **genre → author → series**.

- The vault is every top-level folder of the device root except the nook, hidden ones, and `_trash` and `_dups` left by kobold 0.7 (a move into the trash cleans them up). Books loose at the top of the device root are not read.
- Genre is the first two folder levels with their order prefixes stripped: `01_Fiction/02_Sci-Fi_Fantasy/…` → `fiction/sci-fi_fantasy`. A folder that looks like an author (`Surname, Given` or `Given Surname`) ends the genre early, so `programming/Dietrich, Erik/…` is genre `programming` with the author straight under it. Books under `inbox`, `archives`, `_inbox` or `_broken` have no genre from their folder.
- The nook is the top-level folder whose name is `nook` after the order prefix (`00_Nook`, `Nook`); when there is none, `Nook/` is created on the first import.
- Inside the nook a book lies loose, or in the folder of its series once the nook holds two books of it (`kobold.verbs.nook_folder`). In order, a book goes: back to the folder it left, when the reader removed it and the folder is still there; to the folder a book of its series already lies in, whoever made it; to `Nook/<Series>/` when a book of its series lies loose or comes in the same batch, and the loose one is moved there by a step of that batch; else to the nook itself. A series is one first author's (`kobold.series.kin`), and `kobold.series` reads it from the index alone, with what the last update recorded about the device, so a menu leaves the card asleep. The verb itself looks at the files.
- Author folders are `Surname, Given`. An epub's `file-as` sort name and an fb2's name tags are taken as they are; a plain `Given Surname` string is split by rule, and for Cyrillic names the rule knows a few hundred given names, patronymics and surname endings, so `Роджер Желязни` and `Шевчук Валерій` both file under the surname. Existing folders win: if you already have `Le Guin, Ursula K.`, that spelling is reused.
- A series gets its own folder only when the vault holds more than one book of it.
- Canonical file name: `Surname, Given - Title (Series 03) (Year).epub`, FAT-safe, ≤ 255 bytes. A book is renamed to it when it is filed into the vault, tidied or copied into the nook, never where it lies.

Format support: epub and fb2 are read for metadata and cover; mobi, azw, azw3, pdf and djvu are described from their filename (libgen, Anna's Archive, `[Series №N]`, `Title - Author` and friends). `.part` files on the device are indexed as unfinished downloads, and only ever offered to `kb remove`. Library folders leave out unreadable and unfinished files.

## What a keystroke reads

Nothing on the device. Alfred runs `kb` afresh for every key, and a card or disk that has gone to sleep makes whoever asks it wait until it is awake, so the nook and the vault are declared to hoard as storages that sleep:

- **Where the nook and the vault folders are, and that they are reachable**, is what the last update recorded in the index, as long as that update reached all of them. An update that found the device missing records that too, and then every keystroke looks for it, so plugging it in shows at once; a missing device answers immediately.
- **Each nook book's progress, the vault's genre folders and KOReader's last book** (the seed of **More like the last book**) are noted by every update in `seen.json` in the cache folder, and read from there while the device is left asleep. Clearing the cache leaves rows without progress until the next update.
- **The library folder and the folders that feed it** are looked at on every keystroke as before; they are on the Mac's own disk.

A book removed on the reader stays in the list as a nook book until the next update, since the list does not look at the card. Opening its menu does look, once: when the file is gone and the nook is there, the menu leads with **To the nook** for a book the vault or the library still has, and with **Update the index** for a book with no other copy, and leaves out what needs the file. The same check stands behind a ↩ that would open the book directly. **To the nook** itself checks the file too, so it copies again over a stale index. A sidecar the reader left behind is kept, and a dictionary in it is replaced only when a new one was made.

A book whose only copies are in a library folder that is not there stays in the list as *not reachable*, in case the folder is on a drive that returns. **Remove** on it deletes those sightings from the index and touches no file; an update that finds the file again lists it again, and undo has nothing to put back. Books of an unplugged reader are not offered this.

A book that cannot hold a cover (pdf, djvu, mobi) gets `cover.<ext>` in its sidecar, which KOReader's `DocSettings:findCustomCoverFile` takes for the cover of any book; kobold reads the same file when it indexes a device book, and touches the book's date so the index reads it again. A cover is written into the device copies of a book only: an epub keeps its cover's place in the zip, or gets `kobold-cover` in its manifest; an fb2 gets the picture as its cover-page binary. The book's identity is a hash of its text, so the index knows it as the same book. Before writing, the whole file is copied to `cover-undo` in the data folder (the newest 60 are kept) and undo copies it back. The candidates of a picker are downloaded once into `coverpick` in the cache folder and dropped when a cover is set, as is hoard's thumbnail of the book, which is otherwise written once.

An update is the background one, started by **Update the index** or by a `kb` typed more than ten minutes after the last, and the one that ends every ↩ that changes something: to the nook, `kb done`, `kb remove`, `kb fix`, undo. Those read the device as it is, and so does `kb fix` while it lists its plan.

## What an action reads

The index, wherever it can. An update notes every book's place, size, subjects, description and opening text, so what follows asks the index and leaves the card alone:

- **The vault's folders, file names and sizes** (`kobold.vault`, and the sizes in each sighting) are the indexed books' own; only the shelves' two top levels are listed on the device, so that a genre folder made by hand is filed into before it holds a book. For the same reason an empty genre folder is no junk to the tidy plan, and `kobold.sidecars.escort` makes the folder again when a move to the nook emptied it and hoard pruned it: its name carries the order prefix the book is filed back by. A tidy plan stats no file, and one that names books (**Fix** in a menu) does not walk the device for junk; only the whole-device plan does.
- **Likeness and the genre rules** read a book's subjects, description and opening text back from the index (`kobold.contents`), not from its file.
- **KOReader's history, collections and bookmarks** are rewritten once for a batch of moves, not once for every book: `kobold.sidecars` notes each move as hoard reports it and `settle` writes them when the update that ends the action begins its survey, or when the process ends. The sidecar next to a book still moves with it at once.
- **The genre rules** in `kobold-rules.sqlite` are read in three queries for a whole update, and the store stays open for the run.

What still walks every place is the update itself, which hoard runs after each action that changed something.

Set the environment variable `KOBOLD_TIMING=1` in the workflow (the `[x]` panel) to see what was read and how long it took: every listing of the device root and every sidecar read prints a `kobold timing:` line, with a total when the run ends. Keystrokes print to Alfred's debugger, the background update to `worker.log`, where a first line of several seconds is the device waking up.

## Reading lists

A list is nothing but a folder: `kobold.lists.of_found` reads a nook book's list off its path, the folders between the nook and the file, less the last one when that is the folder its series shares. Nothing about lists is stored, so a folder made by hand on the reader is a list, and a list is gone when its folder is: hoard and the escort prune the folders a move empties.

The picker is a view of the window, `list #<book>` or `list #* <search>`, whose rows come from `kobold.listpick`: the lists counted from the nook's books, **Off the list** for a book that is on one, and **New list** for a typed name that is none yet. A verb is handed books and nothing else, so ↩ first writes the name to `list.pick` in the data folder (`lists.pick`) and then runs the `list` verb, `kobold.verbs.to_list`, which reads it: the cover chooser works the same way. A nook book is moved; any other is brought as **To the nook** brings it, with the list's folder for the nook's. The list is one more fact of a row (`kobold.facts`), shown in the subtitle line.

## The window

`workflow/kobold.alfredui/` is an Alfred UI bundle: `ui.json` and `components/` describe the window, and every event runs one script, `scripts/window`, which prints one JSON action for Alfred to apply. The script is a shim over `kobold.window`:

| Mode | Run by | Answers with |
| --- | --- | --- |
| `search <typed> <view>` | opening the window, a pause in typing | the rows, the first one selected and shown in the pane, the counters with the filters in use marked |
| `tick <typed> <selected> <fingerprint> <watch> <view>` | the pulse, once a second while a job runs | the job bar; the rows only if they changed, keeping the selection |
| `menu one\|all <typed> <row> <view> <back> <backview>` | →, double-click, ⌘⇧↩ | the menu view for the book, or for every book found; on a row that is not a book, what `act default` answers |
| `act <key> <typed> <row> <view> <back> <backview>` | ⌘↩ ⌘⌥↩ ⌃↩, and `menu` on a row that is not a book | what `hoard.py act` would do for the verb on that key, or for the menu entry, then the list it leads to and a line for the footer; in a book's menu a key acts on that book, when the menu has the entry |
| `typed <text> <row> <view> <back> <backview> <shown>` | an edit that left a line break or a tab in the field: ↩, ⇥ | for a line break what `menu one` answers, for a tab what `expand` answers, and the field without the character. When the text is ahead of `<shown>`, the line the list was drawn for, the key is for the first row the text finds, not for `<row>` |
| `opened <typed>` | the window has opened | the line `kb <words>` was typed with, put in the field |
| `toggle <filter> <text>` | a click on a header counter | the search with that filter typed or removed |
| `expand <typed> <row> <view>` | ⌃I, and `typed` for ⇥ | the row in the field: a search for a book's title that keeps the filters typed, the view of an action row, the filter of a place in the stats; nothing on any other row |
| `leave <view> <back> <backview>` | ⌃[ ⌘. | one step back: the search the view interrupted, with the book whose menu was left selected, or the menu that opened the view, with that entry selected; `finish` when there is no view |
| `arrow-back <view> <back> <backview>` | ← | the same, but nothing when there is no view |
| `look <typed> <row> <view>` | ⌘Y | nothing; hands the file to `qlmanage` |
| `copy <typed> <row> <view>` | ⌥⌘C | the path for the clipboard and a line for the footer |

The search field never reaches hoard as typed, because hoard reads a first word as a command. Three things stand between them:

- **A search is a command of its own.** `kobold.query` takes the `+place`, `-place` and `±untagged` words out of what was typed, and `kobold.selection` asks hoard for `found <the other words>`, where `found` is a command that exists only for that call (as home's does), with the places as its `on` and `off` and the genre test as its `keep`. So `nook` or `fix` among the words are only words, and `batch:found <words>` hands a kind verb every book found, past the 40 rows.
- **A view is hidden state.** The lists hoard keeps behind a command (`stats`, `fix`, `std`, `name`, `model`, `rnd`, `like #<id>`, the pickers `tag #<id>` and `std #<key>`) are opened by a row or a follow-up and kept in the `view` variable; hoard is asked for `<view> <typed>`. `kobold.views` says which views typing narrows; in the others typing leaves for a search. `stats` is narrowed by kobold, not hoard: with words or filters typed, the rows are the books of that search and `kobold.dashboard.found_panel` fills the overview panel from every book `kobold.selection.gathered` returns. `back` and `backview` hold what a step back, or a pick, returns to. What a menu entry only opens (a picker, the neighbours) steps back to that menu: its `backview` is the menu's view and its `back` is the menu's own way back, `<length of its backview>:<its backview><its back>` (`kobold.views.behind`). A pick there returns to the search behind the menu.
- **Help is a view with articles.** `kobold.guide` holds the topics: a line, a few paragraphs and examples. The `help` view is narrowed by kobold, every typed word having to be in a line; ↩ on a line opens the view `article <n>`, whose rows are the examples and whose side pane, `helppane`, is filled with the paragraphs as the mosaic's is with covers. Typing there turns the view back into `help`, and `back` leads to where the article was opened. `? word` in a search puts the matching lines above the books.
- **Actions are rows.** `kobold.actions` matches a lone word against the action names, loosely, and puts hoard's own `update` or `undo` head, or a row that opens a view, above the books. Whether hoard offers `std`, `name`, `model` or `like` here is read from the completions it answers to their first two letters.

The field is a text area, as in ariadne. A text field keeps ↩ to itself and hands ⇥ to the focus ring; a text area types both, so every `changed` runs `scripts/typed`, a shell shim, twice. `typed note` answers at once: *Working…* in `notice` when the text holds a line break or a tab, and otherwise `hint` shown or hidden, the label behind the field that stands in for the placeholder a text area lacks. `typed ask` then hands over to `window typed`, off the UI thread, and only for such a key. `window typed` answers a line break as ↩ on the selected row and a tab as ⇥, and takes the character out of the field. ⇧↩ types the same line break, so it is a plain ↩, and the menu for every book found has ⌘⇧↩ alone. A search that arrives with either character in it answers nothing, so it cannot redraw the list under what the key is about to show. A text the field holds before it has the focus comes up selected, so the field starts empty and `launched` puts the typed line in.

The other keys are the root view's `shortcuts`. → shares `actions/menu-one.json` with the double-click, and ⌘⇧↩ is `actions/menu-all.json`. ← ⌃[ and ⌘. step back through the script; ⎋ and ⌘W are a `finish` with no script, so they close the window from anywhere. ← and → are shortcuts as ↑ and ↓ are, at the price of the caret's own steps. A shortcut that asks the script for something that may take a while first writes *Working…* into `notice`, the left of the footer; an answer with nothing to say takes it off again. An answer that shows another list claims the search token (`kobold.latest`), so a search still on its way cannot draw the old list over it. The header counters are borderless buttons, the control a click belongs on.

Alfred UI has no event for a modifier being held, so the pane cannot follow the keys as Alfred's result subtitles do: `kobold.cells` writes every key a row answers into its `action`, one a line, and the label has their height reserved. The mosaic of covers (`kobold.mosaic`) is a third pane beside the book and the stats, filled like the stats when the view is the menu for every book found.

The menus are `kobold.menus`, and a menu is a view too, `menu #<id> <lead verb>` or `menu #* <the search>`: its entries are rows of the list, so Alfred's own selection, ↑ ↓ and typing work on them, and no popup is involved. A book's entries come from its `mods` and from `can` among its facts (`kobold.places.offers`); the ⌘⇧↩ menu counts the same offers over every book found, in a `keep` that tallies as hoard walks them (`selection.census`). **Fix** is hoard's `apply` of `plan:<words>` on a kind whose `lint` sees only the chosen books and drops the steps without a book, so the journal and undo know it as any other fix. One genre for all goes through hoard's `#*<words>` and `#**<words>` targets, which know words and nothing else: hence no such entry beside a place filter.

Besides that the rows are hoard's own, from `api.filter`, with two things layered on top:

- **Facts instead of a subtitle.** The window's kind is `KIND` with `subtitle` replaced by `kobold.facts.packed`, which returns the same facts as JSON behind a marker byte; `kobold.cells` turns them into a row's colours, bar and texts. Rows hoard writes itself (heads, fix steps, genre choices) have no marker and get a symbol.
- **Home.** An empty query asks hoard for a command that exists only for that call and keeps the wanted ids and the nook books in progress (`kobold.home`), 40 at most because hoard cuts a command there, then orders them: the nook books with progress first, the one read last on top, a finished one with `done` as its ↩, then one timeline of openings and additions. Every update notes in `seen.json`, beside the progress, when each nook book was last read: the date of its sidecar, which KOReader rewrites as you read, and KOReader's history when it is under the device root (it is not when KOReader lives on other storage than the books); the window's own openings are in `opened.json` in the data folder. The index knows which update first saw a book but not when that update ran, so `kobold.runs` notes each run's time in `runs.json` as the window meets it; a book of an untimed run, or of the first build, falls back to its file date.

The side pane follows the selection without a script: `actions/show-selected.json` copies the selected row's values into the pane. It is generated from `kobold.pane.PANE`, and a test fails when the two drift. `kobold.dashboard` builds the `stats` bars from the index; books finished per month are the `done` rows of hoard's journal, so they count what kobold filed and was not undone. The `stats` view fills one panel per scope (`kobold.scope`: the overview and each place); every row carries which panels to hide, so the same selection action swaps them as the cursor moves.

A verb's follow-up (`kb tag #<id> ` after *To the nook* on an untagged book) becomes the view instead of reopening Alfred's search bar. The window passes `follow_up=` to `api.act` (hoard 1.12) and takes the query from there; a bare `kb tag`, for several untagged books, becomes the search `+nook +untagged`.

Two races are closed in the script. Searches run in the background, so each claims a token in the cache folder before it looks and prints nothing if a newer search has claimed since: an answer to what is no longer typed never replaces the list. And only a tick stops the pulse, and not for five seconds after ↩ started a job (`watch`), so the worker has time to show up.

`workflow/assemble.py` builds what is released: hoard's bundle, plus the window bundle, a `kb` keyword that opens it, the old list moved to `kbc`, and every workflow setting exported to the window's scripts.

## Feeding the library

`KIND.gather` names the `pull` verb (`kobold.pulling`), and hoard runs it at the start of every asked-for update, before the storages are read, with the index as the last update left it. The library storage is the library folder and then the feeding folders, so a book that waits in one is listed where it is. The verb walks each feeding folder itself: a file the index knows is filed from its indexed title and author, corrected names included; a new one is read once. Files are moved with `shutil.move`, so a library on another volume works, and never through hoard's steps, which stay inside the device. The changes go into the journal under `pull`; its undo moves the files back and writes their paths to `held-back.json`, which the next pull reads. With **Keep vault books in the library** on, the same verb then copies each vault book the index shows without a library copy, going by the index of the last update, so the storages are not read twice; undo removes those copies and holds their vault paths back, and a held path is kept while the place it lies in is away, an unplugged reader say.

## The demo library

`kobold.demo` is the switch, and it is on the hot path: importing `kobold` calls `demo.redirect(os.environ)`, which costs one `isfile` while the demo is off. The mark is the file `demo/on` in the workflow's data folder. With it there, the device root, the library folder, the feeding folders and hoard's data and cache folders are pointed into `demo/` (`kobo`, `library`, `downloads`, `data`, `cache`), **Keep vault books in the library** and **Make a dictionary for each nook book** are turned off, **Genres** is a list of the demo's own, and what those settings held is kept as JSON in `KOBOLD_DEMO_LEFT`. hoard builds every context from the environment, so the keystroke, the action and the worker it starts all land in the demo, and a process that inherits the redirected settings is not redirected twice. The real index is never opened while the demo is on.

`kobold.showcase.switch` is what ↩ on the row runs (`window.switched`). Entering clears `demo/`, has `kobold.demobooks.lay_out` write the files, marks, redirects and stages: one update, which also pulls the download into the library, then the genres the catalogue names are set, one nook book is finished and two openings are noted, all through hoard's own verbs, so the journal, the rules and `opened.json` hold what a real session would have left. Leaving restores the settings and removes `demo/`.

`kobold.demobooks.BOOKS` is the catalogue: each book's title, author as its file spells it, year, a line about it, subjects, cover, and its copies as a place and a path, so a misfiled or oddly named file is simply written that way. The books are real and out of copyright. The subjects of the English ones are those of their [Standard Ebooks](https://standardebooks.org) edition, Library of Congress headings, behind the BISAC heading a publisher's file would lead with, which is what the genre rules read. Epubs and fb2s are real files with that metadata and a one-paragraph text, the same for every copy of a book, so copies share a fingerprint; a pdf or mobi is its magic bytes.

A cover is named by its file in `kobold/democovers/`: the Standard Ebooks cover of that edition, a public-domain painting under the title, scaled to 320×480, twenty of them in 600 KB. They ship in the workflow, so entering the demo needs no network. An epub or fb2 holds its cover; a pdf or mobi has it as `cover.jpg` in its sidecar, where KOReader and kobold look. A book with `PLAIN`, the ones Standard Ebooks does not publish, gets a 360×540 png in one of eight colours, written with `zlib` alone, and one with `BARE` gets none. File dates are three days apart in catalogue order and sidecar dates follow each book's `Reading`, which is what home's timeline is drawn from. To show a new feature, add a book or a loose file there and a row to `tests/test_showcase.py`.

A caption is `kobold.caption`. ⌘L is a root shortcut that runs `window caption`, which answers with a `sheet` command while the demo is on: Alfred UI has no command that moves the focus, so a field that should be typed into at once has to arrive focused, and a sheet's field does. Its root view names ⎋ itself, because the window's root closes the window on ⎋ and the deepest view wins a key. ↩ in the field runs `window captioned <text>`, which keeps the line in `demo/caption.txt`, closes the sheet and replaces the component `caption`, an empty view above the footer, with a clear band that centres a translucent plate no wider than the line; an empty line puts the empty view back. The line does not wrap: a label that wraps asks for the height of several lines. It is replaced and not hidden, since a hidden component keeps its room. `window opened` replaces it again from the kept line, and the switch empties it. ⌥⌘L runs `window caption-kept`, which replaces the band from the kept line with no sheet and leaves the footer alone: it is how `make video` shows a caption, having written `demo/caption.txt` itself.

`workflow/video.py` films scenarios. A scenario is read into steps, each an AppleScript line and the pause after it: `System Events` presses the keys, Alfred's own `search` types the keyword, and a word outside ASCII goes through the clipboard, since `keystroke` only has the keys of the layout in use. A caption is not typed at all: the recorder writes it into the demo folder and presses ⌥⌘L. Before a scenario the demo is entered afresh in the workflow's real data folder, so every video starts from the same library, and it is left afterwards. The opening is played first, because the window's frame can only be asked of System Events once it is up; then `screencapture -v -R -V<seconds>` films that frame for exactly as long as the scenario is planned to take, and saves the video when that time is up. So the steps are held to a timeline: each has a slot, its pause plus an allowance for the `osascript` call, and the next one waits for the slot to end however long the call took. A line is typed by one script that loops over its letters, not by a call a letter. A video that is missing or empty afterwards stops the run with what `screencapture` said. Keys go to whatever is in front, so two checks stand before them: after the opening the front window of Alfred must have the size `ui.json` gives kobold's, since `kb` answered by a list of books would have ↩ act on the first one; and every call that presses a key first asks System Events whether Alfred still has a window, and fails when it has not.

The old list, `kbc`, has no row for the switch, but it reads whichever library the window was switched to.

## The cover gallery

`kobold.gallery` writes `gallery/index.html` in the data folder and hands it to `open`. It is off every keystroke's path: the module is loaded by the window only, and its work is done once, on ↩.

- **The books** are every entity of the index, gathered as a batch action gathers them, so the 40-row limit of a list does not apply.
- **Read** is a `done` in the journal or `status = "complete"` in the summary KOReader keeps beside the book; the time is the journal's, or else the sidecar's. **Being read** is a book in the nook.
- **Reviews** are `rating` and `note` of that same summary (`kobold.progress.read_review`), read from the first reachable device copy that has a sidecar. Nothing of this is indexed: a reader that is not connected gives no reviews.
- **Covers** are the files hoard keeps in the cache's `icons/` folder, copied to `gallery/covers/` under the book's id; the folder is emptied first. A book without one gets a tile drawn in CSS, its hue taken from the title.
- **The page** is one file: `gallery.css` and `gallery.js`, which lie beside the module, are put into it. Everything a book says of itself goes through `html.escape`.

## The atlas

`kobold.atlas` writes `gallery/atlas.html`; `kobold.gallery.written` makes both pages, and `kobold.pages` holds what they share.

- **What the page carries** is one JSON list in a script element: for each book its title, author, surname, year, genre, state, cover, the time it came, and the 128-bit signature hoard keeps beside the book's likeness vector (`vectors.sig`), in hex. With several models the one that has signed the most books is used. Books are listed in the order of their ids, so the layout's seed gives the same map each time.
- **The layout is done in the browser**, by `atlas_layout.js`. Signatures that differ in few bits stand for vectors that are close, so each book's 8 nearest are found by counting differing bits, all pairs, in typed arrays. Each link is weighted by the cosine those bits stand for, to the fourth power: kin outweighs chance neighbours by ten to a hundred times. Then, as UMAP does, linked books are drawn together in proportion to that weight and every book is pushed from a few taken at random, in steps that shrink to nothing. Kin stops a set distance short, so a clump is a cluster and not a point; a slight pull to the middle keeps untied clumps in sight.
- **Clumps** are not read off the picture: books are kin when each has the other among its nearest and the link is strong enough, and kin of kin are one clump, named when a surname covers 60% of it or a genre 40%.
- **`atlas_view.js`** draws on a canvas with additive lights, and holds the pointer, zoom, search, colours and the timelapse. The two scripts are put into the page one after the other and share a scope, so they may declare no name twice; a test checks it.
- **Depth** is a third coordinate from a range of the books: the year, the date added or the file's size. `heights` in `atlas_layout.js` places a book by its rank among the known values, from -1 to 1, so one book far off does not flatten the rest; a book without a value lies on the ground below. The view turns and tilts the map round its middle and draws it in perspective (`turned`, `nearness`); lying flat and unturned it is the map as before, to the pixel.
- **Tests** for the layout run it under `node` and are skipped where there is none. The view was driven in headless Chrome by hand, not in the suite.

## Where things are

Alfred's workflow data folder, `~/Library/Application Support/Alfred/Workflow Data/com.anokhin.kobold`, holds `kobold.sqlite`: the index (what kobold reads back from it is in `kobold.index`), your genres, the standard spellings, the model's answers and the last 300 exchanges with it, the vectors and the undo journal, `opened.json`: the books opened from the window, `runs.json`: when each update ran, `held-back.json`: the files an undone pull left where they arrived, and `kobold-rules.sqlite`: each book's subjects and the genre rules learned from your picks. Both survive workflow updates and cache clears. The cache folder, `~/Library/Caches/com.runningwithcrayons.Alfred/Workflow Data/com.anokhin.kobold`, holds the covers, `seen.json` and `worker.log`, where background updates and model passes write what went wrong.

**Upgrading from 0.5:** 0.6 is kobold rebuilt on hoard. **Device root** and **Library folders** carry over; the first update builds the new index. Not carried over: genres from `catalogue.tsv` (vault books get theirs from their folders again, nook books need one set), the model's answers and vectors, and the model settings, which are now **Chat model server**, **Embeddings server** and their keys. `books.db`, `oracle.tsv`, `oracle.log`, `vectors.db`, `journal.jsonl` and `covers/` in the data folder are no longer read; delete them when you like. Gone for now: `kb catalogue`, `kb classify` (use `kb tag`), the `kbi` keyword (use `kb lib`), searching by folder, path, subject or language, the green nook frame and pdf thumbnails.

## From a terminal

The workflow is hoard's command line with the kobold kind, so the same commands work in a checkout:

```
export KOBOLD_ROOT=/Volumes/Transcend/kobo
export KOBOLD_SOURCES="$HOME/Books"
export KOBOLD_INBOXES="$HOME/Downloads"
export alfred_workflow_data="$HOME/Library/Application Support/Alfred/Workflow Data/com.anokhin.kobold"
export alfred_workflow_cache="$HOME/Library/Caches/com.runningwithcrayons.Alfred/Workflow Data/com.anokhin.kobold"
uv run python -m hoard kobold update
uv run python -m hoard kobold filter --text delany
uv run python -m hoard kobold plan                  the tidy steps, nothing moved
uv run python -m hoard kobold ask name --dry-run    what the model would be sent
uv run python -m hoard kobold doctor                Python, SQLite, folders, settings and servers
```

`filter` without `--text` prints Alfred's JSON, whose `arg` is a book's fingerprint; `act <verb> <fingerprint>…` runs a verb on books, e.g. `act to_nook …`, `act done …`, `act undo`. Without the two `alfred_workflow_*` variables the terminal uses `~/.local/share/hoard/kobold`, a copy of its own.
