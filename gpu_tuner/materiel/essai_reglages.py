"""Partie 4 de TESTS_PC.md (tests 14 à 16) : premiers réglages réels, minuscules et remis à l'origine.

Lancé par le raccourci « Tests partie 4 » (script `outils_pc/partie4_reglages.ps1`, qui appelle
`gpu-tuner-cli.exe essai-reglages`). C'est le MÊME code que la recherche : le pilote NVIDIA du logiciel
(fonctions R555+ d'abord) et la garde (`securite/garde.py`), qui valide chaque valeur avec les bornes,
l'écrit dans le journal avant de l'appliquer, la relit, et remet l'origine.

- Étape 1 :
  - test 14 : plafond de fréquence ABAISSÉ à 2000 MHz pendant une charge FurMark de 30 s, puis origine. Sous
    FurMark, la RTX 5070 tourne à 2430–2490 MHz (bridée par sa puissance, partie 3) : un plafond plus bas que
    la fréquence d'origine est le réglage le plus sûr possible, et il se voit dans la fréquence mesurée ;
  - test 15 : décalage GPU de +15 MHz, relu, 10 s, puis origine ;
  - test 16 (première moitié) : +15 MHz laissé en place, puis redémarrage demandé.
- Étape 2, après le redémarrage : le décalage a-t-il disparu ? Puis origine dans tous les cas.

Jamais d'autre valeur que 2000 MHz de plafond et +15 MHz de décalage ; ni tension, ni puissance, ni VRAM.
Un arrêt brutal pendant l'étape 1 laisse au pire un plafond plus bas ou +15 MHz : sans danger, et effacé par
un redémarrage (c'est ce que vérifie le test 16).

Statut : passé en entier sur le PC le 20/12/2026 (RTX 5070, SPEC.md §9.5) ; simulé dans
tests/test_essai_reglages.py.
"""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Any

from ..fichiers import ecrire_atomique
from ..journal import Journal
from ..modeles import Marque, Mode, Reglage
from ..securite.bornes import calculer_bornes
from ..securite.garde import Garde, RefusReglage
from .base import PiloteGPU

PLAFOND_ESSAI_MHZ = 2000
DECALAGE_ESSAI_MHZ = 15
MARGE_PLAFOND_MHZ = 50  # fréquence mesurée acceptée jusqu'à plafond + 50 MHz (pas de 15 MHz, arrondis)
DUREE_CHARGE_S = 30
CHAUFFE_S = 5  # premières secondes de la charge ignorées (démarrage de FurMark)
TEMP_ARRET_C = 85  # arrêt de la charge au-delà (aux réglages d'origine : 74 °C au plus, partie 3)
ATTENTE_DECALAGE_S = 10

FICHIER_RESULTATS = "resultats_partie4.txt"
FICHIER_JOURNAL = "partie4_journal.jsonl"
FICHIER_ATTENTE = "partie4_attente_redemarrage.json"  # présent : l'étape 2 doit suivre le redémarrage

Charge = Callable[[], AbstractContextManager[Any]]


class Sortie:
    """Affiche chaque ligne et la recopie dans resultats_partie4.txt."""

    def __init__(self, fichier: Path, afficher: Callable[[str], None], ajouter: bool) -> None:
        self.fichier = fichier
        self.afficher = afficher
        if not ajouter:
            fichier.write_text("", encoding="utf-8")

    def __call__(self, ligne: str = "") -> None:
        self.afficher(ligne)
        with self.fichier.open("a", encoding="utf-8") as f:
            f.write(ligne + "\n")


def charge_furmark(chemin: str, duree_s: int = DUREE_CHARGE_S + CHAUFFE_S + 5) -> Charge:
    """FurMark dans une fenêtre 1280×720, options relevées dans sa vraie aide (fixture furmark_aide.txt)."""

    @contextmanager
    def lancer() -> Iterator[subprocess.Popen]:
        p = subprocess.Popen([chemin, "--demo", "furmark-vk", "--width", "1280", "--height", "720",
                              "--max-time", str(duree_s)])
        try:
            yield p
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()

    return lancer


def _garde(pilote: PiloteGPU, dossier: Path, origine: Reglage, mode: Mode) -> Garde:
    """Bornes du mode, comme pendant une recherche : OC+UV pour le plafond seul (test 14), OC pour le décalage
    seul (tests 15 et 16 ; en OC+UV, un décalage exige un plafond, SPEC §12.2)."""
    cap = pilote.capacites()
    desactives = {p for p, c in cap.parametres.items() if not c.disponible}
    bornes = calculer_bornes(Marque.NVIDIA, mode, pilote.plages(), origine, desactives=desactives)
    nr = () if cap.plafond_relisible else ("plafond_gpu_mhz",)
    return Garde(pilote, bornes, Journal(dossier / FICHIER_JOURNAL), non_relisibles=nr)


def _verifier_carte(pilote: PiloteGPU, sortie: Sortie) -> bool:
    info = pilote.identifier()
    sortie(f"Carte : {info.nom} (pilote {info.pilote_version})")
    if info.marque is not Marque.NVIDIA:
        sortie("Partie 4 automatique : cartes NVIDIA seulement pour l'instant (Radeon : annexe de TESTS_PC.md).")
        return False
    if not info.prise_en_charge:
        sortie(f"Carte non prise en charge : {info.raison}")
        return False
    return True


def etape1(pilote: PiloteGPU, dossier: Path, charge: Charge | None = None,
           attendre: Callable[[float], None] = time.sleep, afficher: Callable[[str], None] = print) -> bool:
    """Tests 14, 15 et première moitié du 16. Renvoie True si le redémarrage peut suivre (+15 MHz en place)."""
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / FICHIER_ATTENTE).unlink(missing_ok=True)
    sortie = Sortie(dossier / FICHIER_RESULTATS, afficher, ajouter=False)
    sortie("Gpu-auto-tweak : TESTS_PC.md, partie 4, étape 1 (tests 14, 15 et 16) : premiers réglages réels, minimes")
    if not _verifier_carte(pilote, sortie):
        return False
    origine = pilote.lire_reglage()
    sortie(f"Réglage d'origine : {origine.en_dict()}")
    if origine["decalage_gpu_mhz"] != 0 or origine["decalage_vram_mhz"] != 0:
        sortie("Un décalage est déjà en place (logiciel de réglage ?) : essais annulés par prudence. "
               "Remets-le à 0 (ou redémarre le PC), puis relance.")
        return False
    # Origine notée AVANT toute écriture : l'étape 2 (après redémarrage) la remet.
    ecrire_atomique(dossier / "partie4_origine.json", json.dumps(origine.en_dict()))
    garde_plafond = _garde(pilote, dossier, origine, Mode.OC_UV)
    garde = _garde(pilote, dossier, origine, Mode.OC)
    ok14 = ok15 = False
    try:
        ok14 = _test14(pilote, garde_plafond, origine, charge, attendre, sortie)
        ok15 = _test15(pilote, garde, origine, attendre, sortie)
    finally:  # Ctrl+C ou erreur : l'origine est remise avant tout
        garde.restaurer("fin des tests 14 et 15")
    sortie(f"\nRésumé : test 14 {'réussi' if ok14 else 'à regarder'}, test 15 {'réussi' if ok15 else 'à regarder'}")
    sortie(f"Origine remise et relue : {'oui' if garde.derniere_restauration_ok else 'NON'} "
           f"({pilote.lire_reglage().en_dict()})")
    if not garde.derniere_restauration_ok:
        sortie("ÉCHEC du retour à l'origine : redémarre le PC (les réglages NVML ne devraient pas survivre).")
        return False
    if not ok15:
        sortie("\n===== Test 16 : sauté (le décalage de +15 MHz n'a pas pu être écrit et relu au test 15) =====")
        return False
    return _test16_avant(pilote, garde, origine, dossier, sortie)


def _test14(pilote: PiloteGPU, garde: Garde, origine: Reglage, charge: Charge | None,
            attendre: Callable[[float], None], sortie: Sortie) -> bool:
    sortie(f"\n===== Test 14 : plafond de fréquence abaissé à {PLAFOND_ESSAI_MHZ} MHz sous charge =====")
    demande = Reglage({**origine, "plafond_gpu_mhz": PLAFOND_ESSAI_MHZ})
    try:
        res = garde.appliquer(demande)
    except RefusReglage as e:
        sortie(f"Refusé par la garde (rien n'a été écrit) : {e}")
        return False
    sortie(f"Écriture du plafond : {'acceptée' if res.conforme else 'NON conforme : ' + res.motif}")
    if not res.conforme:
        return False
    if charge is None:
        sortie("FurMark introuvable : plafond écrit puis retiré, mais non vérifié en charge.")
        garde.restaurer("test 14 fini")
        return True
    frequences: list[float] = []
    temp_max = 0.0
    with charge():
        attendre(CHAUFFE_S)
        for _ in range(DUREE_CHARGE_S):
            attendre(1)
            e = pilote.capteurs(0.0)
            if (e.charge_pct or 0) >= 90 and e.freq_gpu is not None:
                frequences.append(e.freq_gpu)
            temp_max = max(temp_max, e.temp_gpu or 0.0)
            if e.temp_gpu is not None and e.temp_gpu > TEMP_ARRET_C:
                sortie(f"Température {e.temp_gpu:.0f} °C au-delà de {TEMP_ARRET_C} °C : charge arrêtée.")
                break
    garde.restaurer("test 14 fini")
    if not frequences:
        sortie("La carte n'a jamais été en charge (FurMark ne s'est pas lancé ?) : plafond non vérifié.")
        return False
    f_max = max(frequences)
    respecte = f_max <= PLAFOND_ESSAI_MHZ + MARGE_PLAFOND_MHZ
    sortie(f"En charge ({len(frequences)} relevés) : fréquence {min(frequences):.0f}–{f_max:.0f} MHz, "
           f"{temp_max:.0f} °C au plus")
    limite = PLAFOND_ESSAI_MHZ + MARGE_PLAFOND_MHZ
    sortie(f"Plafond respecté : {'oui' if respecte else 'NON'} (attendu au plus {limite} MHz)")
    return respecte


def _test15(pilote: PiloteGPU, garde: Garde, origine: Reglage, attendre: Callable[[float], None],
            sortie: Sortie) -> bool:
    sortie(f"\n===== Test 15 : décalage GPU de +{DECALAGE_ESSAI_MHZ} MHz, puis retour automatique =====")
    try:
        res = garde.appliquer(Reglage({**origine, "decalage_gpu_mhz": DECALAGE_ESSAI_MHZ}))
    except RefusReglage as e:
        sortie(f"Refusé par la garde (rien n'a été écrit) : {e}")
        return False
    voie = getattr(pilote, "voies", {}).get("decalage_gpu_mhz", "fonction inconnue")
    if not res.conforme:
        sortie(f"Écriture NON conforme ({voie}) : {res.motif}")
        return False
    sortie(f"Écrit +{DECALAGE_ESSAI_MHZ} MHz par {voie} : relu {pilote.lire_reglage()['decalage_gpu_mhz']} MHz")
    attendre(ATTENTE_DECALAGE_S)
    ok = garde.restaurer("test 15 fini")
    sortie(f"Retour à l'origine : relu {pilote.lire_reglage()['decalage_gpu_mhz']} MHz "
           f"({'confirmé' if ok else 'NON confirmé'})")
    return ok


def _test16_avant(pilote: PiloteGPU, garde: Garde, origine: Reglage, dossier: Path, sortie: Sortie) -> bool:
    sortie(f"\n===== Test 16 : +{DECALAGE_ESSAI_MHZ} MHz laissé en place, puis redémarrage =====")
    res = garde.appliquer(Reglage({**origine, "decalage_gpu_mhz": DECALAGE_ESSAI_MHZ}))
    if not res.conforme:
        sortie(f"Écriture NON conforme : {res.motif}")
        return False
    ecrire_atomique(dossier / FICHIER_ATTENTE, json.dumps({"laisse": DECALAGE_ESSAI_MHZ,
                                                            "origine": origine.en_dict()}))
    sortie(f"Relu avant redémarrage : {pilote.lire_reglage()['decalage_gpu_mhz']} MHz. Le PC doit maintenant "
           "redémarrer ; la suite se lance toute seule à l'ouverture de session.")
    return True


def etape2(pilote: PiloteGPU, dossier: Path, afficher: Callable[[str], None] = print) -> bool:
    """Après le redémarrage : le décalage a-t-il disparu ? Puis origine dans tous les cas."""
    sortie = Sortie(dossier / FICHIER_RESULTATS, afficher, ajouter=(dossier / FICHIER_RESULTATS).exists())
    sortie("\n===== Test 16 (suite) : après le redémarrage =====")
    attente = dossier / FICHIER_ATTENTE
    if not attente.exists():
        sortie("Aucun essai en attente : l'étape 1 n'a pas laissé de décalage. Rien à faire.")
        return False
    donnees = json.loads(attente.read_text(encoding="utf-8"))
    origine = Reglage(donnees["origine"])  # du fichier, pas de la carte : la carte a pu garder le réglage
    if not _verifier_carte(pilote, sortie):
        return False
    actuel = pilote.lire_reglage()
    disparu = actuel["decalage_gpu_mhz"] == origine["decalage_gpu_mhz"]
    sortie(f"Décalage GPU relu après redémarrage : {actuel['decalage_gpu_mhz']} MHz "
           f"(laissé avant : +{donnees['laisse']} MHz)")
    sortie("Le réglage a disparu au redémarrage : oui (bon pour la sécurité)" if disparu else
           "Le réglage a SURVÉCU au redémarrage : important pour la sécurité, à signaler.")
    ok = _garde(pilote, dossier, origine, Mode.OC).restaurer("partie 4 : après redémarrage")
    sortie(f"Origine remise et relue : {'oui' if ok else 'NON'} ({pilote.lire_reglage().en_dict()})")
    if ok:
        attente.unlink(missing_ok=True)
    return ok and disparu
