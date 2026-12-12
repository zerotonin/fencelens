# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — conf                                                ║
# ║  « the developer guide and API »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Sphinx with MyST Markdown and the Furo theme.                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Sphinx configuration for the fencelens documentation."""

from __future__ import annotations

from importlib import metadata

project = "fencelens"
author = "Bart R. H. Geurten"
copyright = "2026, Bart R. H. Geurten"  # noqa: A001
try:
    release = metadata.version("fencelens")
except metadata.PackageNotFoundError:
    release = "unknown"

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
]
source_suffix = {".md": "markdown", ".rst": "restructuredtext"}
myst_heading_anchors = 3
exclude_patterns = ["_build"]

autodoc_mock_imports = ["PySide6"]
autodoc_member_order = "bysource"
autodoc_typehints = "description"
napoleon_google_docstring = True
napoleon_numpy_docstring = False

html_theme = "furo"
html_title = f"fencelens {release}"
html_static_path = ["_static"]
# The package's own logo, so there is one copy of it.
html_logo = "../src/fencelens/resources/icons/fencelens.svg"
html_favicon = html_logo
