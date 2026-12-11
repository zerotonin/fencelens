# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_help_catalog                                   ║
# ║  « every link lands somewhere »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Help links, anchors, page and section parity,                   ║
# ║  and the navigation history.                                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Help links, pages, anchors, language parity and navigation history."""

from __future__ import annotations

import re

import pytest

from fencelens.constants import LANGUAGES
from fencelens.help_catalog import (
    HelpCatalog,
    HelpLink,
    LinkHistory,
    parse_help_page,
    parse_help_url,
)
from fencelens.i18n import TextCatalog

HELP_URL = re.compile(r"help://[a-z0-9_/#-]+")


def test_parse_help_url_with_section():
    assert parse_help_url("help://index#languages") == HelpLink("index", "languages")


def test_parse_help_url_with_nested_page():
    assert parse_help_url("help://vendors/monil") == HelpLink("vendors/monil")


@pytest.mark.parametrize(
    "url", ["https://example.org", "help://", "help://../secret", "help://Index"]
)
def test_parse_help_url_rejects_bad_links(url):
    with pytest.raises(ValueError):
        parse_help_url(url)


@pytest.mark.parametrize("url", ["help://index", "help://index#keyboard"])
def test_help_link_round_trip(url):
    assert parse_help_url(url).to_url() == url


def test_parse_help_page_removes_anchor_markers():
    page = parse_help_page("# Title\n\n## Time zone {#time-zone}\ntext")
    assert "{#" not in page.markdown
    assert "## Time zone" in page.markdown
    assert page.anchors == {"time-zone": 1}


def test_parse_help_page_counts_headings_outside_code_only():
    text = "# A\n```bash\n# not a heading\n```\n## *B* {#b}\n#hashtag\n## C {#c}\n"
    assert parse_help_page(text).anchors == {"b": 1, "c": 2}


def test_find_gaps_reports_missing_pages_and_sections(make_help_catalog):
    catalog = make_help_catalog(
        {
            "en": {"index": "# A\n## B {#b}\n", "extra": "# E\n"},
            "de": {"index": "# A\n"},
        }
    )
    gaps = catalog.find_gaps()
    assert "page 'extra' missing in 'de'" in gaps
    assert "section index#b missing in 'de'" in gaps


def test_resolve_refuses_unknown_pages_and_sections(make_help_catalog):
    catalog = make_help_catalog({"en": {"index": "# A\n"}})
    with pytest.raises(FileNotFoundError, match="'nowhere'"):
        catalog.resolve("en", HelpLink("nowhere"))
    with pytest.raises(KeyError, match="'b'"):
        catalog.resolve("en", HelpLink("index", "b"))


# ─────────────────────────────────────────────────────────────────
#  Shipped help
# ─────────────────────────────────────────────────────────────────


def test_shipped_help_has_the_same_pages_and_sections_in_every_language():
    assert HelpCatalog().find_gaps() == []


def collect_help_links() -> set[str]:
    catalog = HelpCatalog()
    links = set()
    for language in LANGUAGES:
        texts = TextCatalog.load(language)
        links.update(HELP_URL.findall(" ".join(texts.text(key) for key in texts.text_keys())))
        for page in catalog.pages(language):
            links.update(HELP_URL.findall(catalog.load_page(language, page).markdown))
    return links


def test_every_help_link_resolves_in_every_language():
    catalog = HelpCatalog()
    links = collect_help_links()
    assert links
    for url in links:
        for language in LANGUAGES:
            catalog.resolve(language, parse_help_url(url))


# ─────────────────────────────────────────────────────────────────
#  Navigation history
# ─────────────────────────────────────────────────────────────────


def test_link_history_back_forward_and_truncation():
    history = LinkHistory()
    assert history.current is None
    for page in ("a", "b", "c"):
        history.visit(HelpLink(page))
    assert history.back() == HelpLink("b")
    assert history.can_go_forward
    history.visit(HelpLink("d"))
    assert not history.can_go_forward
    assert history.back() == HelpLink("b")
    assert history.forward() == HelpLink("d")


def test_link_history_ignores_a_repeated_visit():
    history = LinkHistory()
    history.visit(HelpLink("a"))
    history.visit(HelpLink("b"))
    history.visit(HelpLink("b"))
    assert history.back() == HelpLink("a")


def test_link_history_refuses_to_move_past_the_ends():
    history = LinkHistory()
    history.visit(HelpLink("a"))
    with pytest.raises(IndexError):
        history.back()
    with pytest.raises(IndexError):
        history.forward()


def test_a_page_list_links_every_page_of_a_folder_by_title(make_help_catalog):
    catalog = make_help_catalog(
        {
            "en": {
                "index": "# Help\n\n<!-- pages: vendors -->\n",
                "vendors/zeta": "# Acme exports\n",
                "vendors/alpha": "# Zebra exports\n",
            }
        }
    )
    markdown = catalog.load_page("en", "index").markdown
    assert (
        "- [Acme exports](help://vendors/zeta)\n- [Zebra exports](help://vendors/alpha)" in markdown
    )


def test_page_list_titles_skip_byte_order_marks_and_anchors(make_help_catalog, tmp_path):
    catalog = make_help_catalog(
        {"en": {"index": "<!-- pages: vendors -->\n", "vendors/acme": "\n# Acme {#top}\n"}}
    )
    page = tmp_path / "help" / "en" / "vendors" / "acme.md"
    page.write_text("\ufeff" + page.read_text(encoding="utf-8"), encoding="utf-8")
    assert catalog.load_page("en", "index").markdown == "- [Acme](help://vendors/acme)"


def test_page_list_markers_in_code_blocks_stay_as_they_are(make_help_catalog):
    text = "```\n<!-- pages: vendors -->\n```\n"
    catalog = make_help_catalog({"en": {"index": text, "vendors/acme": "# Acme\n"}})
    assert "<!-- pages: vendors -->" in catalog.load_page("en", "index").markdown
