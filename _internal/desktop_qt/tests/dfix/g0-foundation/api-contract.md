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
normal x/y/height changes from their displayed values. Moving ancestor transforms,
reduced-mode content-size changes and the full placement matrix remain acceptance
work; do not infer they passed from the normal relayout unit test.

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
There is one owner creation and one retained owner per LazyPopup. Owner caching
preserves owner jobs and exit state; there is no automatic owner eviction.

The complete Qt ensure audit found PlayerBar.qml:148 and tst_modal_layer.qml.
The test now waits for ready. G3 MUST migrate the former before integration:

    voice.ensure(owner => owner.fromAlert())

G3 must also scope the alert to its current Player session and cancel on teardown.
The old voice.ensure().fromAlert() is incompatible with nullable async readiness.
Do not merge this API into an integration branch without that consumer migration.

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

ContentSlide uses the same latest-intent serialization for inner page changes.
An interrupt coalesces the newest request and lets the current visual finish
naturally. It does not call complete(), _finish() or neutralize a visible page at
the event boundary. This preserves the shared-cover composite without readback.
It DOES NOT implement immediate composite retargeting. That stricter acceptance
criterion is still open. A normal transition paints one outgoing and one incoming
page. Push/Back is 300/200 ms; shared cover stays 350 ms both ways. Reduced mode
uses opacity-only movement <=120 ms with endpoints in [0,1].

The admission ceiling is 16 retained route entries, including roots and child routes.
The loading wrapper and a retiring outgoing owner are transient overhead; livePages
counts route entries, not every QObject/delegate in a page. Four
roots retain their unexported user/scroll state; there is no root TTL eviction.
This is an item ceiling, NOT a byte-bounded cache. A byte/TTL policy needs a
verified state-export contract from the screen owners before hidden roots can be
evicted. The 30-cycle 200-book fixture ended with four roots and zero pending
create/intent. Its RAM results are in evidence; they are not installed-app RAM.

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
narrow windows. Work-area signals refit ordinary windows. Full Windows outer-rect,
minimum-track, DPI/display and restore matrices remain unaccepted.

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
checks. Qt's threaded scene-graph animation driver conflicts with the synthetic
test clock in two native unit cases; their failures are preserved, not disabled.
The source commit is a tested component/API handoff, not full G0 acceptance. See
the final result for measured numbers and explicit remaining criteria.
