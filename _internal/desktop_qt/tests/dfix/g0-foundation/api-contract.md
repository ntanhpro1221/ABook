# G0 foundation API v1 - implementation handoff

Branch: dev/b181-desktop-g0-foundation. Baseline: 9ce3fa805fb2b33d0629f205bd0fdbdc1bfb24a2.
This branch implements the interfaces below. Integration still requires the
consumer migrations and remaining acceptance work listed here. IO-v1 belongs
to G2 and is not implemented or released by this commit.

## Modal and Popover

Keep open/show/close/dismiss. Popover also keeps closeNow. closed means an accepted
close request; it is never delayed until the end of the animation. Popover adds
closed/dismiss compatibly. readonly contentAlive is exactly open || shown > 0.
exitFinished is emitted once when an accepted exit reaches zero. Reopening
increments lifetimeGeneration and cancels the former completion. Popover also
rejects a delayed close-guard reply from a former lifetime.

Consumers bind inner Loader.active to contentAlive and retain their payload until
exitFinished. Migrating only the Loader does not preserve a cleared payload.
BookPage belongs to G1; ScriptTab/Cast popups belong to G4. Those files are not
modified here. closed keeps its former meaning for every existing listener.

Normal durations remain Modal 220/150 ms and Popover 120/90 ms. Reduced motion
uses fade <=120 ms with no translation or scale animation. Popover keeps its
initial placement side, constrains its height to that side's room and animates
normal x/y/height changes from their displayed values. A reduced-mode relayout retains the current rectangle, fades out in 60 ms,
commits the newest placement at zero opacity, and fades in in 60 ms. Geometry is
never interpolated in reduced mode. The placement clamp uses the bounded panel
height rather than the unbounded content height. Arbitrary moving ancestor
transforms remain outside the direct-anchor signal contract.

## LazyPopup

The Loader remains inactive until first use and asynchronous after activation.
ready means status Ready with a live owner; loading reflects asynchronous Loader
creation. open reflects accepted intent before readiness and owner.open afterward.
contentAlive includes a pending accepted open or the owner's remaining exit.

show/toggle/close/dismiss accept intent synchronously. They never force creation.
ensure(done) returns an already ready owner or null. If ready, done(owner) can run
before ensure returns. Otherwise it runs on GUI only for the still-current
generation. ensure() without a callback starts creation and returns item or null.
Close/dismiss cancels queued callbacks and pending open intent. Repeated show
coalesces, toggle operates on intent, errors clear pending work and emit failed.
Round 3 adds `capturePendingBack`, default false. When true, an accepted show
intent owns one cancellable Nav layer until its real owner is shown. Back cancels
the pending intent without closing the underlying route. Ready-owner closed and
close-guard semantics stay unchanged. G3 and G4 already provide caller-owned
pending layers and must leave this option false to avoid duplicate layers.
There is one owner creation and one retained owner per LazyPopup. Owner caching
preserves owner jobs and exit state; there is no automatic owner eviction.

The complete Qt ensure audit found PlayerBar.qml:148 and tst_modal_layer.qml.
The test now waits for ready. G3 MUST migrate the former before integration:

    voice.ensure(owner => owner.fromAlert())

G3 must also scope the alert to its current Player session and cancel on teardown.
The old voice.ensure().fromAlert() is incompatible with nullable async readiness.
REQUESTS.md from G3 reports that its own branch has completed this migration;
that is a consumer report, not an integrated-runtime verification in G0.
Integration must include that G3 change.

## ScreenStack

Keep show/push/pop/popToRoot/topPage/rootContent. topPage/rootContent return null
until the route exists and never construct synchronously. show(index, done) adds
a request-scoped GUI callback with the root content. Another route request cancels
an undelivered callback. main and sidebar readiness consumers migrate together.

loading includes a queued route, dispatch and incubation. ready means the selected
root is ready with no pending construction/intent; busy also includes movement.
sectionOrder defaults to [0,3,1,2]. All 12 section direction pairs use this rank.
There is at most one incubator and one latest pending route. Stale creation is
destroyed before it can be selected or deliver the request callback. Missing,
unready or failed components emit failed and retain the current scene.

Round 3 adds composite interruption without changing any v1 method or signal.
ScreenStack pauses the old clocks at the request boundary and asynchronously
captures its own Qt surface (including the shared cover). The latest generation
then retargets that single outgoing image toward the ready incoming page. No old
animation is completed. At most one capture is in flight; subsequent requests
coalesce during that capture. ContentSlide captures its common visual parent so
the old image and translated live content both survive interruption. The parent
must contain the source and ContentSlide, as in the existing callers; the overlay
clips its parent's captured rectangle. This performs GPU readback, not a promise
of zero capture latency. The event boundary and snapshot boundary are tested
separately. Capture/ready time is reported separately from GUI submit time.
Normal uninterrupted Push/Back remains 300/200 ms, shared cover 350 ms, and
reduced mode remains an opacity-only fade <=120 ms.

The route admission ceiling stays 16. Round 3 adds an opt-in hidden-root cache:

    property var navigationCache: ({
        costBytes: measuredConservativeRetainedBytes,
        canEvict: noOwnerJobsOrDirtyUnexportedState,
        save: () => serializableState,
        restore: state => restoreStateBeforePresentation(state)
    })

The cache admits only hidden roots of depth one. `canEvict` must include the
owner's pending jobs, payloads, draft and focus/scroll state. Export/restore is
synchronous and bounded; state must round-trip through JSON. Restore completes
before a recreated root can become selected. Failures retain the previous scene
and saved state. A generation change during restore discards that creation.
Unknown owners and deeper stacks are pinned; G0 never destroys their state.
G1/G3/G4/G5 own the screen declarations and must publish measured byte charges
and state hooks before their roots become evictable.

Additive controls: cacheByteLimit=16 MiB, cacheTtlMs=30000, stateByteLimit=256 KiB.
cachedBytes counts declared charges; savedStateBytes counts UTF-8 JSON bytes.
trimCache() expires eligible roots and applies LRU byte/item pressure. The timer
stops when no eligible hidden roots remain. cacheEvicted(index, reason) reports
`ttl` or `budget`. cacheRetained(index, reason) reports a pinned owner on
owner-busy, state-export-failed or state-byte-limit. Such an owner is never
discarded to make accounting look successful. pinnedPages is explicit excluded
residency; cachedBytes is
NOT total QObject memory or installed-app RAM. compositeBytes estimates the
current snapshot's uncompressed physical RGBA payload (DPR included), separate
from cache charges; one previous snapshot may coexist with its replacement until
the capture callback. GPU upload/staging and allocator overhead require process
RAM measurement. No source content is downsampled to meet a cache budget.

Main exposes a lightweight loading response. NowPlaying uses asynchronous Loader
creation, generation-guarded open intent, a cancellable pending Nav layer and the
existing 8000 ms closed-owner TTL. Player book/loaded changes and route generations
invalidate pending opening; cancellation deactivates creation if no owner exists.
Loader Loading notifications restart the shared pump after asynchronous compilation.
Dfix0Deferred accepts the latest action callback while
incubating; its dismiss cancels the pending invocation. Existing ready action
owners are retained. Generic popup owners still own their cancellation/dirty-job
policy.

Later.incubate(owner) is a shared GUI incubation pump for idle/secondary windows:
4 ms scheduling, at most 2 ms requested incubation budget per tick, no timer after
all construction finishes. Qt script/compilation/GC work is not preemptible by
that budget; it is not a hard 2 ms latency guarantee. Later.call remains the
owner/context-aware deferred-callback primitive.

## WindowMode and Main

Keep mini as the requested destination; transitioning means the current geometry
clock runs. expanded stays an accepted expansion notification. readonly
fullOpacity and miniOpacity come from one modeProgress and sum to one. Geometry
uses the same normalized clock. Reversal starts from the displayed rect/progress;
it never completes the old transition or saves an intermediate fullRect. Reduced
mode applies target geometry without tween and fades <=120 ms.

Main keeps full/mini surfaces alive while their opacity is positive and gates
input during movement. Player/audio identity is untouched. G3 consumes these
opacities in MiniPlayer as needed; actual Main plus G3 integration still needs
validation. Do not treat the two-surface audit fixture as the full application.

WindowChrome adds clientWorkArea(window) and fitRect(window, rect), in logical
coordinates including native frame margins. WindowMode accepts optional
fitGeometry(rect) and workArea properties; legacy callers fall back to Platform.
Main uses frame-aware bounds for initial/restore sizing and a compact sidebar on
narrow windows. Work-area signals refit ordinary windows. Round 3 measures the native platform geometry versus GetWindowRect because
QWindowKit can report Qt frameMargins=0 while Win32 still adds its invisible
border. Fit/minimum bounds round inward and reserve one logical far-edge pixel
for QScreen's native/logical rounding. Main refreshes bounds after attach and
normal restore; work-area/DPI changes refit the shell and retarget WindowMode.
The isolated native matrix uses real Win32/QWindowKit and process-local screen
notifications at Qt DPR 1/1.25/1.5; it never changes physical OS display settings.
GetDpiForWindow is logged independently: Qt scale-factor coverage must not be
misreported as changing the monitor's real Win32 DPI to 96/120/144.
Physical display removal and live user-DPI changes still require integration
validation. The geometry harness is not a complete Main+G3 content-layout audit.

## Navigation controls, hit areas and activity

PageSwitch preserves labels/index/picked, label, arrow/Home/End keys and accessible
tabs. Tabs use fixed text slots with a fading 2 px underline; no moving thumb.
FilterRow already uses options/value/picked with underline; these names stay.
ChoiceChip remains a value selector. G1/G3/G4/G5 migrate navigation callers with
their ownership; this patch does not convert every ChoiceChip into a tab.

Interactive and ValuePicker use Theme.focus. The Platform test stub has writable
keyboardNav with default/reset false. Focus tests explicitly enable it. NavItem
has role, name, checkable/checked and selected state. Switch paints 44x24 inside
a 44x32 hit item. ImportBox paints 16x16 inside 32x32. Fixed-size callers such as
AddBook's 20px declaration belong to G2 and still require migration.

Text-only Button busy/request state no longer changes its leading slot, label x
or implicit width. A bottom indicator uses existing padding. StateIcon preserves
the currently painted weights/scales across interruptions. It bounds old layers
to 32; at the bound it coalesces names until the current fade finishes naturally.
A settled icon releases all old layers.

UiActivity keeps wanted=true and adds still. Vu keeps still and adds wanted=true.
Running requires wanted, !still, positive ancestor opacity, effective visibility,
an attached window that is neither Hidden nor Minimized, and (for Vu) normal
motion. Focus loss alone does not stop visible activity. G4 wires CastSample's
wanted to actual preview demand; its opacity-zero path is already suppressed by
the shared predicate. No per-frame visibility polling is introduced.

## Integration exclusions and validation boundaries

No DesktopApi, Python backend, quality policy, generated tokens or P4 file is
changed. P4 still owns missing cast record, waiting for ACK, stale response/session
identity and peer owner validation. IO-v1 is independently published by G2:
imageDataAsync(file,done), fileBase64Async(local,done), cancelIo(jobId), GUI-once
{ok,data,error} callbacks, caller generation and bounded workers/queue.

Software deterministic motion tests and native real-time audits are different
checks. The test animation clock now borrows the native render loop driver's installed
slot and restores it afterward. install() alone had merely warned without
replacing the installed driver. The reduced Modal also polishes its hidden
positioners before opening; its geometry no longer recenters on the first
native frame. The former failures and new passing logs are both retained.
The source commit is a tested component/API handoff, not full G0 acceptance. See
the final result for measured numbers and explicit remaining criteria.

## Compatibility revision - round 3

This is an additive revision of the API v1 released at 677f801d5. Public method
names, nullable readiness, closed/exitFinished meanings, opacity properties and
consumer migration requirements remain unchanged. No consumer must adopt the
cache hooks to keep its existing state. Cache migration is required to claim
byte/TTL-bounded hidden-root residency for that owner.

## G4 scheduling request - investigation boundary

G4 reports a 200-row Studio list ready median of 2411.434 ms while GUI submit
remains bounded. Later's shared pump requests 2 ms every 4 ms and stops when
incubation ends. Neither compilation/JS nor a nested component completion can
be preempted by that request budget. No per-pump slice/gap trace was supplied,
so this report does not assign the full delay to scheduling or increase the
global budget. A source-level candidate in G4 ProjectsScreen is the cell's
`height: body.item ? body.item.height : 0` with an inner Loader: verify live
delegate admission and zero-height cells during incubation before tuning the
pump. This is an unverified hypothesis; G4 owns the delegate and full state
export. Record shell-ready, model-ready, first usable rows and incubation work
separately. G0 has not changed G4's files or claimed a completion improvement.

G1's selected-weight request is implemented additively in FilterRow: selected
text uses weightMedium (500), other labels use weightRegular (400). Each slot is
measured at weightMedium, so emphasis never changes the row geometry. Existing
options/value/picked, scrolling and keyboard behavior stay compatible.

Round 3 retention validation is not fully accepted. The 30-cycle interrupted
Back fixture ended at private WS 209.734 MiB versus baseline 185.621 MiB, above
the permitted 204.183 MiB. Commit and last-ten-cycle slopes passed. Composite
bytes and pending work returned to zero, which does not prove that allocator/
render resources meet the WS budget. No working-set trim or forced collection
was used. That soak preceded only the final FilterRow font-weight change; its
source delta is recorded. See the delivery report for all remaining criteria.

## Compatibility revision - round 4 snapshot ownership

API v1 entry points and lifecycle meanings remain unchanged. Snapshot images in
ScreenStack and ContentSlide now have an explicit QObject owner and release
boundary. `Later.ownGrab(owner, result)` adopts a completed QQuickItemGrabResult;
`Later.releaseGrab(result)` schedules its destruction after the current callback.
These are internal additive helpers: ship later.h and the QML changes together.
Clearing a QML var alone previously left the native image and grabber URL cache
eligible for a later JavaScript collection. No forced GC or working-set trim is
part of this fix. A snapshot stays alive throughout its visible transition,
including interrupted replacement. Completion, replacement, cancellation and
owner destruction release it. The weak-reference runtime regression checks actual
QQuickItemGrabResult destruction without requesting a collection.

WindowChrome also subscribes to displays added after attach, not just the screens
present at startup. Screen removal and migration invalidate cached frame margins
and trigger refitting. Repeated notification never duplicates screen signal
subscriptions. The expanded matrix covers negative screen origins and work areas
inset at the top/left. Its display notifications remain process-local; it does
not certify physical hotplug, a real OS DPI change, or complete Main+G3 layout.

The test Platform adds availableWorkArea with its previous 1920x1080 default;
reset restores that value and keyboardNav=false. The WindowChrome stub emits
workAreaChanged when this area changes. This enables actual Main restore/minimum
bindings and shell controls to be tested at the 1280x800@150% client viewport
without forcing minimumWidth=960 or changing the OS display. Native outer-frame
checks remain independent of this client-layout stub.

PendingIndicator adds delayMs=180, preserving its existing caller default.
Main opts into delayMs=0 for navigation and NowPlaying requests: pending feedback
is requested in the same call, rather than after the old 180 ms timer. Cancellation
stops that timer and cannot publish stale feedback. Fades use the existing
120/90 ms tokens (reduced <=120 ms), and UiActivity stops hidden/transparent
spinner work. No geometry animation is added. This removes a known intentional
delay; it does not certify changed pixels within 33 ms while non-preemptible
compilation/construction or external CPU load blocks the UI. G3's first-painted
criterion and G4's content-completion investigation remain open until measured.


## Round 4 resumed Q1 validation

fitRect now applies the bounded QWindow minimum before clamping the origin.
Otherwise a 1x1 request at a work-area edge is expanded by Windows only after
positioning, allowing its far edge to escape. The new WindowChrome regression
fails on the preceding implementation (1x1 instead of 320x240) and passes after
this change. No geometry assertion or minimum is disabled.

The expanded negative-origin native matrix exposed a simulation limit: a
QWindowSystemInterface geometry notification updates QScreen, but not the
Windows QPlatformScreen monitor origin. Qt's high-DPI conversion reads the latter.
Consequently fractional-DPR negative-origin rows do not represent a coherent
monitor configuration. Their failures remain in the evidence; no full native
negative-origin/DPI acceptance is claimed. The 100% native negative-origin rows,
positive-origin fractional-DPR rows, Main software negative-origin matrix and
notification subscriptions are separately reported. Physical OS DPI/hotplug
and combined Main+G3 content validation remain open.

G4's later REQUESTS reports that measured-height placeholders fixed its confirmed
zero-height-delegate admission defect on its own branch. G0 does not claim that
consumer change or its measured results. Root byte/state export is still absent.
