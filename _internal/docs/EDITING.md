# Editing in every player (Windows + Android) - approved design (Lead, 02-10)

Owner rules: no split listen/edit; Windows and Android do the same no-toolchain edits; Studio toolchain on Windows unlocks the
rest; .abook vs .abookproj = one format, two extents (like .psd/.psb); "Lưu" keeps type, "Lưu thành…" offers both.

Android save policy (Lead, 02-12-2026): each Save deliberately exports a new document through CREATE_DOCUMENT,
keeping the original file type. A previous export URI or persistent SAF permission does not authorize overwrite.
Cancel leaves edits unsaved; successful export marks the exported edits saved. A provider returning a nonempty
document is refused before opening an output stream. Offline music catalog selection remains deferred (S09).
Hash-locked files (abook.quality_policy.QUALITY_IMPLEMENTATION_FILES, incl. listener_overrides.py, database.py) are only CALLED.

Edit classes: L = book-layer edit, applies at once, no toolchain. W = wish, recorded anywhere (overrides.json entry shape),
applied by a Studio run. T = needs toolchain (explain, never hide).

| Edit (server.py route) | Class | Stored today |
|---|---|---|
| Book title (:1700) | L | studio_title.json |
| Cover (:2063/:2082) | L | cover.jpg + cover.json |
| Character display name (:1636) | L | names.json (baked into cast/scripts at pack) |
| Chapter titles | L new | derived from SQLite (store.py:246) |
| Music on/off/level/silence/ban (:1807) | L | music_overrides.json / music_plan.json; .abook has baked cues |
| Music swap/re-pick (:798,:838) | L (desktop first; phone later = TS port of music_select) | same |
| Review ok (:2045) | L | reviews.json |
| Pronunciation (:1898) | W | overrides.json |
| Who says this line (:1952), merge (:1607) | W | overrides.json speakers + aliases.json |
| Line kind/emotion/spoken text (:1995) | W | overrides.json lines |
| Voice/gender (:2022) | W | overrides.json voices |
| Retake (:1653) | W | overrides.json retakes |
| Pending list/withdraw (:1567,:1575) | W mgmt | store.py:401-436 |
| Work inbox/casting/name readings | read-only views; phone via views/ snapshot | SQLite |
| Reading preview, start/stop, new book, redo | T | - |

Architecture:
- /api/app (and Android local equivalent) returns capabilities {toolchain, workshop, link}. UI gates by these.
- With a desktop workshop: existing sidecars are truth. Without (any .abook; .abookproj on phone / no-Studio Windows):
  `edits.json` in the book folder holds L edits + wishes; readers overlay it (Python abook/webui/book_edits.py used by
  packages.listen/cast/script; Kotlin BookEdits.kt used by LibraryPlugin). Book layer never modified in place.
- fold(): Studio machine replays edits.json through existing writers (names.set_name, store.set_display_title,
  listener_overrides.request_*, music_plan.write_overrides), re-stamping requested_at (phone clock skew), then clears it.
- Phone: api() (api.ts:313) gets a pluggable transport; on Android -> EbookLibrary.studio({method,path,body}) ->
  LocalStudio.kt implementing the L/W subset with the same JSON. React Studio screens reused.
- Synced books (Store.computerBooks) push edits.json to POST /sync/v1/books/<id>/edits: L folds; wishes go to an approval
  inbox unless device has remoteStudio permission. Stranger files: producer opening an edited .abook (fingerprints
  recognise own project) gets "N thay đổi - áp vào dự án?".
- Format: book layer + edit layer (edits.json, edits/cover.jpg) = v4 only when edits exist. .abookproj = book layer +
  project.json + project/ + sources/ + views/. .abook rejects project/ sources/ views/. edits.json carries no device names.
  Script segments gain stableId + textSha256 (additive). bookfile.repack(folder,out). extract() merges local edits.json.
  projectfile v2: book layer via bookfile helpers, MP3/WAV stored once (aliases), views/*.json snapshots, same-project fold
  on open instead of duplicating.
- Kotlin: BookDocument reader (both mimetypes), BookDocumentWriter (ZipOutputStream; mimetype first stored; stored
  MP3/WAV with CRC). Phone copies project/ sources/ byte-for-byte, never opens project.sqlite3.
- .abook -> .abookproj = marker project.json {"workshop":"pending"} (+ optional sources/); Studio machine offers
  "Dựng xưởng" and seeds from cast voice keys, wishes, names. Loses sources, analysis history, per-line WAVs, seeds;
  whole audio re-produced.

Phases: P0 capabilities + stableId/textSha256 + spec v4. P1 L edits on .abook both platforms + edits.json overlay +
merge on re-import + Lưu/Lưu thành .abook v4 + producer fold. P2 wishes + sync edits inbox. P3 .abookproj v2
(dedupe, views/, marker, same-project fold, phone opens/saves). P4 phone music swap, cover web search.
Risks: hash lock; two writers (last-writer-wins per key, conflicts listed at fold, wishes never auto-applied); hashed
entries untouched (cover to edits/); edits.json untrusted (caps, schema); phone storage duplicates audio for .abookproj.

---

# What P0 + P1 actually built (updated with the implementation, 03-10)

Reference implementation: `abook/webui/book_edits.py` (Python) and `BookEdits.kt`, `LocalStudio.kt`, `BookDocumentWriter.kt`
(Android, `mobile/android/app/src/main/java/vn/abook/player`). Both read the same fixtures, `tests/fixtures/book_edits/`
(generated by `tests/book_edits_fixtures.py`); the Python run of each case is the golden file the Kotlin code must reproduce.

## Capabilities (`ui/src/shared/capabilities.ts`)

`{toolchain, workshop, link}`, per book:

- `toolchain` - Studio is installed and usable on this Windows install. Dev builds (`App.studio is None`): true. Packaged
  app: installed and not outdated. Android: always false.
- `workshop` - the book has a project here (`store.is_project`). Android: always false (the phone never opens a sqlite).
- `link` - the book is a "Trên máy khác" book (streamed from another paired computer, not owned by this device).

Delivered as `GET /api/app` -> `capabilities` (`?book=<id>` fills `workshop`/`link`; without it only `toolchain` means
anything), as `capabilities` on every listen book JSON (`/api/listen/library`, `/api/listen/books/<id>`), and on Android as
`capabilities` on every book the plugin returns + `EbookLibrary.capabilities({id})`. The UI edits a book when
`workshop || !link` (`canEdit`); toolchain-only actions stay visible, disabled, with "cần cài Studio".

## Where an edit lives

| Book | Title | Cover | Character name | Chapter title | Music |
|---|---|---|---|---|---|
| workshop (project) | `studio_title.json` | `cover.jpg` + `cover.json` | `names.json` | `chapter_titles.json` (new; read by `store.chapter_names`) | `music_overrides.json` |
| no workshop (imported .abook / phone) | `edits.json` `title` (and `author`: a workshop project has no author to edit) | `edits/cover.jpg` + `cover` | `characters` | `chapters` | `music` |

Reading transform (no workshop only, text-only books): `edits.json` `skip` - lines the listener left out of the reading (below).

A book with a workshop never has `edits.json`. A book without one never has the sidecars. The book layer (`book.json`,
`cast.json`, `scripts/`, `cover.jpg`, music, audio) is never modified in place.

## `edits.json` (version 1)

```
{"format": "abook-edits", "version": 1,
 "title": "Tên mới",                        absent = unchanged
 "author": "Tên tác giả",                   absent = unchanged; "" = no author (cleared); clean text <= 160 code points
 "cover": null | {"color": "#aabbcc", "width": 96, "height": 128, "version": 1759400000},
                                            absent = unchanged; null = no cover (drawn from the title);
                                            object = use edits/cover.jpg (version = cache-buster the writer picks)
 "characters": {"<cast.json name>": "<shown name>"},
 "chapters": {"<chapter id>": {"title": "Chương 12", "subtitle": "Hồi kết"}},      each field optional
 "skip": {"<chapter id>": ["Dịch: Nhóm Lục Bình"]},  lines left out of the reading (accepted credit-line suggestions)
 "music": {"enabled": false, "levelDb": -24.0, "silenced": ["<chapter id>:<start ms>"],
           "pins": {"<chapter id>:<start ms>": "local:<sha1>"},
           "tracks": {"<sha1>": {"ext": "mp3", "title": "...", "creator": "...", "duration": 184.0, "lufs": -14.2}}}}   each field optional
```

`pins` = a cue the listener switched to one of their own tracks ("Nhạc của tôi", docs/MUSIC_IMPORT.md); `tracks` describes exactly
the tracks the pins name (no more, no fewer - anything else refuses the file): `ext` one of mp3 / m4a / ogg / opus / flac / wav,
`title` / `creator` clean text <= 200 code points when present, `duration` in (0, 1e6] seconds, `lufs` in [-100, 20] (measured
from the file itself). No licence or attribution: the file's own name and artist are all ABook shows. The track FILE sits in the
book folder as `music/<sha1>.<ext>` - the place a producer's own track would be - and `repack` / `BookDocumentWriter` add it to the
file next to the book layer (the book layer's `package.files` is never rewritten; the saved file's list covers it).

`skip` = lines of a chapter the reader view and read-aloud leave out - the importer's credit-line suggestions
(`importers.credit_suggestions`, Studio's `text_processing.credit_lines` rule) that the listener accepted, off by default. Only a reading
transform: the chapter text (`texts/<n>.txt`) is never changed and unticking reads the line again. Applied to the first 6 non-blank lines of
the chapter, comparing whitespace-squeezed lines (`textScript.ts` `withoutLines` = `Paragraphs.withoutLines` - the phone's read-aloud core
must split into exactly the reader's paragraphs; "Làm trước" uses it too). `apply_manifest` copies the chapter's list to `chapters[].skip`.

Strict (untrusted input - it arrives inside someone else's .abook): only these keys (plus `wishes`, below); size <= 1 MiB; <= 2000 characters,
5000 chapters, 5000 silenced cues, 5000 pins; `skip`: <= 5000 chapters, 1..20 distinct clean lines each, <= 300 code points per line; title/chapter text <= 160 code points, character names <= 80 (the server's
`TITLE_MAX` / `names.MAX_NAME`); text must already be clean (no control characters, no whitespace other than single ASCII
spaces, no leading/trailing space) - validation REFUSES, it never repairs; `levelDb` in [-40, -6]; cover color `#rrggbb` or
"", sizes 0..20000; `edits/cover.jpg` must exist iff `cover` is an object, be a JPEG, <= 8 MiB. Any violation refuses the
whole file. No device names or paths are stored (the only times are the `requested_at` stamps of wishes, see P2a). Writers store the minimum: a value equal to the book layer's is
removed (no-op edits never count), `enabled: true` is never stored.

Counting ("N thay đổi"): title + author + cover + each character + each chapter + each distinct skipped line (one line skipped in 200 chapters
counts once) + enabled + levelDb + each silenced cue + each pin + each wish (P2a).

## Overlay (what the listener sees)

`apply_manifest(book, edits)`: `title`; `author` (empty = the key is dropped); `parts[].title` = `"<new title> · Phần N"`; `chapters[]` `title` / `subtitle` /
`fullTitle` (`fullTitle` = `title · subtitle`, or `title` when the subtitle is empty); `cover` -> `null` or
`{file: "edits/cover.jpg", ...cover}`; `music`. `apply_cast`: `displayName` = the edit, `originalName` = the pre-edit original
(`originalName`, else `displayName`) unless the edit equals it; `firstChapter` follows a renamed chapter `title`.
`apply_script`: `speaker` = new display name (scripts store the display name at pack time), `title` = renamed `fullTitle`.
`apply_music`: a pinned cue's `track` becomes `music/<sha1>.<ext>` and `tracks` gains `{file, link: "local:<sha1>", title?,
creator?, lufs?}` (kept when the producer's own book already holds that name); `levelDb` replaces the level and every cue's
`gainDb` is recomputed with `music_plan.cue_gain_db(level, track.lufs, track.speechBand)` (a pinned cue gets its gain from the
level in force even when `levelDb` is not edited); `enabled: false` empties `chapters`; silenced cues are dropped. A cue's key is
`"<chapterId>:<round(start * 1000)>"`.

Merge on re-import, `merge(local, incoming)`: the key present on this device wins, the rest is taken from the file; silenced
cues are a union; skipped lines are a union per chapter; pins are a union (this device's pin wins on a cue both pinned) and `tracks` keeps only what the merged pins name.
The pinned track FILES follow: an extract keeps this device's files (`BookFile._keep_local_edits`, `BookFileImport.keepLocalEdits`) and
adopting into a fuller book takes the incoming file's (`book_edits.adopt(..., member)`). Report `{adopted, kept, conflicts, cover: "local" | "incoming" | null}`.

## Routes (same JSON on the Python server and `LocalStudio.kt` for a book without a workshop)

Reading suggestions (text-only books): `GET /api/books/<id>/suggestions` -> `{suggestions: [{chapter, title, line, skipped}]}` (credit lines
found in each chapter's text, and whether they are skipped now); `PUT /api/books/<id>/skip {line, chapters: [id...], skip}` ->
`{skip: {"<chapter id>": [lines]}}` (`book_edits.set_skip_line` / `BookEdits.setSkipLine`). The "Thêm sách từ file…" preview lists the same
suggestions (`suggestions: [{chapter, line}]`) and applies the ticked ones right after adding.

All under `/api/books/<id>`; the server also accepts them for workshop books (same shapes, existing sidecars).

| Request | Response |
|---|---|
| `PUT /title {title}` | `{"title"}` (workshop: the project summary, as before) |
| `PUT /author {author}` | `{"author"}` (clean text; empty = no author; refused for a workshop project) |
| `PUT /cover {image: dataURL}` (or `{url}`, desktop only) | `{"cover": {color, width, height, version}}` |
| `DELETE /cover` | `{"cover": null}` |
| `POST /characters/rename {character, name}` | `{character, name, original, renamed}` |
| `PUT /chapters/<n>/title {title?, subtitle?, revert?}` | `{chapterId, title, subtitle, fullTitle}` |
| `GET /music` | `{package: true, hasMusic, enabled, levelDb, defaultLevelDb, cues: [{key, chapterId, chapter, start, end, title, creator, silenced, pinned?: true}]}` |
| `PUT /music {enabled?, levelDb?, silence?: {key: bool}, pins?: {key: "local:<sha1>" \| null}}` | the same view; any other key -> 400. A pin copies the track's file from this device's "Nhạc của tôi" into the book folder (400 "Bài này không còn trong Nhạc của tôi" when it is gone); `null` goes back to the producer's track and drops the file |
| `GET /music/scenes/<cue key>/alternatives` | `{key, alternatives: [], mine: [{link, title, creator, attribution: "", duration, analysed, fits: false}]}` - a packaged cue has no mood to score, so only "Nhạc của tôi" (every track but the one in use) is offered; 404 for an unknown cue |
| `GET /api/music/local`, `DELETE /api/music/local/<sha1>`, `POST /api/music/local/analyze` | this device's "Nhạc của tôi" (docs/MUSIC_IMPORT.md) - the phone answers them in `LocalStudio.kt` with the desktop's JSON |
| `GET /edits` | `{applied: N, waiting: 0}` (workshop: `waiting` = edits from a file awaiting "áp vào dự án?") |
| `DELETE /edits` | `{applied: 0, waiting: 0}` |
| `GET /cast`, `GET /chapters/<n>/script` | the overlaid cast / script |
| `POST /save {as?: "abook"}` (desktop) | `{file, folder, size, edits}`; `as: "abookproj"` -> a `.abookproj` (P3); no `as` keeps the file type the book came in |
| `POST /edits/fold` (workshop only) | `{applied, skipped, music, requests}` (`requests`: wishes turned into pending requests) |

Errors are `{"error": "<Vietnamese sentence>"}` with 400 / 404 / 409 (`ValueError` -> 400).

## Saving and file format v4

`bookfile.repack(folder, out)`: the book layer byte for byte (hashes already known are not recomputed), plus `edits.json`
and `edits/cover.jpg` when there are edits; then `package.version` is 4 (otherwise the lowest version that fits: 1 / 2 / 3).
`package.files` is recomputed over every entry; `manifest.json` (Readium) is regenerated from the overlaid book. Android:
`BookDocumentWriter.write(bookDir, out)` does the same with `ZipOutputStream` (mimetype first and stored, `.mp3` / `.wav` /
`.jpg` stored with CRC). `.abook` v4 rejects `project/`, `sources/`, `views/` (unknown names). "Lưu thành .abookproj" from a
no-workshop book writes a "waiting for its workshop" project file (P3, below).

Re-importing the same book never wipes edits: `BookFile.extract` merges the folder's `edits.json` with the file's (local
wins); an "existing" book adopts the file's edits in place (`book_edits.adopt`). Android `BookFileImport` does the same.

## Producer fold

Opening an `.abook` that fingerprint-matches one of this computer's projects and carries `edits.json`: the edits are stashed
(`edits_incoming.json`) and `open-book-file` answers `{how: "project", edits: N}`; the UI shows "N thay đổi - áp vào dự
án?" as a toast with an action -> `POST /edits/fold` -> `book_edits.fold` (the existing writers: `store.set_display_title`,
`covers.save_cover_bytes`, `names.set_name`, `store.set_chapter_title`, `music_plan.write_overrides`; silenced cues map back
to scenes by chapter + start; music pins of imported tracks too: `stash_incoming` copies the pinned files out of the opened book into
`edits_incoming_music/`, `fold` imports each into this machine's "Nhạc của tôi" (`LocalMusic.import_file`, same sha1 dedupe,
title/creator from the edit layer when the file has none) and writes the pin for the cue's scenes via `write_overrides`; a pin
whose file is missing / wrong / whose cue is gone is skipped and its reason goes to `reasons`). Nothing is applied without the click; "Bỏ qua" = `DELETE /edits`.

## P2a - wishes (W class) on a book without a workshop

A listener on a book with no workshop (any `.abook`, desktop or phone) can still ask for the edits that need a Studio run.
They are only RECORDED: `edits.json` gets a `wishes` section whose entries have exactly the shapes of `overrides.json`
(`listener_overrides.py`); they are never applied to audio, nor to any text the listener sees. The listener sees
"Đang chờ Studio" marks (cast row: `pendingVoice`; the "Việc đang chờ Studio" list), and "Lưu" / "Lưu thành" carry them.

```
"wishes": {"pronunciations": {"<surface_key>": {"surface", "spoken_form", "requested_at", "replaced"?}},
           "speakers":       {"<stableId>": {"speaker", "text_sha256", "requested_at", "new"?: {"gender"}, "replaced"?}},
           "lines":          {"<stableId>": {"text_sha256", "kind", "emotion", "intensity", "spoken"?, "requested_at"}},
           "voices":         {"<CHARACTER_KEY>": {"preset", "gender", "avoid", "requested_at", "replaced"?}},
           "retakes":        {"<stableId>": {"text_sha256", "requested_at"}},
           "aliases":        [{"alias", "person", "at"}]}                       each section optional
```

Code: Python `abook/webui/book_wishes.py` (validate/merge/count, the writers, `pending_details`, `fold`), Kotlin `BookWishes.kt`
(+ `VietnameseReading.kt`: the syllable validator `spelling` uses). Both read the same fixtures (`edits/wishes*.json`,
`invalid/wishes_*`, `merge/wishes_*`, `contract/wishes_*`, all generated by `tests/book_edits_fixtures.py`).

- **Writers do not copy Studio's logic.** Python builds a temp folder holding `overrides.json` with the current wishes, CALLS the
  real `listener_overrides.request_*` / `withdraw_requests` / `cancel_retake` on it and reads the result back (so the entry shape,
  the "replaced" memory and Hoàn tác are Studio's own; the locked files are untouched). Kotlin re-implements those few writers and
  is held to the same JSON by the contract fixtures (`"$requestedAt#N"` stands for the clock stamped by step N).
- **Same routes, same JSON** (Python server for a package book, `LocalStudio.kt` on the phone): `POST /pronunciation`, `/speaker`,
  `/line`, `/voice`, `/review`, `/characters/merge`, `/chapters/<n>/retake`, `GET /pending-changes`, `POST /pending-changes/withdraw`,
  `GET /wishes` (the reader's per-line view, below);
  `GET /pronunciations/reach?surface=` (before saving a word reading: lines with the word, recorded lines that would be re-recorded -
  `name_readings.package_reading_reach`; `blocked` counts the lines whose word the producer turns into a pause or a word before looking up readings, on the phone too: `SpokenSymbols.toWords` = `spoken_symbols_to_words`, shared cases in `spoken_symbols.json`);
  `GET /edits` -> `{applied, waiting: 0, wishes}`. Validation uses the script segments (`stableId` + `textSha256`) and `cast.json`
  instead of SQLite; the Vietnamese error sentences are the workshop's. Not on a package: `bracketRule` / `everywhere` (they need
  the analysis database) are ignored; `/review` records only the retake; `/voice` with neither preset nor gender is refused.
- **One click = one change**: `speakers` and `retakes` entries with an equal `requested_at` count and withdraw as one. `count()` =
  applied edits + wishes; `manifest.wishes` (also `listen` JSON `wishes`) says how many of the N are wishes.
- **Untrusted file**: `validate` is as strict as phase 1 (exact keys and types, clean text, caps - 2000 pronunciations / lines /
  voices / aliases, 5000 speakers / retakes - `intensity` 0..3, `requested_at` finite and positive; any violation refuses the whole
  file). `edits.json` stays <= 1 MiB and a writer that would exceed it answers `TOO_BIG` instead of writing a file it could not read.
- **Merge on re-import**: union by entry key, the local entry wins per key, aliases are unioned, and if the union would exceed the
  caps the local wishes alone are kept. There are no tombstones: withdrawing a wish is local only - re-importing a file that still
  holds it brings it back.
- **Producer fold** (`POST /edits/fold` -> `book_edits.fold` -> `book_wishes.fold`): each wish becomes a request through the CALLED
  `listener_overrides.request_*` writers, `requested_at` re-stamped (now + index * 1e-3 per distinct original click, so clicks keep
  their order and the phone's clock skew does not matter), pre-checked with `store.*_request_problem`; the ones that no longer fit
  the project are skipped. Response `{applied, skipped, music, requests}`; the requests then sit in the normal pending list.
- **`GET /wishes`** (same JSON on the Python server and `LocalStudio.kt`; `book_wishes.by_line` / `BookWishes.byLine`; contract case
  `wishes_by_line`): what the reader marks "đang chờ Studio" - `{"pronunciations": [{key, surface, spokenForm, requestedAt}],
  "lines": {"<stableId>": {"speaker"?: {name, shown, requestedAt}, "delivery"?: {kind, emotion, intensity, spoken?, requestedAt},
  "retake"?: {requestedAt}}}}`. `shown` is the name the listener sees (`displayName`, "người kể", or the typed name); nothing is
  checked against the book (a line that is gone is simply never asked for). A workshop book answers it empty (its requests live in
  `overrides.json`).
- **UI** (`ui/src`): on a book without a workshop the cast tab offers "Đổi giới tính" and "Gộp vào…" (`GenderDialog` / `MergeDialog`
  with `waiting`), the book menu shows "Việc đang chờ Studio (N)" (`listen/WishesDialog.tsx`, sharing `PendingList` with
  "Áp dụng thay đổi"), and the producer's fold toast reports `requests`. **Per line**, in the reader (`listen/ReaderScreen.tsx`,
  desktop and phone - the same screen): tap a sentence -> "Sửa câu này" (`listen/LineWishes.tsx`) opens one dialog with who says it
  (`SpeakerMenu`), kind / emotion / spoken text (`DeliveryMenu`), the reading of one word of the line (`EditReading`, picked from the
  line's own words - a book without a workshop has no name list), and retake the line (`POST /review`). These are the very menus of
  Studio's script tab (exported from `studio/ScriptTab.tsx` / `NameReadings.tsx`), so the rules and words are shared; only the write
  differs. A line with something waiting carries a clock mark in the text, and the dialog lists each waiting item with "Bỏ"
  (`POST /pending-changes/withdraw`) under the `WAITING_STUDIO` sentence; speaker and reading toasts offer "Hoàn tác". Greyed, with
  the reason, never hidden: "Nghe thử" and "Dùng cho mọi sách" in the reading editor (they need a workshop / the computer's shared
  list), speaker on a narration line, retake in a chapter with no audio, a line without `stableId` (a file packed by an old Studio),
  and the whole button on a streamed ("link") book (`LINK_BOOK`) or a workshop book without Studio. A workshop book with Studio gets
  "Sửa trong Studio" (desktop: the same line in the script tab). `shared/capabilities.ts`: `lineEditing(caps)` decides which.
  `POST /pending-changes/withdraw` is not propagated through re-import (see above).

## P2b - the sync edits inbox (phone -> computer)

A book the phone DOWNLOADED from its paired computer (`Store.computerBooks` with a `book.json`) is now editable on the phone like an
imported `.abook`: `LocalStudio` accepts it (`editable`), `edits.json` + `edits/cover.jpg` + pinned `music/<sha1>.<ext>` are written next
to the downloaded files, the overlay shows. Capabilities gain `sync` (`{toolchain, workshop, link, sync}`): `sync` = downloaded from the
main computer (editable, edits go home; no "Lưu"/"Lưu thành" - the book belongs to the computer), `link` = not editable here (streamed
and not downloaded, or a book of another paired device - `source`). Streamed books became editable too in P2d (below).

**Wire format.** `POST /sync/v1/books/<id>/edits`, `Content-Type: application/zip`, body = a zip holding exactly `edits.json`, `edits/cover.jpg`
(iff `cover` is an object) and `music/<sha1>.<ext>` (iff pinned). Same TLS-pinned link and device token as every `/sync/v1` route; <= 150 MiB
(`edits_inbox.MAX_PACKAGE_BYTES`, `Content-Length` required, 413 before reading). Reply `{applied, skipped, music, requests, waiting,
skippedWishes, conflicts: [{kind, key, label}], reasons?}`. `GET .../edits` -> `{waiting}` (this device's inbox items). 400 = package refused,
nothing applied (message is the Vietnamese sentence), 404 unknown book, 409 not a project, 415 not a zip, 401 not paired.

**Untrusted input.** `edits_inbox.read_package` allows only those member names (no duplicates, no encryption, total size and per-track caps) and
runs `book_edits.read_layer` - the very gate `BookFile` uses for a stranger's `.abook` v4 (`edits.json` strict `validate`, pinned files present
and nothing else under `music/`, cover iff object, JPEG, <= 8 MiB). One violation refuses the whole package. Only a book in the library that is
a project (`store.is_project`) is accepted.

**Computer side (`webui/edits_inbox.py`).**
- L edits fold at once through `book_edits.fold_edits` - the producer fold of P1 refactored so both callers share it (`fold` = stash -> `fold_edits`;
  the sync path passes the cover bytes and the temp dir of the pinned tracks). Pins are imported into "Nhạc của tôi" (`SyncApp.my_music`) and the
  music plan is rebuilt (`after_edits` -> `App._music_after_change`). Nothing touches the open-a-file stash (`edits_incoming.json`).
- Wishes: `may_produce` = the global `remoteStudio` switch AND the device's `studio` permission (the same two conditions as remote Studio
  production). True -> `book_wishes.fold` (real requests in `overrides.json`, `requested_at` re-stamped). False -> the APPROVAL INBOX
  `edits_inbox.json` next to the project: `{devices: {<device id>: {name, at, wishes}}, recent: [...]}`, `wishes` in the `edits.json` shape,
  merged per key with the newer push winning (`book_wishes.merge`). Never auto-applied. An inbox "item" = one click (`speakers`/`retakes` with
  equal `requested_at` are one; each pronunciation / line / voice / alias is one); id `"<section>:<first key>"`.
- Decisions (desktop only; not in `remote_studio.ALLOWED`): `GET /api/books/<id>/edits-inbox` -> `{devices: [{id, name, at, items: [{id, kind,
  label, chapter?, lines, section, keys, requestedAt}]}], waiting, recent}` (labels reuse `store.label_*`, people via `store.person_label`);
  `POST .../edits-inbox/apply {device, items?}` -> `book_wishes.fold` on exactly those entries -> `{requests, skipped, left}` (a wish the project
  no longer fits is skipped and counted); `POST .../edits-inbox/skip {device, items?}` -> `{removed, left}`. `items` absent = the whole device.
- Conflicts (last-writer-wins per key): the computer remembers, per device, the values it last folded from it (`edits_synced.json`). A key is
  a CONFLICT only if the computer already has its own value for it (title override, own cover, renamed character, chapter title, non-default
  music on/off or level) that differs from the incoming value AND from what this device sent last time - i.e. somebody else changed it since.
  The phone's value still wins; the labels come back in `conflicts` and are kept in `recent` (last 10 pushes). Silenced cues are a union and
  pins just overwrite: they never conflict.
- UI: `studio/PhoneEdits.tsx` at the top of the project's "Việc cần duyệt" tab (and added to its count): per device "Áp dụng tất cả" / "Bỏ qua
  tất cả", per item Áp dụng / Bỏ qua, and "Điện thoại đã gửi gần đây" with conflicts. Hidden on remote Studio.

**Phone side (`EditsSync.kt`).** `snapshot` (edits + cover bytes; a missing cover / pinned file is an explained error, never silently dropped) ->
`writePackage` (zip in `Store.root/edits_out_<id>.zip`, streamed from disk by `SyncLink.request(upload = file)`) -> reply -> refresh the book from
the computer (`LibraryPlugin.downloadBook`, no "Đã tải xong" toast) -> `BookEdits.subtract(sent, sentCover)` removes exactly what was sent (a key
the listener changed meanwhile - different value, different cover bytes - stays; sent pinned tracks' files are dropped; wishes are removed too: they
now live on the computer as requests or inbox items) -> state. State file `sync_edits.json` in the book folder (NOT in `edits.json`, which stays
free of device info): `{state: "sent"|"error", at, applied, skipped, requests, waiting, skippedWishes, conflicts[], error?}`; `Store.shown` adds
`editsSync: {pending, last}` to every downloaded computer book (`pending` = `BookEdits.count`). Triggers: `LibraryPlugin.studio` after any
successful non-GET edit -> `EditsSync.schedule` (4 s debounce, single-thread executor, retries after 60 s and 300 s then waits for the next
trigger); `remoteLibrary` -> `scheduleAllPending`; the menu item "Gửi về máy tính" -> `EbookLibrary.sendEdits` (rejects with the reason; edits
stay). Background results fire the `editsSync` listener event (`android/downloads.ts` `watchEditsSync`).
UI: `listen/SendEdits.tsx` - `EditsSyncBanner` under the title (`shared/editsSync.ts` `editsSyncNote`: pending / error with reason / sent with
what the computer did, waiting items "chưa làm gì cho tới khi chủ máy đồng ý", conflicts) and `SendEditsItem` in the book menu (greyed with the
reason when nothing is pending).

**Not covered.** The desktop as a CLIENT (a book streamed from another computer - `remote_books` - stays read-only on the desktop; no push);
books shared by a phone (`LibraryServer.kt`) do not accept pushes; the inbox cannot be decided from remote Studio.

## P2d - editing a streamed book and a book of another paired device (phone, 09-10)

The phone no longer answers 409 for books it does not hold in full. `LocalStudio.editable` accepts every book with a package on the phone:
`book.json` (downloaded / opened from a file) or `stream.json` (streamed, not downloaded). `BookEdits.rawBook` falls back to `stream.json`, so
`edits.json` / `edits/cover.jpg` / pinned `music/` sit next to it exactly as for a downloaded book; `Store.streamed` / `playableManifest` /
`playableBooks` lay the overlay on streamed books too (title, cover, chapters, music show in the library and player). Where the edits go
(`Store.homeOf`, `Store.editDestination`):

- the main computer, streamed or downloaded: `sync` (unchanged wire format). After the computer accepts, a downloaded book is re-downloaded; a
  streamed one only re-fetches `stream.json` and the cover (`LibraryPlugin.refreshAfterPush`) - never the whole book.
- another paired COMPUTER (`Peers`, library reply `kind: "computer"` remembered in the peer record; the manifest carries `sourceKind`): `sync`
  too - the same zip goes to `POST /sync/v1/books/<remoteId>/edits` over that peer's pinned link (`Peers.request(upload=)`).
- another paired PHONE (or a peer whose kind is not known yet): `local` - editable, never sent (a phone's `LibraryServer` takes no edits), the
  page says "N thay đổi chỉ có trên điện thoại này" (`LocalEditsBanner`); no "Lưu / Chia sẻ" for it; per-line wishes are greyed with the
  reason (nobody could carry them out).

Capabilities gain `local`; the phone never reports `link: true` any more (the desktop still does for a phone-shared book, which it cannot
edit). Unpairing a peer deletes its streamed books' folders, so it never does so silently while edits are unsent: `Peers.unsent(key)` counts the
unsent changes of those streamed books (downloaded books stay with their edits), `Peers.forget` refuses with the count unless the caller says
`discard`, and `peerForget({send: true})` first pushes every book home (`Peers.sendUnsent` -> `EditsSync.pushNow`; one failure stops before anything
is removed). The page (`DevicesScreen` -> `shared/useUnpair` + `UnpairDialog`, copy in `shared/unpair.ts`) asks first when `peerUnsent` reports
changes: "Gửi trước rồi gỡ" (only when the peer is a computer that answers), "Vẫn gỡ, bỏ thay đổi", "Huỷ". The desktop has the same box for
"Máy tính khác" (`remote_books.unsent_edits` / `send_unsent` / `Computers.forget(discard=)`, `GET /api/computers/<id>/unsent`,
`DELETE /api/computers/<id>?edits=send|discard`; a bare DELETE with unsent edits answers 409). Not offered: "save as a book of my own" - a streamed
book has no audio on the phone, so keeping it would mean downloading the whole book first and re-homing it as a standalone one (own id, no
`source`, edits layered on a full package), which is a separate feature. Disconnecting the main computer (`unpair`) deletes no book, so it asks nothing. `EditsSync.scheduleAllPending` walks every book with a package
(`Store.bookIds`) instead of only downloaded main-computer books.

## Not built (later phases)

Swapping a cue to a CATALOG track on the phone (nor on the desktop, for a book without a workshop - see P4) (only the listener's
own tracks can be pinned to a packaged book - there is no catalogue offline and no mood to rank by); an in-place "Lưu" that overwrites the original file (desktop "Lưu" writes `Đã xuất/<title>.abook` or `.abookproj`,
Android asks where with the system "create document" picker).

## P3 - `.abookproj` version 3 (built 03-10)

Format reference: `docs/ABOOKPROJ_FILE_FORMAT.md`. Code: Python `webui/projectfile.py` (+ `project_views.py`, `workshop.py`, `packages.py`,
`fingerprints.py`, shared helpers in `bookfile.py`), Kotlin `ProjectDocument.kt` (shared rules, `project.json` kept in the book folder),
`BookFileImport.kt` (the reader: both mimetypes), `BookDocumentWriter.kt` (`write(dir, out, asProject)`), `LocalStudio.kt` (views routes),
`LibraryPlugin.saveBook({id, as})`. Version 1 and 2 of the file are not read (the app is unreleased; the format version went from the
development 2 to 3 cleanly).

**What existed before.** The listening layer inside a project file and its Android import (chapter audio addressed at
`project/output/chapters/...`, one-way) were there; chapter MP3s were already stored once. What was missing: the same bytes still
occurred twice for the voice samples (`samples/n.wav` and `project/work/...wav`) and the cover; there was no way to keep or save a
project on the phone; no marker; no same-project check on open.

**Dedupe = aliases.** `aliases_for(described)` (Python) / `ProjectDocument.aliasesFor` (Kotlin): media entries with equal size + SHA-256
collapse to one real entry (listening-layer name preferred, else first by name); the others are listed in `project.json` `aliases` and not
written. Chapters now use the very `.abook` names (`chapters/x.mp3`, a `book.json` identical to the one of an `.abook`), which removed the
`audio_entry` special case from `bookfile.listening_layer` and the `relocateChapters` hack on the phone. Readers resolve aliases when they
read bytes (`ProjectFile.read/copy_member/_copy_checked`, `book_edits.read_layer` through `_Resolved`; Kotlin `ProjectLayout.resolve`). Hashing is
done once per file on disk (`_described` caches by real path), so the chapter MP3 is not hashed twice.

**Views.** `views/work.json|casting.json|names.json` = the very JSON of `GET /work`, `/casting`, `/pronunciations`, taken by
`project_views.snapshot` (a view that fails is left out; a backup never fails because of a snapshot). A book imported from a project file
answers those routes from the snapshot (Python `Handler._view` for a package book, `LocalStudio.projectView`), 404 when there is none;
`/casting/<n>` (per-line detail) is not snapshotted. UI: "Việc của xưởng (chỉ đọc)" in the book menu (`listen/ProjectFileItems.tsx`), same on both platforms.

**One book, three kinds of folder.** An imported book folder may hold nothing extra (from `.abook`), or `project.json` (verbatim) +
`views/` (+ `project/` + `sources/` byte for byte when `workshop` is `present`) (from `.abookproj`). `packages.workshop_state/project_file`
(and `ProjectDocument.info`, in `Store.shown`) expose `projectFile: {workshop, views, built?}` in the listen book JSON. "Lưu" keeps the file type
(server `POST /save` with no `as`, `saveBook` with no `as`); "Lưu thành..." offers both. `projectfile.repack(folder, out)` / `BookDocumentWriter(asProject)` write
the book layer (`bookfile.book_layer` - the same function `bookfile.repack` uses) + edit layer + the kept workshop. A folder without
`project.json` becomes `workshop: "pending"`. `repack` never opens `project.sqlite3`; aliased `project/` entries are re-derived from sizes + hashes.

**Open on a computer** (`App.open_project_file`): Studio present + workshop present -> if every chapter of the file is byte-identical to a chapter
of an existing project, that project is the same project (no duplicate): the file edits are stashed (`book_edits.stash_incoming`) and the
existing "N thay đổi - áp vào dự án?" toast offers the fold (`how: "project"`); otherwise a new project (`how: "studio"`, edits stashed too).
Workshop pending, or no Studio on this machine -> imported as a book (`packages.import_opened`, shared with `.abook`), workshop kept in the
folder. A project file for a book already imported from an `.abook` replaces it (local edits merged) so it gains the marker.

**"Dựng xưởng"** (`POST /api/books/<id>/workshop`, `workshop.build`): pending book -> new project through the same `_create_book` as the new-book
wizard; chapter text from the `sources/` of the file if present else rebuilt from `scripts/`; voices seeded by recreating the profile from the
`cast.json` voice key with `character_registry.voice_profile_spec` and pinning it (`ProjectDB.upsert_voice_profile` /
`set_locked_character_voice` - CALLED, never edited); display names via `names.set_name`; cover; wishes through `book_wishes.fold`
(wishes tied to a stableId drop out and are counted). `workshop_built.json` in the book folder remembers the project so the menu offers "Mở xưởng đã
dựng". Lost, said in the menu text: sources (unless included), analysis history, recorded lines, seeds, candidates; all audio is produced again.

**Shared fixtures.** `tests/fixtures/book_edits/written/`: `python_workshop.abookproj` (aliases, views, sources; local paths rewritten to neutral ones and the
sqlite vacuumed), `python_pending.abookproj` (base + `everything` edits), and the Kotlin-written `kotlin_workshop.abookproj`, `kotlin_pending.abookproj`
(copied from `app/build/` after `:app:testDebugUnitTest`). Python checks the Kotlin files (`tests/test_project_file_workshop.py`), Kotlin imports the
Python ones and writes them again (`BookFileImportTest`, `BookDocumentWriterTest`, `LocalStudioTest`).

**Limits / decisions to revisit.**
- The phone keeps the whole workshop (GBs for a long project) next to the listening layer: the price of saving a `.abookproj` without opening the database.
  The aliases keep the chapter audio single, but per-line WAVs and candidates are on the phone too.
- A `present` workshop on a machine without Studio is editable (L edits and wishes, as for an `.abook`) but nothing of it can run.
- The text rebuilt for "Dựng xưởng" is the text of the scripts joined by paragraph: close to, but not, the original source.
- Assumptions that a later "layered book" (text only -> analysed -> cast -> partial audio) will have to relax. P3 kept them out of the new code where it
  was cheap (a project file does not require any chapter with audio; `BookDocumentWriter(asProject)` does not either), but these remain:
  `bookfile.listening_layer` / `projectfile._listening_book` return no `book.json` when no chapter has audio (a project with scripts but no
  audio has no listening layer); `content_key` / `fingerprints.shared_chapters` / `Store.findByChapters` identify a book by its chapter AUDIO
  hashes, so text-only books have no identity and would all collide on one folder; `workshop._sources` rebuilds text from `scripts/`; the `.abook`
  writers (`bookfile._seal`, `BookDocumentWriter.write`) still refuse a book without audio; aliases are media-only (text layers are not deduplicated).
  **Fixed 03-10 by the text-only book (format version 5, docs/LISTEN_ANYTHING.md section 1)**: `listening_layer` / `_listening_book` produce a layer from chapter sources
  when there is no audio; `content_key` / `fingerprints` / `Store.findByChapters` fall back to the hashes of the chapter texts (`identity_prints`); the writers are
  `bookfile.seal` / `BookDocumentWriter.seal` and accept a book with texts and no audio; `workshop._sources` copies `texts/<n>.txt`. Still open: aliases stay media-only,
  and a book that has only SOME chapters as text (a mix) is not written by any producer yet.

# What P4 built (phone: music swap, cover web search - 03-10)

## Music swap / re-pick: nothing to port, and why

The plan said "phone later = TS port of `music_select`". Checked against the code, there is nothing to rank, on either platform:

- `music_select.rank` scores a SCENE (valence / arousal / tension / sd / confidence, from the analysis of the text) against catalogue
  tracks. A packaged book (`.abook`, `.abookproj` on the phone) carries only the producer's cues (`start`, `end`, `track`, `gainDb`,
  and since 2026-11-17 the scene's 13 emotion intensities `emotions` for "Vì sao bài này"): no valence / arousal / tension to rank with. The desktop therefore does not rank for a book without a workshop either: `server._packaged_alternatives` answers
  `alternatives: []` and only the "Nhạc của tôi" group. That is exactly what P1 built on the phone (`LocalStudio.alternatives`, contract
  case `music_pins`), so "Đổi bài" for a book without a workshop is already the same on both platforms: swap a cue to one of the
  listener's own tracks, stored as an `edits.json` `music.pins` entry (L edit), folded by the producer. "Chọn lại nhạc" (re-pick the whole
  plan) needs the analysis and the catalogue, i.e. a workshop - it stays in Studio (class T).
- The phone caches no catalogue (no manifest, no `cells/`; `MusicStore` only holds imported tracks), so there is no candidate set to
  rank even if cues carried a mood.
- What a catalogue swap would need is a format change, not a port: the producer would have to write each cue's scene mood into the book
  layer (`music.chapters[].valence/arousal/tension`, additive) and the phone would need the catalogue cells. Not built: it touches
  `.abook` v4 (P3's territory), and old files would never have it. If wanted later: add the fields in `music_plan.package`, port
  `music_select.rank` to Kotlin with goldens from Python (same shape as `tests/cover_search_fixtures.py`), fetch `manifest.json` + the
  needed `cells/<v>_<a>.json` over HTTPS. No vocal detection or any other gate on imported tracks, ever (owner rule).

## Cover web search

Same three public sources as the desktop (iTunes, Open Library, Google Books), same JSON, on a book without a workshop:

| Request | Response |
|---|---|
| `GET /api/books/<id>/cover/search?q=` | `{query, results: [{provider, title, author, thumb, url}], failed: ["itunes" | "open_library" | "google_books"]}` (<= 30 results, one per image URL) |
| `PUT /api/books/<id>/cover {url}` | `{"cover": {color, width, height, version}}` - the image is downloaded by the phone, written to `edits/cover.jpg` through the same `BookEdits.setCover` as a picked file |

- **Code**: `CoverSearch.kt` (port of `webui/cover_search.py`), `LocalStudio.kt` (`GET /cover/search`, `PUT /cover {url}`, both run OUTSIDE
  the edit lock so a slow source never blocks other edits), `ui/src/shared/CoverSearch.tsx` (`CoverSearchDialog`, now shared by Studio's
  `CoverEditor` and by "Sửa sách" in `listen/EditBook.tsx`, which is how the desktop gets it for a package book too - the server already
  accepted `{url}` for packages). Query-string parameters of a GET travel in `body` over the phone transport
  (`android/localStudio.ts`; the native core ignores `?...`).
- **Goldens**: `tests/cover_search_fixtures.py` runs Python's `search()` on canned provider answers (all three sources, duplicates,
  foreign hosts, missing art, a failing source, the iTunes "ebook" half failing, query cleaning and encoding, the 30 cap) and writes
  `tests/fixtures/cover_search/cases.json`; `tests/test_cover_search_fixtures.py` fails if the committed file is not what Python answers
  today; `CoverSearchTest.kt` replays every case against a fake `CoverSearch.Http` and demands the same URLs requested, the same JSON,
  the same allow-list decisions. The network is never touched by a test.
- **Limits are Python's**: image hosts only `is<N>-ssl.mzstatic.com`, `covers.openlibrary.org`, `books.google.com`,
  `books.googleusercontent.com`, HTTPS only; <= 16 MiB (`Covers.MAX_UPLOAD_BYTES`, read +1 byte to see the overflow, "Ảnh quá lớn");
  min side 64 / max side 1400 / JPEG 88 by the codec (`CoverCodec`); the same Vietnamese refusal sentences. Stricter than Python on
  purpose: a URL with `user@`, a backslash, whitespace or a non-numeric port is refused (two URL parsers could disagree about the host),
  and every redirect hop must stay HTTPS (Open Library redirects its images to archive.org, so hops are not host-checked, as in Python).
- **Not covered**: a book that is streamed from another computer ("link") is not editable, so it has no search; the phone's image
  thumbnails are loaded by the WebView straight from the sources (there is no CSP), only the chosen image goes through the allow-list.
