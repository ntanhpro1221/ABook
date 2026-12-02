# Player and music regression checks

Run this directory with the locally built Qt 6.11.3 `WidthTests` target. The
fixtures use the real Player and QML components with fake network/audio and do
not start a Python host, a model or an audio device.

- `tst_player_music.qml`: keyed removal, retained exit payload, moving footer,
  tab continuity, reduced-motion fade, preview bounds, mini edge targets,
  pending-popup Back and voice-alert cancellation including a same-book reopen.
  The reduced player-page check observes opacity at the exact layout-change
  signal: the old geometry stays through fade-out, changes at zero opacity,
  and fades back in within the 120 ms clock.
- `tst_music_viewport.qml`: light/dark preview geometry for physical target
  sizes 1280x800, 1920x1080 and 2560x1440, plus a narrow 853x533 logical stress
  viewport and 853x501 (1280x752 target work area at 150%). Physical sizes are
  converted using the window's measured DPR.
  The fixture paints Theme.bg behind the screen so light/dark captures include
  the actual theme surface instead of the test window's default clear color.
  The 58-character title is a catalog boundary fixture; 247 characters are
  synthetic stress data. This does not emulate Windows work-area changes.
- `tst_music_soak.qml`: 30 remove/restore cycles, then 10 seconds idle; checks
  the delegate/pool count against the initial viewport population.
- `tst_window_integration.qml`: actual Main, MiniPlayer and NowPlaying share
  the Player, keep the cursor, reuse the warm owner and unload after Main's TTL.

Use offscreen/software for deterministic clock tests. Native runs require the
private-desktop verification in the harness before QGuiApplication, D3D11,
threaded rendering and an actual AMD adapter log. Do not use the synthetic
animation clock as a native frame-time measurement. Capture only the test's
own Qt surface; image `save()` is void, and the runner must verify output files.

The two music panes are created only after selection and retained for this
screen's lifetime. NowPlaying has 11 deferred popup slots; each retains at most
one owner and dies with NowPlaying. Main owns its existing 8000 ms TTL. These
are owner/item bounds, not a byte-bounded ScreenStack cache or installed-app RAM
claim. Root eviction still needs the G0 screen-state export contract.
