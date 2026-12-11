# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — init                                                ║
# ║  « a lens on virtual-fencing data »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Version lookup via setuptools-scm metadata.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""fencelens: import, check and explore virtual-fencing collar data."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("fencelens")
except PackageNotFoundError:
    __version__ = "0.0.0"
