"""One slow peer must not keep completed peers in a loading state."""
import threading
import pytest

from abook.webui import remote_books


def test_each_peer_finishes_independently_and_state_is_transient(tmp_path, monkeypatch):
    computers = remote_books.Computers(tmp_path / "computers.json")
    monkeypatch.setattr(computers, "_read", lambda: {"computers": {"one": {"name": "A", "token": "private"}, "two": {"name": "B"}}})
    entered = {key: threading.Event() for key in ("one", "two")}
    release = {key: threading.Event() for key in entered}

    def work(root, peers, key, report):
        entered[key].set()
        assert release[key].wait(5)

    monkeypatch.setattr(remote_books, "_refresh_computer_inner", work)
    threads = {key: threading.Thread(target=remote_books._refresh_computer, args=(tmp_path, computers, key, {})) for key in entered}
    for thread in threads.values(): thread.start()
    try:
        assert all(event.wait(5) for event in entered.values())
        assert all(row.get("refreshing") for row in computers.list())
        assert all("token" not in row for row in computers.list())
        release["one"].set(); threads["one"].join(5)
        rows = {row["id"]: row for row in computers.list()}
        assert not rows["one"].get("refreshing") and rows["two"]["refreshing"]
    finally:
        for event in release.values(): event.set()
        for thread in threads.values(): thread.join(5)
    assert not any(row.get("refreshing") for row in computers.list())
    assert not computers.path.exists()


def test_refresh_errors_always_release_the_row(tmp_path, monkeypatch):
    computers = remote_books.Computers(tmp_path / "computers.json")
    def fail(*args): raise RuntimeError("synthetic failure")
    monkeypatch.setattr(remote_books, "_refresh_computer_inner", fail)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        remote_books._refresh_computer(tmp_path, computers, "one", {})
    assert computers._refreshing == {}
