# G0 owned test namespace

- `tst_foundation.qml`: lifetime, interruption, reduced motion, bounded cache,
  activity, hit areas and WindowMode contracts. Run through WidthTests.
- `window_matrix.cpp`: explicit private-desktop Win32 geometry harness. Build
  G0WindowMatrixTests only; no default ctest entry can expose it accidentally.
- `api-contract.md`: additive API v1 contract and consumer migration notes.

Native runs must verify the thread desktop differs from the input desktop before
QGuiApplication. The matrix changes screen notifications only inside its process.
It does not switch desktops, change display settings, move the cursor or send
native input. The baseline build uses desktop-base WindowChrome and its original
960x600 Main minimum, preserving the same fixture and native assertions.
