"""Horloge : virtuelle en simulation (instantanée), réelle sur le matériel."""

from __future__ import annotations

import time


class Horloge:
    def maintenant(self) -> float:
        raise NotImplementedError

    def avancer(self, secondes: float) -> None:
        raise NotImplementedError


class HorlogeVirtuelle(Horloge):
    def __init__(self, depart: float = 0.0) -> None:
        self._t = depart

    def maintenant(self) -> float:
        return self._t

    def avancer(self, secondes: float) -> None:
        self._t += max(0.0, secondes)


class HorlogeReelle(Horloge):
    def maintenant(self) -> float:
        return time.monotonic()

    def avancer(self, secondes: float) -> None:
        time.sleep(max(0.0, secondes))
