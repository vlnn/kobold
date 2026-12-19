# Dictionaries for the books you read

When a book goes to the nook, kobold makes a small dictionary for it and puts it where KOReader looks for dictionaries. Long-press a name in the book and it says who that is. Nothing about any book is kept in this repository: every dictionary is generated on your Mac from the book's own text and from what can be looked up about it.

## When one is made

- **To the nook** makes one for each book it brings, once the file is there. Switch this off with **Make a dictionary for each nook book**.
- **Dictionary…** in a nook book's menu lists the sources a dictionary can be made from, and its first row makes it again. `kb dict`, or **Make their dictionaries** for a whole search, rebuilds with each book's kept choice.

A dictionary lives in the book's own sidecar, `<book>.sdr/kobold/`, beside KOReader's reading progress. It is synced with the book and moves with it when the book is finished, fixed or removed; nothing has to be synced from `.adds/koreader`. KOReader itself only reads dictionaries from its own folder, so the plugin below is what puts a book's dictionary to use.

Every attempt is written to `dictionary.log` in kobold's data folder (Alfred's workflow data folder for kobold): the work found on Wikidata, how many people it lists, how many of them the text names, whether the chat model answered, and where the dictionary went or why there is none. A failed lookup never stops a book from arriving, and one source failing does not stop the others: without Wikidata your glossaries are still used, and without the model only the guessed names are missing.

To watch one book being done, run it from the repository:

```
uv run python -m kobold.explain "/path/to/Nook/I, Claudius.fb2"
```

It prints the title, author and language as read from the file and each step after that, and writes the dictionary into the book's sidecar. It does not use the chat model.

## Where the articles come from

**Wikidata, found by title and author.** kobold searches for the book's title in the book's language, takes the first work that shares an author's name with the book, and reads the people Wikidata lists for it: its characters, its narrator and its subjects, named in the book's language where Wikidata has that.

- If the narrator is also a character and a real person, as Claudius is, kobold walks that person's family three links out and describes everyone by kinship: "Claudius's paternal grandmother". Those articles give the birth year and the parents and leave out Wikidata's own description, which tends to say how things ended. Adoptions, which Wikidata marks, are not counted as parentage.
- Everyone else gets Wikidata's one-line description.

**The book's text decides what goes in.** A person is only included when the text names them: by their full name, by one of Wikidata's other names for them, or by a part of their name ("Drusus" for Nero Claudius Drusus). A name several people share gets one article listing up to four of them, nearest relation first. In languages other than English a one-word name also matches with up to three letters added, and every form found becomes a lookup word.

**Choosing the sources.** A book's sources are every Wikidata work of its title and every file of the companions folder whose name starts with the title. The author's own work and your files start switched on; another author's work of the same title (a play, a film) is listed switched off, for when kobold took the wrong one. ↩ on a row switches it. The choice, what Wikidata offered and how many entries each source gave at the last build are kept in `companions.json` in the data folder.

**Wikipedia.** When a work has an article in the book's language or in English, the article is a source. kobold asks for the pages the article links to, each with its one-line description, and makes an entry for every page whose name the book uses: "Capri — Island in the Tyrrhenian Sea, Italy (Wikipedia)". A page named with two words is also found by its first ("Athenodorus" for *Athenodorus Cananites*) when no other linked page starts with it. Wikipedia is read last and explains only words no other source has, so a relative keeps kobold's kinship line and is not given the line that says what became of them. A name that is an ordinary lower-case word elsewhere in the book is passed over.

**Fan wikis.** A wiki about the book's world (on Fandom, or any other that runs MediaWiki, such as Tolkien Gateway or the Coppermind) is a source that starts switched off. kobold finds one in two ways. It guesses a Fandom address from the series and the title (`dune.fandom.com`, `wheeloftime.fandom.com`) and offers the wiki only if it has pages for at least three of the names the book is fullest of, so a wiki that merely shares the name is not taken for the book's. Or you point at one: drag the wiki's address from the browser into the companions folder and name the shortcut after the book (`Dune.webloc`, or a `.url` file); that one is offered without proof. When the source is on, kobold asks the wiki about the names no other source has explained, up to 150 of them, each used at least three times, and takes the first sentence of each page: "Arrakis … was a harsh desert planet … (Dune Wiki)". Pages that only list meanings are passed over. A wiki is written by fans who know the ending, and a first sentence often tells it.

**A dictionary you downloaded.** A StarDict dictionary (`.ifo` with its `.idx` and `.dict` or `.dict.dz`) named after the book is a source like a glossary: the entries whose headwords occur in the book are taken, as plain text. Dictionaries that hold more than one field per entry, or sound and pictures, are passed over, as are Kindle-format ones.

**The chat model, for names nobody claims, when you turn it on.** With **Let the chat model guess names** on and a chat model set up, kobold shows it the capitalised words that are frequent in the book but belong to no one ("Castor"), each in a sentence, beside the list of people, and asks which person each one means. An answer is kept only when it pairs an asked name with a listed person; it shows in the article as "In the book: Castor (guessed)". The answers are kept in `companions.json` in the data folder and not asked for again; delete a book's entry there to ask anew. The setting is off by default: for *I, Claudius* a local model attached France, Germany and the Rhine to the narrator's father and two tutors to Nero. With it off, earlier guesses are not used either.

**Which words lead to a person.** A person's full name and Wikidata's other names for them always do. A single word of the name does too ("Drusus"), and a word of a two-word byname ("Augusta" of "Livia Augusta"), unless it follows *of* or *the* ("Mauretania", "Elder"), is someone's whole name already, or is carried by more than three people ("Marcus"). Places and periods are found by their whole name only. Up to three people sharing a word are listed nearest first. An article names one father and one mother at most.

**Your own companions.** Set **Companion glossaries** to a folder. Any epub, fb2, html or tsv file there whose name starts with a book's title is read into that book's dictionary: `The Will of the Many - glossary.epub`, `I, Claudius notes.tsv`. kobold reads definition lists, paragraphs that open with a term in bold, and headed sections, and a tsv is `term<tab>definition`. Only entries whose term occurs in the book are used. This is the way to cover a book Wikidata knows nothing about.

## What it does not do yet

- It reads epub and fb2. Other formats have no text to match names against and get no dictionary.
- A work is matched by its title as the file gives it. A translated title finds the work only when Wikidata has a label in that language.
- A name part that is somebody else's whole name is not shared: "Nero" leads to the emperor, not to every Nero Caesar.
- The model's guesses are used as given, marked as guesses. There is no step to approve them one by one.
- Companion files are matched to one book by title, not to a series.

## The plugin

`koreader/firstmention.koplugin` is what makes KOReader use a book's dictionary, and it underlines each name where the book first mentions it. Without it the dictionary stays in the sidecar unused. Copy it into `.adds/koreader/plugins/` and restart KOReader.

When a book opens that carries a dictionary in its sidecar, the plugin does two things.

- **It installs the dictionary on the device**: the files are copied into KOReader's `data/dict/kobold/<book id>/`, again whenever kobold has remade them. The dictionary is set as preferred for this book and switched off for all others, so a name in another book is not answered from it. A copy whose book is gone from the device is removed the next time any book opens.
- **It tells kobold**: it leaves a short report, `connected.txt`, in the sidecar's `kobold` folder, which syncs back with the book. The side pane of a nook book then reads **✓ dictionary in use on the reader · 43 of 150 names underlined ahead**; before that it reads **○ dictionary made · open the book on the reader to connect it**, and **– no dictionary** when none was made. If the plugin itself failed, the pane shows the error it met. A remade dictionary has to be connected again.
- **It underlines the names ahead**: it searches the book once for the words in the `*.terms.tsv` and remembers, in the book's sidecar, where each name is next mentioned from the page you are on. In a book you are starting that is its first mention; in a book you are halfway through, the names you met long ago are marked where they come up again, not back in chapter one.

Each such place gets a dashed underline. Looking a name up, under any of its spellings, removes its underline for that book. **First mentions** in the tools menu switches it off for a book, brings the underlines back, searches again from the page you are on, or shows the same status kobold is told. The search can take a while in a long book, and runs again when the dictionary has been remade.

On a card or drive that is not Mac-formatted, macOS leaves a `._name` file beside each file it writes. The plugin and kobold pass over every name that starts with a dot.

The plugin's report names its version and the terms file it read. When the plugin on the reader is older than the one this kobold was released with, the pane says so in place of a count; install the plugin again from `koreader/firstmention.koplugin`. After writing a dictionary kobold removes the `._` files macOS left beside it.

It works in reflowable books, not in pdf or djvu. Its logic is in `firstmention_core.lua` and is tested from pytest under LuaJIT (`lupa`), with KOReader's own modules replaced by stand-ins.

## In the code

| Module | Does |
| --- | --- |
| `kobold.wikidata` | the three queries (works by title, a work's cast, a person's family) and reading their answers |
| `kobold.kinship` | the cheapest path from the narrator to each relative, and its name; a marriage costs three blood steps |
| `kobold.booktext`, `kobold.mentions` | the book's plain text, the forms a name takes in it, and the frequent names nobody claims |
| `kobold.callings` | the question to the chat model and what is accepted of its answer |
| `kobold.glossary` | entries out of a companion file |
| `kobold.companion` | people and entries become articles |
| `kobold.stardict` | the four StarDict files, as plain text |
| `kobold.explain` | the verb, the folder in the sidecar, what is remembered |
