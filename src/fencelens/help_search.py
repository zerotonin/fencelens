# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — help_search                                         ║
# ║  « every word, best section first »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Sections of the help pages that hold each                       ║
# ║  query word, ranked, with a short excerpt.                       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Find help sections that contain every word of a query.

Pages are split at their headings; a section matches when each query word
occurs in it (ignoring case, so "cue" also finds "cues"). Sections whose
heading holds the words come first, then those that use them most often.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from fencelens.help_catalog import (
    ALSO_LINE,
    ATX_HEADING,
    CODE_FENCE,
    HEADING_ANCHOR,
    MARKDOWN_LINK,
    HelpCatalog,
    HelpLink,
    find_title,
)

MAX_HITS = 30
EXCERPT_CHARS = 70
QUERY_WORD = re.compile(r"\w{2,}")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
MARKUP = re.compile(r"[*`|#>]+|<!--.*?-->")
# Characters that Markdown (or the HTML it allows) would read as markup.
MARKDOWN_SPECIAL = re.compile(r"([\\`*_\[\]()<>#!|&~])")


@dataclass(frozen=True)
class Section:
    """One heading of a help page and the text below it."""

    anchor: str
    heading: str
    body: str


@dataclass(frozen=True)
class SearchHit:
    """A matching section: where it is, what it is called, and the words around the match."""

    link: HelpLink
    title: str
    excerpt: str


def find_query_words(query: str) -> list[str]:
    """The words searched for: letters and digits, two or more, lower case."""
    return [word.lower() for word in QUERY_WORD.findall(query)]


def search_help(catalog: HelpCatalog, language: str, query: str) -> list[SearchHit]:
    """Sections of the ``language`` pages containing every word of ``query``, best first."""
    words = find_query_words(query)
    if not words:
        return []
    scored = []
    for page in sorted(catalog.pages(language)):
        source = catalog.read_source(language, page)
        page_title = find_title(source) or page
        for section in split_sections(source):
            score = score_section(section, words)
            if score:
                hit = SearchHit(
                    HelpLink(page, section.anchor),
                    name_section(page_title, section.heading),
                    find_excerpt(section.body, words),
                )
                scored.append((-score, len(scored), hit))
    return [hit for *_, hit in sorted(scored, key=lambda item: item[:2])][:MAX_HITS]


def split_sections(source: str) -> list[Section]:
    """Sections at every heading outside code; text before the first heading is dropped.

    A heading without an anchor links to the nearest anchored heading above it.
    """
    sections: list[Section] = []
    body: list[str] = []
    is_in_code = False
    for line in source.splitlines():
        if CODE_FENCE.match(line):
            is_in_code = not is_in_code
        if not is_in_code and ATX_HEADING.match(line):
            if sections:
                sections[-1] = Section(sections[-1].anchor, sections[-1].heading, "\n".join(body))
            match = HEADING_ANCHOR.match(line)
            inherited = sections[-1].anchor if sections else ""
            heading, anchor = match.groups() if match else (line, inherited)
            sections.append(Section(anchor, heading.lstrip("#").strip(), ""))
            body = []
        elif not ALSO_LINE.match(line):
            body.append(line)
    if sections:
        sections[-1] = Section(sections[-1].anchor, sections[-1].heading, "\n".join(body))
    return sections


def score_section(section: Section, words: list[str]) -> int:
    """0 unless every word occurs; more for words in the heading and for frequent words."""
    heading = section.heading.lower()
    text = f"{heading}\n{to_plain_text(section.body).lower()}"
    if not all(word in text for word in words):
        return 0
    in_heading = all(word in heading for word in words)
    return (1000 if in_heading else 0) + sum(text.count(word) for word in words)


def name_section(page_title: str, heading: str) -> str:
    """``Page › Section``, or just the page title for its top section."""
    return page_title if heading == page_title else f"{page_title} › {heading}"


def find_excerpt(body: str, words: list[str]) -> str:
    """About ``EXCERPT_CHARS`` characters of plain text either side of the first match."""
    text = to_plain_text(body)
    matches = (re.search(re.escape(word), text, re.IGNORECASE) for word in words)
    found = [match.start() for match in matches if match]
    if not found:
        return text[: 2 * EXCERPT_CHARS].strip()
    start = max(0, min(found) - EXCERPT_CHARS)
    end = min(len(text), min(found) + EXCERPT_CHARS)
    excerpt = text[start:end].strip()
    return f"{'…' if start else ''}{excerpt}{'…' if end < len(text) else ''}"


def to_plain_text(markdown: str) -> str:
    """Link texts without targets, no pictures, emphasis or table markup, one line."""
    text = MARKUP.sub(" ", MARKDOWN_LINK.sub(r"\1", IMAGE.sub(" ", markdown)))
    return " ".join(text.split())


def escape_markdown(text: str) -> str:
    """``text`` shown as written: no emphasis, link or HTML tag in it takes effect."""
    return MARKDOWN_SPECIAL.sub(r"\\\1", text)
