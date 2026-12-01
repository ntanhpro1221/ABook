"""The onset spike measurement - recorded, but deliberately not a gate.

A listener reported that one preset made the word "Mẹ" unintelligible behind a sound like a
water drop hitting steel. This measurement was built to find it and then failed its own A/B
test: the twelve segments it scored worst were judged to have no audible defect. These tests
pin what it measures so the numbers stay meaningful, and one of them pins that it does not
fail anything.
"""

from __future__ import annotations

import numpy as np
import pytest

from abook.audio_io import (
    SEGMENT_ONSET_CLICK_MAX_WIDTH_MS,
    SEGMENT_ONSET_CLICK_RATIO,
    onset_click_metrics,
    signal_metrics,
)

RATE = 24000


def _voiced(seconds: float, f0: float = 180.0) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    wave = sum(np.sin(2 * np.pi * f0 * n * t) / n for n in (1, 2, 3, 4))
    return (0.25 * wave / np.max(np.abs(wave))).astype(np.float32)


def _flagged(audio: np.ndarray) -> bool:
    ratio, width = onset_click_metrics(audio, RATE)
    return ratio > SEGMENT_ONSET_CLICK_RATIO and 0.0 < width < SEGMENT_ONSET_CLICK_MAX_WIDTH_MS


def test_clean_speech_is_not_flagged() -> None:
    assert not _flagged(_voiced(2.0))


def test_narrow_spike_at_onset_is_flagged() -> None:
    audio = _voiced(2.0).copy()
    spike = int(RATE * 0.002)
    audio[spike : spike + max(1, int(RATE * 0.002))] += 0.7
    assert _flagged(audio)


def test_wide_burst_at_onset_is_not_flagged() -> None:
    """A plosive is just as loud but carries into aspiration, so it must survive."""
    audio = _voiced(2.0).copy()
    start = int(RATE * 0.002)
    width = int(RATE * 0.030)
    audio[start : start + width] += 0.7 * np.hanning(width).astype(np.float32)
    assert not _flagged(audio)


def test_spike_late_in_the_utterance_is_not_flagged() -> None:
    """The same word mid-sentence was judged good, so only the opening is policed."""
    audio = _voiced(3.0).copy()
    late = int(RATE * 1.6)
    audio[late : late + max(1, int(RATE * 0.002))] += 0.7
    assert not _flagged(audio)


def test_silence_and_tiny_buffers_are_safe() -> None:
    assert onset_click_metrics(np.zeros(RATE, dtype=np.float32), RATE) == (0.0, 0.0)
    assert onset_click_metrics(np.zeros(8, dtype=np.float32), RATE) == (0.0, 0.0)


@pytest.mark.parametrize("audio", [np.zeros(0, dtype=np.float32), _voiced(1.0)])
def test_signal_metrics_always_carries_the_keys(audio: np.ndarray) -> None:
    metrics = signal_metrics(audio, RATE)
    assert "onset_click_ratio" in metrics
    assert "onset_click_width_ms" in metrics


def test_the_measurement_never_fails_a_segment() -> None:
    """The A/B test rejected it as a gate; nothing may fail audio on it until that changes."""
    import inspect

    from abook import audio_io

    source = inspect.getsource(audio_io.validate_audio_array)
    assert "onset_click" not in source


def test_onset_measurement_avoids_direct_boxcar_convolution(monkeypatch) -> None:
    def direct_convolution(*_args, **_kwargs):
        pytest.fail("full-wave direct convolution scales with both samples and window size")

    monkeypatch.setattr(np, "convolve", direct_convolution)
    ratio, width = onset_click_metrics(_voiced(0.2), RATE)
    assert np.isfinite(ratio) and np.isfinite(width)


@pytest.mark.parametrize("rate", [8000, 11025, 22050, 24000, 44100, 48000, 96000])
@pytest.mark.parametrize("kind", ["silence", "noise", "speech", "spike"])
def test_linear_onset_measurement_matches_direct_convolution(monkeypatch, rate, kind) -> None:
    from abook import audio_io

    rng = np.random.default_rng(172)
    audio = rng.normal(0, 0.1, round(rate * 0.2))
    if kind == "silence":
        audio[:] = 0
    elif kind == "speech":
        audio = 0.1 * np.sin(np.arange(audio.size) * 2 * np.pi * 181 / rate)
        audio[:round(rate * 0.02)] = 0
    elif kind == "spike":
        audio[:round(rate * 0.04)] = 0
        audio[round(rate * 0.04):round(rate * 0.042)] += 0.7

    def direct_mean(power, size, *, mode, cval):
        assert mode == "constant" and cval == 0.0
        return np.convolve(power, np.ones(size) / size, mode="same")

    actual = onset_click_metrics(audio, rate)
    with monkeypatch.context() as reference:
        reference.setattr(audio_io, "uniform_filter1d", direct_mean, raising=False)
        expected = onset_click_metrics(audio, rate)
    assert actual[0] == pytest.approx(expected[0], rel=1e-11, abs=1e-12)
    assert actual[1] == expected[1]
