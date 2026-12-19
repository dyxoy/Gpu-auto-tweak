# PyInstaller (mode dossier : la bibliothèque PySide6/LGPL reste remplaçable). À TESTER SUR LE PC.
# -*- mode: python -*-

a = Analysis(["lanceur_gui.py"], pathex=[".."], datas=[("../donnees", "donnees")], hiddenimports=[])
pyz = PYZ(a.pure)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name="gpu-tuner", console=False)

# pynvml : importé à la demande par `tests-pc` (gpu_tuner/materiel/lecture_pc.py), Python inclus dans le .exe.
b = Analysis(["lanceur_cli.py"], pathex=[".."], datas=[("../donnees", "donnees")], hiddenimports=["pynvml"])
pyz_b = PYZ(b.pure)
cli = EXE(pyz_b, b.scripts, [], exclude_binaries=True, name="gpu-tuner-cli", console=True)

c = Analysis(["lanceur_surveillant.py"], pathex=[".."])
pyz_c = PYZ(c.pure)
surveillant = EXE(pyz_c, c.scripts, [], exclude_binaries=True, name="gpu-tuner-surveillant", console=False)

COLLECT(gui, a.binaries, a.datas, cli, b.binaries, b.datas, surveillant, c.binaries, c.datas,
        name="gpu-tuner")
