# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_texts                                          ║
# ║  « four texts per control »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Labels, tips and What's-this markup.                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Control texts on actions and widgets, and the What's-this markup."""

from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel

from fencelens.gui.texts import apply_texts, apply_tips, build_whats_this
from fencelens.i18n import TextCatalog

TEXTS = TextCatalog(
    "en",
    {
        "k.label": "&Open",
        "k.tip": "Open a project.",
        "k.more": "a < b, see [THI](help://glossary#thi) and [x](javascript:alert(1))",
        "k.help": "help://index",
        "help.more_link": "More",
    },
)


def test_whats_this_text_escapes_markup_and_links_to_the_help():
    html = build_whats_this(TEXTS, "k")
    assert "a &lt; b" in html
    assert 'href="help://index"' in html
    assert '<a href="help://glossary#thi">THI</a>' in html
    assert "javascript" not in html.split("[x]")[0] and 'href="javascript' not in html


def test_apply_texts_sets_label_and_all_tips(qapp):
    action = QAction()
    apply_texts(action, TEXTS, "k")
    assert action.text() == "&Open"
    assert action.toolTip() == action.statusTip() == "Open a project."
    assert action.whatsThis() == build_whats_this(TEXTS, "k")


def test_apply_tips_leaves_the_widget_text_alone(qapp):
    label = QLabel("unchanged")
    apply_tips(label, TEXTS, "k")
    assert label.text() == "unchanged"
    assert label.toolTip() == "Open a project."
