# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — help_glossary                                       ║
# ║  « every term explained once, linked everywhere »                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Glossary terms from the help page and the                       ║
# ║  first-mention link rule for help and texts.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Glossary terms and the rule that their first mention links to the glossary.

The glossary page (``help/<language>/glossary.md``) has one ``##`` section
per term, ``## Sound cue {#sound-cue}``, optionally followed by a line
``<!-- also: audio cue -->`` with other forms of the term. A form matches
at the start of a word with any case of its first letter, so ``Sound cue``
also finds "sound cues" but ``THI`` does not find "this".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from fencelens.constants import GLOSSARY_PAGE
from fencelens.help_catalog import (
    ALSO_LINE,
    HEADING_ANCHOR,
    MARKDOWN_LINK,
    HelpCatalog,
    HelpLink,
)

TERM_LEVEL = "## "
# Text that is not prose: fenced code, inline code and headings.
NOT_PROSE = re.compile(r"^(```|~~~).*?^\1[^\n]*$|`[^`\n]*`|^#{1,6}\s[^\n]*$", re.M | re.S)


@dataclass(frozen=True)
class GlossaryTerm:
    """One glossary section and the words that name it."""

    anchor: str
    forms: tuple[str, ...]

    @property
    def url(self) -> str:
        return HelpLink(GLOSSARY_PAGE, self.anchor).to_url()

    @property
    def pattern(self) -> re.Pattern[str]:
        alternatives = (
            f"[{re.escape(form[0].upper())}{re.escape(form[0].lower())}]{re.escape(form[1:])}"
            for form in self.forms
        )
        return re.compile(rf"(?<![\w-])(?:{'|'.join(alternatives)})")


def load_terms(catalog: HelpCatalog, language: str) -> list[GlossaryTerm]:
    return parse_glossary(catalog.read_source(language, GLOSSARY_PAGE))


def parse_glossary(text: str) -> list[GlossaryTerm]:
    """The terms of a glossary page, in page order."""
    terms: list[GlossaryTerm] = []
    for line in text.splitlines():
        heading = HEADING_ANCHOR.match(line)
        also = ALSO_LINE.match(line)
        if heading and heading.group(1).startswith(TERM_LEVEL):
            name = heading.group(1).removeprefix(TERM_LEVEL).strip()
            terms.append(GlossaryTerm(heading.group(2), (name,)))
        elif also and terms:
            extra = tuple(form.strip() for form in also.group(1).split(",") if form.strip())
            terms[-1] = GlossaryTerm(terms[-1].anchor, terms[-1].forms + extra)
    return terms


def find_unlinked_terms(text: str, terms: list[GlossaryTerm]) -> list[str]:
    """Terms whose first mention in ``text`` is not a link to their glossary section.

    Mentions in code, headings and links to other places do not count.
    Returns the mentions as written, for the test message.
    """
    prose = NOT_PROSE.sub(lambda match: " " * len(match.group(0)), text)
    links = [(link.start(), link.end(), link.group(2)) for link in MARKDOWN_LINK.finditer(prose)]
    unlinked = []
    for term in terms:
        for mention in term.pattern.finditer(prose):
            url = next((url for start, end, url in links if start < mention.start() < end), None)
            if url is None or url == term.url:
                if url is None:
                    unlinked.append(mention.group(0))
                break
    return unlinked
