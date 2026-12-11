# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_files                                          ║
# ║  « most specific role wins »                                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Roles, combined files, detection and messages.                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Recognising files by their header: roles, specificity, combined files, messages."""

from __future__ import annotations

import pytest

from fencelens.errors import ImportFormatError
from fencelens.importers.files import FileRoles, assign_files, match_roles, score_files

ROLES = FileRoles(
    "Demo",
    {"fixes": frozenset({"id", "t", "y", "x"}), "events": frozenset({"id", "t", "signal"})},
    frozenset({"fixes"}),
)


def write(tmp_path, name, header):
    path = tmp_path / name
    path.write_text(header + "\n", encoding="utf-8")
    return path


def test_the_most_specific_role_wins():
    assert match_roles({"id", "t", "y", "x", "signal"}, ROLES) == (["fixes", "events"], [])
    nested = FileRoles("Demo", {"a": frozenset({"id"}), "b": frozenset({"id", "k"})}, frozenset())
    assert match_roles({"id", "k"}, nested) == (["b"], ["a"])


def test_a_combined_file_fills_both_roles(tmp_path):
    path = write(tmp_path, "log.csv", "id,t,y,x,signal")
    assert assign_files([path], ROLES) == {"fixes": path, "events": path}


def test_an_optional_role_may_be_missing(tmp_path):
    path = write(tmp_path, "pos.csv", "id,t,y,x")
    assert assign_files([path], ROLES) == {"fixes": path}


def test_a_missing_required_role_is_named(tmp_path):
    path = write(tmp_path, "ev.csv", "id,t,signal")
    with pytest.raises(ImportFormatError, match="ev.csv: Demo export lacks the fixes file"):
        assign_files([path], ROLES)


def test_two_files_for_one_role_are_refused(tmp_path):
    first, second = write(tmp_path, "a.csv", "id,t,y,x"), write(tmp_path, "b.csv", "id,t,y,x")
    with pytest.raises(ImportFormatError, match="b.csv: second fixes file next to a.csv"):
        assign_files([first, second], ROLES)


def test_an_unknown_file_names_the_closest_role_and_its_missing_columns(tmp_path):
    path = write(tmp_path, "pos.csv", "id,t,y,lon")
    with pytest.raises(ImportFormatError, match="as a fixes file it lacks the columns \\['x'\\]"):
        assign_files([path], ROLES)


def test_an_unrelated_file_names_the_roles(tmp_path):
    path = write(tmp_path, "notes.csv", "a,b")
    with pytest.raises(ImportFormatError, match="not a Demo file \\(fixes, events\\)"):
        assign_files([path], ROLES)


def test_detection_counts_files_with_at_least_half_of_a_role(tmp_path):
    renamed = write(tmp_path, "pos.csv", "id,t,y,lon")
    unrelated = write(tmp_path, "notes.csv", "id,a,b")
    assert score_files([renamed], ROLES) == 0.75
    assert score_files([unrelated], ROLES) == 0.0
    assert score_files([], ROLES) == 0.0
