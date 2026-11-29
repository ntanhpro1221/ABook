from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
from pathlib import Path

import psutil
import pytest

from abook.bounded_logs import BoundedLog, TailBuffer, start_logged_process
from tests.async_wait import wait_until


def script(tmp_path: Path, body: str) -> list[str]:
    path = tmp_path / 'producer.py'
    with path.open('w', encoding='utf-8', newline='') as handle:
        handle.write(body)
    return [sys.executable, '-X', 'utf8', str(path)]


def test_startup_trims_both_files_in_place_and_keeps_the_tail(tmp_path):
    path = tmp_path / 'server.log'
    old = tmp_path / 'server.old.log'
    path.write_bytes(b'0' * 1000 + b'last-line\n')
    old.write_bytes(b'1' * 1000 + b'old-tail\n')
    log = BoundedLog(path, 32)
    assert path.read_bytes() == b'0' * 22 + b'last-line\n'
    assert old.read_bytes() == b'1' * 23 + b'old-tail\n'
    log.write(b'end')
    assert path.stat().st_size <= 32
    assert old.stat().st_size <= 32
    assert old.read_bytes().endswith(b'last-line\n')
    assert path.read_bytes() == b'end'


def test_rotation_is_bounded_even_for_an_unterminated_huge_line(tmp_path):
    log = BoundedLog(tmp_path / 'server.log', 64)
    log.write(b'x' * 10000 + b'FINAL')
    assert log.path.stat().st_size <= 64
    assert log.backup.stat().st_size <= 64
    assert log.path.read_bytes().endswith(b'FINAL')


def test_rotation_retains_recent_complete_records_and_last_line(tmp_path):
    log = BoundedLog(tmp_path / 'server.log', 32)
    rows = [f'{number:06}\n'.encode() for number in range(20)]
    for row in rows:
        log.write(row)
    log.write(b'final-without-newline')
    data = log.backup.read_bytes() + log.path.read_bytes()
    assert data.endswith(rows[-4] + rows[-3] + rows[-2] + rows[-1] + b'final-without-newline')


@pytest.mark.skipif(os.name != 'nt', reason='Windows sharing semantics')
def test_windows_rotation_with_both_files_open_without_delete_sharing(tmp_path):
    from ctypes import wintypes as w
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    api.CreateFileW.restype = w.HANDLE
    api.CloseHandle.argtypes = [w.HANDLE]
    path = tmp_path / 'server.log'
    old = tmp_path / 'server.old.log'
    path.write_bytes(b'a' * 80 + b'tail\n')
    old.write_bytes(b'b' * 80 + b'old\n')
    handles = [api.CreateFileW(str(item), 0x80000000, 3, None, 3, 0, None) for item in (path, old)]
    assert all(handle != w.HANDLE(-1).value for handle in handles)
    try:
        log = BoundedLog(path, 32)
        log.write(b'first\n')
        log.write(b'2' * 28 + b'\n')
        log.write(b'FINAL\n')
        assert path.read_bytes() == b'FINAL\n'
        assert old.read_bytes().endswith(b'2' * 28 + b'\n')
        assert max(path.stat().st_size, old.stat().st_size) <= 32
    finally:
        for handle in handles:
            api.CloseHandle(handle)


def test_threads_and_processes_serialize_rotation(tmp_path):
    path = tmp_path / 'shared.log'
    root = str(Path(__file__).resolve().parents[1])
    command = script(tmp_path, f'import sys\nsys.path.insert(0, {root!r})\n'
                     'from pathlib import Path\nfrom abook.bounded_logs import BoundedLog\n'
                     f'log = BoundedLog(Path({str(path)!r}), 256)\n'
                     'for i in range(100): log.write("child-record\\n")\n')
    child = subprocess.Popen(command, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    def write():
        log = BoundedLog(path, 256)
        for _ in range(100):
            log.write('thread-record\n')
    threads = [threading.Thread(target=write) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert child.wait(15) == 0
    log = BoundedLog(path, 256)
    log.write('FINAL\n')
    assert max(path.stat().st_size, log.backup.stat().st_size) <= 256
    assert path.read_bytes().endswith(b'FINAL\n')
    assert all(row in (b'child-record', b'thread-record', b'FINAL')
               for row in (log.backup.read_bytes() + path.read_bytes()).splitlines())


def test_live_rotation_and_wait_drains_stdout_stderr_and_final_bytes(tmp_path):
    path = tmp_path / 'server.log'
    command = script(tmp_path, 'import os, time\n'
                     'for i in range(100):\n'
                     ' os.write(1, b"out-record\\n" * 10)\n'
                     ' os.write(2, b"err-record\\n" * 10)\n'
                     ' time.sleep(.005)\n'
                     'os.write(2, b"FINAL-no-newline")\n')
    process = start_logged_process(command, path, max_bytes=256)
    old = path.with_suffix('.old.log')
    assert wait_until(old.exists, timeout=10)
    assert old.exists() and process.poll() is None
    assert process.wait(15) == 0
    assert process.log_error is None
    assert path.read_bytes().endswith(b'FINAL-no-newline')
    assert max(path.stat().st_size, old.stat().st_size) <= 256


@pytest.mark.skipif(os.name != 'nt', reason='Windows console allocation')
def test_native_producer_has_no_console_window(tmp_path):
    path = tmp_path / 'console.log'
    command = script(tmp_path, 'import ctypes\nprint(ctypes.windll.kernel32.GetConsoleWindow(), flush=True)\n')
    process = start_logged_process(command, path)
    assert process.wait(10) == 0
    assert path.read_text().strip() == '0'


def test_fragmented_final_record_is_kept_together_when_rotation_is_due(tmp_path):
    path = tmp_path / 'server.log'
    command = script(tmp_path, 'import os, time\n'
                     'os.write(1, b"012345678\\n" * 5)\n'
                     'time.sleep(.1)\nos.write(1, b"FINAL-prefix-")\n'
                     'time.sleep(.1)\nos.write(1, b"suffix-without-newline")\n')
    process = start_logged_process(command, path, max_bytes=64)
    assert process.wait(15) == 0
    assert path.read_bytes() == b'FINAL-prefix-suffix-without-newline'
    assert path.with_suffix('.old.log').read_bytes() == b'012345678\n' * 5


def test_stderr_capture_does_not_change_the_stdout_protocol(tmp_path):
    command = script(tmp_path, 'import os\nos.write(1, b"protocol\\n")\nos.write(2, b"diagnostic-tail")\n')
    tail = TailBuffer(32)
    process = start_logged_process(command, tail, stderr_only=True, stdout=subprocess.PIPE, text=True)
    assert process.stdout.read() == 'protocol\n'
    assert process.wait(10) == 0
    assert tail.read() == b'diagnostic-tail'


@pytest.mark.skipif(os.name != 'nt', reason='Windows Job Object')
def test_a_server_exit_reaps_a_runner_that_kept_its_output_pipe(tmp_path):
    runner = tmp_path / 'runner.py'
    with runner.open('w', encoding='utf-8', newline='') as handle:
        handle.write('import time\ntime.sleep(60)\n')
    command = script(tmp_path, 'import subprocess, sys\n'
                     f'p = subprocess.Popen([sys.executable, "-X", "utf8", {str(runner)!r}], creationflags=0x08000000)\n'
                     'print(p.pid, flush=True)\n')
    path = tmp_path / 'server.log'
    process = start_logged_process(command, path)
    assert process.wait(10) == 0
    pid = int(path.read_text())
    assert wait_until(lambda: not psutil.pid_exists(pid))


@pytest.mark.parametrize('windowless', [False, True])
def test_stdin_log_owner_preserves_final_bytes_on_eof(tmp_path, windowless):
    module = Path(__file__).resolve().parents[1] / 'abook' / 'bounded_logs.py'
    path = tmp_path / 'startup.log'
    executable = str(Path(sys.executable).with_name('pythonw.exe')) if windowless and os.name == 'nt' else sys.executable
    process = subprocess.Popen([executable, '-X', 'utf8', str(module), '--log', str(path), '--stdin-log'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    process.stdin.write(b'startup-record\nFINAL-no-newline')
    process.stdin.close()
    assert process.wait(10) == 0, process.stderr.read()
    assert path.read_bytes() == b'startup-record\nFINAL-no-newline'


@pytest.mark.skipif(os.name != 'nt', reason='Windows PowerShell launcher')
@pytest.mark.parametrize('windowless', [False, True])
def test_startup_launcher_log_pipe_works_on_windows_powershell_51(tmp_path, windowless):
    root = Path(__file__).resolve().parents[1]
    source = (root / 'scripts/start_windows.ps1').read_text(encoding='utf-8-sig')
    functions = source[source.index('function Start-StartupLogging'):source.index('function Show-StartupHeader')]
    path = tmp_path / 'startup.log'
    executable = str(Path(sys.executable).with_name('pythonw.exe')) if windowless else sys.executable
    probe = tmp_path / 'startup-probe.ps1'
    def quote(value):
        return "'" + str(value).replace("'", "''") + "'"
    with probe.open('w', encoding='utf-8-sig', newline='') as handle:
        handle.write('$ErrorActionPreference = "Stop"\n'
                     '[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)\n'
                     f'$Pythonw = {quote(executable)}\n$InternalRoot = {quote(root)}\n'
                     f'$StartupLog = {quote(path)}\n$script:StartupLogger = $null\n'
                     + functions + '\nStart-StartupLogging\n'
                     'if ($null -eq $script:StartupLogger) { throw "logger did not start" }\n'
                     'Write-StartupOutput "synthetic-startup-\u0111"\n'
                     'Write-StartupOutput "FINAL"\nStop-StartupLogging\n')
    result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(probe)],
                            capture_output=True, timeout=20, check=False, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, result.stderr
    assert path.read_text(encoding='utf-8').splitlines() == ['synthetic-startup-\u0111', 'FINAL']


def test_a_failed_log_reader_kills_its_producer_instead_of_blocking_it(tmp_path, monkeypatch):
    path = tmp_path / 'server.log'
    def fail(*_args):
        raise OSError('synthetic-full-disk')
    monkeypatch.setattr(BoundedLog, 'write', fail)
    process = start_logged_process(script(tmp_path, 'import os\nwhile True: os.write(1, b"x" * 65536)\n'), path)
    assert process.wait(15) != 0
    assert isinstance(process.log_error, OSError)


def test_studio_setup_uses_the_bounded_writer_and_preserves_command_output(tmp_path, monkeypatch):
    from abook import bounded_logs
    from abook.webui.studio_setup import StudioSetup

    log_class = BoundedLog
    monkeypatch.setattr(bounded_logs, 'BoundedLog', lambda path: log_class(path, 128))
    setup = StudioSetup(tmp_path / 'Studio', tmp_path, gpu=lambda: None)
    command = script(tmp_path, 'import os\nfor i in range(80): os.write(1, b"setup-record\\n")\n'
                     'os.write(2, b"FINAL-no-newline")\n')
    output = setup._run(command, 'synthetic setup')
    assert output.endswith('FINAL-no-newline')
    path = setup.root / 'logs' / 'setup.log'
    assert path.read_bytes().endswith(b'FINAL-no-newline')
    assert max(path.stat().st_size, path.with_suffix('.old.log').stat().st_size) <= 128


def test_studio_ollama_start_failure_stops_only_the_process_it_started(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from abook import bounded_logs
    from abook.webui import studio_setup

    setup = studio_setup.StudioSetup(tmp_path / 'Studio', tmp_path, gpu=lambda: None)
    executable = setup.ollama_executable
    executable.parent.mkdir(parents=True)
    executable.touch()
    monkeypatch.setattr(setup, '_ollama_alive', lambda: False)
    monkeypatch.setattr(studio_setup, 'time', SimpleNamespace(sleep=lambda _seconds: None))
    calls = []
    class Process:
        def poll(self):
            return None
        def kill(self):
            calls.append('kill')
        def wait(self, timeout):
            calls.append(('wait', timeout))
    def start(command, path, **kwargs):
        calls.append((command, path, kwargs))
        return Process()
    monkeypatch.setattr(bounded_logs, 'start_logged_process', start)
    with pytest.raises(studio_setup.SetupError):
        setup.ensure_ollama()
    command, path, kwargs = calls[0]
    assert command == [str(executable), 'serve']
    assert path == setup.root / 'logs' / 'ollama.log'
    assert kwargs['env']['USERPROFILE'] == str(setup.root / 'ollama-home')
    assert kwargs['cwd'] == str(setup.root / 'ollama-home')
    assert calls[1:] == ['kill', ('wait', 5)]


@pytest.mark.skipif(os.name != 'nt', reason='Windows Job Object')
@pytest.mark.parametrize('exit_kind', ['normal', 'hard', 'terminate'])
def test_owner_exit_cleans_up_server_and_grandchild(tmp_path, exit_kind):
    root = str(Path(__file__).resolve().parents[1])
    server = tmp_path / 'server.py'
    with server.open('w', encoding='utf-8', newline='') as handle:
        handle.write('import subprocess, sys, time, pathlib\n'
                     'if len(sys.argv) > 1: time.sleep(60); sys.exit(0)\n'
                     'child = subprocess.Popen([sys.executable, "-X", "utf8", __file__, "grandchild"], creationflags=0x08000000)\n'
                     f'marker = pathlib.Path({str(tmp_path / "pids")!r})\n'
                     'marker.with_suffix(".part").write_text(str(child.pid), encoding="ascii", newline="")\n'
                     'marker.with_suffix(".part").replace(marker)\n'
                     'time.sleep(60)\n')
    command = script(tmp_path, f'import sys, os, time\nsys.path.insert(0, {root!r})\n'
                     'from pathlib import Path\nfrom abook.bounded_logs import start_logged_process\n'
                     f'p = start_logged_process([sys.executable, "-X", "utf8", {str(server)!r}], Path({str(tmp_path / "server.log")!r}))\n'
                     'print(p.pid, flush=True)\n'
                     f'while not Path({str(tmp_path / "pids")!r}).exists(): time.sleep(.01)\n'
                     + ('os._exit(0)\n' if exit_kind == 'hard' else 'time.sleep(60)\n' if exit_kind == 'terminate' else ''))
    owner = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             creationflags=subprocess.CREATE_NO_WINDOW)
    server_pid = int(owner.stdout.readline())
    assert wait_until((tmp_path / 'pids').exists, timeout=15)
    grandchild_pid = int((tmp_path / 'pids').read_text())
    if exit_kind == 'terminate':
        owner.kill()
    assert owner.wait(15) == 0 or exit_kind == 'terminate'
    assert wait_until(lambda: not any(psutil.pid_exists(pid) for pid in (server_pid, grandchild_pid)), timeout=10)
    assert not psutil.pid_exists(server_pid)
    assert not psutil.pid_exists(grandchild_pid)


@pytest.mark.parametrize('windowless', [False, True])
def test_stdio_owner_captures_native_writes_and_final_unterminated_line(tmp_path, windowless):
    root = str(Path(__file__).resolve().parents[1])
    path = tmp_path / 'host.log'
    command = script(tmp_path, f'import sys, os\nsys.path.insert(0, {root!r})\n'
                     'from pathlib import Path\nfrom abook.bounded_logs import capture_stdio\n'
                     f'with capture_stdio(Path({str(path)!r}), stdout=True):\n'
                     ' os.write(1, b"native-out\\n")\n os.write(2, b"native-err\\n")\n'
                     ' print("FINAL", end="", flush=True)\n')
    if windowless and os.name == 'nt':
        command[0] = str(Path(sys.executable).with_name('pythonw.exe'))
    done = subprocess.run(command, capture_output=True, timeout=15, check=False,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert done.returncode == 0, done.stderr
    assert done.stdout == done.stderr == b''
    assert path.read_bytes() == b'native-out\nnative-err\nFINAL'


@pytest.mark.skipif(os.name != 'nt', reason='Win32 standard handle writes')
def test_stdio_owner_captures_win32_writefile_stderr(tmp_path):
    root = str(Path(__file__).resolve().parents[1])
    path = tmp_path / 'host.log'
    command = script(tmp_path, f'import sys, ctypes\nsys.path.insert(0, {root!r})\n'
                     'from ctypes import wintypes as w\nfrom pathlib import Path\n'
                     'from abook.bounded_logs import capture_stdio\n'
                     'api = ctypes.WinDLL("kernel32", use_last_error=True)\n'
                     'api.GetStdHandle.argtypes = [w.DWORD]\napi.GetStdHandle.restype = w.HANDLE\n'
                     'api.WriteFile.argtypes = [w.HANDLE, ctypes.c_char_p, w.DWORD, ctypes.POINTER(w.DWORD), ctypes.c_void_p]\n'
                     f'with capture_stdio(Path({str(path)!r})):\n'
                     ' count = w.DWORD()\n'
                     ' if not api.WriteFile(api.GetStdHandle(-12), b"WIN32-FINAL", 11, ctypes.byref(count), None):\n'
                     '  raise ctypes.WinError(ctypes.get_last_error())\n'
                     ' assert count.value == 11\n')
    result = subprocess.run(command, capture_output=True, timeout=15, check=False,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, result.stderr
    assert result.stdout == result.stderr == b''
    assert path.read_bytes() == b'WIN32-FINAL'
