# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — gui.texts                                           ║
# ║  « label, tip, more, help in one call »                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Tooltips, status tips and What's-this bubbles                   ║
# ║  with a clickable link into the help.                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Give actions and widgets their texts from one key group.

Every control is described by four texts below one key (see
``CONTROL_TEXT_FIELDS``): ``label``, ``tip`` (short tooltip and status-bar
text), ``more`` (longer explanation) and ``help`` (a ``help://`` link).
Qt tooltips cannot be clicked, so the clickable link into the help lives in
the What's-this bubble (Shift+F1); ``more`` may also link glossary terms.
"""

from __future__ import annotations

import re
from html import escape

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget

from fencelens.constants import CONTROL_TEXT_FIELDS
from fencelens.i18n import TextCatalog

# Links a ``more`` text may carry, ``[term](help://glossary#term)``; all other
# markup is escaped.
HELP_LINK_MARKUP = re.compile(r"\[([^\]]+)\]\((help://[a-z0-9_/#-]+)\)")


def apply_texts(action: QAction, texts: TextCatalog, key: str) -> None:
    """Set label, tooltip, status tip and What's-this text of ``action``."""
    action.setText(texts.text(f"{key}.{CONTROL_TEXT_FIELDS[0]}"))
    apply_tips(action, texts, key)


def apply_tips(target: QAction | QWidget, texts: TextCatalog, key: str) -> None:
    """Set tooltip, status tip and What's-this text; the label is the caller's business."""
    tip = texts.text(f"{key}.{CONTROL_TEXT_FIELDS[1]}")
    target.setToolTip(tip)
    target.setStatusTip(tip)
    target.setWhatsThis(build_whats_this(texts, key))


def build_whats_this(texts: TextCatalog, key: str) -> str:
    """Rich text for the What's-this bubble: explanation plus a help link."""
    _, _, more_field, help_field = CONTROL_TEXT_FIELDS
    more = HELP_LINK_MARKUP.sub(r'<a href="\2">\1</a>', escape(texts.text(f"{key}.{more_field}")))
    link = escape(texts.text(f"{key}.{help_field}"), quote=True)
    label = escape(texts.text("help.more_link"))
    return f'<p>{more}</p><p><a href="{link}">{label}</a></p>'
