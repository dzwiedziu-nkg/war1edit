"""All interface text, Polish and English, in one place. No translation files to ship."""

LANGUAGES = ("pl", "en")

# key -> (Polish, English)
STRINGS: dict[str, tuple[str, str]] = {
    "app.title": ("war1edit — edytor scenariuszy", "war1edit — scenario editor"),
    "lang.pl": ("Polski", "Polish"),
    "lang.en": ("Angielski", "English"),
    "menu.file": ("Plik", "File"),
    "menu.file.new": ("Nowy scenariusz…", "New scenario…"),
    "menu.file.open": ("Otwórz…", "Open…"),
    "menu.file.save": ("Zapisz", "Save"),
    "menu.file.save_as": ("Zapisz jako…", "Save as…"),
    "menu.file.quit": ("Zakończ", "Quit"),
    "menu.file.import": ("Importuj z WarCraft II…", "Import from WarCraft II…"),
    "import.done": ("Mapa jest otwarta jako nowy scenariusz.\n\n"
                    "Pominięci gracze: {players}\nPominięte jednostki i budynki: {dropped}\n"
                    "Przesunięte jednostki i budynki: {moved}\nKopalnie z ograniczoną ilością złota: {mines}\n"
                    "Pola zastąpione innym terenem: {terrain}\n"
                    "Jednostki i budynki do usunięcia przed instalacją (limit {limit}): {over_limit}",
                    "The map is open as a new scenario.\n\n"
                    "Players omitted: {players}\nUnits and buildings omitted: {dropped}\n"
                    "Units and buildings moved: {moved}\nMines capped at the gold limit: {mines}\n"
                    "Cells with substituted terrain: {terrain}\n"
                    "Units and buildings to remove before installing (limit {limit}): {over_limit}"),
    "err.pud_file": ("Plik jest uszkodzony lub nie jest mapą WarCraft II.",
                     "The file is damaged or is not a WarCraft II map."),
    "err.pud_section": ("Brak sekcji {section} w mapie WarCraft II lub ma ona złą długość.",
                        "The WarCraft II map's {section} section is missing or has the wrong length."),
    "err.pud_era": ("Nieznany zestaw kafelków WarCraft II ({era}).", "Unknown WarCraft II tileset ({era})."),
    "err.pud_size": ("Nieobsługiwany rozmiar mapy WarCraft II ({width}×{height}).",
                     "Unsupported WarCraft II map size ({width}×{height})."),
    "err.pud_slot": ("Zestaw kafelków slotu nie pasuje do mapy WarCraft II.",
                     "The slot's tileset does not match the WarCraft II map."),
    "menu.file.export64": ("Eksportuj do WarCraft II (64×64)…", "Export to WarCraft II (64×64)…"),
    "menu.file.export128": ("Eksportuj do WarCraft II (128×128, dwa razy większa)…",
                            "Export to WarCraft II (128×128, twice the size)…"),
    "menu.file.export128c": ("Eksportuj do WarCraft II (128×128, bazy w dawnym rozmiarze)…",
                             "Export to WarCraft II (128×128, bases keep their size)…"),
    "file.type.pud": ("Mapa WarCraft II", "WarCraft II map"),
    "export.done": ("Zapisano mapę WarCraft II:\n{path}\n\n"
                    "To przekład, nie kopia — tych rzeczy WarCraft II nie ma albo ma inaczej:\n"
                    "• drogi przedstawiono jako gruz po murach (pominięte pola: {roads})\n"
                    "• mosty: {bridges} pól zamieniono na bród z gołej ziemi\n"
                    "• jednostki bez odpowiednika albo bez miejsca: pominięto {dropped}\n"
                    "• jednostki przesunięte (budynki bywają tam większe): {moved}\n\n"
                    "Brzegi wody dostały pas wybrzeża, ścieżki są pasem gołej ziemi. Celów misji, zachowania "
                    "przeciwnika i tekstów ten format nie przenosi — ustaw je w edytorze map WarCraft II.",
                    "WarCraft II map saved:\n{path}\n\n"
                    "It is a translation, not a copy -- these things WarCraft II lacks or does differently:\n"
                    "• roads are drawn as wall rubble ({roads} cells skipped)\n"
                    "• bridges: {bridges} cells turned into a ford of bare earth\n"
                    "• units with no counterpart or no room: {dropped} left out\n"
                    "• units moved aside (buildings are often bigger there): {moved}\n\n"
                    "Shores got a band of coast, paths are strips of bare earth. Mission goals, enemy behaviour "
                    "and texts do not fit in this format -- set them in the WarCraft II map editor."),
    "menu.scenario": ("Scenariusz", "Scenario"),
    "menu.scenario.undo": ("Cofnij", "Undo"),
    "menu.scenario.redo": ("Ponów", "Redo"),
    "menu.scenario.settings": ("Ustawienia…", "Settings…"),
    "menu.scenario.slot": ("Zmień slot…", "Change slot…"),
    "menu.game": ("Gra", "Game"),
    "menu.game.choose": ("Wskaż katalog gry…", "Choose game folder…"),
    "menu.game.install": ("Zainstaluj w slocie…", "Install into slot…"),
    "menu.game.restore_slot": ("Przywróć slot…", "Restore slot…"),
    "menu.game.restore_all": ("Przywróć oryginalną grę…", "Restore original game…"),
    "menu.game.play": ("Zagraj teraz", "Play now"),
    "menu.game.patches": ("Łatki gry…", "Game patches…"),
    "menu.game.stats": ("Statystyki jednostek…", "Unit statistics…"),
    "menu.game.custom": ("Własne jednostki…", "Custom units…"),
    "menu.game.edit_save": ("Edytuj zapis gry…", "Edit saved game…"),
    "install.replaces": ("W tym slocie jest już inna, zmieniona misja (nie zainstalowana teraz z tego okna). "
                         "Zostanie zastąpiona — jeśli to jedyna kopia czyjejś pracy, najpierw ją zachowaj.",
                         "This slot already holds another changed mission (not installed from this window now). "
                         "It will be replaced — if it is the only copy of somebody's work, keep it first."),
    "err.no_dosbox": ("Nie znalazłem DOSBoxa. Na Windows edytor używa DOSBoxa z katalogu gry (wydanie GOG), "
                      "gdzie indziej polecenia „dosbox” — zainstaluj go.",
                      "DOSBox was not found. On Windows the editor uses the DOSBox in the game's folder (GOG release), "
                      "elsewhere the “dosbox” command — please install it."),
    "play.started": ("Gra startuje. Edytor sam przejdzie do misji „{slot}” — nie klikaj w tym czasie w inne okna.",
                     "The game is starting. The editor will take it to the mission “{slot}” — please do not click "
                     "other windows meanwhile."),
    "play.done": ("Misja „{slot}” powinna już trwać.", "The mission “{slot}” should be running now."),
    "play.manual": ("Przejdź do misji sam: rozpocznij kampanię ({race}), w misji naciśnij Enter, wpisz "
                    "„corwin of amber”, Enter, potem Enter, „{cheat}”, Enter.",
                    "Go to the mission yourself: start the {race} campaign, in the mission press Enter, type "
                    "“corwin of amber”, Enter, then Enter, “{cheat}”, Enter."),
    "play.closed": ("Gra została zamknięta.", "The game was closed."),
    "play.focus": ("Okno gry straciło fokus, więc edytor przestał w nim pisać.",
                   "The game's window lost the focus, so the editor stopped typing into it."),
    "play.no_typing": ("Edytor nie umie tu pisać w oknie gry (na Linuksie potrzebny jest program xdotool).",
                       "The editor cannot type into the game's window here (on Linux it needs the xdotool program)."),
    "menu.view": ("Widok", "View"),
    "menu.view.zoom": ("Powiększenie", "Zoom"),
    "menu.view.language": ("Język", "Language"),
    "tool.smart": ("Teren", "Terrain"),
    "tool.terrain": ("Kafelki", "Tiles"),
    "kind.water": ("woda", "water"),
    "kind.forest": ("las", "forest"),
    "kind.land": ("ląd", "land"),
    "kind.bridge": ("most (przeciągnij wzdłuż)", "bridge (drag along it)"),
    "kind.path": ("ścieżka", "path"),
    "kind.darker.0": ("ciemniejsza trawa", "darker grass"),
    "kind.lighter.0": ("jaśniejsza trawa", "lighter grass"),
    "kind.darker.1": ("ciemniejszy grunt", "darker ground"),
    "kind.lighter.1": ("jaśniejszy grunt", "lighter ground"),
    "kind.darker.2": ("ciemniejsze klepisko", "darker floor"),
    "kind.lighter.2": ("jaśniejsze klepisko", "lighter floor"),
    "kind.floor": ("klepisko", "earthen floor"),
    "kind.rock": ("skała", "rock"),
    "kind.paved": ("bruk", "paving"),
    "kind.carpet": ("czerwony dywan", "red carpet"),
    "kind.ruin": ("zgliszcza {size}", "ruins {size}"),
    "tool.decor": ("Dekoracje", "Decorations"),
    "hint.decor": ("Kamienie, krzaki, kratery, drogowskaz, skrzynie, meble i inne ozdoby terenu. Lewy przycisk "
                   "stawia wybrany kafelek, prawy pobiera kafelek z mapy.",
                   "Stones, bushes, craters, the signpost, chests, furniture and other scenery. The left button "
                   "places the chosen tile, the right one picks a tile up from the map."),
    "hint.smart": ("Maluj rodzaj terenu: brzegi wody, przejścia trawy i bruku, krawędzie lasu, zakręty i "
                   "rozwidlenia ścieżek, ściany jaskiń dobierają się same. Prawy przycisk przywraca ląd "
                   "(w lochu: klepisko). Most: przeciągnij od brzegu do brzegu (co najmniej 4 pola). "
                   "Zgliszcza: kliknij lewy górny róg.",
                   "Paint a kind of terrain: shores, grass and paving borders, wood edges, path bends and "
                   "junctions, cave walls take care of themselves. The right button gives land back (in a "
                   "dungeon: earthen floor). Bridge: drag from bank to bank (at least 4 cells). "
                   "Ruins: click where the top left corner goes."),
    "smart.unavailable": ("W oryginalnych mapach z tym zestawem kafelków edytor nie znalazł reguł terenu. "
                          "Użyj narzędzia Kafelki.",
                          "The editor found no terrain rules in the original maps of this tileset. "
                          "Use the Tiles tool."),
    "tool.units": ("Jednostki", "Units"),
    "tool.roads": ("Drogi", "Roads"),
    "tool.walls": ("Mury", "Walls"),
    "tool.flags": ("Przejezdność", "Passability"),
    "tool.select": ("Zaznacz", "Select"),
    "tool.area": ("Obszar", "Area"),
    "hint.tool_key": ("Skrót klawiszowy: {number}.", "Shortcut: {number}."),
    "hint.area": ("Przeciągnij lub kliknij jeden narożnik, a potem drugi z klawiszem Shift. "
                  "Ctrl+C kopiuje, Ctrl+V wkleja od pola pod kursorem. "
                  "Delete usuwa zawartość zaznaczenia.",
                  "Drag a rectangle, or click one corner and Shift+click the other. "
                  "Ctrl+C copies it. Ctrl+V pastes with its top left under the pointer. "
                  "Delete clears the selection to plain land."),
    "minimap.title": ("Minimapa · przeciągnij, aby przewinąć", "Minimap · drag to scroll"),
    "menu.scenario.mirror_lr": ("Odbij mapę lewo–prawo", "Mirror map left–right"),
    "menu.scenario.mirror_tb": ("Odbij mapę góra–dół", "Mirror map top–bottom"),
    "tool.routes": ("Trasy AI", "AI routes"),
    "routes.name": ("Trasa {n} (waga {weight})", "Route {n} (weight {weight})"),
    "routes.none": ("Dodaj trasę, a potem klikaj pola mapy, aby wyznaczyć jej przebieg.",
                    "Add a route, then click map cells to place its points."),
    "routes.add": ("Dodaj trasę", "Add route"),
    "routes.remove": ("Usuń trasę", "Remove route"),
    "routes.weight": ("Waga", "Weight"),
    "hint.routes": ("Wybierz trasę z listy. Kliknij pole, żeby dopisać punkt na końcu trasy. "
                    "Przeciągnij punkt, żeby go przesunąć, lub kliknij go prawym przyciskiem, żeby go usunąć.",
                    "Choose a route from the list. Click a cell to append a point. "
                    "Drag a point to move it, or right-click it to remove it."),
    "err.routes": ("Nieprawidłowe dane trasy AI.", "Invalid AI route data."),
    "err.route_weight": ("Waga trasy musi być liczbą całkowitą od 0 do 100.",
                         "The route weight must be a whole number from 0 to 100."),
    "hint.terrain": ("Pojedyncze kafelki: lewy przycisk maluje, prawy pobiera kafelek z mapy, "
                     "Shift+przeciągnięcie wypełnia prostokąt.",
                     "Single tiles: left button paints, right button picks a tile from the map, "
                     "Shift+drag fills a rectangle."),
    "hint.units": ("Lewy przycisk stawia, prawy usuwa. Właścicielem jest wybrany gracz; kopalnie są neutralne.",
                   "Left button places, right button removes. The selected player owns it; mines are neutral."),
    "hint.cells": ("Lewy przycisk rysuje, prawy wymazuje. Właścicielem jest wybrany gracz.",
                   "Left button draws, right button erases. The selected player owns it."),
    "hint.flags": ("Kolor pokazuje, czym gra uzna każde pole. Lewy przycisk maluje wybraną wartością, "
                   "prawy pobiera ją z mapy. Malowanie terenu ustawia wartość typową dla kafelka.",
                   "Colour shows what the game takes each cell for. Left button paints the chosen value, "
                   "right button picks it from the map. Painting terrain sets the tile's usual value."),
    "label.player": ("Gracz:", "Player:"),
    "label.zoom": ("Zoom:", "Zoom:"),
    "player.0": ("Gracz (0)", "Player (0)"),
    "player.computer": ("Komputer ({n})", "Computer ({n})"),
    "player.4": ("Neutralny (4)", "Neutral (4)"),
    "race.0": ("Ludzie", "Humans"),
    "race.1": ("Orkowie", "Orcs"),
    "tileset.0": ("las", "forest"),
    "tileset.1": ("bagno", "swamp"),
    "tileset.2": ("loch", "dungeon"),
    "slot.name": ("{race} {n} ({tileset})", "{race} {n} ({tileset})"),
    "slot.label": ("{name} · cel: {goal}", "{name} · goal: {goal}"),
    "slot.modified": (" · ZMIENIONY", " · MODIFIED"),
    "flag.0": ("wolne", "free"),
    "flag.128": ("las albo ściana", "forest or wall"),
    "flag.64": ("woda", "water"),
    "flag.16": ("most", "bridge"),
    "flag.12": ("drzwi (loch)", "door (dungeon)"),
    "flag.32": ("wyjście dla bohaterów (0x20)", "exit for heroes (0x20)"),
    "settings.victory": ("Warunek zwycięstwa:", "Victory condition:"),
    "settings.heroes": ("Ilu bohaterów musi dojść do wyjścia:", "Heroes who must reach the exit:"),
    "victory.none": ("jak w slocie: „{goal}”", "as in the slot: “{goal}”"),
    "victory.1": ("zbuduj 6 farm i 2 inne budynki (ratusz, koszary, kościół, wieża)",
                  "build 6 farms and 2 more buildings (town hall, barracks, church, tower)"),
    "victory.2": ("zniszcz wszystkie jednostki i budynki graczy 1–3", "destroy every unit and building of players 1–3"),
    "victory.4": ("doprowadź bohaterów do wyjścia", "bring the heroes to the exit"),
    "victory.6": ("zniszcz wrogów i doprowadź bohaterów do wyjścia", "destroy the enemies and bring the heroes out"),
    "settings.victory_note": ("Bohaterowie to Lothar i Garona gracza 0; wyjście zaznacz narzędziem Przejezdność. "
                              "Śmierć Lothara albo Garony to zawsze porażka (z łatką „Lothar i Garona komputera "
                              "mogą zginąć” tylko śmierć bohatera gracza albo neutralnego). W misji Orkowie 6 gra "
                              "dodatkowo przegrywa, gdy padnie wieża ludzi.",
                              "Heroes are player 0's Lothar and Garona; mark the exit with the Passability tool. "
                              "If Lothar or Garona dies, the mission is lost (with the patch “The computer's Lothar "
                              "and Garona may die”, only if the hero was the player's own or neutral). In the Orcs 6 "
                              "slot the game also counts the loss of a human tower as a defeat."),
    "warn.invisible": ("Gra nie ma w tym slocie obrazka: {name}, gracz {player} ({count}×, pierwsza na {x},{y}). "
                       "Jednostka będzie w grze, ale niewidzialna. Gracz ma obrazki swojej rasy, komputer rasy "
                       "wrogów i stworów z lochów; postacie i stolice są tylko w swoich misjach.",
                       "The game has no picture in this slot of {name}, player {player} ({count}, the first at "
                       "{x},{y}). It will be in the game, but invisible. Player 0 has the pictures of his race, the "
                       "computer those of the enemy race and the dungeon creatures; characters and capitals exist "
                       "only in their own missions."),
    "warn.no_exit": ("Cel to wyprowadzenie bohaterów, a na mapie nie ma pól wyjścia (Przejezdność → wyjście).",
                     "The goal is to bring heroes out, but the map has no exit cells (Passability → exit)."),
    "warn.no_orders": ("Medivh gracza 0 (także neutralny, gdy gracz go uratuje) zaznaczony osobno nie ma "
                       "przycisków rozkazów; wykonuje tylko rozkazy wydane grupie z inną jednostką. Łatka gry "
                       "„Przyciski rozkazów dla Medivha” (Gra → Łatki gry…) daje mu ruch, stop, atak i czary.",
                       "Player 0's Medivh (a neutral one too, once the player rescues him) has no command buttons "
                       "when selected alone; he only follows orders given to a group with another unit. The game "
                       "patch “Command buttons for Medivh” (Game → Game patches…) gives him Move, Stop, "
                       "Attack and his spells."),
    "warn.hero_death": ("{name} należy do gracza komputerowego, a jego śmierć i tak oznacza w grze Twoją porażkę. "
                        "Łatka gry „Lothar i Garona komputera mogą zginąć” (Gra → Łatki gry…) to zmienia.",
                        "{name} belongs to a computer player, yet in the game that hero's death is still your "
                        "defeat. The game patch “The computer's Lothar and Garona may die” (Game → Game patches…) "
                        "changes that."),
    "warn.no_heroes": ("Gracz 0 ma na początku mniej bohaterów, niż wymaga cel misji ({n}). "
                       "W trakcie misji może uratować neutralnego Lothara lub Garonę.",
                       "Player 0 starts with fewer heroes than the exit requires ({n}). "
                       "A captive Lothar or Garona can be rescued during the mission."),
    "status.none": ("Wskaż katalog gry (menu Gra), a potem utwórz scenariusz (menu Plik).",
                    "Choose the game folder (Game menu), then create a scenario (File menu)."),
    "status.game": ("Gra: {path}. Utwórz albo otwórz scenariusz (menu Plik).",
                    "Game: {path}. Create or open a scenario (File menu)."),
    "status.map": ("Slot: {slot} · cel slotu: „{goal}” · x={x} y={y} · kafelek {tile}",
                   "Slot: {slot} · slot goal: “{goal}” · x={x} y={y} · tile {tile}"),
    "title.untitled": ("bez nazwy", "untitled"),
    "file.type": ("Scenariusz war1edit", "war1edit scenario"),
    "file.type.campaign": ("Kampania war1edit", "war1edit campaign"),
    "menu.file.export_campaign": ("Eksportuj kampanię…", "Export campaign…"),
    "menu.game.install_campaign": ("Zainstaluj kampanię…", "Install campaign…"),
    "campaign.nothing": ("Brak zmienionych misji do wyeksportowania.", "There are no modified missions to export."),
    "campaign.confirm": ("Zastąpić poniższe misje scenariuszami z kampanii?",
                         "Replace the following missions with the scenarios in this campaign?"),
    "campaign.with_rules": ("Gra ma zmienione zasady: liczb w statystykach: {numbers}; własne jednostki: {custom}. "
                            "Zapisać je w pliku kampanii? Kto ją zainstaluje, dostanie je razem z misjami. "
                            "„Nie” zapisuje same misje.",
                            "The game's rules are changed: numbers in the statistics: {numbers}; custom units: "
                            "{custom}. Keep them in the campaign file? Whoever installs it gets them with the "
                            "missions. “No” saves the missions alone."),
    "campaign.rules": ("Kampania przynosi własne zasady gry: zmienionych liczb w statystykach: {numbers}; własne "
                       "jednostki: {custom}. Zastąpią one statystyki i własne jednostki, które gra ma teraz.",
                       "The campaign brings rules of its own: changed numbers in the statistics: {numbers}; custom "
                       "units: {custom}. They replace the statistics and the custom units the game has now."),
    "campaign.rules.none": ("brak", "none"),
    "campaign.installed": ("Kampania została zainstalowana.", "The campaign is installed."),
    "err.campaign_file": ("Oczekiwano pliku kampanii war1edit w wersji 1.",
                          "Expected a version 1 war1edit campaign file."),
    "err.campaign_empty": ("Kampania nie zawiera żadnych scenariuszy.", "The campaign contains no scenarios."),
    "err.campaign_duplicate": ("Kampania zawiera kilka scenariuszy dla tego samego slotu.",
                               "The campaign contains multiple scenarios for the same slot."),
    "ask.discard": ("Scenariusz ma niezapisane zmiany. Porzucić je?",
                    "The scenario has unsaved changes. Discard them?"),
    "err.need_game": ("Najpierw wskaż katalog gry (menu Gra).", "Choose the game folder first (Game menu)."),
    "err.need_scenario": ("Najpierw utwórz albo otwórz scenariusz (menu Plik).",
                          "Create or open a scenario first (File menu)."),
    "err.file": ("Nie udało się odczytać lub zapisać pliku {path}: {reason}",
                 "Could not read or write the file {path}: {reason}"),
    "err.number": ("{what}: wpisz liczbę całkowitą od {lo} do {hi}.",
                   "{what}: enter a whole number from {lo} to {hi}."),
    "err.mine_gold": ("Złoto w kopalni musi być wielokrotnością {step}, najwyżej {limit}.",
                      "Gold in a mine must be a multiple of {step}, at most {limit}."),
    "dialog.new.title": ("Nowy scenariusz", "New scenario"),
    "dialog.new.hint": ("Wybierz misję kampanii, którą Twój scenariusz zastąpi w grze. Nowa mapa przejmuje jej "
                        "zestaw kafelków i ustawienia (cel, rasy, przeciwnika); ustawienia zmienisz w menu Scenariusz.",
                        "Choose the campaign mission your scenario will replace in the game. The new map takes over "
                        "its tileset and settings (goal, races, opponent); you can change the settings in the "
                        "Scenario menu."),
    "dialog.new.open": ("Otwórz z pliku…", "Open from file…"),
    "start.game": ("Edytor potrzebuje Twojej kopii gry Warcraft: Orcs & Humans. Bierze z niej mapy, kafelki "
                   "i obrazki jednostek.\n\nW następnym oknie wskaż katalog, w którym gra jest zainstalowana "
                   "(ten z plikiem WAR.EXE). Edytor go zapamięta.",
                   "The editor needs your copy of Warcraft: Orcs & Humans. It takes the maps, tiles and unit "
                   "pictures from it.\n\nIn the next window, choose the folder where the game is installed "
                   "(the one with WAR.EXE). The editor will remember it."),
    "play.note": ("Uruchomi się DOSBox z grą. Nie dotykaj wtedy klawiatury ani myszy: edytor sam przejdzie przez "
                  "menu gry i włączy Twoją mapę. Trwa to do minuty.",
                  "DOSBox will start with the game. Do not touch the keyboard or the mouse then: the editor goes "
                  "through the game's menus by itself and starts your map. It takes up to a minute."),
    "note.hide": ("Nie pokazuj więcej tej informacji", "Do not show this again"),
    "dialog.new.from_original": ("Zacznij od oryginalnej mapy tego slotu (odznacz, żeby zacząć od pustej)",
                                 "Start from this slot's original map (untick to start from an empty one)"),
    "dialog.slot.title": ("Zmień slot", "Change slot"),
    "dialog.slot.hint": ("Do wyboru są sloty z tej samej kampanii z tym samym zestawem kafelków. "
                         "Zmiana slotu wczytuje jego warunek zwycięstwa i trasy AI.",
                         "Choose a slot in the same campaign with the same tileset. "
                         "Changing slots loads the new slot’s win condition and AI routes."),
    "dialog.restore.title": ("Przywróć slot", "Restore slot"),
    "dialog.restore.hint": ("Wybierz zmieniony slot, w którym ma wrócić oryginalna misja.",
                            "Choose a modified slot to put the original mission back into."),
    "dialog.restore.none": ("Żaden slot nie jest zmieniony.", "No slot is modified."),
    "dialog.settings.title": ("Ustawienia scenariusza", "Scenario settings"),
    "settings.general": ("Ogólne", "General"),
    "settings.sides": ("Strony", "Sides"),
    "settings.upgrades": ("Ulepszenia", "Upgrades"),
    "settings.campaign": ("Kampania", "Campaign"),
    "settings.player_race": ("Rasa gracza", "Player race"),
    "settings.enemy_race": ("Rasa przeciwników", "Opponents’ race"),
    "settings.owner": ("Gracz {n}", "Player {n}"),
    "settings.computer": ("Komputer", "Computer"),
    "settings.no_ai": ("Bez strategicznej SI", "No strategic AI"),
    "settings.controller_note": ("Bez strategicznej SI gracz nie prowadzi gospodarki ani nie wysyła oddziałów "
                                 "do ataku. Jego żołnierze walczą z pobliskimi wrogami, a budynki liczą się "
                                 "przy sprawdzaniu zwycięstwa.",
                                 "An owner with no strategic AI runs no economy and sends no attacks. Its soldiers "
                                 "still fight nearby enemies and its buildings count for victory."),
    "settings.ai": ("Komputerowy przeciwnik", "Computer opponent"),
    "ai.none": ("Jak w slocie", "Slot's own"),
    "ai.easy": ("Łatwy", "Easy"),
    "ai.normal": ("Normalny", "Normal"),
    "ai.hard": ("Trudny", "Hard"),
    "settings.ai_note": ("Poziom określa, jak często budynki przeciwnika zaczynają szkolić jednostki "
                         "i jak duże oddziały wyruszają na trasy ataku.",
                         "The preset sets how often enemy buildings start training units and how many troops "
                         "gather before leaving on an attack route."),
    "settings.tier.0": ("Podstawowe", "Base"),
    "settings.tier.1": ("I", "I"),
    "settings.tier.2": ("II", "II"),
    "upgrade.0": ("Siła strzał / włóczni", "Arrow / spear strength"),
    "upgrade.1": ("Siła mieczy / toporów", "Sword / axe strength"),
    "upgrade.2": ("Szybsze konie / wilki", "Faster horses / wolves"),
    "upgrade.3": ("Przywołanie skorpionów / pająków", "Summon scorpions / spiders"),
    "upgrade.4": ("Ognisty deszcz / trująca chmura", "Rain of Fire / Cloud of Poison"),
    "upgrade.5": ("Przywołanie żywiołaka wody / demona", "Summon water elemental / daemon"),
    "upgrade.6": ("Leczenie / wskrzeszanie zmarłych", "Healing / Raise Dead"),
    "upgrade.7": ("Dalekowidzenie / mroczny wzrok", "Far Seeing / Dark Vision"),
    "upgrade.8": ("Niewidzialność / przeklęta zbroja", "Invisibility / Unholy Armour"),
    "upgrade.9": ("Wytrzymałość tarcz", "Shield strength"),
    "settings.spell_note": ("Jednostki sterowane przez komputer korzystają z zaklęć gracza 1.",
                            "Computer casters use player 1’s spells."),
    "settings.after": ("Po zwycięstwie", "After victory"),
    "settings.end": ("Koniec kampanii", "End of campaign"),
    "settings.music": ("Muzyka na mapie", "Map music"),
    "music.2": ("Ludzie I", "Human I"),
    "music.3": ("Ludzie II", "Human II"),
    "music.4": ("Ludzie III", "Human III"),
    "music.5": ("Orkowie I", "Orc I"),
    "music.6": ("Orkowie II", "Orc II"),
    "music.7": ("Orkowie III", "Orc III"),
    "settings.briefing_note": ("Gra wybiera odprawę według rasy gracza kończącego misję "
                               "i numeru misji docelowej.",
                               "The next briefing uses the current player’s race and the destination mission number."),
    "err.upgrade_rows": ("Ulepszenia muszą mieć 10 wierszy.", "Upgrades must have 10 rows."),
    "err.next_slot": ("Następny slot musi być liczbą całkowitą od 117 do 140 lub 0 (koniec kampanii).",
                      "The next slot must be a whole number from 117 to 140, or 0 to end the campaign."),
    "settings.gold": ("Złoto", "Gold"),
    "settings.lumber": ("Drewno", "Lumber"),
    "settings.allowed": ("Co gracz może szkolić, budować i rzucać", "What the player may train, build and cast"),
    "settings.objectives": ("Cele misji — najwyżej {limit} znaków; w oryginałach do 11 znaków w wierszu:",
                            "Mission objectives — at most {limit} characters; the originals use up to 11 per line:"),
    "settings.briefing": ("Odprawa — najwyżej {limit} znaków; polskie litery gra pokaże bez ogonków:",
                          "Briefing — at most {limit} characters; accented letters lose their marks in the game:"),
    "settings.camera": ("Początkowa pozycja kamery (x, y):", "Starting camera position (x, y):"),
    "button.ok": ("OK", "OK"),
    "button.cancel": ("Anuluj", "Cancel"),
    "props.none": ("Kliknij jednostkę lub budynek na mapie. Przeciągnięcie przesuwa, Delete usuwa.",
                   "Click a unit or building on the map. Dragging moves it, Delete removes it."),
    "props.owner": ("Właściciel:", "Owner:"),
    "props.gold": ("Złoto w kopalni:", "Gold in the mine:"),
    "props.delete": ("Usuń", "Delete"),
    "install.confirm": ("Zainstalować scenariusz w slocie „{slot}”? Oryginalna misja w tym slocie zostanie zastąpiona.",
                        "Install the scenario into slot “{slot}”? The original mission in that slot will be replaced."),
    "install.first_backup": ("To pierwsza instalacja: obecny plik gry zostanie uznany za oryginał "
                             "i skopiowany do:\n{path}\nTej kopii edytor nigdy nie nadpisze.",
                             "This is the first install: the present game file will be taken as the original "
                             "and copied to:\n{path}\nThe editor will never overwrite that copy."),
    "install.warnings": ("Ostrzeżenia:", "Warnings:"),
    "install.more": ("… i jeszcze {n}.", "… and {n} more."),
    "install.done": ("Scenariusz jest zainstalowany w slocie „{slot}”. Uruchom grę i wybierz tę misję.",
                     "The scenario is installed in slot “{slot}”. Start the game and choose that mission."),
    "restore.slot.done": ("W slocie „{slot}” jest znów oryginalna misja.",
                          "Slot “{slot}” holds the original mission again."),
    "dialog.patches.title": ("Łatki gry", "Game patches"),
    "dialog.patches.hint": ("Łatki zmieniają kilka bajtów w WAR.EXE i działają w każdej grze uruchomionej z tego "
                            "katalogu, także w kampanii i w zapisanych grach. Oryginał zostaje obok jako "
                            "WAR.EXE.war1edit-orig; odznacz łatkę, by ją zdjąć.",
                            "The patches change a few bytes of WAR.EXE and work in every game started from this "
                            "folder, the campaign and saved games too. The original stays beside it as "
                            "WAR.EXE.war1edit-orig; untick a patch to take it off."),
    "file.type.save": ("Zapisy gry Warcrafta", "Warcraft saved games"),
    "dialog.save.title": ("Zapis gry „{name}” · {mission}", "Saved game “{name}” · {mission}"),
    "save.safe": ("Zmiany bezpieczne", "Safe changes"),
    "save.reveal": ("Odkryj całą mapę", "Reveal the whole map"),
    "save.objectives": ("Cele misji (najwyżej {limit} znaków, tyle co teraz):",
                        "Mission objectives (at most {limit} characters, as many as now):"),
    "save.col.unit": ("Jednostka", "Unit"),
    "save.col.owner": ("Właściciel", "Owner"),
    "save.col.cell": ("Pole", "Cell"),
    "save.col.hp": ("Życie", "HP"),
    "save.col.mana": ("Mana", "Mana"),
    "save.set": ("Ustaw wybranej jednostce", "Set for the chosen unit"),
    "save.careful": ("Do sprawdzenia w grze", "To be checked in the game"),
    "save.careful.note": ("Te zmiany dotykają kilku miejsc zapisu naraz. Działają na bezczynnych jednostkach "
                          "(także bohaterach i stworach) oraz gotowych budynkach bez zajęcia; jednostkę w ruchu "
                          "albo w walce najpierw zatrzymaj. Dodać można to, czego obrazek gra ma w tej misji dla "
                          "tego gracza, poza własnymi jednostkami i dwoma stworami, które sprowadza tylko czar. Po "
                          "zmianie wczytaj zapis w grze i sprawdź wynik.",
                          "These changes touch several places of the save at once. They work on idle units (heroes "
                          "and creatures too) and on finished buildings with no job; stop a unit that walks or "
                          "fights first. What can be added is what the game has a picture of in this mission for "
                          "that player, apart from custom units and the two creatures only a spell brings. After a "
                          "change, load the save in the game and check the result."),
    "save.cell": ("Pole", "Cell"),
    "save.cell.hint": ("kliknij pole na mapie", "click a cell on the map"),
    "save.cell_now": ("teraz: kafelek {tile}, {flag}", "now: tile {tile}, {flag}"),
    "save.move": ("Przenieś tutaj", "Move here"),
    "save.remove": ("Usuń", "Remove"),
    "save.stop": ("Zatrzymaj", "Stop"),
    "save.set_owner": ("Zmień właściciela", "Give to this owner"),
    "save.add": ("Dodaj na tym polu", "Add on this cell"),
    "save.tile": ("Kafelek:", "Tile:"),
    "save.set_cell": ("Zmień pole", "Change the cell"),
    "save.victory": ("Warunek zwycięstwa:", "Victory:"),
    "save.victory.same": ("bez zmian", "unchanged"),
    "save.done": ("Zapis gry zmieniony. Poprzednia wersja pliku została obok jako {backup}.",
                  "The saved game is changed. The file's previous version stays beside it as {backup}."),
    "err.save_format": ("To nie jest zapis gry dla jednego gracza z wersji 1.22h (oryginalnej albo z łatkami tego "
                        "edytora) albo plik jest uszkodzony.",
                        "This is not a single-player saved game of version 1.22h (stock or with this editor's "
                        "patches), or the file is damaged."),
    "err.save_pick": ("Najpierw wybierz jednostkę z listy albo kliknij ją na mapie.",
                      "First choose a unit in the list or click it on the map."),
    "err.save_unit": ("W tym miejscu zapisu nie ma jednostki w grze.", "There is no unit in play in that slot."),
    "err.save_building": ("Życie i manę można zmieniać tylko jednostkom, nie budynkom.",
                          "Hit points and mana can be changed for units only, not for buildings."),
    "err.save_hp": ("Życie tej jednostki może wynosić od 1 do {limit}.",
                    "This unit's hit points can be from 1 to {limit}."),
    "err.save_mana": ("Manę mają tylko czarodzieje; może wynosić od 0 do 255.",
                      "Only casters have mana; it can be from 0 to 255."),
    "err.save_text": ("Cele misji mogą mieć tu najwyżej {limit} znaków: tyle, ile ma obecny tekst.",
                      "The objectives can take at most {limit} characters here: as many as the present text."),
    "err.save_objectives": ("Nie można zapisać celów misji. {reason}", "Cannot save the objectives. {reason}"),
    "err.save_busy": ("Stan jednostki lub budynku albo powiązanie z innym obiektem uniemożliwia tę zmianę.",
                      "The state of this unit or building, or a link to another object, prevents this change."),
    "err.save_cell": ("To pole jest zajęte, nieprzejezdne albo poza mapą.",
                      "That cell is taken, impassable or off the map."),
    "err.save_kind": ("Gra nie obsługuje tego typu przy tej zmianie w tej misji.",
                      "The game does not support this type for this change in this mission."),
    "err.save_full": ("Ten zapis nie ma już wolnego miejsca na jednostkę.",
                      "This save has no free slot left for a unit."),
    "err.save_owner": ("Ta zmiana właściciela jest niedostępna w tej misji.",
                       "This ownership change is unavailable in this mission."),
    "err.save_hall": ("Ten gracz ma jeszcze inny ratusz lub zamek albo robotnika, który korzysta z jego położenia.",
                      "This owner has another hall or castle, or a worker depends on the hall site."),
    "err.save_gold": ("Tylko kopalni podaje się zapas złota, od 1 do 2147483647.",
                      "Only a mine takes a gold reserve, from 1 to 2147483647."),
    "err.save_cargo": ("Robotnik musi najpierw oddać ładunek.", "The worker must deliver its cargo first."),
    "err.save_job": ("Stan zadania tego budynku nie pozwala na tę zmianę.",
                     "The state of this building's job prevents this change."),
    "err.save_worker": ("Wyprowadzić można górnika z kopalni albo jedynego budowniczego z placu budowy gracza.",
                        "Release a miner from a mine or the sole builder from the player's construction site."),
    "err.save_terrain": ("Zmienić można tylko puste pole naturalnego terenu (bez jednostki, budynku, drogi i muru), "
                         "na kafelek z tego zestawu.",
                         "Only an empty cell of natural ground (no unit, building, road or wall) can be changed, to "
                         "a tile of this tileset."),
    "err.save_odd": ("Zapis ma w tym miejscu niespójne dane, więc edytor tej zmiany nie zrobi.",
                     "The save's data do not agree with one another there, so the editor will not make this change."),
    "err.save_victory": ("Ta gra ma warunek zwycięstwa innego rodzaju (gra dowolna), którego edytor nie zmienia.",
                         "This game has a victory rule of another kind (a custom game), which the editor does not "
                         "change."),
    "err.save_changed": ("Plik {path} zmienił się, odkąd został otwarty: gra zapisała w nim nowszy stan. Nic nie "
                         "zostało zapisane; otwórz go jeszcze raz.",
                         "The file {path} has changed since it was opened: the game saved a newer state into it. "
                         "Nothing was written; open it again."),
    "err.save_value": ("Ta wartość jest poza zakresem.", "That value is out of range."),
    "patch.pictures": ("Wszystkie jednostki widoczne w każdej misji", "Every unit visible in every mission"),
    "patch.pictures.about": ("Stwory z lochów, postacie i stolice mają obrazki u każdego gracza i w każdej misji. "
                             "Oryginalne misje wyglądają jak dotąd; jednostki obcej rasy dostają kolor swojej "
                             "strony (u gracza-człowieka jego orkowie są niebiescy, a ludzie wroga czerwoni). "
                             "Gra zajmuje ok. 0,8 MB pamięci więcej. Żywiołak ognia i demon mają poza lochami "
                             "trochę inne kolory, zamki na bagnach i w lochach też.",
                             "Dungeon creatures, characters and capitals have pictures for every player in every "
                             "mission. The original missions look as before; units of the other race get their "
                             "side's colour (a human player's orcs are blue, the enemy's humans red). The game "
                             "takes about 0.8 MB more memory. Outside dungeons the fire elemental and the daemon "
                             "are coloured a little differently, and so are the castles in swamps and dungeons."),
    "patch.medivh": ("Przyciski rozkazów dla Medivha", "Command buttons for Medivh"),
    "patch.medivh.about": ("Medivh gracza zaznaczony osobno dostaje przyciski ruchu, stopu i ataku kulą ognia oraz "
                           "dwa czary Medivha komputera: przyzwanie pająków (60 many za każdego, do czterech naraz) "
                           "i demona (255, czyli pełny pasek). Nie trzeba ich wynajdywać. Widać też jego pasek "
                           "many: na starcie ma 85, a każdy strzał kosztuje 5, jak u innych czarodziejów. Chmurę "
                           "trucizny ma, gdy gracz zna ten czar. W oryginale Medivh nie ma żadnego przycisku "
                           "i wykonuje tylko rozkazy wydane grupie, w której jest jednostka z przyciskami. Ranny "
                           "zostaje bez przycisków, a Griselda i Garona z samym ruchem i stopem: gra nie ma dla "
                           "nich ataku.",
                           "A Medivh of the player's, selected alone, gets the buttons Move, Stop and Attack (a "
                           "fireball) and the two spells of the computer's Medivh: Summon Spiders (60 mana for "
                           "each spider, up to four at a time) and Summon Daemon (255, a full bar). They need no "
                           "research. His magic bar shows too: he starts with 85, and every shot costs 5, as with "
                           "other casters. He has Cloud of Poison when the player knows that spell. The original "
                           "gives him no buttons, and he only follows orders given to a group with a unit that has "
                           "buttons. The wounded soldier stays without buttons, and Griselda and Garona with Move "
                           "and Stop alone: the game has no attack for them."),
    "patch.heroes": ("Lothar i Garona komputera mogą zginąć", "The computer's Lothar and Garona may die"),
    "patch.heroes.about": ("W oryginale śmierć Lothara albo Garony oznacza porażkę gracza, także gdy bohater należał "
                           "do gracza komputerowego. Z łatką tak kończy się tylko śmierć bohatera gracza albo "
                           "neutralnego (jeńca); bohater komputera ginie jak zwykła jednostka.",
                           "In the original the death of Lothar or Garona is the player's defeat, even when the "
                           "hero belonged to a computer player. With the patch only the death of the player's own "
                           "hero or a neutral one (a captive) ends the game; a computer's hero dies like any unit."),
    "patch.castle": ("Zamek odbudowuje się jako zamek", "A castle is rebuilt as a castle"),
    "patch.castle.about": ("W oryginale robotnik gracza, który stracił ratusz, może go odbudować w tym samym miejscu "
                           "(budowle zaawansowane → „rebuild the town hall”, gdy scenariusz zezwala na ratusz) "
                           "i zawsze stawia zwykły ratusz, także tam, gdzie stał Stormwind Keep albo Blackrock "
                           "Spire. Z łatką po zamku staje zamek rasy robotnika, za cenę i w czasie zamku "
                           "(oryginalnie 2500 złota i 2000 drewna; cenę zmienisz w statystykach jednostek). Dotyczy "
                           "zamku, który stał, gdy łatka była już włączona. Gracza z samymi robotnikami gra uznaje za "
                           "pokonanego dopiero poniżej 400 złota albo 400 drewna, choć zamek kosztuje więcej.",
                           "In the original a worker of a player who lost his hall can rebuild it on the same spot "
                           "(advanced structures → “rebuild the town hall”, when the scenario allows the Town "
                           "Hall), and always raises a plain Town Hall, even where a Stormwind Keep or a Blackrock "
                           "Spire stood. With the patch a castle of the worker's race follows a castle, at a "
                           "castle's price and time (2,500 gold and 2,000 lumber in the original; the unit "
                           "statistics change the price). It holds for a castle that stood while the patch was on. "
                           "A player with workers alone is still declared defeated only below 400 gold or 400 "
                           "lumber, though a castle costs more."),
    "patch.units": ("Do 712 jednostek", "Up to 712 units"),
    "patch.units.about": ("Gra mieści 712 jednostek, budynków i kopalń zamiast 200, razem z tymi, które powstaną "
                          "w trakcie gry. Na starcie mapa zmieści ich ok. 680 (opis poziomu ma najwyżej 3000 "
                          "bajtów). Gry zapisane bez łatki nie wczytają się z nią i odwrotnie. W grze sieciowej "
                          "łatkę muszą mieć obie strony (tego trybu nie sprawdzano).",
                          "The game holds 712 units, buildings and mines instead of 200, counting those made "
                          "during play. A map can start with about 680 of them (a level description takes at most "
                          "3000 bytes). Games saved without the patch do not load with it, and the other way "
                          "round. In a network game both sides need the patch (that mode was not tested)."),
    "patches.units_off": ("Bez łatki gra wczyta tylko pierwsze {limit} jednostek i budynków, a te misje mają ich "
                          "więcej: {slots}. Reszta po cichu zniknie z gry. Zdjąć łatkę mimo to?",
                          "Without the patch the game loads only the first {limit} units and buildings, and these "
                          "missions have more: {slots}. The rest will silently be missing. Take the patch off "
                          "all the same?"),
    "patch.level": ("Większe poziomy (wymaga 712 jednostek)", "Bigger levels (needs 712 units)"),
    "patch.level.about": ("Opis poziomu może mieć 8192 bajty zamiast 3000, więc mapa zmieści na starcie wszystkie "
                          "712 obiektów, dużo dróg i murów. Zapis gry rośnie do ok. 120 KB; gry zapisane z samą "
                          "łatką 712 jednostek nadal się wczytają, a nowe zapisy wymagają tej łatki.",
                          "A level description may take 8192 bytes instead of 3000, so a map can start with all "
                          "712 objects and plenty of roads and walls. Saved games grow to about 120 KB; games saved "
                          "with the 712 units patch alone still load, and new saves need this patch."),
    "patches.level_off": ("Bez łatki gra nie uruchomi misji z opisem dłuższym niż {limit} bajtów, a te misje go "
                          "mają: {slots}. Zdjąć łatkę mimo to?",
                          "Without the patch the game will not start a mission whose description is over {limit} "
                          "bytes, and these missions have one: {slots}. Take the patch off all the same?"),
    "patches.done": ("WAR.EXE zmieniony. Zmiana działa od następnego uruchomienia gry.",
                     "WAR.EXE changed. The change works from the next start of the game."),
    "restore.all.confirm": ("Przywrócić oryginalne pliki gry? Wszystkie zainstalowane scenariusze znikną z gry "
                            "(pliki scenariuszy zostają), łatki WAR.EXE i zmienione statystyki też.",
                            "Restore the original game files? Every installed scenario will be removed from "
                            "the game (scenario files stay), and so will the WAR.EXE patches and changed "
                            "statistics."),
    "restore.data_only": ("Przywrócono oryginalny DATA.WAR, ale nie WAR.EXE: {reason}",
                          "The original DATA.WAR is back, but not WAR.EXE: {reason}"),
    "restore.exe_only": ("Przywrócono oryginalny WAR.EXE. DATA.WAR nie ma kopii zapasowej ({path}), więc został "
                         "bez zmian.",
                         "The original WAR.EXE is back. DATA.WAR has no backup ({path}), so it was left as it is."),
    "restore.all.done": ("Gra jest znów oryginalna.", "The game is original again."),
    "restore.numbers": ("Statystyki jednostek zostały takie, jakie były: kopii WAR.EXE sprzed zmian już nie ma.",
                        "The unit statistics stayed as they were: the copy of WAR.EXE from before the changes is "
                        "gone."),
    "language.restart": ("Język zmieni się po ponownym uruchomieniu edytora.",
                         "The language will change after the editor is restarted."),
    "slot.changed": ("Scenariusz jest teraz przeznaczony dla slotu „{slot}” — obowiązuje cel tego slotu.",
                     "The scenario now targets slot “{slot}” — that slot's goal applies."),
    "text.objectives": ("Cele misji", "Mission objectives"),
    "text.briefing": ("Odprawa", "Briefing"),
    "err.text_char": ("{what}: w grze nie ma znaku „{char}”. Dostępne są tylko litery łacińskie "
                      "bez polskich znaków, cyfry i podstawowa interpunkcja.",
                      "{what}: the game has no character “{char}”. Only plain Latin letters, "
                      "digits and basic punctuation are available."),
    "err.text_long": ("{what}: tekst ma {length} znaków, a najdłuższy w oryginalnej grze ma {limit}.",
                      "{what}: the text has {length} characters; the longest one in the original game has {limit}."),
    "err.level_too_big": ("Opis poziomu zajmuje {size} bajtów. Gra wczytuje najwyżej {limit} bajtów. Łatka gry "
                          "„Większe poziomy” (Gra → Łatki gry…) podnosi limit do 8192.",
                          "The level description is {size} bytes. The game can load at most {limit} bytes. The "
                          "game patch “Bigger levels” (Game → Game patches…) raises the limit to 8192."),
    "err.too_many_units": ("Scenariusz zawiera łącznie {count} jednostek i budynków. Przed instalacją zmniejsz "
                           "ich liczbę do {limit}. Do limitu wliczają się też kopalnie. Łatka gry „Do 712 "
                           "jednostek” (Gra → Łatki gry…) podnosi limit do 712.",
                           "The scenario has {count} units and buildings. Reduce the total to {limit} or fewer "
                           "before installing. Mines also count. The game patch “Up to 712 units” (Game → Game "
                           "patches…) raises the limit to 712."),
    "err.bad_game_data": ("Nie udało się odczytać poziomów z {path}: {reason}. "
                          "Czy to pełna wersja Warcraft: Orcs & Humans?",
                          "Could not read the levels from {path}: {reason}. "
                          "Is this the full version of Warcraft: Orcs & Humans?"),
    "err.slot_mismatch": ("Ten scenariusz wymaga slotu z tej samej kampanii z tym samym zestawem kafelków.",
                          "This scenario needs a slot in the same campaign with the same tileset."),
    "err.bad_tile": ("Scenariusz używa kafelka nr {tile}, a zestaw kafelków tego slotu ma ich tylko {count}. "
                     "Plik scenariusza jest uszkodzony albo powstał dla innej gry.",
                     "The scenario uses tile no. {tile}, but this slot's tileset has only {count}. "
                     "The scenario file is damaged or was made for a different game."),
    "warn.unknown_unit": ("Jednostka nieznanego typu {type} na polu ({x}, {y}) — gra może jej nie obsłużyć.",
                          "A unit of unknown type {type} at ({x}, {y}) — the game may not handle it."),
    "warn.out_of_map": ("{name} na polu ({x}, {y}) wystaje poza mapę.",
                        "{name} at ({x}, {y}) sticks out of the map."),
    "warn.overlap": ("{name} na polu ({x}, {y}) nachodzi na inną jednostkę lub budynek.",
                     "{name} at ({x}, {y}) overlaps another unit or building."),
    "warn.on_blocked": ("{name} na polu ({x}, {y}) stoi na lesie, ścianie albo wodzie.",
                        "{name} at ({x}, {y}) stands on forest, wall or water."),
    "warn.no_player_units": ("Gracz nie ma żadnej jednostki ani budynku — misja skończyłaby się od razu.",
                             "The player has no unit or building — the mission would end at once."),
    "warn.unreachable_mine": ("Robotnicy gracza {player} nie mają dojścia do żadnej kopalni złota. "
                              "Jeden z nich stoi na polu ({x}, {y}).",
                              "None of player {player}'s workers can reach a gold mine. One is at ({x}, {y})."),
    "warn.unreachable_enemies": ("Jednostki gracza nie dojdą do wroga {name} na polu ({x}, {y}), a misję wygrywa "
                                 "się, niszcząc wszystkich wrogów. Uda się tylko, jeśli da się go zniszczyć z daleka.",
                                 "The player's units cannot walk to the enemy {name} at ({x}, {y}), and the mission "
                                 "is won by destroying every enemy. It works only if it can be destroyed from afar."),
    "warn.unreachable_exit": ("Żaden bohater gracza 0 nie może dojść do wyjścia.",
                              "None of player 0's heroes can reach an exit."),
    "err.changed_meanwhile": ("Plik gry zmienił się, gdy okno było otwarte (inne okno edytora?). Nic nie "
                              "zainstalowano; spróbuj jeszcze raz.",
                              "The game file changed while the window was open (another editor window?). Nothing "
                              "was installed; try again."),
    "err.no_data_war": ("W katalogu {dir} nie ma pliku DATA.WAR.",
                        "No DATA.WAR file was found in {dir}."),
    "err.many_data_war": ("W katalogu {dir} jest kilka plików DATA.WAR: {paths}. "
                          "Wskaż katalog z jedną kopią gry.",
                          "Several DATA.WAR files were found in {dir}: {paths}. "
                          "Choose a folder that holds a single copy of the game."),
    "err.not_archive": ("{path} nie jest poprawnym archiwum gry: {reason}",
                        "{path} is not a valid game archive: {reason}"),
    "err.no_war_exe": ("W katalogu {dir} nie ma pliku WAR.EXE.", "No WAR.EXE file was found in {dir}."),
    "dialog.stats.title": ("Statystyki jednostek", "Unit statistics"),
    "stats.note": ("Te liczby gra trzyma w swoim programie (WAR.EXE), więc obowiązują w każdej misji, także "
                   "w oryginalnej kampanii, i u wszystkich graczy. Budynki i jednostki z zapisanej gry zachowują "
                   "życie, które miały. W grze sieciowej obie strony muszą mieć takie same liczby. Zmieniona "
                   "wartość ma w nawiasie tę sprzed zmian; puste pole znaczy, że w tym wierszu takiej liczby nie ma.",
                   "The game keeps these numbers in its program (WAR.EXE), so they hold in every mission, the "
                   "original campaign included, and for every player. Buildings and units of a saved game keep "
                   "the hit points they had. In a network game both sides need the same numbers. A changed value "
                   "has the one from before the changes in brackets; an empty cell means the row has no such number."),
    "stats.tab.units": ("Jednostki", "Units"),
    "stats.tab.buildings": ("Budynki", "Buildings"),
    "stats.tab.spells": ("Czary", "Spells"),
    "stats.tab.research": ("Badania", "Research"),
    "stats.tab.upgrades": ("Broń i tarcze", "Weapons and shields"),
    "stats.name.units": ("Jednostka", "Unit"),
    "stats.name.buildings": ("Budynek", "Building"),
    "stats.name.spells": ("Czar", "Spell"),
    "stats.name.research": ("Badanie", "Research"),
    "stats.name.upgrades": ("Poziom ulepszenia", "Level of the upgrade"),
    "stats.about.units": ("Trafienie zabiera obrażenia (plus premia za miecze albo topory, której nie mają łucznik "
                          "i włócznik) pomniejszone o pancerz celu (plus premia za tarcze), nie mniej niż zero, a do "
                          "tego obrażenia przebijające (plus premia za strzały albo włócznie u łucznika i włócznika); "
                          "najwięcej 255. Strzał katapulty którejkolwiek rasy liczy się od liczby z wiersza "
                          "katapulty ludzi. Zanik: co ile taktów przyzwany stwór traci siły, 0 wyłącza. Widzenie: "
                          "szerokość i wysokość pola, które jednostka odkrywa, gdy stoi (rogi są ścięte); gra ma "
                          "tylko 5, 6, 7, 8, 9 i 11, a w marszu każda jednostka odkrywa pas szeroki na 5 pól. Krok: "
                          "ile taktów trwa przejście jednego pola, więc mniej znaczy szybciej; jeźdźcom szybsze "
                          "wierzchowce odejmują od niego 5 i 10, a robotnik z ładunkiem ma o 8 więcej. Krok jest "
                          "zapisany w DATA.WAR; własna jednostka chodzi tak jak jej wzór.",
                          "A hit takes the damage (plus the bonus of swords or axes, which the archer and the "
                          "spearman do not get) less the target's armour (plus the bonus of shields), no less than "
                          "nothing, and on top of it the piercing damage (plus the bonus of arrows or spears for "
                          "the archer and the spearman); 255 at most. A catapult's shot, of either race, is "
                          "counted from the number in the human catapult's row. Decay: every how many ticks a "
                          "summoned creature weakens, 0 for never. Sight: the width and height of what a unit "
                          "uncovers while it stands (the corners are cut); the game has only 5, 6, 7, 8, 9 and 11, "
                          "and on the march every unit uncovers a path 5 cells wide. Pace: how many ticks one cell "
                          "of walking takes, so less is faster; faster mounts take 5 and 10 off a rider's, and a "
                          "worker with a load has 8 more. The pace is kept in DATA.WAR; a custom unit walks as the "
                          "unit it is made from."),
    "stats.about.buildings": ("Droga i mur mają tylko cenę, za jedno pole.",
                              "A road and a wall have a price only, for one cell."),
    "stats.about.spells": ("Zasięg w polach mają leczenie, niewidzialność, wskrzeszanie, zbroja, deszcz ognia "
                           "i chmura trucizny; dalekowidzenie sięga wszędzie. Mana to koszt rzucenia, od 0 do 127; "
                           "żywiołak wody i demon mogą kosztować do 255. Przyzwanie kosztuje za każdego stwora (gra "
                           "przyzywa do czterech naraz, póki starcza many), wskrzeszanie za każdy podniesiony "
                           "szkielet, a leczenie za każdy punkt życia: tu gra umie liczyć tylko po 1, 3 albo 7 many. "
                           "Komputer rzuca niewidzialność, zbroję, wskrzeszanie i chmurę przy tym samym koszcie, "
                           "a Medivh przyzywa pająki, gdy tylko go na nie stać. Z innymi przyzwaniami komputer "
                           "czeka jak w oryginale na 255 many, a deszcz ognia zaczyna przy 150.",
                           "Healing, invisibility, raise dead, unholy armor, rain of fire and cloud of poison have "
                           "a range, in cells; far seeing reaches anywhere. Mana is what a cast costs, 0 to 127; "
                           "the water elemental and the daemon may cost up to 255. A summons costs for each "
                           "creature (the game summons up to four at once while the mana lasts), raise dead for "
                           "each skeleton raised, and healing for each hit point: there the game can only count "
                           "1, 3 or 7 mana. The computer casts invisibility, armour, raising and the cloud at the "
                           "same cost, and Medivh summons spiders as soon as he can pay for them. With the other "
                           "summons the computer waits for 255 mana as in the original game, and it starts a rain "
                           "of fire at 150."),
    "stats.about.research": ("Czas jest wspólny dla obu poziomów badania. Cena badań broni, tarcz i wierzchowców "
                             "jest w zakładce „Broń i tarcze”.",
                             "Both levels of a research take the same time. The price of weapon, shield and mount "
                             "researches is in the tab “Weapons and shields”."),
    "stats.about.upgrades": ("Premia jest łączna: to, co jednostka ma na danym poziomie, a nie przyrost. Premia broni "
                             "jest wspólna dla mieczy, toporów, strzał i włóczni. Cena dotyczy pierwszego i drugiego "
                             "zakupu każdego z badań: strzał, mieczy, wierzchowców i tarcz.",
                             "The bonus is the total a unit has at that level, not the step. The weapon bonus is "
                             "shared by swords, axes, arrows and spears. The price is that of the first and of the "
                             "second purchase of each such research: arrows, swords, mounts and shields."),
    "stats.hp": ("Życie", "Hit points"),
    "stats.armor": ("Pancerz", "Armour"),
    "stats.damage": ("Obrażenia", "Damage"),
    "stats.piercing": ("Przebijające", "Piercing"),
    "stats.range": ("Zasięg", "Range"),
    "stats.time": ("Czas", "Time"),
    "stats.gold": ("Złoto", "Gold"),
    "stats.lumber": ("Drewno", "Lumber"),
    "stats.decay": ("Zanik", "Decay"),
    "stats.sight": ("Widzenie", "Sight"),
    "stats.walk": ("Krok", "Pace"),
    "stats.reach": ("Zasięg", "Range"),
    "stats.mana": ("Mana", "Mana"),
    "stats.research": ("Czas", "Time"),
    "stats.spell_gold": ("Złoto", "Gold"),
    "stats.weapon": ("Premia broni", "Weapon bonus"),
    "stats.shield": ("Premia tarczy", "Shield bonus"),
    "stats.step_gold": ("Cena", "Price"),
    "stats.set": ("Zmień", "Set"),
    "stats.originals": ("Oryginalne wartości", "Original values"),
    "stats.done": ("Statystyki zapisane w grze.", "The statistics are written into the game."),
    "dialog.custom.title": ("Własne jednostki", "Custom units"),
    "custom.note": ("Gra ma typy jednostek, których nie używa żadna misja. Dwa z nich mogą tu dostać wygląd, animacje "
                    "i atak wybranej jednostki oraz własną nazwę. Życie, pancerz, obrażenia, zasięg i widzenie "
                    "zaczynają od liczb wzoru; zmienisz je w Statystykach jednostek. Taką jednostkę stawia się na "
                    "mapie jak każdą inną, dowolnemu graczowi. Definicja siedzi w plikach gry (WAR.EXE i DATA.WAR), "
                    "a nie w scenariuszu, więc obowiązuje w każdej misji, i włącza łatkę „Wszystkie jednostki "
                    "widoczne w każdej misji”. Jednostki nie szkoli się w budynkach i komputer jej nie produkuje.\n"
                    "Obrazek może być własny: zapisz arkusz (PNG ze wszystkimi klatkami, po pięć w rzędzie), "
                    "przemaluj go i wczytaj. Arkusz ma paletę gry i program, który ją zachowuje, zachowa kolory "
                    "co do jednego; z innego obrazka edytor bierze najbliższe kolory, a przezroczyste piksele "
                    "zostają puste. Odcienie czerwieni i błękitu drużyny gra zamienia miejscami u drugiej strony.",
                    "The game has unit types no mission uses. Two of them can get here the look, the animations "
                    "and the attack of a unit you choose, and a name of their own. Hit points, armour, damage, "
                    "range and sight start as that unit's; Unit statistics change them. Such a unit is placed on "
                    "the map like any other, for any player. The definition lives in the game's files (WAR.EXE and "
                    "DATA.WAR), not in the scenario, so it holds in every mission, and it switches on the patch "
                    "“Every unit visible in every mission”. The unit is not trained in buildings, and the "
                    "computer does not produce it.\n"
                    "The picture can be its own: save the sheet (a PNG of every frame, five to a row), paint over "
                    "it and load it. The sheet has the game's palette, and a program that keeps it keeps every "
                    "colour exactly; of any other picture the editor takes the nearest colours, and see-through "
                    "pixels stay empty. The team's shades of red and blue change places for the other side."),
    "custom.unit": ("Jednostka {n} (typ {kind})", "Unit {n} (type {kind})"),
    "custom.name": ("Nazwa:", "Name:"),
    "custom.donor": ("Wygląda i walczy jak:", "Looks and fights like:"),
    "custom.picture": ("Obrazek:", "Picture:"),
    "custom.picture.donor": ("wzoru", "the donor's"),
    "custom.picture.own": ("własny", "its own"),
    "custom.sheet.save": ("Zapisz arkusz…", "Save the sheet…"),
    "custom.sheet.load": ("Wczytaj arkusz…", "Load a sheet…"),
    "custom.sheet.drop": ("Jak wzór", "As the donor"),
    "file.type.png": ("Obrazek PNG", "PNG picture"),
    "err.custom_sheet": ("Ten obrazek nie jest arkuszem tej jednostki: potrzebny jest obrazek {width}×{height} "
                         "pikseli, czyli {count} klatek po {frame_width}×{frame_height}, po pięć w rzędzie. Zapisz "
                         "arkusz wzoru i maluj po nim.",
                         "This picture is not a sheet of this unit: it takes a picture of {width}×{height} pixels, "
                         "which is {count} frames of {frame_width}×{frame_height}, five to a row. Save the donor's "
                         "sheet and paint over it."),
    "custom.out_of_step": ("Animacje własnych jednostek w DATA.WAR nie zgadzają się z WAR.EXE i nie udało się ich "
                           "poprawić: {reason}",
                           "The animations of the custom units in DATA.WAR do not match WAR.EXE and could not be "
                           "put right: {reason}"),
    "custom.done": ("Własne jednostki zapisane w grze.", "The custom units are written into the game."),
    "err.custom_name": ("Nazwa „{name}” nie pasuje: od 1 do {most} znaków, bez polskich liter i bez znaku @.",
                        "The name “{name}” does not fit: 1 to {most} characters, plain letters only, no @."),
    "err.custom_picture": ("Ten obrazek nie pasuje do wzoru jednostki: wzór ma {count} klatek na polu "
                           "{width}×{height} pikseli i własny obrazek musi mieć tyle samo.",
                           "This picture does not fit the unit it is made from: that one has {count} frames on a "
                           "canvas of {width}×{height} pixels, and a picture of its own must have as many."),
    "err.custom_donor": ("Własną jednostkę można zrobić tylko z jednostki z listy.",
                         "A custom unit can be made only from a unit of the list."),
    "err.stat_choice": ("Wartość {value} nie pasuje: gra ma tu tylko {values}.",
                        "The value {value} does not fit: the game has only {values} here."),
    "err.walk_value": ("Krok {value} nie pasuje do tej jednostki: jej chód mieści od {lo} do {hi} taktów na pole.",
                       "A pace of {value} does not fit this unit: its walk takes from {lo} to {hi} ticks a cell."),
    "err.walk_shared": ("Chodu jednostki typu {kind} nie da się tak zmienić: edytor nie zna jej programu chodzenia "
                        "albo dzieli go ona z jednostką, która ma dostać inny krok.",
                        "The walk of unit type {kind} cannot be changed like that: the editor does not know its "
                        "walking program, or it shares it with a unit that is to get another pace."),
    "err.rules_file": ("Zasady gry zapisane w tym pliku kampanii są uszkodzone albo pochodzą z nowszego edytora.",
                       "The rules of the game kept in this campaign file are damaged or come from a later editor."),
    "err.undo_left": ("Poprzedniej zmiany nie udało się cofnąć: plik sprzed niej leży jako {path}. Przywróć go "
                      "ręcznie pod właściwą nazwą (albo usuń, jeśli gra jest w porządku) i spróbuj ponownie.",
                      "An earlier change could not be taken back: the file from before it is kept as {path}. Put "
                      "it back by hand under its proper name (or remove it, if the game is all right) and try "
                      "again."),
    "err.stat_value": ("Wartość {value} nie pasuje: dozwolone są liczby od {lo} do {hi}, co {step}.",
                       "The value {value} does not fit: numbers from {lo} to {hi} in steps of {step} do."),
    "err.exe_changed": ("Program gry (WAR.EXE) zmienił się, gdy to okno było otwarte (inne okno edytora?). Nic nie "
                        "zapisano; otwórz to okno jeszcze raz.",
                        "The game's program (WAR.EXE) changed while this dialog was open (another window of the "
                        "editor?). Nothing was written; open the dialog again."),
    "err.unknown_exe": ("{path} to inna wersja gry niż ta z GOG (1.22h) albo plik już zmieniony innym narzędziem. "
                        "Łatki pasują tylko do tamtej wersji, więc plik został bez zmian.",
                        "{path} is another version of the game than the GOG one (1.22h), or a file already changed "
                        "by another tool. The patches fit that version only, so the file was left as it is."),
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
