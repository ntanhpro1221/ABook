# G4 Studio lifecycle contract

Foundation API: G0 v1, commit 677f801d5888af98e43df545c021396241c49cb1.
Desktop comparison source: 9ce3fa805fb2b33d0629f205bd0fdbdc1bfb24a2.

StudioScreen creates its route bodies with asynchronous URL Loaders and the G0
incubation pump. Initial properties are provided with setSource before component
completion; assigning store afterward can miss a query's first load. The public
projectsScreenModel/projectsList/projectScreenList/newStore properties are nullable
until their owner is ready. Callers wait for readiness rather than forcing creation.

Retained owner ceilings per Studio root:

- One ProjectsScreen, while the current peer permits Studio access.
- One NewProjectStore draft, retained for revisiting the builder, replaced on peer change.
- One selected project or builder visual tree. ContentSlide owns the outgoing pixels.
- One list dialog owner after first use, one newest pending invocation and one pending
  Back layer. Back, hiding the list or destroying its owner cancels pending creation.
- One picker owner per live NewSource and one newest pending picker action.

These are owner ceilings, not a byte/TTL cache or a limit on backend jobs. The
current library's model payload remains in StudioStore. No screen data is exported
or evicted speculatively. G2 owns file jobs and NewProjectStore/NewProjectLogic.

Script popups keep their accepted line/script payload until exitFinished. Their
inner Loaders use contentAlive. A reopened popup uses G0's lifetime generation;
deferred focus restoration has a separate generation and cannot steal reopened focus.
Removed project delegates freeze their last payload, including when a replacement
with the same ID arrives before the outgoing delegate finishes fading.

CastSample sets Vu.wanted only for an active, nonloading, nonpaused preview. Its
loading spinner uses UiActivity. ProjectSteps and StudioChapterRow also state their
actual Vu demand. Visibility, effective opacity and Hidden/Minimized behavior remain
owned by G0's UiActivity/Vu. No player identity or audio path is changed.

ProjectScreen owns the main primary action. PrecastBanner and PrecastReview receive
the remaining primary budget. NewDrop gives the primary action to the currently
available source route; the create footer owns it after source readiness. Inline
template saving uses outline buttons. Closing source/footer surfaces relinquish
their primary budget immediately while their existing animation continues.

Run tst_studio_lifecycle.qml with the local Qt 6.11.3 WidthTests harness using
offscreen/software. The deterministic clock checks popup payload lifetime, cancelled
close/reopen, Back/Escape/outside dismissal, row removal/replacement, cancellation of
pending dialog/new-project work, preview activity and P3 empty-script semantics.
Studio1/2/4/6 regressions exercise the actual route/store trees, including remote
requests, source selection, volume split and Precast. Studio4 adds a whole-page
primary-action check in two themes at widths 480 and 1280.

Native timings and soak evidence are external to the repository. Offscreen clock
tests are not a native animation, frame presentation or installed-application RAM
certificate. NewProjectStore's IO-v1 migration must be integrated from G2 separately.
