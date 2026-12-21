"""Notification Windows en bas à droite de l'écran (SPEC.md §12.7 bis).

Affichée par la tâche de démarrage quand le réglage appliqué n'a pas été remis (pilote mis à jour, arrêt anormal
du PC…) ou quand il a été remis malgré une mise à jour du pilote (option cochée). Elle passe par l'icône de la
zone de notification de Qt (`QSystemTrayIcon.showMessage`), que Windows 10 et 11 montrent comme les autres
notifications (et gardent dans le centre de notifications). Un clic sur la notification ouvre Gpu-auto-tweak.
Rien n'est installé et rien ne reste ouvert : l'icône disparaît après quelques secondes. À tester sur le PC.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

DUREE_S = 20  # le temps que la notification reste affichée (l'icône disparaît ensuite)

Notifier = Callable[[str, str], None]


def ouvrir_gpu_tuner() -> None:
    """Le clic sur la notification : la fenêtre de Gpu-auto-tweak (version installée seulement)."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).with_name("gpu-tuner.exe")
        try:
            subprocess.Popen([str(exe)])  # noqa: S603 - l'exécutable installé à côté de celui-ci
        except OSError:
            pass


def afficher(titre: str, texte: str, duree_s: int = DUREE_S,
             au_clic: Callable[[], None] | None = ouvrir_gpu_tuner) -> bool:
    """Montre la notification et attend ``duree_s`` secondes. Renvoie False si Windows n'a pas de zone de
    notification disponible (rien n'est montré)."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QStyle, QSystemTrayIcon

    app = QApplication.instance() or QApplication([])
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return False
    icone = QSystemTrayIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation))
    icone.setToolTip("Gpu-auto-tweak")
    if au_clic is not None:
        icone.messageClicked.connect(au_clic)
        icone.messageClicked.connect(app.quit)
    icone.show()
    icone.showMessage(titre, texte, QSystemTrayIcon.MessageIcon.Information, duree_s * 1000)
    QTimer.singleShot(duree_s * 1000, app.quit)
    app.exec()
    icone.hide()
    return True
