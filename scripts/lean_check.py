# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — lean_check                                          ║
# ║  « small files, short functions, UTF-8 »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Gate script: module and function size limits                    ║
# ║  and explicit encoding on text I/O.                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Check what ruff cannot: module size, function size and some text I/O.

Ruff (PLW1514) already flags ``open()`` and ``Path.open()`` without an
encoding when it can infer the type. This script adds ``read_text`` and
``write_text`` on any object, and the module-level openers of ``io``,
``codecs`` and the compression modules.

Usage:
    python scripts/lean_check.py src scripts tests
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

MAX_FUNCTION_LINES = 40
WARN_MODULE_LINES = 400
MAX_MODULE_LINES = 600
TEXT_IO_METHODS = frozenset({"read_text", "write_text"})
TEXT_BY_DEFAULT_OPENERS = frozenset({"io", "codecs"})
BINARY_BY_DEFAULT_OPENERS = frozenset({"gzip", "bz2", "lzma"})


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    message: str
    is_error: bool = True

    def __str__(self) -> str:
        level = "error" if self.is_error else "warning"
        return f"{self.path}:{self.line}: {level}: {self.message}"


def check_file(path: Path) -> list[Finding]:
    """Run every check on one Python file."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    return [
        *check_module_size(path, source),
        *check_function_sizes(path, tree),
        *check_text_encoding(path, tree),
    ]


def check_module_size(path: Path, source: str) -> list[Finding]:
    n_lines = len(source.splitlines())
    if n_lines > MAX_MODULE_LINES:
        return [Finding(path, 1, f"module has {n_lines} lines (max {MAX_MODULE_LINES})")]
    if n_lines > WARN_MODULE_LINES:
        message = f"module has {n_lines} lines (split above {WARN_MODULE_LINES})"
        return [Finding(path, 1, message, is_error=False)]
    return []


def check_function_sizes(path: Path, tree: ast.AST) -> list[Finding]:
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            n_lines = count_function_lines(node)
            if n_lines > MAX_FUNCTION_LINES:
                message = f"function {node.name!r} has {n_lines} lines (max {MAX_FUNCTION_LINES})"
                findings.append(Finding(path, node.lineno, message))
    return findings


def count_function_lines(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """Lines from ``def`` to the end, without the docstring."""
    n_lines = node.end_lineno - node.lineno + 1
    first = node.body[0]
    is_docstring = (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    )
    if is_docstring:
        n_lines -= first.end_lineno - first.lineno + 1
    return n_lines


def check_text_encoding(path: Path, tree: ast.AST) -> list[Finding]:
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and is_text_io_without_encoding(node):
            findings.append(Finding(path, node.lineno, "text I/O without encoding='utf-8'"))
    return findings


def is_text_io_without_encoding(call: ast.Call) -> bool:
    if any(keyword.arg == "encoding" for keyword in call.keywords):
        return False
    function = call.func
    if not isinstance(function, ast.Attribute):
        return False
    if function.attr in TEXT_IO_METHODS:
        return True
    if function.attr == "open" and isinstance(function.value, ast.Name):
        return is_module_open_in_text_mode(function.value.id, find_mode(call))
    return False


def is_module_open_in_text_mode(module: str, mode: str) -> bool:
    """``gzip.open`` and friends read bytes unless ``t`` is given; ``io.open`` reads text."""
    if module in BINARY_BY_DEFAULT_OPENERS:
        return "t" in mode
    if module in TEXT_BY_DEFAULT_OPENERS:
        return "b" not in mode
    return False


def find_mode(call: ast.Call) -> str:
    """The literal ``mode`` argument (second position or keyword), or ``""``."""
    mode = next((keyword.value for keyword in call.keywords if keyword.arg == "mode"), None)
    if mode is None and len(call.args) > 1:
        mode = call.args[1]
    if isinstance(mode, ast.Constant) and isinstance(mode.value, str):
        return mode.value
    return ""


def iter_python_files(roots: list[Path]) -> list[Path]:
    files = []
    for root in roots:
        files.extend([root] if root.is_file() else sorted(root.rglob("*.py")))
    return files


def main(argv: list[str] | None = None) -> int:
    """Print findings; return 1 if any is an error."""
    roots = [Path(arg) for arg in (argv if argv is not None else sys.argv[1:])]
    findings = [finding for path in iter_python_files(roots) for finding in check_file(path)]
    for finding in findings:
        print(finding)
    return 1 if any(finding.is_error for finding in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
