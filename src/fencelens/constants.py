# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — constants                                           ║
# ║  « one source of truth for names and paths »                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Languages, resource folders inside the package                  ║
# ║  and the help-link scheme.                                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Names, resource paths and language settings shared across fencelens."""

from __future__ import annotations

from pathlib import Path
from typing import Final

APP_NAME: Final = "fencelens"

# ┌────────────────────────────────────────────────────────────┐
# │ Languages  « every visible text exists in each of these »  │
# └────────────────────────────────────────────────────────────┘

LANGUAGES: Final = ("en", "de")
DEFAULT_LANGUAGE: Final = "en"
SETTINGS_LANGUAGE_KEY: Final = "language"

# Texts below every control key: label, tooltip, What's-this text, help link.
CONTROL_TEXT_FIELDS: Final = ("label", "tip", "more", "help")

# ┌────────────────────────────────────────────────────────────┐
# │ Resources  « shipped inside the package »                  │
# └────────────────────────────────────────────────────────────┘

RESOURCE_DIR: Final = Path(__file__).resolve().parent / "resources"
TEXTS_DIR: Final = RESOURCE_DIR / "texts"
HELP_DIR: Final = RESOURCE_DIR / "help"

# ┌────────────────────────────────────────────────────────────┐
# │ Help links  « help://page#section »                        │
# └────────────────────────────────────────────────────────────┘

HELP_SCHEME: Final = "help"
HELP_HOME_PAGE: Final = "index"
HELP_HOME_URL: Final = f"{HELP_SCHEME}://{HELP_HOME_PAGE}"
