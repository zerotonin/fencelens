# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — importers.parsing                                   ║
# ║  « errors with file and row »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Headers, times, numbers and vendor words.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Helpers for importers: load headers and text tables, parse times, numbers and words.

Errors name the file, the row as a spreadsheet shows it (header = row 1),
the column as it is written in the file, and the value, so the user can
open the file and look. Blank lines count as rows; a quoted cell that spans
several lines counts once, so rows after it are reported a little early.
Pass columns with their vendor names.
"""

from __future__ import annotations

import csv
from collections.abc import Mapping
from pathlib import Path

import pandas as pd

from fencelens.constants import TIMESTAMP_UNIT
from fencelens.errors import ImportFormatError

HEADER_ROWS = 1
UTC_OFFSET = r"(?:Z|[+-]\d\d(?::?\d\d)?)$"


def load_header(path: Path) -> list[str]:
    """Column names of a CSV file, without surrounding spaces.

    Raises:
        ImportFormatError: If the file is missing, empty, not UTF-8 or not CSV.
    """
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            header = next(csv.reader(handle), None)
    except FileNotFoundError:
        raise ImportFormatError(path.name, "file does not exist") from None
    except OSError as error:
        raise ImportFormatError(path.name, f"cannot be opened ({error.strerror})") from None
    except UnicodeDecodeError as error:
        raise ImportFormatError(path.name, f"is not UTF-8 text (byte {error.start})") from None
    except csv.Error as error:
        raise ImportFormatError(path.name, f"is not a CSV file ({error})") from None
    if not header:
        raise ImportFormatError(path.name, "is empty")
    return [name.strip() for name in header]


def load_csv_text(path: Path, columns: list[str]) -> pd.DataFrame:
    """Load ``columns`` as text; empty and missing cells become empty strings.

    Raises:
        ImportFormatError: If a column is missing or the file cannot be read.
    """
    missing = set(columns) - set(load_header(path))
    if missing:
        raise ImportFormatError(path.name, f"missing columns {sorted(missing)}")
    wanted = set(columns)
    try:
        frame = pd.read_csv(
            path,
            usecols=lambda name: name.strip() in wanted,
            dtype=str,
            keep_default_na=False,
            skip_blank_lines=False,
            encoding="utf-8-sig",
        )
    except UnicodeDecodeError:
        raise ImportFormatError(path.name, "is not UTF-8 text") from None
    except pd.errors.ParserError as error:
        raise ImportFormatError(path.name, f"cannot be read as CSV ({error})") from None
    frame = frame.rename(columns=str.strip).fillna("")
    return frame[(frame != "").any(axis=1)]


def fail_at_first(bad_values: pd.Series, source: str, problem: str) -> None:
    """Raise for the first of ``bad_values`` (a filtered column that keeps its row index).

    ``problem`` is formatted with ``value`` and ``column``.

    Raises:
        ImportFormatError: If ``bad_values`` is not empty.
    """
    if not bad_values.empty:
        value, column = repr(bad_values.iloc[0]), repr(bad_values.name)
        row = int(bad_values.index[0]) + HEADER_ROWS + 1
        raise ImportFormatError(source, problem.format(value=value, column=column), row)


def require_values(values: pd.Series, source: str) -> None:
    """Refuse empty cells in a column that must be filled.

    Raises:
        ImportFormatError: At the first empty cell.
    """
    fail_at_first(values[values.str.strip() == ""], source, "empty cell in {column}")


def parse_utc_times(values: pd.Series, source: str) -> pd.Series:
    """ISO 8601 times with an offset or ``Z`` → UTC datetimes, to the stored precision.

    Raises:
        ImportFormatError: At the first time without a time zone or that cannot be read.
    """
    require_values(values, source)
    text = values.str.strip()
    has_offset = text.str.contains(UTC_OFFSET, regex=True, na=False)
    fail_at_first(text[~has_offset], source, "time {value} in {column} has no time zone")
    times = pd.to_datetime(text, format="ISO8601", utc=True, errors="coerce")
    fail_at_first(text[times.isna()], source, "cannot read time {value} in {column}")
    return times.dt.floor(TIMESTAMP_UNIT)


def parse_numbers(values: pd.Series, source: str) -> pd.Series:
    """Decimal numbers with a point; empty cells become missing.

    Raises:
        ImportFormatError: At the first non-empty cell that is not a number.
    """
    text = values.str.strip()
    numbers = pd.to_numeric(text, errors="coerce")
    fail_at_first(
        text[numbers.isna() & (text != "")], source, "{value} in {column} is not a number"
    )
    return numbers.astype(float)


def map_words(values: pd.Series, words: Mapping[str, str], source: str) -> pd.Series:
    """Translate vendor words into shared vocabulary.

    Raises:
        ImportFormatError: At the first word that is not in ``words``.
    """
    mapped = values.str.strip().map(words)
    fail_at_first(values[mapped.isna()], source, "unknown word {value} in {column}")
    return mapped.astype(str)
