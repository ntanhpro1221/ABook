"""Transcript của Whisper cũng là văn bản do model sinh ra.

Nguồn thứ tư, tìm ra khi rà lại danh sách "dữ liệu nào từ bên ngoài đi vào mà không qua chỗ
làm sạch" — và danh sách ba nguồn ban đầu của tôi thiếu đúng cái này.

sqlite từ chối nửa cặp surrogate lạc y hệt `sha256_text`, nên một transcript hỏng ghi vào cột
`asr_text` là một lô 13 giờ chết. Và `_grant_machine_acceptances` đưa `asr_text` vào cả `reason`
lẫn `db.event`, nên nó còn lan xa hơn.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from abook.io_utils import sha256_text, strip_lone_surrogates

VO = json.loads('"\\ud83d"')


def test_sqlite_refuses_it_too_not_just_the_hash() -> None:
    """Lý do phải dọn ASR chứ không chỉ dọn Ollama."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t(x TEXT)")
    with pytest.raises(UnicodeEncodeError):
        conn.execute("INSERT INTO t VALUES(?)", (f"nghe ra {VO} roi",))


def test_a_cleaned_transcript_reaches_sqlite_and_the_hash() -> None:
    cleaned = strip_lone_surrogates(f"nghe ra {VO} roi")
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t(x TEXT)")
    conn.execute("INSERT INTO t VALUES(?)", (cleaned,))
    assert conn.execute("SELECT x FROM t").fetchone()[0] == "nghe ra  roi"
    sha256_text(cleaned)


@pytest.mark.parametrize('engine', ['openai', 'faster'])
def test_both_engine_branches_are_cleaned(engine) -> None:
    """Fresh decodes and reused transcripts must both be safe for SQLite."""
    from types import SimpleNamespace
    import numpy as np
    from abook.asr import WhisperVerifier

    calls = []
    def transcribe(*args, **kwargs):
        calls.append(1)
        if engine == 'openai':
            return {'text': f'Synthetic {VO} input', 'segments': []}
        return iter([SimpleNamespace(text=f'Synthetic {VO} input', start=0., end=0.5)]), None

    verifier = WhisperVerifier({'asr': {'engine': engine, 'device': 'cpu'}}, lambda _: None)
    verifier.model = SimpleNamespace(transcribe=transcribe)
    for confirmation in (False, True):
        text = verifier._transcribe_audio(np.zeros(16000, dtype=np.float32), 1., confirmation=confirmation)
        assert text == 'Synthetic  input'
        with sqlite3.connect(':memory:') as conn:
            conn.execute('CREATE TABLE transcript(text TEXT)')
            conn.execute('INSERT INTO transcript VALUES (?)', (text,))
        sha256_text(text)
    assert len(calls) == 1


def test_real_emoji_survive() -> None:
    text = json.loads('"\\ud83d\\ude00 xin chào"')
    assert strip_lone_surrogates(text) == text
