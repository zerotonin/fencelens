# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — i18n                                                ║
# ║  « every label in English and German »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  TOML text catalogs flattened to dotted keys;                    ║
# ║  language choice from settings or locale.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Interface texts per language, read from TOML files and looked up by key.

Each language has one file ``resources/texts/<language>.toml``. Nested
tables become dotted keys, so ``[menu.file.quit] label = "Quit"`` is the
key ``menu.file.quit.label``.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from fencelens.constants import DEFAULT_LANGUAGE, LANGUAGES, TEXTS_DIR


class MissingTextError(KeyError):
    """A text key is not defined for the active language."""


class TextCatalog:
    """Interface texts of one language, looked up by dotted key."""

    def __init__(self, language: str, texts: dict[str, str]) -> None:
        self.language = language
        self._texts = texts

    @classmethod
    def load(cls, language: str, texts_dir: Path = TEXTS_DIR) -> TextCatalog:
        """Read ``<language>.toml`` from ``texts_dir``.

        Raises:
            ValueError: If ``language`` is not supported or the file is malformed.
        """
        if language not in LANGUAGES:
            raise ValueError(f"unsupported language {language!r}; expected one of {LANGUAGES}")
        return cls(language, load_text_file(texts_dir / f"{language}.toml"))

    def text_keys(self) -> set[str]:
        return set(self._texts)

    def text(self, key: str, **values: object) -> str:
        """Return the text for ``key``, with ``{placeholders}`` filled from ``values``."""
        try:
            template = self._texts[key]
        except KeyError:
            raise MissingTextError(f"no {self.language!r} text for key {key!r}") from None
        return template.format(**values) if values else template


def load_text_file(path: Path) -> dict[str, str]:
    """Read one TOML text file into a flat ``{dotted key: text}`` mapping."""
    try:
        with path.open("rb") as handle:
            return flatten_keys(tomllib.load(handle))
    except (tomllib.TOMLDecodeError, TypeError) as error:
        raise ValueError(f"{path.name}: {error}") from error


def flatten_keys(table: dict[str, object], prefix: str = "") -> dict[str, str]:
    """Turn nested TOML tables into dotted keys; every leaf must be a string."""
    flat: dict[str, str] = {}
    for name, value in table.items():
        key = f"{prefix}{name}"
        if isinstance(value, dict):
            flat.update(flatten_keys(value, f"{key}."))
        elif isinstance(value, str):
            flat[key] = value
        else:
            raise TypeError(f"text {key!r} must be a string, not {type(value).__name__}")
    return flat


def pick_language(locale_name: str) -> str:
    """Map a system locale such as ``de_DE`` to a supported language."""
    code = locale_name.split("_")[0].split("-")[0].lower()
    return code if code in LANGUAGES else DEFAULT_LANGUAGE


def resolve_language(stored: object, locale_name: str) -> str:
    """Use the remembered language if it is valid, else follow the system locale."""
    if stored in LANGUAGES:
        return str(stored)
    return pick_language(locale_name)
