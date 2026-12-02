# G0 owned test namespace

- `tst_foundation.qml`: lifetime, interruption, reduced motion, bounded cache,
  activity, hit areas and WindowMode contracts. Run through WidthTests.
- `window_matrix.cpp`: explicit private-desktop Win32 geometry harness. Build
  G0WindowMatrixTests only; no default ctest entry can expose it accidentally.
- `api-contract.md`: additive API v1 contract and consumer migration notes.
- `tst_main_workarea.qml`: actual Main bindings and client shell bounds at
  3 resolutions x 3 scale-derived client areas x 2 themes. Uses the existing
  200-book stub and 24 valid music records; it does not assert native frame/DPI
  conversion or all content-owned text/delegate bounds.

Native runs must verify the thread desktop differs from the input desktop before
QGuiApplication. The matrix changes screen notifications only inside its process.
It does not switch desktops, change display settings, move the cursor or send
native input. The baseline build uses desktop-base WindowChrome and its original
960x600 Main minimum, preserving the same fixture and native assertions.

Round 4 adds weak readback observations in test_width.cpp, snapshot lifetime
regressions (Back, finish, hide and owner destruction), negative-origin work
areas and display notification/refit assertions. The native previous-version
control is built outside the repo from exact f6bbeaace WindowChrome sources.
No assertion or dataset is weakened for either control.

The shared Platform/WindowChrome test stubs now expose a configurable work area,
preserving the 1920x1080 default and keyboardNav=false/reset behavior. The Main
client-layout fixture models WindowChrome's decoration removal with a frameless
window. Native frame/min-track assertions remain in the separate real QWindowKit
matrix. Client geometry is inspected after render polish, not before anchors have
processed a resize notification.


Round 4 resumed adds test_windowchrome.cpp regressions for minimum-before-origin
fitting and display notification subscriptions. The full fractional-DPR
negative-origin native matrix remains unaccepted because its QScreen-only
notification does not move the native platform monitor. Its failing assertions
are preserved; no green whole-matrix claim is made.
