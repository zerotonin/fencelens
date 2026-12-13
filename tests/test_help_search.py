# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_help_search                                    ║
# ║  « found where it is written »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Sections, ranking and excerpts; every                           ║
# ║  glossary term found in every language.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Help search: sections, ranking, excerpts and the shipped pages."""

from __future__ import annotations

import pytest

from fencelens.constants import LANGUAGES
from fencelens.help_catalog import HelpCatalog, HelpLink
from fencelens.help_glossary import load_terms
from fencelens.help_search import (
    EXCERPT_CHARS,
    escape_markdown,
    find_excerpt,
    find_query_words,
    search_help,
    split_sections,
)

PAGES = {
    "en": {
        "index": "# Start\n\nIntro text.\n\n## Weather {#weather}\n\nRain and THI per hour.\n",
        "measures/daily": (
            "# Daily\n\n## Columns {#columns}\n\n| `thi_max` | THI maximum, the [THI](x.md) |\n"
            "\n## THI and rain {#thi}\n\nShort.\n<!-- also: rainfall -->\n"
        ),
    }
}


@pytest.fixture
def catalog(make_help_catalog):
    return make_help_catalog(PAGES)


def test_sections_split_at_headings_outside_code():
    sections = split_sections("# Top\n\nA\n\n```\n# not a heading\n```\n## Two {#two}\n\nB\n")
    assert [(section.anchor, section.heading) for section in sections] == [
        ("", "Top"),
        ("two", "Two"),
    ]
    assert "# not a heading" in sections[0].body


def test_every_word_must_occur_and_headings_rank_first(catalog):
    hits = search_help(catalog, "en", "thi rain")
    assert [hit.link for hit in hits] == [
        HelpLink("measures/daily", "thi"),
        HelpLink("index", "weather"),
    ]
    assert hits[0].title == "Daily › THI and rain"
    assert search_help(catalog, "en", "rainfall") == []
    assert search_help(catalog, "en", "  ") == []


def test_excerpts_are_plain_text_around_the_first_match():
    body = "word " * 30 + "the [THI](help://glossary#thi) is **high** " + "word " * 30
    excerpt = find_excerpt(body, ["thi"])
    assert excerpt.startswith("…") and excerpt.endswith("…")
    assert "the THI is high" in excerpt and "help://" not in excerpt


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_glossary_term_is_found_in_its_glossary_section(language):
    catalog = HelpCatalog()
    for term in load_terms(catalog, language):
        hits = search_help(catalog, language, term.forms[0])
        assert HelpLink("glossary", term.anchor) in [hit.link for hit in hits], term


def test_the_excerpt_is_centred_on_the_match_after_many_sharp_s():
    body = "Straße " * 40 + "Das Signal kommt." + " Ende" * 30
    excerpt = find_excerpt(body, ["signal"])
    before = excerpt.index("Signal") - 1  # without the leading ellipsis
    assert before == pytest.approx(EXCERPT_CHARS, abs=2)


def test_a_heading_without_anchor_links_to_the_anchored_heading_above():
    source = "# Page\n\n## Running {#run}\n\nText.\n\n### Details\n\nMore.\n"
    assert [section.anchor for section in split_sections(source)] == ["", "run", "run"]


def test_one_letter_words_are_not_searched_for():
    assert find_query_words("a.b <b> Kp") == ["kp"]


def test_escaped_text_shows_as_written():
    assert escape_markdown("<b>x</b> [d](u) a_b") == "\\<b\\>x\\</b\\> \\[d\\]\\(u\\) a\\_b"
