# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_parsing                                        ║
# ║  « every error names the row »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Headers, times, numbers and vendor words.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared parsing helpers: every error names file, row and value."""

from __future__ import annotations

import pandas as pd
import pytest

from fencelens.errors import ImportFormatError
from fencelens.importers.parsing import (
    LocalTimes,
    load_csv_text,
    load_header,
    map_words,
    parse_counts,
    parse_local_times,
    parse_local_times_per_animal,
    parse_numbers,
    parse_utc_times,
    require_values,
)


def column(name, values):
    return pd.Series(values, dtype=str, name=name)


def test_load_header_strips_names_and_byte_order_mark(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text('\ufeff"Short ID", Time \n1,2\n', encoding="utf-8")
    assert load_header(path) == ["Short ID", "Time"]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "a.csv: file does not exist"),
        (b"", "a.csv: is empty"),
        (b"Zeit,Tier\xe4\n", "a.csv: is not UTF-8 text \\(byte 9\\)"),
    ],
)
def test_load_header_says_why_a_file_cannot_be_read(tmp_path, content, message):
    path = tmp_path / "a.csv"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(ImportFormatError, match=message):
        load_header(path)


def test_load_csv_text_keeps_leading_zeros_and_empty_cells(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id,lat,extra\n002889,,x\n", encoding="utf-8")
    table = load_csv_text(path, ["id", "lat"])
    assert table.to_dict("records") == [{"id": "002889", "lat": ""}]


def test_load_csv_text_tolerates_spaces_around_header_names(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id, lat ,extra\n1,2,3\n", encoding="utf-8")
    assert load_csv_text(path, ["id", "lat"]).columns.tolist() == ["id", "lat"]


def test_load_csv_text_names_missing_columns(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id\n1\n", encoding="utf-8")
    with pytest.raises(ImportFormatError, match="a.csv: missing columns \\['lat'\\]"):
        load_csv_text(path, ["id", "lat"])


def test_load_csv_text_refuses_non_utf8_bytes_far_into_the_file(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"id,name\n" + b"1,cow\n" * 50_000 + b"2,K\xfch\n")
    with pytest.raises(ImportFormatError, match="a.csv: is not UTF-8 text"):
        load_csv_text(path, ["id", "name"])


def test_load_csv_text_names_a_broken_csv(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text('id,name\n1,"open quote\n', encoding="utf-8")
    with pytest.raises(ImportFormatError, match="a.csv: cannot be read as CSV"):
        load_csv_text(path, ["id", "name"])


def test_parse_utc_times_accepts_z_and_offsets():
    times = parse_utc_times(
        column(
            "t",
            ["2026-06-01T10:00:00.000Z", "2026-06-01T12:00:00+02:00", "2026-06-01T12:00:00+0200"],
        ),
        "a.csv",
    )
    assert times.nunique() == 1
    assert str(times.dt.tz) == "UTC"


def test_parse_utc_times_rounds_down_to_milliseconds():
    times = parse_utc_times(
        column("t", ["2026-06-01T10:00:00.0001Z", "2026-06-01T10:00:00.0009Z"]), "a.csv"
    )
    assert times.nunique() == 1


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        ("2026-06-01T10:00:00", "time '2026-06-01T10:00:00' in 't' has no time zone"),
        ("2026-06-01", "time '2026-06-01' in 't' has no time zone"),
        (
            "2026-06-01T10:61:00Z",
            "cannot read time '2026-06-01T10:61:00Z' in 't' \\(expected ISO 8601\\)",
        ),
        ("", "empty cell in 't'"),
    ],
)
def test_parse_utc_times_names_the_row_and_the_problem(bad, message):
    with pytest.raises(ImportFormatError, match=f"a.csv, row 3: {message}"):
        parse_utc_times(column("t", ["2026-06-01T10:00:00Z", bad]), "a.csv")


def test_parse_numbers_turns_empty_cells_into_missing():
    numbers = parse_numbers(column("x", ["1.5", " ", "-2"]), "a.csv")
    assert numbers.isna().tolist() == [False, True, False]


def test_parse_numbers_names_the_row_of_a_non_number():
    with pytest.raises(ImportFormatError, match="row 3: '1,5' in 'x' is not a number"):
        parse_numbers(column("x", ["1.5", "1,5"]), "a.csv")


def test_require_values_names_the_first_empty_cell():
    with pytest.raises(ImportFormatError, match="row 4: empty cell in 'x'"):
        require_values(column("x", ["1", "2", " "]), "a.csv")


def test_map_words_translates_and_names_unknown_words():
    words = {"epulse": "pulse"}
    assert map_words(column("k", ["epulse "]), words, "a.csv").tolist() == ["pulse"]
    with pytest.raises(ImportFormatError, match="row 2: unknown word 'zap'"):
        map_words(column("k", ["zap"]), words, "a.csv")


def test_load_csv_text_fills_cells_missing_from_a_short_row(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id,lat,time\n1,2\n", encoding="utf-8")
    assert load_csv_text(path, ["id", "lat", "time"]).to_dict("records") == [
        {"id": "1", "lat": "2", "time": ""}
    ]


def test_rows_after_blank_lines_keep_their_spreadsheet_number(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("x\n1\n\n\nnope\n", encoding="utf-8")
    table = load_csv_text(path, ["x"])
    assert len(table) == 2
    with pytest.raises(ImportFormatError, match="a.csv, row 5: 'nope'"):
        parse_numbers(table["x"], "a.csv")


@pytest.mark.parametrize("value", ["2026-06-01T12:00:00+02:00 ", " 2026-06-01T12:00:00+02"])
def test_parse_utc_times_accepts_spaces_and_hour_offsets(value):
    times = parse_utc_times(column("t", [value]), "a.csv")
    assert times.iloc[0] == pd.Timestamp("2026-06-01T10:00:00Z")


BERLIN = LocalTimes("Europe/Berlin", "%d.%m.%Y %H:%M")


def test_parse_local_times_converts_summer_and_winter_time():
    times = parse_local_times(
        column("t", ["01.06.2026 10:00", "01.12.2026 10:00"]), BERLIN, "a.csv"
    )
    assert [str(time) for time in times] == [
        "2026-06-01 08:00:00+00:00",
        "2026-12-01 09:00:00+00:00",
    ]


def test_parse_local_times_reads_iso_without_a_format():
    times = parse_local_times(
        column("t", ["2026-06-01T10:00:00"]), LocalTimes("Europe/Berlin"), "a.csv"
    )
    assert str(times.iloc[0]) == "2026-06-01 08:00:00+00:00"


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("25.10.2026 02:30", "happens twice in Europe/Berlin \\(autumn clock change\\)"),
        ("29.03.2026 02:30", "does not exist in Europe/Berlin \\(spring clock change\\)"),
        ("2026-06-01T10:00:00+02:00", "expected format '%d.%m.%Y %H:%M'"),
        ("tomorrow", "cannot read time 'tomorrow'"),
    ],
)
def test_parse_local_times_names_the_row_and_the_problem(value, message):
    with pytest.raises(ImportFormatError, match=f"row 3: .*{message}"):
        parse_local_times(column("t", ["01.06.2026 10:00", value]), BERLIN, "a.csv")


def test_parse_counts_reads_whole_numbers_and_empty_cells_as_zero():
    counts = parse_counts(column("n", ["3", "2.0", ""]), "a.csv")
    assert counts.tolist() == [3, 2, 0]


@pytest.mark.parametrize("bad", ["1.5", "-1"])
def test_parse_counts_refuses_fractions_and_negatives(bad):
    with pytest.raises(ImportFormatError, match=f"row 3: '{bad}' in 'n' is not a count"):
        parse_counts(column("n", ["1", bad]), "a.csv")


@pytest.mark.parametrize(
    ("value", "time_format", "utc"),
    [
        ("20260601-1000", "%Y%m%d-%H%M", "2026-06-01 08:00:00+00:00"),
        ("10:00 01-06-2026", "%H:%M %d-%m-%Y", "2026-06-01 08:00:00+00:00"),
    ],
)
def test_local_formats_with_dashes_are_not_taken_for_offsets(value, time_format, utc):
    local = LocalTimes("Europe/Berlin", time_format)
    assert str(parse_local_times(column("t", [value]), local, "a.csv").iloc[0]) == utc


def test_iso_local_times_with_an_offset_are_refused():
    with pytest.raises(ImportFormatError, match="has a time zone; expected local time"):
        parse_local_times(column("t", ["2026-06-01T10:00:00+02:00"]), LocalTimes("UTC"), "a.csv")


def test_parse_utc_times_reads_a_format_with_an_offset():
    times = parse_utc_times(column("t", ["01.06.2026 10:00 +0200"]), "a.csv", "%d.%m.%Y %H:%M %z")
    assert str(times.iloc[0]) == "2026-06-01 08:00:00+00:00"


def test_parse_counts_can_require_at_least_one():
    with pytest.raises(ImportFormatError, match="'0' in 'n' is not a count of at least 1"):
        parse_counts(column("n", ["1", "0"]), "a.csv", minimum=1)


def test_repeated_autumn_time_without_a_step_back_is_refused():
    values = column("t", ["25.10.2026 01:59", "25.10.2026 02:30", "25.10.2026 03:30"])
    with pytest.raises(ImportFormatError, match="row 3: .*happens twice .* do not show which"):
        parse_local_times(values, BERLIN, "a.csv")


def test_repeated_autumn_hour_with_one_step_back_is_placed():
    values = column("t", ["25.10.2026 02:30", "25.10.2026 02:10", "25.10.2026 02:40"])
    times = parse_local_times(values, BERLIN, "a.csv").dt.strftime("%H:%M")
    assert times.tolist() == ["00:30", "01:10", "01:40"]


def test_times_per_animal_are_placed_per_animal():
    frame = pd.DataFrame(
        {
            "id": ["a", "b", "a", "b"],
            "t": ["25.10.2026 02:30", "25.10.2026 02:30", "25.10.2026 02:10", "25.10.2026 02:10"],
        }
    )
    times = parse_local_times_per_animal(frame, BERLIN, "a.csv").dt.strftime("%H:%M")
    assert times.tolist() == ["00:30", "00:30", "01:10", "01:10"]


@pytest.mark.parametrize("value", ["20260601T100000+0200", "2026-06-01T10+02:00"])
def test_compact_iso_offsets_are_recognised(value):
    times = parse_utc_times(column("t", [value]), "a.csv")
    assert str(times.iloc[0]) == "2026-06-01 08:00:00+00:00"


def test_offsets_the_pattern_misses_still_stop_a_local_import():
    values = column("t", ["2026-06-01T10:00:00+02:00", "2026-06-01 10+02:00"])
    with pytest.raises(ImportFormatError, match="has a time zone|have a time zone"):
        parse_local_times(values.iloc[1:], LocalTimes("Europe/Berlin"), "a.csv")
