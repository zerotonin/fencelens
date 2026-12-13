# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — parsing                                             ║
# ║  « errors with file and row »                                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Headers, times, numbers and vendor words.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Load headers and text tables, parse times, numbers and words: for importers and weather files.

Errors name the file, the row as a spreadsheet shows it (header = row 1),
the column as it is written in the file, and the value, so the user can
open the file and look. Blank lines count as rows; a quoted cell that spans
several lines counts once, so rows after it are reported a little early.
Pass columns with their vendor names.
"""

from __future__ import annotations

import csv
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd

from fencelens.constants import TIMESTAMP_UNIT
from fencelens.errors import ImportFormatError

HEADER_ROWS = 1
# An offset counts only right after a clock time (HH:MM[:SS[.fff]], or compact
# ISO after a T such as T1000 or T10), so local formats such as ``20260601-1000``
# or ``10:00 01-06-2026`` are not mistaken for offsets and a bare date is not
# taken as midnight UTC.
UTC_OFFSET = (
    r"(?:[0-9]:[0-9]{2}(?::[0-9]{2})?|T[0-9]{2,6})(?:[.,][0-9]+)?"
    r"\s*(?:Z|[+-][0-9]{2}(?::?[0-9]{2})?)$"
)
ISO_FORMAT = "ISO8601"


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
    header = load_header(path)
    missing = set(columns) - set(header)
    if missing:
        hint = (
            " (the file seems to separate columns with ';', not ',')"
            if is_semicolon_header(header)
            else ""
        )
        names = ", ".join(f'"{name}"' for name in sorted(missing))
        raise ImportFormatError(path.name, f"missing columns {names}{hint}")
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


def is_semicolon_header(header: list[str]) -> bool:
    """True if a comma-read header looks like one column of ';'-separated names."""
    return len(header) == 1 and ";" in header[0]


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


def parse_utc_times(values: pd.Series, source: str, time_format: str | None = None) -> pd.Series:
    """Times with an offset or ``Z`` → UTC datetimes, to the stored precision.

    Args:
        values:      Text cells.
        source:      File name for messages.
        time_format: ``strptime`` format that contains ``%z``; None for ISO 8601.

    Raises:
        ImportFormatError: At the first time without a time zone or that cannot be read.
    """
    require_values(values, source)
    text = values.str.strip()
    if time_format is None:
        has_offset = text.str.contains(UTC_OFFSET, regex=True, na=False)
        fail_at_first(text[~has_offset], source, "time {value} in {column} has no time zone")
    times = pd.to_datetime(text, format=time_format or ISO_FORMAT, utc=True, errors="coerce")
    fail_at_first(text[times.isna()], source, cannot_read_time(time_format))
    return times.dt.floor(TIMESTAMP_UNIT)


def cannot_read_time(time_format: str | None) -> str:
    expected = f"format {time_format!r}" if time_format else "ISO 8601"
    return f"cannot read time {{value}} in {{column}} (expected {expected})"


@dataclass(frozen=True)
class LocalTimes:
    """How to read times written without an offset.

    Attributes:
        time_zone:   IANA zone the times were written in, e.g. ``Europe/Berlin``.
        time_format: ``strptime`` format such as ``%d.%m.%Y %H:%M``; None for ISO 8601.
    """

    time_zone: str
    time_format: str | None = None


def validate_time_settings(time_zone: str | None, time_format: str | None) -> None:
    """Check preset time settings: a format has ``%z`` exactly when there is no zone.

    Raises:
        ValueError: Naming the setting that is wrong.
    """
    has_offset = time_format is not None and "%z" in time_format
    if time_zone is None:
        if time_format is not None and not has_offset:
            raise ValueError(
                "'time_format' without %z needs a 'time_zone' "
                "(times without an offset are local times)"
            )
        return
    if has_offset:
        raise ValueError("a 'time_format' with %z needs no 'time_zone'")
    try:
        ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"unknown time zone {time_zone!r}") from None


def parse_local_times(values: pd.Series, local: LocalTimes, source: str) -> pd.Series:
    """Local wall-clock times of one sequence (one animal, or rows in time order) → UTC.

    See :func:`parse_local_times_per_animal`, which this calls with one animal.
    """
    frame = pd.DataFrame({"": "", values.name: values}, index=values.index)
    return parse_local_times_per_animal(frame, local, source)


def parse_local_times_per_animal(frame: pd.DataFrame, local: LocalTimes, source: str) -> pd.Series:
    """Local wall-clock times → UTC datetimes, to the stored precision.

    ``frame`` holds the animal column and the time column, in that order and
    under their names in the file, with rows in file order. A time in the hour
    that repeats at the autumn clock change is placed by the animal's own
    sequence: before its one step back in time it is summer time, after it
    winter time.

    Raises:
        ImportFormatError: At the first time that carries an offset, cannot be
            read, does not exist (spring), or repeats where the sequence does
            not show which pass it belongs to.
    """
    animals, values = frame.iloc[:, 0], frame.iloc[:, 1]
    require_values(values, source)
    text = values.str.strip()
    naive = parse_naive_times(text, local, source)
    zone = local.time_zone
    is_missing = naive.dt.tz_localize(zone, ambiguous=True, nonexistent="NaT").isna()
    problem = f"time {{value}} in {{column}} does not exist in {zone} (spring clock change)"
    fail_at_first(text[is_missing], source, problem)
    zoned = naive.dt.tz_localize(zone, ambiguous="NaT", nonexistent="NaT")
    is_twice = zoned.isna()
    if is_twice.any():
        is_summer = infer_summer_time(naive[is_twice], animals[is_twice])
        problem = (
            f"time {{value}} in {{column}} happens twice in {zone} (autumn clock change) "
            "and the order of the rows (per animal) does not show which"
        )
        fail_at_first(text[is_twice][is_summer.isna()], source, problem)
        zoned[is_twice] = naive[is_twice].dt.tz_localize(
            zone, ambiguous=is_summer.astype(bool).to_numpy()
        )
    return zoned.dt.tz_convert("UTC").dt.floor(TIMESTAMP_UNIT)


def parse_naive_times(text: pd.Series, local: LocalTimes, source: str) -> pd.Series:
    """Wall-clock times without a zone.

    Raises:
        ImportFormatError: At the first time that carries an offset or cannot be read.
    """
    if local.time_format is None:
        has_offset = text.str.contains(UTC_OFFSET, regex=True, na=False)
        problem = "time {value} in {column} has a time zone; expected local time"
        fail_at_first(text[has_offset], source, problem)
    try:
        naive = pd.to_datetime(text, format=local.time_format or ISO_FORMAT, errors="coerce")
    except ValueError:
        naive = None
    if naive is None or isinstance(naive.dtype, pd.DatetimeTZDtype):
        raise ImportFormatError(source, "times have a time zone; expected local times")
    fail_at_first(text[naive.isna()], source, cannot_read_time(local.time_format))
    return naive


def infer_summer_time(naive: pd.Series, animals: pd.Series) -> pd.Series:
    """True (summer) or False (winter) per repeated-hour time; missing where unclear.

    Per animal and clock-change night, in file order, the repeated hour must
    step back exactly once; a file may span several autumns.
    """
    groups = [animals, naive.dt.date]
    steps_back = naive.groupby(groups).diff() < pd.Timedelta(0)
    passes = steps_back.groupby(groups).cumsum()
    is_clear = steps_back.groupby(groups).transform("sum") == 1
    return (passes == 0).where(is_clear).astype("boolean")


def parse_counts(values: pd.Series, source: str, minimum: int = 0) -> pd.Series:
    """Whole numbers ≥ ``minimum`` (``3`` or ``3.0``); empty cells count as 0.

    Raises:
        ImportFormatError: At the first value that is not a whole number ≥ ``minimum``.
    """
    numbers = parse_numbers(values, source).fillna(0)
    is_bad = (numbers < minimum) | (numbers % 1 != 0)
    problem = "{value} in {column} is not a count" + (f" of at least {minimum}" if minimum else "")
    fail_at_first(values[is_bad], source, problem)
    return numbers.astype(int)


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


# ─────────────────────────────────────────────────────────────────
#  Files before reading: present, and not a saved web page
# ─────────────────────────────────────────────────────────────────

# Enough to see an HTML start after a byte-order mark and blank lines.
HTML_SNIFF_BYTES = 512


def validate_paths(paths: list[Path]) -> None:
    """Raise for the first path that is not an existing file.

    Raises:
        ImportFormatError: Naming the missing file.
    """
    for path in paths:
        if not path.is_file():
            raise ImportFormatError(path.name, "file does not exist")
        if is_web_page(path):
            raise ImportFormatError(
                path.name,
                "this is a web page (HTML), not a data file; often a login or error page"
                " was saved instead of the file. Download the export again",
            )


def is_web_page(path: Path) -> bool:
    """True if the file starts like an HTML document."""
    with path.open("rb") as handle:
        start = handle.read(HTML_SNIFF_BYTES).lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return start.startswith((b"<!doctype html", b"<html"))
