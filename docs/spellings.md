# One name per writer, one name per genre

Libraries spell the same writer several ways: `Samuel R. Delany` in one epub, `Delany, Samuel R.` in another, `S. R. Delany` in a third. Without a fix each of these gets its own author folder, its own file names and its own search results. Genres drift the same way: `02_SciFi` next to `03_Sci-Fi`, a hand tag `sci-fi` next to the folder genre `fiction/sci-fi`. Every `kb update` looks for such spellings and proposes a standard for each group. No model is needed.

```
kb update                  Delany, Samuel R.  ←  Samuel R. Delany        applied: only order, case or marks differ
kb spellings ↩             Accept 2
                           Delany, Samuel R.    authors · S. R. Delany · 3 books
                           fiction/sci-fi       tags · sci-fi · 1 book
                           Zelazny, Roger ↔ Желязни, Роджер   authors · link · 5 books
   ↩ on one                Standard: Delany, Samuel R.
   ⌘↩ on one               pick another spelling as the standard, or Keep apart
```

- **Applied on update, no question asked:** spellings that differ only in word order (when one of them is `Surname, Given`, or both name the same surname), case, punctuation, accents (`Stanislaw` / `Stanisław`), `ё`/`е` or apostrophes. For genres: separators, case, `and`, and plurals (`sci-fi_fantasy` / `Sci-Fi and Fantasy`, `thriller` / `Thrillers`). Each update's fixes are one undoable batch. Undoing it means *no*: those spellings are kept apart from then on.
- **Waiting under Spellings:** swapped names with no comma to tell the surname (`Henry James` / `James Henry`), initials (`S. R. Delany`), a missing middle name or patronymic (`Ursula Le Guin`, `Іванов, Іван`), a bare surname, a genre without its parent (`sci-fi` → `fiction/sci-fi`) and synonyms (`sf`, `science fiction` → `scifi`). **Accept N** takes them all as one undoable batch.
- **Which spelling becomes the standard:** for writers, the fullest name first, then proper capitalisation, then a name without `(ed.)`, then accents, then an existing author folder, then the `Surname, Given` form, then the most books. For genres, an existing vault folder wins, then the deeper path (`fiction/sci-fi` over `sci-fi`), then the folder or tag with more books.
- **Never merged:** different people (`Samuel` / `Sarah Delany`), and spellings in different scripts. An ambiguous short form such as `A. Smith`, when both `Adam Smith` and `Alice Smith` exist, is left alone.
- **Linked, not merged:** `Zelazny, Roger` and `Желязни, Роджер` stay two spellings, so each book keeps the name in its own language and its own author folder, but a writer who sounds the same in both scripts is offered as a *link* in `kb std`: `Zelazny, Roger ↔ Желязни, Роджер · authors · link · N books`. ↩ links them, and from then on `kb zelazny` and `kb желязни` both list every edition, in a plain search and after any command, and `kb like` counts the two spellings as one author. Nothing is renamed or moved, and `kb undo` unlinks. The pairing is by sound (`ж`/`z`, `х`/`kh`/`h`, `дж`/`j`, vowels ignored) and asks for matching surnames and compatible given names; a surname that could be two Latin writers (`Грин` with both `Green` and `Grin` on the shelves) is not offered. A pair never offered cannot yet be linked by hand.

A standard sticks. Books that arrive later with a known variant are indexed under the standard, a fix and **Finish** file them into the standard author folder under the standard file name, and a copy into the nook is named the same way. Genre variants disappear from the picker and from the model's choices, books tagged with a variant are retagged, and the next `kb fix` moves books from a variant genre folder into the standard one. Files themselves change only when they are filed or copied, as everywhere else in kobold.
