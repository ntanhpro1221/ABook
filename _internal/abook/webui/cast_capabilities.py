"""Capabilities of the commands implemented by our cast adapter.

A renderer advertisement alone never enables a control. Non-1x playback needs
an implemented backend and renderer evidence before adding a rate here.
"""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CastCapabilities:
    rates: tuple[float, ...] = (1.0,)
    volume: bool = False
    sleep: bool = True

    def view(self) -> dict:
        return {**asdict(self), "rates": list(self.rates)}
