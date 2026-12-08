"""The Audiobook Creation Tool's application package, imported as ``act.*`` with ``src/`` as the one import root.

v0.9.0 P04-A creates the package and its approved boundaries only (plan sections 4 and 6); the application itself
still lives in ``scripts/`` until P04-B/P04-C move it here. Every process entry imports this module first (the
script-entry prologue in ``act/__main__.py``), on any interpreter and before any environment exists, so it stays
standard library only and imports nothing: no settings, models, caches, environments, network or windows.
``act.__version__`` arrives in P04-B from ``act/core/version.py``, the one version authority
(``scripts/shared/version.py`` until then); none is defined here.
"""
