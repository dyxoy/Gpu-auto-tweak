# PyInstaller (mode dossier : la bibliothèque PySide6/LGPL reste remplaçable). À TESTER SUR LE PC.
# Compilé par .github/workflows/compilation.yml (vérifie que le .exe démarre) et publication.yml.
# -*- mode: python -*-
import os

# Chemins absolus : un chemin relatif de `pathex` se lit depuis le dossier où PyInstaller est lancé, pas
# depuis ce fichier (le .exe ne trouvait pas le paquet gpu_tuner).
RACINE = os.path.abspath(os.path.join(SPECPATH, ".."))  # noqa: F821 - SPECPATH fourni par PyInstaller
DONNEES = [(os.path.join(RACINE, "donnees"), "donnees")]  # polices, icônes, outils et traductions (langues/)
# Avant tout le reste, Qt et OpenSSL compris : les variables d'environnement qui feraient charger du code d'ailleurs.
AVANT = [os.path.join(SPECPATH, "avant_tout.py")]  # noqa: F821

# pynvml : l'interface règle la vraie carte (édition publiée), comme la ligne de commande.
a = Analysis([os.path.join(SPECPATH, "lanceur_gui.py")], pathex=[RACINE], datas=DONNEES,  # noqa: F821
             hiddenimports=["pynvml", "adlx", "adlx.ADLX"], runtime_hooks=AVANT)
pyz = PYZ(a.pure)  # noqa: F821
# uac_admin : l'interface règle la carte et crée la tâche de démarrage (droits administrateur), comme les
# raccourcis de test qui se relançaient en administrateur. Windows demande l'autorisation à l'ouverture.
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name="gpu-tuner", console=False,  # noqa: F821
          uac_admin=True)

# pynvml : importé à la demande par `tests-pc` (gpu_tuner/materiel/lecture_pc.py), Python inclus dans le .exe.
# adlx (paquet amd-adlx) : cartes AMD, dans les trois programmes (materiel/ouverture.py).
b = Analysis([os.path.join(SPECPATH, "lanceur_cli.py")], pathex=[RACINE], datas=DONNEES,  # noqa: F821
             hiddenimports=["pynvml", "adlx", "adlx.ADLX"], runtime_hooks=AVANT)
pyz_b = PYZ(b.pure)  # noqa: F821
cli = EXE(pyz_b, b.scripts, [], exclude_binaries=True, name="gpu-tuner-cli", console=True)  # noqa: F821

# pynvml : le surveillant ouvre sa propre connexion NVML pendant une recherche sur la vraie carte.
c = Analysis([os.path.join(SPECPATH, "lanceur_surveillant.py")], pathex=[RACINE], datas=DONNEES,  # noqa: F821
             hiddenimports=["pynvml", "adlx", "adlx.ADLX"], runtime_hooks=AVANT)
pyz_c = PYZ(c.pure)  # noqa: F821
surveillant = EXE(pyz_c, c.scripts, [], exclude_binaries=True, name="gpu-tuner-surveillant",  # noqa: F821
                  console=False)

# gpu-tuner-ventilateurs.exe (Rust) est ajouté ensuite dans le même dossier : scripts/compiler_ventilateurs.py
COLLECT(gui, a.binaries, a.datas, cli, b.binaries, b.datas, surveillant, c.binaries, c.datas,  # noqa: F821
        name="gpu-tuner")
