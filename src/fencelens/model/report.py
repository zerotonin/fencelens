# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.report                                        ║
# ║  « what was removed, what to check »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Findings as codes, rendered in EN or DE.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Import report: what was imported, removed and found worth a look.

Findings are stored as codes with values, so the same report reads in
English or German. Texts are ``report.finding.<code>`` (the summary) and
``report.example.<code>`` (one line per example) in the text catalogs.
Value names ending in ``_at`` hold UTC timestamps and are shown in the
site's local time; names ending in ``_on`` are shown as local dates.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fencelens.constants import ReportValues
from fencelens.i18n import TextCatalog
from fencelens.model.site import SiteInfo


@dataclass(frozen=True)
class Finding:
    """One kind of problem, how often it occurred and a few examples.

    Attributes:
        code:       Text key below ``report.finding`` and ``report.example``.
        count:      How many rows, animals or names are affected.
        examples:   Values of a few cases, e.g. ``{"animal": "002889", "fixes": 9}``.
        params:     Values for the summary text, e.g. thresholds.
        is_removal: True if the affected rows were removed.
    """

    code: str
    count: int
    examples: tuple[ReportValues, ...] = ()
    params: ReportValues = field(default_factory=dict)
    is_removal: bool = False


@dataclass(frozen=True)
class ImportReport:
    """Row counts and findings of one import; stored as JSON in the project file.

    ``kind`` picks the title: ``import`` for imports and weather, ``derived``
    for the report of derived measures.
    """

    importer: str
    created_at: str
    row_counts: dict[str, int]
    findings: tuple[Finding, ...]
    kind: str = "import"

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> ImportReport:
        data = json.loads(text)
        findings = tuple(
            Finding(**{**item, "examples": tuple(item["examples"])}) for item in data["findings"]
        )
        return cls(
            data["importer"],
            data["created_at"],
            data["row_counts"],
            findings,
            data.get("kind", "import"),
        )


def utc_now() -> str:
    """Current time as a stored timestamp."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def render_report(report: ImportReport, texts: TextCatalog, site: SiteInfo) -> list[str]:
    """The report as plain text lines in the language of ``texts``."""
    values = ValueFormatter(texts, site.time_zone)
    created = values.format({"created_at": report.created_at})["created_at"]
    lines = [
        texts.text(
            "report.title" if report.kind == "import" else f"report.title_{report.kind}",
            site=site.name,
            importer=report.importer,
            time=created,
            zone=site.time_zone,
        )
    ]
    for table, count in report.row_counts.items():
        label = texts.text(f"report.table.{table}")
        lines.append(texts.text("report.row_count", table=label, count=count))
    if not report.findings:
        lines.append(texts.text("report.no_findings"))
    for finding in report.findings:
        lines.append(render_finding(finding, texts, values))
        lines.extend(
            "    " + texts.text(f"report.example.{finding.code}", **values.format(example))
            for example in finding.examples
        )
    return lines


def render_finding(finding: Finding, texts: TextCatalog, values: ValueFormatter) -> str:
    """The summary line of one finding, marked as removal or as something to check."""
    marker = texts.text("report.removed_marker" if finding.is_removal else "report.note_marker")
    message = texts.text(
        f"report.finding.{finding.code}", count=finding.count, **values.format(finding.params)
    )
    return f"  {marker} {message}"


class ValueFormatter:
    """Formats report values for one language and time zone."""

    def __init__(self, texts: TextCatalog, time_zone: str) -> None:
        self._texts = texts
        self._zone = ZoneInfo(time_zone)

    def format(self, values: ReportValues) -> dict[str, str]:
        return {name: self._format_value(name, value) for name, value in values.items()}

    def _format_value(self, name: str, value: str | int | float) -> str:
        if name.endswith("_at"):
            return self._format_local(str(value), "report.time_format")
        if name.endswith("_on"):
            return self._format_local(str(value), "report.date_format")
        if name == "kind":
            return self._texts.text(f"report.kind.{value}")
        if name == "variable":
            return self._texts.text(f"report.variable.{value}")
        if isinstance(value, float):
            text = f"{value:g}" if value.is_integer() else f"{value:.1f}"
            return text.replace(".", self._texts.text("report.decimal_separator"))
        return str(value)

    def _format_local(self, utc_text: str, format_key: str) -> str:
        local = datetime.fromisoformat(utc_text).astimezone(self._zone)
        return local.strftime(self._texts.text(format_key))
