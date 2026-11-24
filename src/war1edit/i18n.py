"""All interface text, Polish and English, in one place. No translation files to ship."""

LANGUAGES = ("pl", "en")

# key -> (Polish, English)
STRINGS: dict[str, tuple[str, str]] = {
    "app.title": ("war1edit — edytor scenariuszy", "war1edit — scenario editor"),
    "lang.pl": ("Polski", "Polish"),
    "lang.en": ("Angielski", "English"),
    "text.objectives": ("Cele misji", "Mission objectives"),
    "text.briefing": ("Odprawa", "Briefing"),
    "err.text_char": ("{what}: w grze nie ma znaku „{char}”. Dostępne są tylko litery łacińskie "
                      "bez polskich znaków, cyfry i podstawowa interpunkcja.",
                      "{what}: the game has no character “{char}”. Only plain Latin letters, "
                      "digits and basic punctuation are available."),
    "err.text_long": ("{what}: tekst ma {length} znaków, a najdłuższy w oryginalnej grze ma {limit}.",
                      "{what}: the text has {length} characters; the longest one in the original game has {limit}."),
    "err.level_too_big": ("Na mapie jest za dużo jednostek, dróg i murów, żeby zmieścić je w opisie poziomu.",
                          "The map has too many units, roads and walls to fit in a level description."),
    "err.bad_game_data": ("Nie udało się odczytać poziomów z {path}: {reason}. "
                          "Czy to pełna wersja Warcraft: Orcs & Humans?",
                          "Could not read the levels from {path}: {reason}. "
                          "Is this the full version of Warcraft: Orcs & Humans?"),
    "err.slot_mismatch": ("Tego scenariusza nie da się zainstalować w tym slocie: slot ma inny zestaw "
                          "kafelków albo inną rasę gracza.",
                          "This scenario cannot be installed in this slot: the slot uses a different "
                          "tileset or a different player race."),
    "warn.out_of_map": ("{name} na polu ({x}, {y}) wystaje poza mapę.",
                        "{name} at ({x}, {y}) sticks out of the map."),
    "warn.overlap": ("{name} na polu ({x}, {y}) nachodzi na inną jednostkę lub budynek.",
                     "{name} at ({x}, {y}) overlaps another unit or building."),
    "warn.on_blocked": ("{name} na polu ({x}, {y}) stoi na lesie, ścianie albo wodzie.",
                        "{name} at ({x}, {y}) stands on forest, wall or water."),
    "warn.no_player_units": ("Gracz nie ma żadnej jednostki ani budynku — misja skończyłaby się od razu.",
                             "The player has no unit or building — the mission would end at once."),
    "err.no_data_war": ("W katalogu {dir} nie ma pliku DATA.WAR.",
                        "No DATA.WAR file was found in {dir}."),
    "err.many_data_war": ("W katalogu {dir} jest kilka plików DATA.WAR: {paths}. "
                          "Wskaż katalog z jedną kopią gry.",
                          "Several DATA.WAR files were found in {dir}: {paths}. "
                          "Choose a folder that holds a single copy of the game."),
    "err.not_archive": ("{path} nie jest poprawnym archiwum gry: {reason}",
                        "{path} is not a valid game archive: {reason}"),
    "err.no_backup": ("Brak kopii zapasowej {path}.", "The backup {path} is missing."),
    "err.backup_damaged": ("Kopia zapasowa {path} jest uszkodzona ({reason}). DATA.WAR nie został zmieniony.",
                           "The backup {path} is damaged ({reason}). DATA.WAR was not changed."),
    "err.io": ("Nie udało się odczytać lub zapisać {path}: {reason}. "
               "Sprawdź, czy gra nie jest uruchomiona i czy masz prawo zapisu.",
               "Could not read or write {path}: {reason}. "
               "Check that the game is not running and that you may write there."),
    "err.verify_failed": ("Zapisany plik {path} nie przeszedł sprawdzenia. Oryginał nie został zmieniony.",
                          "The file written for {path} failed verification. The original was not changed."),
    "err.unexpected_change": ("Błąd wewnętrzny: wpis {index} archiwum zmienił się nieoczekiwanie. "
                              "Nic nie zostało zapisane.",
                              "Internal error: archive entry {index} changed unexpectedly. "
                              "Nothing was written."),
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
