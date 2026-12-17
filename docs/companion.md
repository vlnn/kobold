# Dictionaries for the books you read

When a book goes to the nook, kobold makes a small dictionary for it and puts it where KOReader looks for dictionaries. Long-press a name in the book and it says who that is. Nothing about any book is kept in this repository: every dictionary is generated on your Mac from the book's own text and from what can be looked up about it.

## When one is made

- **To the nook** makes one for each book it brings, once the file is there. Switch this off with **Make a dictionary for each nook book**.
- **Make its dictionary** in a nook book's menu, or `kb dict`, makes it again: after you have added a glossary, or to try once more when Wikidata could not be reached.
- Every update removes the dictionaries of books that are no longer in the nook.

A dictionary lives in `.adds/koreader/data/dict/kobold/<book id>/` on the device, so it only reaches the reader when that folder is under your device root or in your sync, like the rest of `.adds/koreader`.

What went right or wrong is one line in `worker.log`: `dictionary: I, Claudius: 61 articles`, `… nothing to explain`, or the error. A failed lookup never stops a book from arriving.

## Where the articles come from

**Wikidata, found by title and author.** kobold searches for the book's title in the book's language, takes the first work that shares an author's name with the book, and reads the people Wikidata lists for it: its characters, its narrator and its subjects, named in the book's language where Wikidata has that.

- If the narrator is also a character and a real person, as Claudius is, kobold walks that person's family three links out and describes everyone by kinship: "Claudius's paternal grandmother". Those articles give the birth year and the parents and leave out Wikidata's own description, which tends to say how things ended. Adoptions, which Wikidata marks, are not counted as parentage.
- Everyone else gets Wikidata's one-line description.

**The book's text decides what goes in.** A person is only included when the text names them: by their full name, by one of Wikidata's other names for them, or by a part of their name ("Drusus" for Nero Claudius Drusus). A name several people share gets one article listing up to four of them, nearest relation first. In languages other than English a one-word name also matches with up to three letters added, and every form found becomes a lookup word.

**The chat model, for names nobody claims.** When a chat model is set up, kobold shows it the capitalised words that are frequent in the book but belong to no one ("Castor"), each in a sentence, beside the list of people, and asks which person each one means. An answer is kept only when it pairs an asked name with a listed person; it shows in the article as "In the book: Castor (guessed)". The answers are kept in `companions.json` in the data folder and not asked for again; delete a book's entry there to ask anew.

**Your own companions.** Set **Companion glossaries** to a folder. Any epub, fb2, html or tsv file there whose name starts with a book's title is read into that book's dictionary: `The Will of the Many - glossary.epub`, `I, Claudius notes.tsv`. kobold reads definition lists, paragraphs that open with a term in bold, and headed sections, and a tsv is `term<tab>definition`. Only entries whose term occurs in the book are used. This is the way to cover a book Wikidata knows nothing about.

## What it does not do yet

- It reads epub and fb2. Other formats have no text to match names against and get no dictionary.
- A work is matched by its title as the file gives it. A translated title finds the work only when Wikidata has a label in that language.
- A name part that is somebody else's whole name is not shared: "Nero" leads to the emperor, not to every Nero Caesar.
- The model's guesses are used as given, marked as guesses. There is no step to approve them one by one.
- Companion files are matched to one book by title, not to a series.

## The plugin

`koreader/firstmention.koplugin` underlines each name where the book first mentions it. Copy it into `.adds/koreader/plugins/` and restart KOReader.

When a book opens whose title is in a `*.books.txt` under the dictionary folder, the plugin searches the book once for the words in the `*.terms.tsv` beside it and remembers, in the book's sidecar, where each headword first appears. Those places get a dashed underline. Looking a name up, under any of its spellings, removes its underline for that book. **First mentions** in the tools menu switches it off for a book, brings the underlines back, or searches again; it also searches again when the dictionary has been remade.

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
| `kobold.stardict` | the four StarDict files |
| `kobold.explain` | the verb, the folder on the device, what is remembered, the clean-up |
