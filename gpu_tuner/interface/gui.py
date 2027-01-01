"""Interface graphique (PySide6) : 3 modes, progression en direct, arrêt d'urgence, transparence.

- Mode développement : GPU simulé (« mode démonstration »), le vrai matériel n'est pas proposé.
- Version publiée (EDITION_PUBLIEE, toutes les versions compilées) : écran de confirmation clair, puis
  l'écran pour débutants sur la vraie carte ; pas de carte simulée.
- Le tableau montre pour chaque réglage : valeur d'ORIGINE, valeur DEMANDÉE, valeur RÉELLEMENT APPLIQUÉE
  (relue dans le pilote). Chaque écriture est ajoutée au journal affiché.
"""

from __future__ import annotations

import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import EDITION_PUBLIEE, __version__, langue
from ..config import Options, Temperatures
from ..fichiers import chemin_lisible
from ..journal import lire_journal
from ..langue import a_traduire, active, tr
from ..materiel.simulation import SCENARIOS
from ..modeles import LIBELLES, Duree, Mode
from ..rapport.rapport import anonymiser
from ..rapport.rapport import ecrire as ecrire_rapport
from ..resultats import DUREES_TYPIQUES
from ..securite.surveillant import LienSurveillant, SurveillantAbsent
from ..simulation import rechercher_en_simulation
from ..systeme.environnement import sortie_utf8
from ..systeme.windows import signaler_ouvert
from .cli import carte_pour, dossier_defaut

DESCRIPTIONS = {
    Mode.OC: "Plus de performances, plus de chaleur : fréquences GPU et VRAM augmentées, limite de puissance "
             "relevée au maximum du fabricant ; tension jamais au-dessus de l'origine.",
    Mode.OC_UV: "Même chaleur, plus de performances : tension abaissée, fréquence relevée, consommation "
                "gardée à celle d'origine.",
    Mode.UV: "Mêmes performances, moins de chaleur : fréquence d'origine, tension la plus basse possible.",
}
AVANT_DE_COMMENCER = a_traduire(
    "Pendant la recherche, n'utilisez pas le PC : cela fausse les mesures, et un plantage pourrait vous faire perdre "
    "votre travail.\n\n• Enregistrez vos fichiers ouverts.\n• Fermez les autres applications.\n• La mise en veille "
    "est bloquée pendant la recherche.\n\nDurée estimée : {duree}.\n\nCommencer ?")


class Travailleur(QObject):
    """Mène la recherche hors du fil de l'interface. Le dossier est fixe : journal, état de la carte et origine
    y restent après un plantage, pour la reprise, le surveillant et la commande « restaurer »."""

    evenement = Signal(str, object)
    termine = Signal(object)

    def __init__(self, scenario: str, graine: int, options: Options, dossier: Path, ralentir_s: float = 0.0,
                 accord_reprise: bool = False, reprise: bool = False) -> None:
        super().__init__()
        self.scenario, self.graine, self.options, self.dossier = scenario, graine, options, dossier
        self.ralentir_s = ralentir_s
        self.accord_reprise = accord_reprise  # demandé dans le fil de l'interface, avant le départ
        self.reprise = reprise
        self.session: Any = None
        self.carte: Any = None
        self._pause = self._arret = False  # demandés avant que la session existe : gardés pour elle

    def executer(self) -> None:
        from ..moteur import ResultatRecherche

        res: Any = None
        lien: LienSurveillant | None = None
        try:
            self.dossier.mkdir(parents=True, exist_ok=True)
            self.carte = carte_pour(self.dossier, self.scenario, self.graine)
            lien = LienSurveillant(self.dossier, temp_max=self.options.temperatures.gpu,
                                   avant_signal=self.carte.sauvegarder)
            lien.demarrer()  # aucune écriture sans surveillant prêt

            def battement() -> None:
                if self.ralentir_s:
                    time.sleep(self.ralentir_s)
                lien.battement()

            lancees: list[Any] = []  # plus d'une : un redémarrage du PC a été simulé, la recherche reprend toute seule

            def noter(s: Any) -> None:
                lancees.append(s)
                self._noter(s)

            res, _ = rechercher_en_simulation(self.carte, self.dossier, self.options,
                                              observateur=lambda e, d: self.evenement.emit(e, d),
                                              battement=battement, sur_session=noter,
                                              confirmer_reprise=lambda: self.accord_reprise or len(lancees) > 1, reprise=self.reprise)
            ecrire_rapport(res, self.dossier)
        except SurveillantAbsent as e:
            lien = None
            res = ResultatRecherche(statut="arret", motif=str(e))
        except Exception as e:  # noqa: BLE001 - l'interface ne doit jamais rester bloquée
            # Recherche déjà finie (rapport impossible à écrire) : son résultat. Avant la session, rien n'est écrit.
            res = res or ResultatRecherche(statut="arret", motif=tr("Erreur interne : {erreur}", erreur=e),
                                           origine_remise=self.session is None)
        finally:
            if self.carte is not None:
                self.carte.sauvegarder()
            if lien is not None:
                lien.terminer(res is not None and res.origine_remise)
        self.termine.emit(res)

    def _noter(self, session: Any) -> None:
        self.session = session
        if self._pause:
            session.pause_demandee = True
        if self._arret:
            session.arret_urgence = True

    def pause(self) -> None:
        self._pause = True
        if self.session is not None:
            self.session.pause_demandee = True

    def urgence(self) -> None:
        self._arret = True
        if self.session is not None:
            self.session.arret_urgence = True


class FenetrePrincipale(QMainWindow):
    def __init__(self, dossier: Path | None = None, confirmer: Any = None, ralentir_s: float = 0.0) -> None:
        super().__init__()
        self.setWindowTitle("Gpu-auto-tweak — meilleur réglage validé")
        self.dossier = dossier or dossier_defaut() / "demonstration"
        self.confirmer = confirmer or self._confirmer_dialogue
        self.ralentir_s = ralentir_s
        self.fil: QThread | None = None
        self.travailleur: Travailleur | None = None
        self.resultat: Any = None
        self.origine: dict[str, int] = {}
        self._construire()

    # ------------------------------------------------------------------ construction
    def _construire(self) -> None:
        central = QWidget()
        v = QVBoxLayout(central)
        bandeau = QLabel("MODE DÉMONSTRATION — carte graphique simulée, aucun matériel n'est touché"
                         if not EDITION_PUBLIEE else "Carte graphique réelle")
        bandeau.setStyleSheet("background:#fff3cd;padding:6px;border-radius:4px;")
        v.addWidget(bandeau)

        g_mode = QGroupBox("1. Choisissez un mode")
        lm = QVBoxLayout(g_mode)
        self.groupe_modes = QButtonGroup(self)
        self.boutons_mode: dict[Mode, QRadioButton] = {}
        for m in Mode:
            b = QRadioButton(f"{m.libelle} — {DESCRIPTIONS[m]}")
            self.groupe_modes.addButton(b)
            self.boutons_mode[m] = b
            lm.addWidget(b)
        self.boutons_mode[Mode.OC_UV].setChecked(True)
        v.addWidget(g_mode)

        g_opt = QGroupBox("2. Réglages (facultatif)")
        f = QFormLayout(g_opt)
        self.duree = QComboBox()
        for d in Duree:
            self.duree.addItem(d.value.capitalize(), d)
        self.duree.setCurrentIndex(1)
        self.temp_max = QDoubleSpinBox()
        self.temp_max.setRange(60, 95)
        self.temp_max.setValue(Temperatures().gpu)
        self.temp_max.setSuffix(" °C")
        self.perte = QDoubleSpinBox()
        self.perte.setRange(0, 10)
        self.perte.setValue(0)
        self.perte.setSuffix(" %")
        self.puissance = QSpinBox()
        self.puissance.setRange(-1, 30)
        self.puissance.setSuffix(" % (0 = limite d'origine)")
        self.puissance.setSpecialValueText("maximum du fabricant (mode OC)")  # affiché pour -1
        self.puissance.setValue(-1)
        self.vram = QCheckBox("Optimiser aussi la VRAM (mode 2)")
        self.scenario = QComboBox()
        for s in sorted(SCENARIOS):
            self.scenario.addItem(s)
        self.graine = QSpinBox()
        self.graine.setRange(1, 10_000)
        f.addRow("Durée", self.duree)
        f.addRow("Température GPU max", self.temp_max)
        f.addRow("Perte de performance max (mode 3)", self.perte)
        f.addRow("Limite de puissance (mode OC)", self.puissance)
        f.addRow("", self.vram)
        f.addRow("Carte simulée", self.scenario)
        f.addRow("Numéro de la carte simulée", self.graine)
        v.addWidget(g_opt)

        h = QHBoxLayout()
        self.b_demarrer = QPushButton("Démarrer")
        self.b_pause = QPushButton("Pause (reprendre plus tard)")
        self.b_urgence = QPushButton("ARRÊT D'URGENCE")
        self.b_urgence.setStyleSheet("background:#c62828;color:white;font-weight:bold;padding:8px;")
        self.b_pause.setEnabled(False)
        self.b_urgence.setEnabled(False)
        self.b_demarrer.clicked.connect(self.demarrer)
        self.b_pause.clicked.connect(self.pause)
        self.b_urgence.clicked.connect(self.urgence)
        for b in (self.b_demarrer, self.b_pause, self.b_urgence):
            h.addWidget(b)
        v.addLayout(h)

        self.etape = QLabel("Prêt.")
        self.etape.setFont(QFont(self.etape.font().family(), weight=QFont.Weight.Bold))
        self.progression = QProgressBar()
        self.progression.setRange(0, 0)
        self.progression.setVisible(False)
        self.dernier = QLabel("")
        self.dernier.setWordWrap(True)
        v.addWidget(self.etape)
        v.addWidget(self.progression)
        v.addWidget(self.dernier)

        self.tableau = QTableWidget(0, 4)
        self.tableau.setHorizontalHeaderLabels(["Réglage", "Origine", "Demandé", "Réellement appliqué (relu)"])
        self.tableau.horizontalHeader().setStretchLastSection(True)
        v.addWidget(QLabel("Valeurs du pilote"))
        v.addWidget(self.tableau)
        self.journal = QListWidget()
        v.addWidget(QLabel("Journal de chaque écriture"))
        v.addWidget(self.journal)
        self.resultat_label = QLabel("")
        self.resultat_label.setWordWrap(True)
        v.addWidget(self.resultat_label)
        self.setCentralWidget(central)
        self.resize(900, 820)

    # ------------------------------------------------------------------ actions
    def mode(self) -> Mode:
        return next(m for m, b in self.boutons_mode.items() if b.isChecked())

    def options(self) -> Options:
        return Options(mode=self.mode(), duree=Duree(self.duree.currentData()),
                       temperatures=Temperatures(gpu=self.temp_max.value()), perte_max=self.perte.value() / 100,
                       autoriser_puissance_pct=None if self.puissance.value() < 0 else self.puissance.value(),
                       vram=True if (self.vram.isChecked() and self.mode() == Mode.OC_UV) else None)

    def _confirmer_dialogue(self, texte: str) -> bool:
        r = QMessageBox.question(self, "Avant de commencer", texte)
        return r == QMessageBox.StandardButton.Yes

    def demarrer(self) -> None:
        opts = self.options()
        if not self.confirmer(tr(AVANT_DE_COMMENCER, duree=tr(DUREES_TYPIQUES[opts.duree]))):
            return
        self.journal.clear()
        self.tableau.setRowCount(0)
        self.resultat = None
        self.resultat_label.setText("")
        # §12.7 : une reprise se confirme ici, dans le fil de l'interface, avant de lancer quoi que ce soit.
        etat = lire_journal(self.dossier / "essais.jsonl").etat_derniere_session()
        accord = reprise = False
        if etat == "interrompue":
            accord = self.confirmer("Une recherche a été interrompue (plantage ou redémarrage). L'essai en cours "
                                    "sera marqué instable. La reprendre ?\n\nNon : les réglages d'origine sont "
                                    "remis et la recherche s'arrête.")
        elif etat == "pause":
            accord = reprise = self.confirmer("Une recherche est en pause. La reprendre ?\n\nNon : une nouvelle "
                                              "recherche commence.")
        self.travailleur = Travailleur(self.scenario.currentText(), self.graine.value(), opts, self.dossier,
                                       self.ralentir_s, accord_reprise=accord, reprise=reprise)
        self.fil = _Fil(self.travailleur)
        self.travailleur.evenement.connect(self.sur_evenement)
        self.travailleur.termine.connect(self.sur_fin)
        self.b_demarrer.setEnabled(False)
        self.b_pause.setEnabled(True)
        self.b_urgence.setEnabled(True)
        self.progression.setVisible(True)
        self.etape.setText("Démarrage…")
        self.fil.start()

    def pause(self) -> None:
        if self.travailleur:
            self.travailleur.pause()
            self.etape.setText("Pause demandée : fin du test en cours, puis retour aux réglages d'origine…")

    def urgence(self) -> None:
        if self.travailleur:
            self.travailleur.urgence()
            self.etape.setText("ARRÊT D'URGENCE : retour immédiat aux réglages d'origine…")

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - nom imposé par Qt
        """Fermer la fenêtre pendant une recherche = pause : l'origine est remise AVANT de quitter (sinon le fil
        serait tué à la sortie du programme avec le réglage d'essai actif), et l'avancée est gardée."""
        if self.fil is not None and self.fil.isRunning():
            self.pause()
            self.fil.wait(120_000)
        event.accept()

    # ------------------------------------------------------------------ événements du moteur
    def sur_evenement(self, evt: str, d: Any) -> None:
        if evt == "etape":
            self.etape.setText(tr(str(d)))
        elif evt == "essai":
            self.dernier.setText(f"Essai n° {d['numero']} ({d['phase']}) en cours…")
        elif evt == "ecriture":
            self._afficher_ecriture(d)
        elif evt == "verdict":
            motif = f" — {d.motifs[0]}" if d.motifs else ""
            self.dernier.setText(f"Essai n° {d.numero} : {d.verdict.value}{motif}")

    def _afficher_ecriture(self, ecr: Any) -> None:
        demande = ecr.demande.en_dict()
        applique = ecr.applique.en_dict() if ecr.applique else {}
        origine = ecr.origine.en_dict()
        self.origine = origine
        self.tableau.setRowCount(len(demande))
        for i, (k, v) in enumerate(demande.items()):
            relu = applique.get(k, "refusé")
            if k in getattr(ecr, "non_relisibles", []):
                relu = f"{relu} (non relisible : vérifié par la fréquence mesurée)"
            for j, val in enumerate((LIBELLES.get(k, k), origine.get(k), v, relu)):
                self.tableau.setItem(i, j, QTableWidgetItem(str(val)))
        etat = "conforme" if ecr.conforme else f"NON CONFORME — origine remise ({ecr.motif})"
        self.journal.addItem(f"Écriture : {', '.join(f'{k}={v}' for k, v in demande.items())} → {etat}")
        self.journal.scrollToBottom()

    def sur_fin(self, res: Any) -> None:
        self.resultat = res
        self.progression.setVisible(False)
        self.b_demarrer.setEnabled(True)
        self.b_pause.setEnabled(False)
        self.b_urgence.setEnabled(False)
        texte = {"valide": "Meilleur réglage validé trouvé.", "aucun": "Aucun réglage meilleur que l'origine.",
                 "arret": "Recherche arrêtée.", "pause": "Recherche en pause (reprise possible).",
                 "pilote_change": "Pilote modifié : nouvelle recherche nécessaire.",
                 "restauration_echouee": "ÉCHEC DE LA REMISE DES RÉGLAGES D'ORIGINE."}.get(res.statut, res.statut)
        if res.final is not None:
            texte += "\nRéglage : " + ", ".join(f"{LIBELLES.get(k, k)} = {v}" for k, v in res.final.en_dict().items())
        if res.motif:
            texte += "\n" + res.motif
        for w in getattr(res, "avertissements", []):
            texte += "\n⚠ " + w
        if res.origine_remise:
            texte += "\nRéglages d'origine remis (relecture confirmée). Rapport : rapport.html"
        else:
            texte += "\nLes réglages d'origine n'ont PAS pu être confirmés : le surveillant réessaiera à la fermeture."
        self.etape.setText("Terminé.")
        self.resultat_label.setText(texte)


class _Fil(QThread):
    """Fil de la recherche : il se termine quand la recherche est finie (pas de boucle d'événements à
    arrêter), ce qui permet de l'attendre à la fermeture de la fenêtre."""

    def __init__(self, travailleur: Travailleur) -> None:
        super().__init__()
        self.travailleur = travailleur

    def run(self) -> None:
        self.travailleur.executer()


def texte_carte_inaccessible(e: Exception) -> str:
    from ..materiel.choix import ChoixImpossible

    if isinstance(e, ChoixImpossible):
        if e.plusieurs:
            return tr("Votre PC a plusieurs cartes graphiques dédiées : cette version ne sait en régler qu'une seule à la "
                      "fois et ne choisit pas à votre place. Rien n'a été modifié.")
        return tr("Votre PC n'a pas de carte graphique dédiée : Gpu-auto-tweak ne règle pas la puce graphique intégrée "
                  "au processeur. Rien n'a été modifié.")
    return tr("Aucune carte graphique NVIDIA ou AMD n'a répondu. Rien n'a été modifié.\n\n• Votre carte est une GeForce "
              "ou une Radeon : installez ou réinstallez son pilote, redémarrez le PC, puis rouvrez Gpu-auto-tweak.\n"
              "• Votre carte est une Intel : cette version ne sait pas la régler.\n\nDétail technique : {detail}",
              detail=f"{type(e).__name__}: {e}")


FICHIER_ERREURS = "erreurs.txt"
TAILLE_MAX_ERREURS = 1_000_000  # une erreur répétée toute une nuit ne remplit pas le disque


def erreur_imprevue(dossier: Any, type_: Any, valeur: Any, trace: Any) -> str:
    """Note une erreur imprévue de la fenêtre et renvoie le texte à montrer. Sans cela, un bouton en erreur ne fait
    rien du tout (.exe sans console) : ni message, ni trace à envoyer. Ce fichier est fait pour être publié : ni nom
    d'utilisateur ni nom du PC, même dans le chemin montré à l'écran."""
    fichier = dossier / FICHIER_ERREURS
    trace_lisible = anonymiser("".join(traceback.format_exception(type_, valeur, trace)))
    try:
        fichier.parent.mkdir(parents=True, exist_ok=True)
        plein = fichier.exists() and fichier.stat().st_size > TAILLE_MAX_ERREURS
        with fichier.open("w" if plein else "a", encoding="utf-8") as f:
            f.write(time.strftime(f"%Y-%m-%d %H:%M:%S Gpu-auto-tweak {__version__}\n") + trace_lisible + "\n")
    except OSError:
        pass
    return tr("Une erreur imprévue s'est produite : {erreur}\n\nRéessayez, ou fermez et rouvrez Gpu-auto-tweak. Si "
              "elle revient, signalez-la sur la page GitHub du projet avec le fichier :\n{fichier}",
              erreur=str(valeur) or type_.__name__, fichier=chemin_lisible(fichier))


def montrer(parent: Any, icone: QMessageBox.Icon, titre: str, texte: str) -> None:
    """Un message et son bouton, dans la langue du logiciel (les boutons de Qt, eux, resteraient en anglais)."""
    boite = QMessageBox(icone, titre, texte, parent=parent)
    boite.setTextFormat(Qt.TextFormat.PlainText)  # une erreur peut contenir « <…> », que Qt prendrait pour du HTML
    boite.addButton(tr("OK"), QMessageBox.ButtonRole.AcceptRole)
    boite.exec()


def _montrer_erreurs(dossier: Any) -> None:
    ouverte: list[bool] = []

    def crochet(type_: Any, valeur: Any, trace: Any) -> None:
        texte = erreur_imprevue(dossier, type_, valeur, trace)
        if ouverte or threading.current_thread() is not threading.main_thread():
            return  # une seule boîte à la fois, et jamais hors du fil de l'interface
        ouverte.append(True)
        try:
            montrer(None, QMessageBox.Icon.Warning, "Gpu-auto-tweak", texte)
        finally:
            ouverte.clear()

    sys.excepthook = crochet


MENAGE_MS = 30_000


def _vraie_carte(app: QApplication) -> int:
    """Édition publiée : l'écran pour débutants sur la vraie carte. AMD : à tester sur le PC."""
    from ..systeme import communaute, ecrans, extinction, mise_a_jour
    from ..systeme.navigateurs import Navigateurs
    from ..systeme.reprise_auto import executer_reel
    from .accueil import FenetreAccueil
    from .cartes import CarteReelle
    from .materiel import Materiel, dossier_materiel
    from .versions import installateur

    dossier = dossier_materiel(dossier_defaut())
    dossier.mkdir(parents=True, exist_ok=True)
    _montrer_erreurs(dossier)
    carte = CarteReelle(dossier, materiel=Materiel(communaute=communaute.lire))
    try:
        carte.pilote()
        carte.identifier()
    except Exception as e:  # noqa: BLE001 - pas de carte dédiée, pilote absent…
        montrer(None, QMessageBox.Icon.Warning, "Gpu-auto-tweak", texte_carte_inaccessible(e))
        return 3
    maj = installateur(dossier)
    f = FenetreAccueil(dossier, carte=carte, taches=executer_reel, lire_communaute=communaute.lire,
                       eteindre=extinction.eteindre, installateur=maj, navigateurs=Navigateurs(dossier),
                       ecrans=ecrans.lire)
    f.show()
    f.ouvrir_navigateurs()  # avant le signal : l'ancienne version, qui se ferme alors, ne les rend pas
    mise_a_jour.signaler_fenetre(dossier)
    if maj is not None:  # l'ancienne version, fermée entre-temps, ne tient plus ses fichiers
        QTimer.singleShot(MENAGE_MS, maj.nettoyer)
    prevenir_avant_l_extinction(app, f)
    threading.Thread(target=carte.nettoyer).start()  # quelques secondes : la fenêtre n'attend pas
    QTimer.singleShot(0, f.ouverture)  # nouvelle version (une fois), paramètres retrouvés ; jamais avec --demarrage
    return app.exec()


def prevenir_avant_l_extinction(app: QApplication, f: Any) -> None:
    """Windows s'éteint, redémarre ou ferme la session : la fenêtre a quelques secondes pour mettre en pause."""
    from ..systeme.windows import prevenu_en_premier

    prevenu_en_premier()
    app.commitDataRequest.connect(f.fin_de_windows, Qt.ConnectionType.DirectConnection)
    app.aboutToQuit.connect(f.fin_de_windows)
    app.aboutToQuit.connect(f.rendre_navigateurs)  # après : sait alors si la recherche reprendra toute seule


def dossier_demande(argv: list[str]) -> Path:
    if "--dossier" in argv and argv.index("--dossier") + 1 < len(argv):
        return Path(argv[argv.index("--dossier") + 1])
    return dossier_defaut()


def appliquer_sens() -> None:
    """Arabe et ourdou : toutes les fenêtres de droite à gauche."""
    QApplication.setLayoutDirection(Qt.LayoutDirection.RightToLeft if active().droite_a_gauche
                                    else Qt.LayoutDirection.LeftToRight)


def demarrage_sans_fenetre(argv: list[str]) -> int:
    """`gpu-tuner.exe --dossier <base> --demarrage` (tâche de démarrage de Windows) : remet le réglage appliqué
    s'il est toujours valable, sans fenêtre ni terminal ; sinon, notification en bas à droite. À tester sur le
    PC."""
    from ..systeme import notification
    from .materiel import demarrage, dossier_materiel

    base = dossier_demande(argv)
    try:
        return demarrage(base, notifier=lambda titre, texte: notification.afficher(titre, texte))
    except Exception:  # noqa: BLE001 - sans cela, Windows montrerait une erreur technique à l'ouverture de session
        erreur_imprevue(dossier_materiel(base), *sys.exc_info())
        return 1


def main() -> int:
    sortie_utf8()  # rouverte par une mise à jour, la fenêtre a une sortie (vers NUL), en cp1252
    langue.activer(base=dossier_demande(sys.argv[1:]))  # avant le premier texte : langue choisie, ou celle de Windows
    if "--demarrage" in sys.argv[1:]:  # avant tout écran : la tâche de démarrage ne montre aucune fenêtre
        return demarrage_sans_fenetre(sys.argv[1:])
    signaler_ouvert()
    app = QApplication.instance() or QApplication(sys.argv)
    appliquer_sens()
    if EDITION_PUBLIEE:  # pas d'avertissement à l'ouverture (21/12/2026) : celui qui installe sait ce que fait
        return _vraie_carte(app)  # le logiciel ; « Avant de commencer » reste avant chaque recherche
    from .accueil import (
        FenetreAccueil,  # l'écran pour débutants (SPEC.md §15 bis) ; « Détails » = cette fenêtre
    )

    f = FenetrePrincipale() if "--details" in sys.argv[1:] else FenetreAccueil()
    f.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
