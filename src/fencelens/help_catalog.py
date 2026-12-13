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
the same links. A line ``<!-- pages: vendors -->`` is replaced by a list of
links to every page in that folder, titled by their first heading, so adding
a page never means editing the index.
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
PAGE_LIST = re.compile(r"^<!-- pages: ([a-z0-9_-]+) -->\s*$")
# Other forms of a glossary term (see help_glossary); not shown.
ALSO_LINE = re.compile(r"^<!-- also: (.+) -->\s*$")
# A Markdown link: its text and its target.
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)\)")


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
    """Remove ``{#anchor}`` markers and ``<!-- also -->`` lines; remember the anchored headings."""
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
        elif not is_in_code and ALSO_LINE.match(line):
            continue
        lines.append(line)
    return HelpPage("\n".join(lines), anchors)


def find_title(text: str) -> str:
    """Text of the first heading outside code blocks, without its anchor; empty if none."""
    is_in_code = False
    for line in text.splitlines():
        if CODE_FENCE.match(line):
            is_in_code = not is_in_code
        elif not is_in_code and ATX_HEADING.match(line):
            match = HEADING_ANCHOR.match(line)
            heading = match.group(1) if match else line
            return heading.lstrip("#").strip()
    return ""


class HelpCatalog:
    """Help pages of all languages below one folder."""

    def __init__(self, help_dir: Path = HELP_DIR) -> None:
        self._help_dir = help_dir

    def language_dir(self, language: str) -> Path:
        """Folder of one language's pages; picture paths in a page are relative to it."""
        return self._help_dir / language

    def pages(self, language: str) -> set[str]:
        root = self._help_dir / language
        return {path.relative_to(root).with_suffix("").as_posix() for path in root.rglob("*.md")}

    def load_page(self, language: str, page: str) -> HelpPage:
        """Read one page, ready for display.

        Raises:
            FileNotFoundError: If the page does not exist in ``language``.
        """
        return parse_help_page(self._expand_page_lists(language, self.read_source(language, page)))

    def read_source(self, language: str, page: str) -> str:
        """The page's Markdown as written, with anchors and comments.

        Raises:
            FileNotFoundError: If the page does not exist in ``language``.
        """
        path = self._help_dir / language / f"{page}.md"
        if not path.is_file():
            raise FileNotFoundError(f"no {language!r} help page {page!r}")
        return path.read_text(encoding="utf-8-sig")

    def _expand_page_lists(self, language: str, text: str) -> str:
        """Replace ``<!-- pages: folder -->`` lines outside code blocks by link lists."""
        lines = []
        is_in_code = False
        for line in text.splitlines():
            if CODE_FENCE.match(line):
                is_in_code = not is_in_code
            match = None if is_in_code else PAGE_LIST.match(line)
            lines.append(self._list_pages(language, match.group(1)) if match else line)
        return "\n".join(lines)

    def _list_pages(self, language: str, folder: str) -> str:
        """Markdown links to the pages in ``folder``, titled by their first heading."""
        titles = {}
        for path in (self._help_dir / language / folder).glob("*.md"):
            titles[f"{folder}/{path.stem}"] = find_title(path.read_text(encoding="utf-8-sig"))
        ordered = sorted(titles.items(), key=lambda item: (item[1] or item[0]).casefold())
        return "\n".join(f"- [{title or page}]({HELP_SCHEME}://{page})" for page, title in ordered)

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
