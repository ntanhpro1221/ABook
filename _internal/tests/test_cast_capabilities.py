import pytest

from abook.webui.cast import CastError, CastPlayers, Renderer
from abook.webui.cast_capabilities import CastCapabilities


def test_capabilities_default_to_implemented_1x_without_claiming_volume():
    assert CastCapabilities().view() == {"rates": [1.0], "volume": False, "sleep": True}
    assert CastCapabilities(volume=True).view()["volume"] is True


@pytest.mark.parametrize("protocol", ["dlna", "gcast"])
def test_discovered_devices_never_imply_variable_rate(protocol):
    renderer = Renderer("id", "device", "speaker", "203.0.113.2", protocol=protocol)
    row = CastPlayers._presence(renderer, None, None, 0)
    assert row["capabilities"]["rates"] == [1.0]
    assert not row["capabilities"]["volume"]
    players = CastPlayers(lambda _: {}, lambda *_: None, lambda *_: None)
    try:
        with pytest.raises(CastError, match="1x"):
            players._apply(renderer, None, {"action": "rate", "rate": 1.5})
    finally:
        players.close()
