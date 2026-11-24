import re
from pathlib import Path

import pytest

from war1edit import i18n
from war1edit.i18n import LANGUAGES, STRINGS, default_language, set_language, t


@pytest.fixture(autouse=True)
def reset_language():
    yield
    set_language("en")


def test_default_language():
    assert [default_language(x) for x in ("pl_PL.UTF-8", "en_US", None, "de_DE", "Polish_Poland.1250")] \
        == ["pl", "en", "en", "en", "pl"]


def test_all_strings_bilingual():
    assert STRINGS
    assert all(len(v) == len(LANGUAGES) and all(v) for v in STRINGS.values())


def test_t_switches_and_formats(monkeypatch):
    monkeypatch.setitem(STRINGS, "_test", ("Slot {n}", "Slot no. {n}"))
    set_language("en")
    assert t("_test", n=3) == "Slot no. 3"
    set_language("pl")
    assert t("_test", n=3) == "Slot 3"
    with pytest.raises(KeyError):
        t("no.such.key")


def test_unknown_language_rejected():
    with pytest.raises(ValueError):
        set_language("de")


def test_every_key_used_in_source_exists():
    src = "".join(p.read_text(encoding="utf-8") for p in Path(i18n.__file__).parent.glob("*.py"))
    used = set(re.findall(r'\bt\(\s*"([^"]+)"', src))
    used |= set(re.findall(r'"((?:err|warn)\.[a-z0-9_.]+)"', src))  # keys carried by exceptions and warnings
    assert used <= set(STRINGS), sorted(used - set(STRINGS))
