"""Diagnostic AMD en LECTURE SEULE, par la liaison officielle `amd-adlx` (ADLX, fournie avec le pilote AMD).

Sert à vérifier sur un vrai PC ce que la simulation ne peut pas prouver : que la liaison s'ouvre, que les noms
des méthodes et la forme de leurs retours sont bien ceux attendus (relevés dans `adlx/ADLX.pyi`, voir
`amd_adlx.py`). Un GPU intégré Radeon (Ryzen 7000, RDNA2) suffit pour cela, même s'il n'est jamais réglé.

Aucune écriture : seules des fonctions `Get…`, `Is…` et les lectures de capteurs sont appelées, et
l'adaptateur n'est utilisé que par `identifier`, `capacites`, `plages`, `lire_reglage` et `capteurs`.
Commandes : `gpu-tuner-cli --hardware diagnostic --amd` et le test 7 de `gpu-tuner-cli tests-pc`.
Jamais essayé sur une vraie carte AMD : à tester sur le PC.
"""

from __future__ import annotations

from typing import Any

from .amd_adlx import PiloteAdlx


def ouvrir_adlx() -> Any:
    """Le module de la liaison officielle (inclus dans le .exe publié)."""
    from adlx import ADLX  # paquet amd-adlx

    return ADLX


def _lire(f: Any) -> Any:
    """Une lecture ; son erreur est notée au lieu d'arrêter le diagnostic."""
    try:
        v = f()
    except Exception as e:  # noqa: BLE001 - on veut tout noter
        return f"ERREUR: {type(e).__name__}: {e}"
    if hasattr(v, "name") and not isinstance(v, str | int | float):
        return str(v.name)  # énumération de la liaison (ADLX_GPU_TYPE…)
    if isinstance(v, dict | list | tuple | str | int | float | bool) or v is None:
        return v
    return repr(v)


def _carte(adlx: Any, index: int) -> dict:
    p = PiloteAdlx(adlx, index)
    g, t = p.gpu, p.tuning
    d: dict[str, Any] = {
        "nom": _lire(g.Name),
        "type": _lire(g.Type),
        "externe": _lire(g.IsExternal),
        "pilote": _lire(g.DriverVersion),
        "logiciel_amd": _lire(g.AMDSoftwareVersion),
        "vram_mo": _lire(g.TotalVRAM),
        "reglage_manuel_gpu": _lire(lambda: t.IsSupportedManualGFXTuning(g)),
        "reglage_manuel_vram": _lire(lambda: t.IsSupportedManualVRAMTuning(g)),
        "reglage_puissance": _lire(lambda: t.IsSupportedManualPowerTuning(g)),
        "reglages_d_usine": _lire(lambda: t.IsAtFactory(g)),
    }
    try:
        info = p.identifier()
        d["gpu_tuner"] = {"prise_en_charge": info.prise_en_charge, "raison": info.raison,
                          "generation": info.generation}
        if info.prise_en_charge:
            d["plages [min, max, pas, defaut]"] = {k: [v.min, v.max, v.pas, v.defaut]
                                                  for k, v in p.plages().items()}
            d["reglage_actuel"] = dict(p.lire_reglage())
    except Exception as e:  # noqa: BLE001
        d["gpu_tuner"] = f"ERREUR: {type(e).__name__}: {e}"
    try:
        e = p.capteurs(0.0)
        d["capteurs"] = {"temp_gpu": e.temp_gpu, "puissance_w": e.puissance_w, "freq_gpu": e.freq_gpu,
                         "freq_vram": e.freq_vram, "tension_mv": e.tension_mv, "temp_point_chaud": e.temp_point_chaud,
                         "temp_memoire": e.temp_memoire, "charge_pct": e.charge_pct}
    except Exception as e:  # noqa: BLE001
        d["capteurs"] = f"ERREUR: {type(e).__name__}: {e}"
    return d


def diagnostic_amd(adlx: Any = None) -> dict:
    """Toutes les cartes AMD vues par ADLX, en lecture seule. Lève une exception si ADLX ne s'ouvre pas."""
    adlx = adlx if adlx is not None else ouvrir_adlx()
    aide = adlx.ADLXHelper()
    res = aide.Initialize()
    nom = getattr(res, "name", res)
    if nom not in ("ADLX_OK", 0, "ADLX_ALREADY_INITIALIZED"):
        raise RuntimeError(f"ADLX ne s'ouvre pas ({nom}) : pilote AMD absent ou trop ancien")
    try:
        n = len(aide.GetSystemServices().GetGPUs())
        return {"liaison": str(getattr(adlx, "__version__", "?")), "nombre_de_cartes": n,
                "cartes": [_carte(adlx, i) for i in range(n)]}
    finally:
        try:
            aide.Terminate()
        except Exception:  # noqa: BLE001 - la lecture est faite, la fermeture est accessoire
            pass
