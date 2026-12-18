"""Stratégies de recherche, une par marque (SPEC.md §8)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..modeles import Marque

if TYPE_CHECKING:
    from ..moteur import Session
    from .base import Strategie


def strategie_pour(session: Session) -> Strategie:
    if session.marque == Marque.NVIDIA:
        from .nvidia import StrategieNvidia
        return StrategieNvidia(session)
    from .amd import StrategieAmd
    return StrategieAmd(session)
