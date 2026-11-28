"""Byte parity and content invalidation for CPU package writing, without models."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import zipfile

import pytest

from abook.webui import bookfile
from tests.test_webui_listen_and_sync import make_project


def test_stored_and_compressed_entries_match_the_standard_zip_writer(tmp_path):
    audio = tmp_path / 'synthetic.mp3'
    audio.write_bytes(bytes(range(256)) * (5 * 1024 + 3))
    script = tmp_path / 'synthetic.json'
    script.write_bytes(b'{"synthetic":true,"values":[1,2,3]}\n' * 2000)
    files = {'chapters/1.mp3':audio,'scripts/1.json':script}
    expected = {name:bookfile.describe(path) for name,path in files.items()}
    actual = tmp_path / 'actual.zip'
    reference = tmp_path / 'reference.zip'
    with zipfile.ZipFile(reference,'w',allowZip64=True) as archive:
        for name in sorted(files,key=bookfile._order):
            archive.write(files[name],name,compress_type=zipfile.ZIP_STORED if name.endswith('.mp3') else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(actual,'w',allowZip64=True) as archive:
        bookfile.write_entries(archive,files,order=bookfile._order,expected=expected)
    assert actual.read_bytes() == reference.read_bytes()


def test_pack_uses_the_current_coverage_hash_without_describing_audio_again(tmp_path,monkeypatch):
    project = make_project(tmp_path)
    described = []
    original = bookfile.describe
    def describe(source,*args,**kwargs):
        if isinstance(source,Path) and source.suffix == '.mp3':
            described.append(source)
        return original(source,*args,**kwargs)
    monkeypatch.setattr(bookfile,'describe',describe)
    out = bookfile.pack(project,tmp_path/'book.abook',partial=True)
    with bookfile.BookFile(out) as opened:
        opened.verify()
    assert described == []


def test_reusing_coverage_hash_keeps_the_complete_package_identical(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    import time
    from types import SimpleNamespace

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 27, tzinfo=timezone.utc)

    monkeypatch.setattr(bookfile, 'datetime', FixedDatetime)
    monkeypatch.setattr(bookfile, 'time', SimpleNamespace(
        localtime=lambda: time.struct_time((2026, 11, 27, 7, 0, 0, 4, 331, -1))))
    project = make_project(tmp_path)
    actual = bookfile.pack(project, tmp_path / 'actual.abook', partial=True)
    original = bookfile.seal

    def describe_every_file(book, files, destination, **kwargs):
        kwargs['known'] = {}
        return original(book, files, destination, **kwargs)

    monkeypatch.setattr(bookfile, 'seal', describe_every_file)
    reference = bookfile.pack(project, tmp_path / 'reference.abook', partial=True)
    assert actual.read_bytes() == reference.read_bytes()


@pytest.mark.parametrize('mutation',['same_size_same_mtime','missing'])
def test_audio_changed_after_coverage_preserves_the_previous_package(tmp_path,monkeypatch,mutation):
    project = make_project(tmp_path)
    out = tmp_path/'book.abook'
    bookfile.pack(project,out,partial=True)
    previous = out.read_bytes()
    original = bookfile.seal
    def seal(book,files,destination,**kwargs):
        source = next(value for name,value in files.items() if name.startswith('chapters/') and isinstance(value,Path))
        if mutation == 'missing':
            source.unlink()
        else:
            stat = source.stat()
            data = bytearray(source.read_bytes())
            data[-1] ^= 1
            source.write_bytes(data)
            os.utime(source,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        return original(book,files,destination,**kwargs)
    monkeypatch.setattr(bookfile,'seal',seal)
    with pytest.raises((bookfile.BookFileError,OSError)):
        bookfile.pack(project,out,partial=True)
    assert out.read_bytes() == previous
    assert not list(tmp_path.glob('.*.part'))


def test_a_second_pack_hashes_current_content_even_with_the_same_size_and_mtime(tmp_path):
    project = make_project(tmp_path)
    out = bookfile.pack(project,tmp_path/'book.abook',partial=True)
    old = out.read_bytes()
    source = next((project/'output'/'chapters').glob('*.mp3'))
    stat = source.stat()
    data = bytearray(source.read_bytes())
    data[-1] ^= 1
    source.write_bytes(data)
    os.utime(source,ns=(stat.st_atime_ns,stat.st_mtime_ns))
    # The durable manifest retains the original hash. A new pack cannot reuse a
    # prior validation based on path existence, length, or timestamp.
    with pytest.raises(bookfile.BookFileError):
        bookfile.pack(project,out,partial=True)
    assert out.read_bytes() == old


def test_progress_can_interrupt_a_stored_entry_at_the_existing_byte_boundary(tmp_path):
    source = tmp_path/'synthetic.mp3'
    source.write_bytes(b'\x03\x17\x29\x41' * (bookfile._TICK // 4 + 257))
    calls = []
    def during(name,size):
        calls.append((name,size))
        raise InterruptedError('synthetic cancellation')
    with zipfile.ZipFile(tmp_path/'partial.zip','w') as archive:
        with pytest.raises(InterruptedError,match='synthetic cancellation'):
            bookfile.write_entries(archive,{'chapters/1.mp3':source},order=bookfile._order,
                expected={'chapters/1.mp3':{'size':source.stat().st_size,'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}},during=during)
    assert calls == [('chapters/1.mp3',bookfile._TICK)]
