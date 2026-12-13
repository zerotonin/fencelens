# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_help_glossary                                  ║
# ║  « first mention, linked »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Term parsing, the link rule, and the shipped                    ║
# ║  help and texts in every language.                               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Glossary terms, and their first mention linked in every page and text."""

from __future__ import annotations

import pytest

from fencelens.constants import GLOSSARY_PAGE, LANGUAGES
from fencelens.help_catalog import HelpCatalog
from fencelens.help_glossary import (
    GlossaryTerm,
    find_unlinked_terms,
    load_terms,
    parse_glossary,
)
from fencelens.i18n import TextCatalog

CUE = GlossaryTerm("sound-cue", ("Sound cue", "audio cue"))
THI = GlossaryTerm("thi", ("THI",))
CUE_LINK = "[sound cues](help://glossary#sound-cue)"


def test_terms_come_from_the_headings_with_their_other_forms():
    page = (
        "# Glossary\n\n## Sound cue {#sound-cue}\n<!-- also: audio cue -->\n\n"
        "Text.\n\n## THI {#thi}\n"
    )
    assert parse_glossary(page) == [CUE, THI]


def test_a_term_matches_at_word_start_with_either_first_letter():
    assert CUE.pattern.search("two sound cues")
    assert CUE.pattern.search("an Audio cue")
    assert not THI.pattern.search("this and that")
    assert not CUE.pattern.search("resound cue")


def test_the_first_mention_must_be_the_glossary_link():
    assert find_unlinked_terms(f"{CUE_LINK}, later sound cues again.", [CUE]) == []
    assert find_unlinked_terms(f"Sound cues first, then {CUE_LINK}.", [CUE]) == ["Sound cue"]


def test_code_headings_and_other_links_do_not_count_as_mentions():
    text = (
        "## Sound cues\n\n`sound_cues` and\n```\nsound cue\n```\n"
        f"[sound cue column](daily.md#columns), then {CUE_LINK}."
    )
    assert find_unlinked_terms(text, [CUE]) == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_help_page_links_the_first_mention_of_each_term(language):
    catalog = HelpCatalog()
    terms = load_terms(catalog, language)
    assert len(terms) >= 10
    unlinked = {
        page: found
        for page in sorted(catalog.pages(language) - {GLOSSARY_PAGE})
        if (found := find_unlinked_terms(catalog.read_source(language, page), terms))
    }
    assert unlinked == {}


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_whats_this_text_links_the_first_mention_of_each_term(language):
    terms = load_terms(HelpCatalog(), language)
    texts = TextCatalog.load(language)
    unlinked = {
        key: found
        for key in texts.text_keys()
        if key.endswith(".more") and (found := find_unlinked_terms(texts.text(key), terms))
    }
    assert unlinked == {}


def test_both_languages_explain_the_same_terms():
    catalog = HelpCatalog()
    anchors = [sorted(term.anchor for term in load_terms(catalog, lang)) for lang in LANGUAGES]
    assert all(found == anchors[0] for found in anchors)
