# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_i18n                                           ║
# ║  « no key left behind in any language »                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Catalog loading, language choice, and parity                    ║
# ║  of the shipped English and German texts.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Text catalogs: loading, lookup, language choice and parity of the shipped texts."""

from __future__ import annotations

from string import Formatter

import pytest

from fencelens.constants import CONTROL_TEXT_FIELDS, LANGUAGES
from fencelens.i18n import (
    MissingTextError,
    TextCatalog,
    flatten_keys,
    load_text_file,
    pick_language,
    resolve_language,
)
from fencelens.weather import ONLINE_PROVIDERS

# Texts that are the same in every language: names and help links.
# A provider's choice in the wizard is often its name, the same in every language.
PROVIDER_LABELS = {f"wizard.weather.{key}.label" for key in ONLINE_PROVIDERS}
SAME_IN_EVERY_LANGUAGE = {
    "app.title",
    "menu.settings.language.en.label",
    "menu.settings.language.de.label",
    "report.row_count",
    "report.example.conflicting_fixes",
    "report.example.conflicting_events",
    "report.example.high_cue_counts",
    "report.example.impossible_values",
    "report.example.station_lacks_variables",
    "report.example.empty_variables",
    "report.example.missing_weather",
    "report.example.conflicting_times",
    "wizard.space_weather.gfz.label",
    "report.variable.hp30",
    "report.variable.ap30",
    "report.variable.kp",
    "dashboard.gnss.normal",
    "dashboard.timeline.distance",
    "dashboard.row.ap30",
    "dashboard.row.hp30",
    "dashboard.row.kp",
    "dashboard.row.thi",
    "dashboard.series.thi",
    "dashboard.speed_item",
    "dashboard.timeline.space_weather",
    "dashboard.timeline.weather",
}


def test_flatten_keys_joins_nested_tables():
    assert flatten_keys({"a": {"b": "x", "c": {"d": "y"}}}) == {"a.b": "x", "a.c.d": "y"}


def test_flatten_keys_rejects_non_text():
    with pytest.raises(TypeError, match="'a.n'"):
        flatten_keys({"a": {"n": 3}})


def test_load_text_file_names_the_file_on_error(tmp_path):
    path = tmp_path / "xx.toml"
    path.write_text("[a]\nn = 3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="xx.toml"):
        load_text_file(path)


def test_text_fills_placeholders():
    assert TextCatalog("en", {"greet": "Hi {name}"}).text("greet", name="Ada") == "Hi Ada"


def test_missing_key_names_language_and_key():
    with pytest.raises(MissingTextError, match="'de'.*'nope'"):
        TextCatalog("de", {}).text("nope")


def test_unsupported_language_is_refused():
    with pytest.raises(ValueError, match="'fr'"):
        TextCatalog.load("fr")


@pytest.mark.parametrize(
    ("locale_name", "expected"),
    [("de_DE", "de"), ("de-AT", "de"), ("en_NZ", "en"), ("fr_FR", "en"), ("C", "en")],
)
def test_pick_language(locale_name, expected):
    assert pick_language(locale_name) == expected


def test_resolve_language_prefers_a_valid_stored_choice():
    assert resolve_language("de", "en_NZ") == "de"
    assert resolve_language("fr", "de_DE") == "de"
    assert resolve_language(None, "en_GB") == "en"


# ─────────────────────────────────────────────────────────────────
#  Shipped texts
# ─────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def catalogs():
    return {language: TextCatalog.load(language) for language in LANGUAGES}


def test_all_languages_have_the_same_keys(catalogs):
    reference = catalogs["en"].text_keys()
    for language, catalog in catalogs.items():
        assert catalog.text_keys() == reference, (
            f"{language}: {sorted(catalog.text_keys() ^ reference)}"
        )


def test_no_text_is_empty(catalogs):
    for language, catalog in catalogs.items():
        for key in catalog.text_keys():
            assert catalog.text(key).strip(), f"{language}: {key} is empty"


def test_placeholders_match_across_languages(catalogs):
    for key in catalogs["en"].text_keys():
        names = {
            language: {field for _, field, _, _ in Formatter().parse(catalog.text(key)) if field}
            for language, catalog in catalogs.items()
        }
        assert len({frozenset(fields) for fields in names.values()}) == 1, f"{key}: {names}"


def test_every_control_group_has_all_four_texts(catalogs):
    keys = catalogs["en"].text_keys()
    groups = {key.rsplit(".", 1)[0] for key in keys if key.rsplit(".", 1)[1] in CONTROL_TEXT_FIELDS}
    for group in groups:
        for field in CONTROL_TEXT_FIELDS:
            assert f"{group}.{field}" in keys, f"{group} has no {field}"


def test_every_text_is_translated(catalogs):
    english = catalogs["en"]
    for language, catalog in catalogs.items():
        if language == "en":
            continue
        for key in english.text_keys() - SAME_IN_EVERY_LANGUAGE - PROVIDER_LABELS:
            if key.endswith(".help"):
                continue
            assert catalog.text(key) != english.text(key), f"{language}: {key} is not translated"
