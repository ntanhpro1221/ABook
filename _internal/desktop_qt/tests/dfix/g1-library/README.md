# G1 library integration and local tests

Foundation dependency: `677f801d5888af98e43df545c021396241c49cb1` (API v1).

`ChapterList` enables product-default delegate reuse with `cacheBuffer: 0`.
`ChapterRow` handles the attached pooled/reused events for both chapter views.
It disables pooled input, releases descendant focus/tooltips, invalidates a
deferred click flag, stops unwanted Vu activity, and snaps transient visual
states only at the identity boundary. Normal live row changes retain animation.
The `pooling` signal lets the owning view close a menu before its anchor is
reassigned. The consumer must snapshot the chapter id/data before opening a menu.
G3 owns ChaptersPopover; it should consume ChapterList rather than force a
different reuse policy. No ChaptersModel API change is required.

BookPage uses G0 `contentAlive` for the chapter-menu Loader and clears its
snapshot only on `exitFinished`. `closed` remains an accepted close request.
Closing an anchored row during pooling detaches the anchor after requesting
close. Reopening relies on G0's lifetime generation to cancel a former exit.

LibraryModel adds `changedRows`, a QVariantList of current row indices notified
with `revisionChanged`. An identical successful polling payload clears the error
without changing revision or emitting dataChanged. Metadata changes on the same
shelf emit dataChanged only for changed rows. Structural changes still reset the
model. A consumer must take a full snapshot initially or after skipping a
revision; it may patch only changedRows after one consecutive revision. Removed
tail rows are represented by the current count. Legacy models without
changedRows retain the full-snapshot path in LibraryScreen.

Search preparation belongs to each LibraryScreen, retaining only entries for its
current books. Unchanged book objects reuse normalized search/natural-sort keys.
The four UI sort choices cache at most four arrays of current entries. No global
book/key history survives screen destruction. Input on shelves of at most 200
books is immediate; larger shelves coalesce typing for 30 ms with a generation
guard. Closing search cancels a pending query. Grouping and Unicode-whitespace
search semantics remain unchanged.

Build tests with the independent harness outside the checkout. Do not run the
application CMake pipeline or regenerate shared tokens/strings. Add
test_librarymodel.cpp and librarymodel.cpp/h to a local LibraryModelTests target;
run tst_library_pool.qml through a WidthTests built from this worktree. Run all
LibraryParity, BookJump, BookMusic, BookPlayerLink, ListeningRecords and
PackageRecordingReview cases without modifying the latter suites.

The package evidence directory contains the copied original probes, retargeted
sources, commands, raw logs and measurements. Test success alone does not certify
the strict AMD interval budget, end-to-end query budget, byte-bounded application
cache, or 30-cycle RAM criterion. Report these separately using current evidence.
