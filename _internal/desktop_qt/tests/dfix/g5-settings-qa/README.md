# Settings and integrated desktop regression checks

Run this directory with the independently built Qt 6.11.3 WidthTests target.
The tests use the real QML components and fake network/audio dependencies.
They do not start a production host or change a listening profile.

Coverage includes:

- Azure region and saved-key placeholders at six widths in both themes, with
  the actual SDK placeholder's `truncated` property observed at runtime.
- Saved-key information wrapping outside the input, control borders, focus
  retention after resize, and switch edge/keyboard activation.
- Latest settings-group intent, content readiness after asynchronous creation,
  and nonzero choice widths and hit areas during asynchronous initialization.
- Usable unanchored popovers, source-link hit area, and deferred fixture I/O
  snapshots, cancellation, and the actual owner-destruction boundary.

`SettingsScreen.contentLoading` forwards SettingsBody loading.
`contentReady` also waits for navigation, the latest requested group, and the
body transition. `contentPage` exposes the current body for diagnostics. A
narrow settings landing page with no selected group has no ready content page.
These properties do not force synchronous construction or preload groups.

BackendTests separately verifies eight bounded, numeric startup milestones:
start, launch_resolved, process_started, host_ready, library_requested,
library_response, library_parsed, and library_model_ready. Repeated refreshes
do not grow or rewrite the map; a new start resets it. Existing readyMs keeps
its original spawn-to-Ready meaning. The fake HTTP host returns 200 books.
This is not a measurement of real host imports or JPEG startup latency.

The integration also registers Dfix2Io in the product manifest and wires G2's
raw Qt-window capture helper into WidthTests. `ABOOK_TEST_KEYBOARD_NAV=1` opts
the test Platform into keyboard navigation, including after reset. Without
that explicit flag, its default remains false. The shared DesktopApi fake
implements deferred IO-v1.1 delivery; actual worker limits and owner handling
are tested by DesktopApiTests, not simulated performance in this fake.

Native tests require a private Windows desktop verified before QGuiApplication.
Do not run them on the input desktop. The measurement harness uses AMD 610M,
D3D11/threaded, no vsync and a wall-clock animation driver because the hidden
desktop cannot supply normal presentation timing. Render completion and image
readback are not display FPS. Software deterministic animation checks remain
separate from real-time measurements.

The integration evidence records all original failures and probe adaptations.
No geometry, focus, listening-state, frame-budget, or quality assertion was
disabled. The historical resize test now waits for asynchronous content before
examining controls; the saved-key test checks the same complete message in its
new wrapping hint. P4's cast files and the quality implementation remain untouched.
