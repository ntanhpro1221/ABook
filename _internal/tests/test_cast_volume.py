"""RenderingControl is optional; transport must work without it."""
import pytest

from abook.webui import cast
from abook.webui.sync import remote_command
from tests.test_cast import Book, _renderer, _players, _found, _now, _until


def test_volume_round_trip_and_external_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(cast, "VOLUME_SECONDS", 0.05)
    monkeypatch.setattr(cast, "PLAYING_POLL", 0.05)
    with _renderer() as device, _players(Book(tmp_path), device) as players:
        speaker = _found(players)["device"]
        assert _now(players)["volume"] is None
        players.send(speaker, {"action": "load", "bookId": "sach", "chapterId": 1, "seconds": 0.0})
        assert _now(players)["volume"] == 30
        players.send(speaker, remote_command({"action": "volume", "level": 55}, cast=True))
        assert device.volume == 55 and _now(players)["volume"] == 55
        device.volume = 12
        _until(lambda: _now(players)["volume"] == 12)
        calls = [args for action, args in device.actions if action == "SetVolume"]
        assert calls[-1] == {"InstanceID": "0", "Channel": "Master", "DesiredVolume": "55"}


@pytest.mark.parametrize("bad", [-1, 101, True, 50.5, "50", None, float("nan")])
def test_invalid_volume_is_rejected_before_transport(bad):
    with pytest.raises(ValueError):
        remote_command({"action": "volume", "level": bad}, cast=True)
    with pytest.raises(ValueError):
        remote_command({"action": "volume", "level": 50})


def test_an_advertised_service_that_rejects_volume_does_not_break_playback(tmp_path):
    with _renderer(volume_control=False) as device, _players(Book(tmp_path), device) as players:
        speaker = _found(players)["device"]
        players.send(speaker, {"action": "load", "bookId": "sach", "chapterId": 1, "seconds": 0.0})
        assert _now(players)["volume"] is None
        _until(lambda: device.state == "PLAYING")
        with pytest.raises(cast.CastError):
            players.send(speaker, {"action": "volume", "level": 50})
        assert device.volume == 30
        players.send(speaker, {"action": "pause"})
        assert not _now(players)["playing"]


def test_no_rendering_service_does_not_send_volume_soap():
    renderer = cast.Renderer("id", "name", "speaker", "203.0.113.2")
    backend = cast.DlnaBackend(renderer)
    assert backend.volume() is None
    with pytest.raises(cast.CastError):
        backend.set_volume(50)


@pytest.mark.parametrize("reported", ["-1", "101", "not a number", "1.5"])
def test_invalid_device_volume_never_becomes_a_capability(reported, monkeypatch):
    renderer = cast.Renderer("id", "name", "speaker", "203.0.113.2", rc_url="http://203.0.113.2/rc", rc_type="rc")
    monkeypatch.setattr(cast, "soap", lambda *a, **kw: {"CurrentVolume": reported})
    assert cast.DlnaBackend(renderer).volume() is None
