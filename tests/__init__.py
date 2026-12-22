"""Les tests lisent les textes français : la langue est fixée ici, pas prise au PC (GitHub teste aussi sur un Windows
en anglais). Les autres langues ont leurs propres tests (test_langues.py)."""

import os

os.environ["GPU_TUNER_LANGUE"] = "fr"
