"""All interface text, Polish and English, in one place. No translation files to ship."""

LANGUAGES = ("pl", "en")

# key -> (Polish, English)
STRINGS: dict[str, tuple[str, str]] = {
    "app.title": ("war1edit — edytor scenariuszy", "war1edit — scenario editor"),
    "lang.pl": ("Polski", "Polish"),
    "lang.en": ("Angielski", "English"),
}

_language = "en"


def default_language(locale_name: str | None) -> str:
    # "pl_PL.UTF-8" on Linux, "Polish_Poland.1250" on Windows
    return "pl" if (locale_name or "").lower().startswith(("pl", "polish")) else "en"


def set_language(code: str) -> None:
    global _language
    if code not in LANGUAGES:
        raise ValueError(f"unsupported language {code!r}")
    _language = code


def t(key: str, **fmt) -> str:
    text = STRINGS[key][LANGUAGES.index(_language)]
    return text.format(**fmt) if fmt else text
