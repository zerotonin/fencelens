# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — help_catalog                                        ║
# ║  « help://page#section, in every language »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Markdown help pages with stable anchors,                        ║
# ║  parity checks and link history.                                 ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Help pages per language, addressed by ``help://page#section`` links.

Pages are Markdown files in ``resources/help/<language>/``, with ATX
headings (``## Title``) only. A heading can carry a language-independent
anchor, ``## Time zone {#time-zone}``, so the English and German page share
the same links.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from fencelens.constants import HELP_DIR, HELP_SCHEME, LANGUAGES

ATX_HEADING = re.compile(r"^#{1,6}\s")
HEADING_ANCHOR = re.compile(r"^(#{1,6}\s+.*?)\s*\{#([a-z0-9-]+)\}\s*$")
CODE_FENCE = re.compile(r"^(```|~~~)")
PAGE_NAME = re.compile(r"^[a-z0-9_-]+(/[a-z0-9_-]+)*$")


@dataclass(frozen=True)
class HelpLink:
    """A page name and an optional section anchor."""

    page: str
    section: str = ""

    def to_url(self) -> str:
        anchor = f"#{self.section}" if self.section else ""
        return f"{HELP_SCHEME}://{self.page}{anchor}"


@dataclass(frozen=True)
class HelpPage:
    """A help page ready for display.

    Attributes:
        markdown: Page text with the ``{#anchor}`` markers removed.
        anchors:  Anchor id → position of its heading among all headings of
                  the page (0 = first), so the viewer can find it after
                  rendering whatever markup the heading contains.
    """

    markdown: str
    anchors: dict[str, int]


def parse_help_url(url: str) -> HelpLink:
    """Split ``help://page#section`` into a :class:`HelpLink`.

    Raises:
        ValueError: If ``url`` is not a help link or names an invalid page.
    """
    prefix = f"{HELP_SCHEME}://"
    if not url.startswith(prefix):
        raise ValueError(f"not a help link: {url!r}")
    page, _, section = url[len(prefix) :].partition("#")
    if not PAGE_NAME.match(page):
        raise ValueError(f"invalid help page name in {url!r}")
    return HelpLink(page, section)


def parse_help_page(text: str) -> HelpPage:
    """Remove ``{#anchor}`` markers from headings and remember which heading had them."""
    lines: list[str] = []
    anchors: dict[str, int] = {}
    n_headings = 0
    is_in_code = False
    for line in text.splitlines():
        if CODE_FENCE.match(line):
            is_in_code = not is_in_code
        elif not is_in_code and ATX_HEADING.match(line):
            match = HEADING_ANCHOR.match(line)
            if match:
                line, anchor = match.groups()
                anchors[anchor] = n_headings
            n_headings += 1
        lines.append(line)
    return HelpPage("\n".join(lines), anchors)


class HelpCatalog:
    """Help pages of all languages below one folder."""

    def __init__(self, help_dir: Path = HELP_DIR) -> None:
        self._help_dir = help_dir

    def pages(self, language: str) -> set[str]:
        root = self._help_dir / language
        return {path.relative_to(root).with_suffix("").as_posix() for path in root.rglob("*.md")}

    def load_page(self, language: str, page: str) -> HelpPage:
        """Read one page.

        Raises:
            FileNotFoundError: If the page does not exist in ``language``.
        """
        path = self._help_dir / language / f"{page}.md"
        if not path.is_file():
            raise FileNotFoundError(f"no {language!r} help page {page!r}")
        return parse_help_page(path.read_text(encoding="utf-8"))

    def resolve(self, language: str, link: HelpLink) -> HelpPage:
        """Load the page of ``link`` and check that its section exists.

        Raises:
            FileNotFoundError: If the page is missing.
            KeyError: If the section anchor is missing.
        """
        page = self.load_page(language, link.page)
        if link.section and link.section not in page.anchors:
            raise KeyError(f"{language!r} help page {link.page!r} has no section {link.section!r}")
        return page

    def find_gaps(self) -> list[str]:
        """Describe pages or sections that exist in one language but not in another."""
        gaps: list[str] = []
        all_pages = set().union(*(self.pages(language) for language in LANGUAGES))
        for page in sorted(all_pages):
            gaps.extend(self._find_page_gaps(page))
        return gaps

    def _find_page_gaps(self, page: str) -> list[str]:
        anchors: dict[str, set[str]] = {}
        gaps: list[str] = []
        for language in LANGUAGES:
            try:
                anchors[language] = set(self.load_page(language, page).anchors)
            except FileNotFoundError:
                gaps.append(f"page {page!r} missing in {language!r}")
        all_anchors = set().union(*anchors.values())
        for language, present in anchors.items():
            gaps.extend(
                f"section {page}#{anchor} missing in {language!r}"
                for anchor in sorted(all_anchors - present)
            )
        return gaps


class LinkHistory:
    """Back and forward navigation between visited help links."""

    def __init__(self) -> None:
        self._links: list[HelpLink] = []
        self._index = -1

    @property
    def current(self) -> HelpLink | None:
        return self._links[self._index] if self._links else None

    @property
    def can_go_back(self) -> bool:
        return self._index > 0

    @property
    def can_go_forward(self) -> bool:
        return self._index < len(self._links) - 1

    def visit(self, link: HelpLink) -> None:
        """Add ``link`` after the current one, dropping any forward history.

        Visiting the current link again changes nothing, so Back never
        leads to the same page.
        """
        if link == self.current:
            return
        del self._links[self._index + 1 :]
        self._links.append(link)
        self._index = len(self._links) - 1

    def back(self) -> HelpLink:
        if not self.can_go_back:
            raise IndexError("no earlier help page")
        self._index -= 1
        return self._links[self._index]

    def forward(self) -> HelpLink:
        if not self.can_go_forward:
            raise IndexError("no later help page")
        self._index += 1
        return self._links[self._index]
