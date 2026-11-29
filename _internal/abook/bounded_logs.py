"""Bound diagnostic logs while producers are running, including native child output.

Only the reader owns the log, never the child. Rotation copies into an existing
backup and truncates in place: Windows readers may keep either file open without
granting delete sharing. Every write, including recovery of oversized logs, uses
the same cross-process lock. Diagnostic files are not durable job evidence.
"""
from __future__ import annotations

import atexit
import ctypes
import hashlib
import logging
import os
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Self

MAX_BYTES = 64 << 20
_CHUNK = 64 << 10
_locks: dict[str, threading.RLock] = {}
_guard = threading.Lock()
_children: set[LoggedProcess] = set()


@contextmanager
def _locked(path: Path) -> Iterator[None]:
    key = os.path.normcase(str(path))  # BoundedLog resolves its path once, before any writes.
    with _guard:
        lock = _locks.setdefault(key, threading.RLock())
    with lock:
        if os.name == 'nt':
            from ctypes import wintypes as w

            api = ctypes.WinDLL('kernel32', use_last_error=True)
            api.CreateMutexW.argtypes = [ctypes.c_void_p, w.BOOL, w.LPCWSTR]
            api.CreateMutexW.restype = w.HANDLE
            api.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
            api.WaitForSingleObject.restype = w.DWORD
            api.ReleaseMutex.argtypes = [w.HANDLE]
            api.CloseHandle.argtypes = [w.HANDLE]
            name = 'Local\\ABook.BoundedLog.' + hashlib.sha256(key.encode('utf-8')).hexdigest()
            handle = api.CreateMutexW(None, False, name)
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                status = api.WaitForSingleObject(handle, 10000)
                if status not in (0, 0x80):  # acquired, or an abandoned owner
                    raise OSError('Timed out acquiring the diagnostic log lock')
                try:
                    yield
                finally:
                    api.ReleaseMutex(handle)
            finally:
                api.CloseHandle(handle)
        else:
            import fcntl

            with path.with_name(path.name + '.lock').open('a+b') as handle:
                fcntl.flock(handle, fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(handle, fcntl.LOCK_UN)


class BoundedLog:
    def __init__(self, path: Path, max_bytes: int = MAX_BYTES) -> None:
        if max_bytes < 1:
            raise ValueError('max_bytes must be positive')
        self.path = Path(path).resolve()
        self.backup = self.path.with_suffix('.old' + self.path.suffix)
        self.max_bytes = max_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _locked(self.path):
            for item in (self.path, self.backup):
                if item.exists() and item.stat().st_size > max_bytes:
                    with item.open('r+b') as handle:
                        handle.seek(-max_bytes, os.SEEK_END)
                        tail = handle.read(max_bytes)
                        handle.seek(0)
                        handle.write(tail)
                        handle.truncate()

    def write(self, data: bytes | str) -> int:
        raw = data.encode('utf-8', 'replace') if isinstance(data, str) else data
        with _locked(self.path):
            # Ordinary records need only append access. Windows read/write opens
            # are much slower under scanners; reserve those for actual rotation.
            # The shared lock keeps this size check and append atomic together.
            with self.path.open('ab') as appended:
                if appended.tell() + len(raw) <= self.max_bytes:
                    appended.write(raw)
                    return len(data)
            # Append handles ignore seek, so rotation uses a separate r+b handle.
            try:
                current_file = self.path.open('r+b')
            except FileNotFoundError:
                current_file = self.path.open('w+b')
            with current_file as current:
                current.seek(0, os.SEEK_END)
                remaining = memoryview(raw)
                while remaining:
                    size = current.tell()
                    if size and size + len(remaining) > self.max_bytes:
                        current.seek(max(0, size - self.max_bytes))
                        tail = current.read(self.max_bytes)
                        try:
                            previous_file = self.backup.open('r+b')
                        except FileNotFoundError:
                            previous_file = self.backup.open('w+b')
                        with previous_file as previous:
                            previous.write(tail)
                            previous.truncate()
                        current.seek(0)
                        current.truncate()
                    count = min(len(remaining), self.max_bytes)
                    current.write(remaining[:count])
                    current.flush()
                    remaining = remaining[count:]
        return len(data)

    def flush(self) -> None:
        pass  # Each write closes the file; the last unterminated line is visible.

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        self.flush()


class LogHandler(logging.Handler):
    def __init__(self, path: Path, max_bytes: int = MAX_BYTES) -> None:
        super().__init__()
        self.log = BoundedLog(path, max_bytes)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.log.write(self.format(record) + '\n')
        except Exception:  # noqa: BLE001 - logging.Handler must not escape into job code
            self.handleError(record)


class _Job:
    """A private job: close kills only this child and all its descendants."""
    def __init__(self) -> None:
        self._close_lock = threading.Lock()
        from ctypes import wintypes as w

        class Basic(ctypes.Structure):
            _fields_ = [('user', ctypes.c_int64), ('job', ctypes.c_int64), ('flags', w.DWORD),
                        ('min', ctypes.c_size_t), ('max', ctypes.c_size_t), ('active', w.DWORD),
                        ('affinity', ctypes.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [('basic', Basic), ('io', ctypes.c_uint64 * 6), ('limits', ctypes.c_size_t * 4)]

        self.api = ctypes.WinDLL('kernel32', use_last_error=True)
        self.api.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
        self.api.CreateJobObjectW.restype = w.HANDLE
        self.api.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        self.api.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        self.api.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
        self.api.CloseHandle.argtypes = [w.HANDLE]
        self.api.OpenThread.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        self.api.OpenThread.restype = w.HANDLE
        self.api.ResumeThread.argtypes = [w.HANDLE]
        self.api.ResumeThread.restype = w.DWORD
        self.handle = self.api.CreateJobObjectW(None, None)
        info = Extended()
        info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.handle or not self.api.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def bind_and_resume(self, process: subprocess.Popen) -> None:
        import psutil

        if not self.api.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise ctypes.WinError(ctypes.get_last_error())
        # CREATE_SUSPENDED leaves exactly the primary thread, before any native
        # code can spawn a runner outside the job. Popen closes its thread handle.
        threads = psutil.Process(process.pid).threads()
        if len(threads) != 1:
            raise OSError('Suspended child must have one primary thread')
        handle = self.api.OpenThread(0x0002, False, threads[0].id)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if self.api.ResumeThread(handle) == 0xFFFFFFFF:
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self.api.CloseHandle(handle)

    def close(self, *, exit_code: int | None = None) -> None:
        with self._close_lock:
            handle, self.handle = self.handle, None
            if handle:
                if exit_code is not None:
                    # Kill-on-close uses status zero on Windows. An explicit kill
                    # (including a failed log reader) must report an unsuccessful exit.
                    self.api.TerminateJobObject(handle, exit_code)
                self.api.CloseHandle(handle)


class TailBuffer:
    """Bounded transient diagnostics; never spill FFmpeg stderr to an unbounded file."""
    def __init__(self, max_bytes: int = _CHUNK) -> None:
        if max_bytes < 1:
            raise ValueError('max_bytes must be positive')
        self.max_bytes = max_bytes
        self.data = b''
        self.position = 0
        self.lock = threading.Lock()

    def write(self, data: bytes) -> None:
        with self.lock:
            self.data = (self.data + data[-self.max_bytes:])[-self.max_bytes:]

    def seek(self, position: int) -> None:
        self.position = position

    def read(self) -> bytes:
        with self.lock:
            return self.data[self.position:]

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        pass


def _copy_records(source: Any, write: Callable[[bytes], Any], max_bytes: int) -> None:
    """Keep a record that fits the cap together, even across separate pipe reads."""
    read = getattr(source, 'read1', source.read)
    pending = bytearray()
    while block := read(_CHUNK):
        search_from = len(pending)
        pending.extend(block)
        while (end := pending.find(b'\n', search_from)) >= 0:
            write(bytes(pending[:end + 1]))
            del pending[:end + 1]
            search_from = 0
        # A producer without newlines must not grow the reader's memory forever.
        while len(pending) >= max_bytes:
            write(bytes(pending[:max_bytes]))
            del pending[:max_bytes]
    if pending:
        write(bytes(pending))


class LoggedProcess:
    """Popen interface whose wait also drains the final bytes into a bounded log."""
    def __init__(self, process: subprocess.Popen, stream: Any, log: BoundedLog | TailBuffer, job: _Job | None) -> None:
        self.process, self.job = process, job
        self.log_error: Exception | None = None
        self._thread = threading.Thread(target=self._drain, args=(stream, log), name='bounded-log', daemon=True)
        with _guard:
            _children.add(self)
        self._thread.start()
        self._watch = threading.Thread(target=self._reap, name='bounded-log-owner', daemon=True)
        self._watch.start()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.process, name)

    def _drain(self, stream: Any, log: BoundedLog | TailBuffer) -> None:
        try:
            source = getattr(stream, 'buffer', stream)
            _copy_records(source, log.write, log.max_bytes)
        except Exception as error:  # noqa: BLE001 - all reader failures must terminate the producer
            self.log_error = error
            # Never leave a native server blocked on a pipe without a reader.
            self.kill()
        finally:
            stream.close()

    def _reap(self) -> None:
        self.process.wait()
        if self.job is not None:
            # A runner may still hold the write end after its server exits.
            self.job.close()
        self._thread.join()
        with _guard:
            _children.discard(self)

    def wait(self, timeout: float | None = None) -> int:
        code = self.process.wait(timeout)
        if self.job is not None:
            self.job.close()
        self._thread.join(timeout)
        if self._thread.is_alive():
            raise subprocess.TimeoutExpired(self.args, timeout)
        return code

    def kill(self) -> None:
        if self.job is not None:
            self.job.close(exit_code=1)
        elif self.process.poll() is None:
            from .process_utils import terminate_process_tree
            terminate_process_tree(self.pid, grace_seconds=1)

    def terminate(self) -> None:
        self.kill()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        self.wait()


def start_logged_process(command: list[str], path: Path | TailBuffer, *, stderr_only: bool = False,
                         max_bytes: int = MAX_BYTES, **kwargs: Any) -> LoggedProcess:
    log = path if isinstance(path, TailBuffer) else BoundedLog(path, max_bytes)
    kwargs.setdefault('stdin', subprocess.DEVNULL)
    kwargs['stderr'] = subprocess.PIPE if stderr_only else subprocess.STDOUT
    if not stderr_only:
        kwargs['stdout'] = subprocess.PIPE
    job = _Job() if os.name == 'nt' else None
    if job is not None:
        kwargs['creationflags'] = kwargs.get('creationflags', 0) | subprocess.CREATE_NO_WINDOW | 0x00000004
    process = None
    try:
        process = subprocess.Popen(command, **kwargs)
        if job is not None:
            job.bind_and_resume(process)
        return LoggedProcess(process, process.stderr if stderr_only else process.stdout, log, job)
    except BaseException:
        if process is not None:
            process.kill()
            process.wait()
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
        if job is not None:
            job.close()
        raise


def _shutdown() -> None:
    with _guard:
        children = tuple(_children)
    for child in children:
        child.kill()
        try:
            child.wait(5)
        except subprocess.TimeoutExpired:
            pass


atexit.register(_shutdown)


def _sync_standard_handle(fd: int) -> None:
    """Keep Win32 native writes and inherited stdio on the CRT pipe, including pythonw."""
    if os.name == 'nt':
        import msvcrt
        from ctypes import wintypes as w

        api = ctypes.WinDLL('kernel32', use_last_error=True)
        api.SetStdHandle.argtypes = [w.DWORD, w.HANDLE]
        if not api.SetStdHandle(-10 - fd, msvcrt.get_osfhandle(fd)):
            raise ctypes.WinError(ctypes.get_last_error())


@contextmanager
def capture_stdio(path: Path, *, stdout: bool = False) -> Iterator[None]:
    """Capture this Python host's native stderr, without a file handle in its launcher.

    The detached supervisor captures both streams in its own process so the GUI
    can exit without losing the log reader or changing supervisor identity.
    """
    log = BoundedLog(path)
    descriptors = (1, 2) if stdout else (2,)
    saved = []
    reader, writer = os.pipe()

    def drain() -> None:
        def write(block: bytes) -> None:
            try:
                log.write(block)
            except Exception:  # noqa: BLE001 - the log is unavailable; the pipe must still drain
                return

        with os.fdopen(reader, 'rb', buffering=0) as source:
            _copy_records(source, write, log.max_bytes)

    thread = threading.Thread(target=drain, name='bounded-stdio', daemon=True)
    previous = (sys.stdout, sys.stderr)
    opened = []
    try:
        for fd in descriptors:
            saved.append((fd, os.dup(fd)))
            os.dup2(writer, fd)
            _sync_standard_handle(fd)
        os.close(writer)
        writer = -1
        for index, fd in ((0, 1), (1, 2)):
            if fd in descriptors and previous[index] is None:
                stream = os.fdopen(os.dup(fd), 'w', encoding='utf-8', buffering=1, newline='')
                opened.append(stream)
                if index == 0:
                    sys.stdout = stream
                else:
                    sys.stderr = stream
        thread.start()
        try:
            yield
        except Exception:
            import traceback
            traceback.print_exc()
            raise
    finally:
        for stream in (sys.stdout, sys.stderr):
            if stream is not None:
                stream.flush()
        for stream in opened:
            stream.close()
        sys.stdout, sys.stderr = previous
        for fd, original in saved:
            os.dup2(original, fd)
            _sync_standard_handle(fd)
            os.close(original)
        if writer >= 0:
            os.close(writer)
        if thread.ident is not None:
            thread.join(5)


def main() -> int:
    """Detached log owner; stdin/stdout remain available for host protocols."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--log', required=True)
    parser.add_argument('--stderr-only', action='store_true')
    parser.add_argument('--append')
    parser.add_argument('--stdin-log', action='store_true')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.append is not None:
        BoundedLog(Path(args.log)).write(args.append + '\n')
        return 0
    if args.stdin_log:
        log = BoundedLog(Path(args.log))
        _copy_records(sys.stdin.buffer, log.write, log.max_bytes)
        return 0
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    with start_logged_process(command, Path(args.log), stderr_only=args.stderr_only,
                              stdin=sys.stdin if args.stderr_only else subprocess.DEVNULL,
                              stdout=sys.stdout if args.stderr_only else subprocess.PIPE) as process:
        return process.wait()


if __name__ == '__main__':
    raise SystemExit(main())
