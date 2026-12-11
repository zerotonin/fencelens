# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_lean_check                                     ║
# ║  « the gate must bite »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Size limits and the text-encoding check.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The size and encoding checks of the red-team gate."""

from __future__ import annotations

import lean_check


def write_module(tmp_path, source):
    path = tmp_path / "module.py"
    path.write_text(source, encoding="utf-8")
    return path


def messages(path):
    return [finding.message for finding in lean_check.check_file(path)]


def test_long_function_is_an_error(tmp_path):
    body = "\n".join(f"    x{i} = {i}" for i in range(lean_check.MAX_FUNCTION_LINES))
    path = write_module(tmp_path, f"def long():\n{body}\n")
    assert any("'long'" in message for message in messages(path))


def test_docstring_does_not_count_towards_function_length(tmp_path):
    docstring = '    """' + "\n" * lean_check.MAX_FUNCTION_LINES + '    """'
    path = write_module(tmp_path, f"def documented():\n{docstring}\n    return 1\n")
    assert messages(path) == []


def test_text_io_without_encoding_is_an_error(tmp_path):
    source = "\n".join(
        [
            "unknown.read_text()",
            "path.write_text('x')",
            "io.open('table.txt')",
            "codecs.open('table.txt', 'r')",
            "gzip.open('labels.csv.gz', 'rt')",
        ]
    )
    path = write_module(tmp_path, source)
    assert len([m for m in messages(path) if "encoding" in m]) == 5


def test_binary_io_explicit_encoding_and_other_openers_are_fine(tmp_path):
    source = "\n".join(
        [
            "gzip.open('a.gz')",
            "io.open('a.bin', 'rb')",
            "bz2.open('a.bz2', mode='wb')",
            "path.read_text(encoding='utf-8')",
            "io.open('a.txt', encoding='utf-8')",
            "zipfile.ZipFile('a.zip').open('monil.csv')",
            "tarfile.open('a.tar')",
            "webbrowser.open('https://example.org')",
        ]
    )
    assert messages(write_module(tmp_path, source)) == []


def test_module_size_warns_then_fails(tmp_path):
    at_limit = write_module(tmp_path, "x = 1\n" * lean_check.WARN_MODULE_LINES)
    assert lean_check.check_file(at_limit) == []
    warn = write_module(tmp_path, "x = 1\n" * (lean_check.WARN_MODULE_LINES + 1))
    findings = lean_check.check_file(warn)
    assert [finding.is_error for finding in findings] == [False]
    fail = write_module(tmp_path, "x = 1\n" * (lean_check.MAX_MODULE_LINES + 1))
    assert [finding.is_error for finding in lean_check.check_file(fail)] == [True]


def test_main_returns_one_on_errors_and_prints_them(tmp_path, capsys):
    path = write_module(tmp_path, "path.read_text()\n")
    assert lean_check.main([str(tmp_path)]) == 1
    assert f"{path}:1: error" in capsys.readouterr().out
    path.write_text("x = 1\n", encoding="utf-8")
    assert lean_check.main([str(tmp_path)]) == 0
