"""Reject new load-sensitive test sites across pytest, JVM, vitest and Qt."""
import json
import socket

import pytest

from scripts.flaky_patterns import BASELINE, Finding, other_patterns, python_patterns, regressions, scan, test_files as source_files


def test_load_sensitive_sites_only_shrink():
    additions = regressions(scan(), json.loads(BASELINE.read_text(encoding="utf-8")))
    assert not additions, "Use a fake clock, a completion signal, an OS-assigned port or isolated temp storage:\n" + "\n".join(
        f"{number} new: {key}" for key, number in sorted(additions.items())
    )


def test_python_aliases_delays_deadlines_ports_and_shared_state_are_detected():
    source = '''
import time as clock
from time import sleep as nap
from datetime import datetime as Date
from socketserver import TCPServer
import tempfile, socket, os, threading
PORT = 4321
nap(.1)
clock.time()
Date.now()
gate.wait(.1)
threading.Event().wait(.1)
socket.socket().bind(('127.0.0.1', PORT))
TCPServer(('localhost', 4322), Handler)
tempfile.gettempdir()
os.chdir('work')
"time.sleep(3)"
# time.sleep(9)
'''
    rules = [rule for _, rule, _ in python_patterns(source)]
    assert rules.count("fixed-delay") == 2
    assert rules.count("wall-clock") == 2
    assert rules.count("short-thread-timeout") == 2
    assert rules.count("fixed-listener-port") == 2
    assert rules.count("shared-temp") == 1
    assert rules.count("process-state") == 1


def test_ephemeral_ports_isolated_temp_and_condition_signals_are_allowed():
    assert list(python_patterns('''
socket.socket().bind(('127.0.0.1', 0))
tempfile.TemporaryDirectory()
tempfile.mkdtemp()
started.wait(5)
''')) == []


def test_string_join_and_boolean_flags_are_not_thread_timeouts():
    # tests/test_qt_keep_anchor.py 0.4.173: `found = True` elsewhere in the module made "\n".join(found) look like join(1).
    assert list(python_patterns('''
found = True
done = True
"\\n".join(found)
worker.join(done)
''')) == []
    assert [rule for _, rule, _ in python_patterns("LIMIT = 1\nworker.join(LIMIT)\n")] == ["short-thread-timeout"]


@pytest.mark.parametrize(("suffix", "source", "expected"), [
    (".kt", '''Thread.sleep(20)
System.currentTimeMillis()
ServerSocket(4321)
File(System.getProperty("java.io.tmpdir"), "shared")
gate.await(1, TimeUnit.SECONDS)
// Thread.sleep(20)
val text = "Thread.sleep(2)"
''', ["fixed-delay", "wall-clock", "fixed-listener-port", "shared-temp", "short-thread-timeout"]),
    (".ts", '''await new Promise(done => setTimeout(done, 20));
Date.now(); new Date();
// setTimeout(done, 10)
const text = "Date.now()";
''', ["fixed-delay", "wall-clock", "wall-clock"]),
    (".qml", '''wait(10); verify(ok)
wait (duration)
spy.wait(1000)
// wait(20)
''', ["qt-fixed-delay", "qt-fixed-delay"]),
    (".cpp", 'QTest::qWait(5);\nwhile (!thread->wait(10)) {}', ["qt-fixed-delay"]),
])
def test_other_languages_ignore_comments_and_strings(suffix, source, expected):
    assert [rule for _, rule, _ in other_patterns(source, suffix)] == expected


def test_qt_visual_waits_must_run_on_the_animation_clock():
    # The helper line that failed under load in the 0.4.174 build (VisualReady.js:73).
    old_helper = 'test.tryVerify(function() { return settled(window.contentItem, probe) }, 5000, "finite visual transitions must finish")'
    assert [rule for _, rule, _ in other_patterns(old_helper, ".qtjs")] == ["qt-visual-wall-wait", "qt-literal-timeout"]
    body = '''tryVerify(function() { return VisualReady.settled(value, qtVisualReady) })
tryVerify(() => body.open && body.settled)
tryVerify(function() { return settled === 5 })
tryVerify(function() { probe.finishTransitions(root, 5000); return settled(root, probe) }, probe.ms(5000))
VisualReady.waitSettled(this, value, qtVisualReady)
'''
    assert [(line, rule) for line, rule, _ in other_patterns(body, ".qml")] == [(1, "qt-visual-wall-wait"), (2, "qt-visual-wall-wait")]
    helper = 'test.verify(test.waitForPolish(window, 5000))\ntest.verify(test.waitForRendering(item, probe.ms(5000)))\ntest.tryCompare(w, "width", 3)\n'
    assert [(line, rule) for line, rule, _ in other_patterns(helper, ".qtjs")] == [(1, "qt-literal-timeout")]
    # Test bodies keep explicit literal bounds (they are not shared helpers); C++ bounds go through TestTiming::ms.
    assert list(other_patterns("tryVerify(function() { return done }, 3000)", ".qml")) == []
    cpp = "QTRY_COMPARE_WITH_TIMEOUT(ready.count(), 1, 3000);\nQTRY_VERIFY_WITH_TIMEOUT(done, TestTiming::ms(3000));\n"
    assert [(line, rule) for line, rule, _ in other_patterns(cpp, ".cpp")] == [(1, "qt-literal-timeout")]


def test_qt_animation_ends_are_waited_for_exactly():
    # 0.4.176 build: tryCompare(page, "p", 1) passed at p = 0.999994 (QML compares numbers within 1e-5); the click that
    # followed was swallowed when the NowPlaying animation ended (WidthTests NowPlayingGeometry, 2-5 of 40 runs).
    body = '''page.show(); tryCompare(page, "p", 1)
tryCompare(sheet, "shown", 0); tryCompare(control, "progress", 1.0)
tryVerify(() => page.p === 1)
tryCompare(list, "count", 1)
tryCompare(page, "p", 0.5)
// tryCompare(page, "p", 1)
'''
    assert [(line, rule) for line, rule, _ in other_patterns(body, ".qml")] == [
        (1, "qt-fuzzy-settle"), (2, "qt-fuzzy-settle"), (2, "qt-fuzzy-settle")]


def test_qt_helper_libraries_are_scanned_as_qml_helpers():
    from scripts.flaky_patterns import suffix_of
    assert suffix_of("desktop_qt/tests/width/VisualReady.js", ".js") == ".qtjs"
    assert suffix_of("ui/src/a.test.js", ".js") == ".js"


def test_ratchet_does_not_allow_swapping_sites_or_adding_duplicate_calls():
    old = Finding("tests/a.py", 1, "fixed-delay", "time.sleep(1)")
    moved = Finding("tests/a.py", 900, "fixed-delay", "time.sleep(1)")
    new = Finding("tests/b.py", 1, "fixed-delay", "time.sleep(1)")
    baseline = {old.key: 1}
    assert not regressions([moved], baseline)
    assert regressions([new], baseline) == {new.key: 1}
    assert regressions([old, old], baseline) == {old.key: 1}


def test_discovery_covers_all_four_stacks_without_entering_node_modules(tmp_path):
    names = ["tests/test_a.py", "mobile/android/app/src/test/java/ATest.kt", "ui/src/a.test.tsx",
             "ui/scripts/a.test.mjs", "desktop_qt/tests/tst_a.qml", "desktop_qt/tests/test_a.cpp",
             "scripts/audit/test_probe.py", "desktop_qt/tools/test_probe.py"]
    for name in [*names, "ui/node_modules/dependency/test.js", "mobile/android/app/build/ATest.kt"]:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    assert {p.relative_to(tmp_path).as_posix() for p in source_files(tmp_path)} == set(names)


def test_java_home_is_not_a_shared_temp_directory():
    assert list(other_patterns('val keytool = File(System.getProperty("java.home"), "bin/keytool")', ".kt")) == []


@pytest.mark.parametrize("name", ["TlsRouteResolverTest.kt", "net/FastConnectTest.kt"])
def test_shipped_tls_tests_cannot_bypass_deadline_rules(tmp_path, name):
    path = tmp_path / "mobile/android/app/src/test/java/vn/abook/player" / name
    path.parent.mkdir(parents=True)
    path.write_text("val end = System.nanoTime() + 123\n", encoding="utf-8")
    assert "fixed-deadline" in {finding.rule for finding in scan(tmp_path)}
    path.write_text("val end = System.nanoTime() + TestTime.nanos(123)\n", encoding="utf-8")
    assert "fixed-deadline" not in {finding.rule for finding in scan(tmp_path)}


def test_elapsed_measurements_are_inventoried_too():
    assert [rule for _, rule, _ in python_patterns("import time\ntime.monotonic()\ntime.perf_counter()\n")] == ["elapsed-clock", "elapsed-clock"]
    assert [rule for _, rule, _ in other_patterns("System.nanoTime()", ".kt")] == ["elapsed-clock"]


@pytest.mark.parametrize("source", [
    "def free():\n s = socket.socket()\n p = s.getsockname()[1]\n s.close()\n return p\n",
    "def free():\n with socket.socket() as s:\n  p = s.getsockname()[1]\n connect(p)\n",
])
def test_released_ports_are_detected_even_with_context_managers(source):
    assert [rule for _, rule, _ in python_patterns(source)] == ["released-port"]


def test_a_port_kept_reserved_until_consumption_is_allowed():
    assert list(python_patterns("def test():\n with socket.socket() as s:\n  p = s.getsockname()[1]\n  connect(p)\n")) == []
    assert [rule for _, rule, _ in other_patterns("val p = ServerSocket(0).use { it.localPort }", ".kt")] == ["released-port"]


def test_stable_service_ports_must_not_be_shared_between_test_processes():
    assert [rule for _, rule, _ in python_patterns("socket.create_server(('127.0.0.1', bluetooth.stable_port(PHONE)))")] == ["fixed-listener-port"]


def test_kotlin_timeouts_respect_units():
    assert list(other_patterns("gate.await(5, TimeUnit.SECONDS)\nthread.join(2000)", ".kt")) == []
    assert [rule for _, rule, _ in other_patterns("gate.await(500, TimeUnit.MILLISECONDS)\nthread.join(50)", ".kt")] == ["short-thread-timeout", "short-thread-timeout"]


def test_refused_port_is_unlistening_and_stays_reserved(refused_tcp_port):
    with socket.socket() as competitor:
        with pytest.raises(OSError):
            competitor.bind(("127.0.0.1", refused_tcp_port))
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", refused_tcp_port), timeout=5)


WALLCLOCK_RULES = {"elapsed-bound", "fixed-deadline", "raw-waitfor"}


def test_hard_wall_clock_limits_are_banned_outside_the_shared_helpers():
    """Use the shared Python/JVM/web/Qt timing helpers; the baseline cannot waive hard upper bounds."""
    stray = [f"{f.path}:{f.line} {f.rule}: {f.code}" for f in scan() if f.rule in WALLCLOCK_RULES]
    assert not stray, "Dùng assert_within / scaled / TestTime / TestTiming / scaledMs / eventually (docs/WALLCLOCK_TESTS.md):\n" + "\n".join(stray)
    assert not [key for key in json.loads(BASELINE.read_text(encoding="utf-8")) if key.split("|")[1] in WALLCLOCK_RULES]


def test_python_elapsed_upper_bounds_and_fixed_deadlines_are_detected():
    source = '''
import time
from time import monotonic as clock
def test():
    started = time.monotonic()
    assert time.monotonic() - started < 2
    took = clock() - started
    assert took <= 0.5
    assert 1.4 < clock() - started < 5
    deadline = time.time() + 10
    until = clock() + timeout
    assert time.monotonic() - started >= 0.09
    assert clock() - started < scaled(2)
    ok = time.monotonic() + scaled(5)
    remaining = deadline - time.monotonic()
    assert remaining <= 0
    stamp = time.time() + 3600  # wallclock-ok: fake clock, no wait
'''
    found = [(line, rule) for line, rule, _ in python_patterns(source) if rule in WALLCLOCK_RULES]
    assert found == [(6, "elapsed-bound"), (8, "elapsed-bound"), (9, "elapsed-bound"), (10, "fixed-deadline"), (11, "fixed-deadline")]


@pytest.mark.parametrize(("suffix", "source", "expected"), [
    (".kt", '''val deadline = System.currentTimeMillis() + 5000
val ok = System.currentTimeMillis() + TestTime.ms(5000)
assertTrue(System.nanoTime() - began < 5_000_000_000L)
assertTrue((System.nanoTime() - began) / 1e9 < 6)
assertTrue(System.nanoTime() - began < TestTime.nanos(5_000_000_000L))
assertTrue((System.nanoTime() - began) / 1_000_000 >= 250)
val fake = System.currentTimeMillis() + 3600_000 // wallclock-ok: fake clock
''', ["fixed-deadline", "elapsed-bound", "elapsed-bound"]),
    (".tsx", '''await vi.waitFor(() => expect(a).toBe(1));
await eventually(() => expect(a).toBe(1));
while (Date.now() - started < 2000) {}
while (Date.now() - started < scaledMs(2000)) {}
expect(Date.now() - clickStarted).toBeGreaterThanOrEqual(150);
''', ["raw-waitfor", "elapsed-bound"]),
])
def test_other_languages_wall_clock_limits_are_detected(suffix, source, expected):
    rules = [rule for _, rule, _ in other_patterns(source, suffix) if rule in WALLCLOCK_RULES]
    assert rules == expected


def test_cpp_elapsed_limits_include_derived_measurements_and_ignore_helpers():
    source = '''
QVERIFY(timer.elapsed() < 50);
QVERIFY(timer.elapsed() <= 50);
const double perRound = timer.nsecsElapsed() / 1e6 / 50;
QVERIFY(perRound < 50.0);
auto latency = std::chrono::steady_clock::now() - started;
QVERIFY(latency < 100);
auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);
QVERIFY(TestTiming::within(timer.elapsed(), 50));
QVERIFY(timer.elapsed() >= 50);
QVERIFY(timer.elapsed() > 50 && count < 3);
QVERIFY(other_latency < 100);
QVERIFY(timer.elapsed() < TestTiming::ms(50));
// QVERIFY(timer.elapsed() < 50);
auto example = "timer.elapsed() < 50";
'''
    assert [rule for _, rule, _ in other_patterns(source, ".cpp") if rule in WALLCLOCK_RULES] == [
        "elapsed-bound", "elapsed-bound", "elapsed-bound", "elapsed-bound", "fixed-deadline"]
