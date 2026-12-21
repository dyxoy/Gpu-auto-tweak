"""Gpu-auto-tweak : meilleur réglage validé d'une carte graphique, en pilotant des outils externes."""

__version__ = "0.1.0.dev0"

# Version de développement : le mode simulé est le mode par défaut et le vrai
# matériel exige --hardware + une confirmation tapée. Dans la version publiée
# (EDITION_PUBLIEE = True, fixé au moment de la compilation), l'interface utilise
# le vrai matériel après un écran de confirmation et la simulation devient
# un « mode démonstration ».
EDITION_PUBLIEE = False
