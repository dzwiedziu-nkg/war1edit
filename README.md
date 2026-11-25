# war1edit

Edytor scenariuszy do **Warcraft: Orcs & Humans** (wersja DOS, np. z GOG).
*English version below.*

Edytor nie zawiera niczego z gry. Kafelki terenu, jednostki i palety czyta
z Twojej własnej kopii gry, a gotowy scenariusz instaluje w jednym z 24 slotów
kampanii — po zrobieniu kopii zapasowej pliku `DATA.WAR`.

## Uruchomienie

Potrzebny jest [uv](https://docs.astral.sh/uv/). Na Linuksie edytor używa systemowego Pythona (3.12 lub
nowszego, z pakietem `python3-tk`), bo tylko jego Tk rysuje wygładzone czcionki z polskimi znakami; tam, gdzie
systemowego Pythona nie ma (np. Windows), `uv` sam ściąga najnowszego. Jeśli katalog `.venv` powstał wcześniej
na innym Pythonie (brzydka, niewygładzona czcionka), usuń go i uruchom `uv sync` jeszcze raz.

```
uv sync
uv run war1edit
```

1. **Gra → Wskaż katalog gry…** — katalog, w którym leży `WAR.EXE` (plik
   `DATA.WAR` jest w podkatalogu `DATA`).
2. **Plik → Nowy scenariusz…** — wybierz slot kampanii. Zacznij od oryginalnej
   mapy slotu albo od pustej.
3. Narzędzia: **Teren** (woda, las, ląd, ciemniejsza i jaśniejsza trawa, ścieżki
   z rozwidleniami, mosty, zgliszcza; w lochach klepisko, skała, bruk i czerwony
   dywan — brzegi, przejścia, krawędzie lasu, zakręty ścieżek, ściany jaskiń i końce
   mostu dobierają się same), **Kafelki** (pojedyncze kafelki z palety), **Dekoracje**
   (wybrane kafelki-ozdoby: kamienie, krzaki, kratery, drogowskaz, skrzynie, meble),
   **Jednostki**, **Drogi**, **Mury**, **Przejezdność**, **Zaznacz**.
   Cofanie: Ctrl+Z, ponawianie: Ctrl+Y.
4. **Scenariusz → Ustawienia…** — złoto i drewno graczy, co gracz może
   szkolić, budować i rzucać, tekst celów, tekst odprawy, kamera.
5. **Plik → Zapisz** — scenariusz to plik `.w1s` (JSON), bez grafik z gry.
6. **Gra → Zainstaluj w slocie…** — przy pierwszej instalacji powstaje kopia
   `DATA.WAR.war1edit-orig`, której edytor już nigdy nie nadpisze. Potem
   uruchom grę i wybierz tę misję.
7. **Gra → Przywróć slot…** albo **Przywróć oryginalną grę…** cofa zmiany.
8. **Plik → Eksportuj do WarCraft II…** zapisuje scenariusz jako mapę `.pud`
   (64×64 albo dwa razy większą, 128×128) — patrz niżej.

## Co trzeba wiedzieć

- **Warunek zwycięstwa jest zaszyty w grze i zależy od slotu.** Scenariusz
  dziedziczy cel oryginalnej misji slotu (edytor go pokazuje). Większość
  slotów to „zniszcz wszystkich wrogów”.
- **Zachowanie przeciwnika też idzie za slotem.** Parametry AI i trasy ataków
  (współrzędne na mapie) są kopiowane z oryginalnej misji; edytor ich jeszcze
  nie zmienia.
- Teksty mogą zawierać tylko znaki ASCII (gra nie ma polskich liter) i nie
  mogą być dłuższe niż najdłuższe oryginalne: cele 39 znaków, odprawa 629.
- Lektor odprawy zostaje oryginalny.
- Budynek postawiony na lesie albo wodzie gra po cichu pomija — edytor przed
  instalacją ostrzega o takich przypadkach.
- Narzędzie Teren uczy się reguł z oryginalnych map Twojej gry (które kafelki
  tworzą brzeg, przejście trawy, krawędź lasu, zakręt ścieżki, most), więc działa
  w zestawach „las” i „bagno”. Najjaśniejsza trawa istnieje w grze tylko wewnątrz
  jaśniejszej, więc pędzel sam dokłada wokół niej pas jaśniejszej. Kolejny
  malowany rodzaj terenu wypiera poprzedni (woda trawę, trawa ścieżkę itd.).
- Trzy ścieżki łączą się kafelkiem rozwidlenia; skrzyżowania czterech gra nie ma,
  więc czwarta odnoga tylko dotyka pozostałych.
- **Lochy.** Nowy scenariusz w lochu to lita skała. „Klepisko” drąży w niej
  korytarze (zawsze na dwie kratki — węższych gra nie umie narysować), „skała” je
  zasypuje; strop ze stalaktytami, boki i skosy dobierają się same. Skała o grubości
  jednej kratki znika: cienkie ściany oryginalne mapy budują z kamiennych murów —
  te stawia się ręcznie z palety Kafelki i pędzel ich nie rusza. Bruk i dwa odcienie
  klepiska maluje się jak trawę; czerwony dywan leży tylko na bruku, więc pędzel sam
  dokłada pod nim bruk.
- **Zgliszcza** (las i bagno) to gotowe prostokąty 2×2, 2×3, 3×2, 3×3 i 4×4: jedno
  kliknięcie wskazuje lewy górny róg. Tych kafelków nie używa żadna oryginalna
  mapa, więc ich położenie w zestawie (tak jak lista dekoracji) jest wpisane w edytor.
- **Droga na ścieżce.** Gra sama zamienia pole ścieżki, na którym leży droga, na
  zwykły kafelek drogi (sprawdzone w grze), więc edytor pokazuje to tak samo.
  Kafelki „bruk na ścieżce” z zestawu „las” są ozdobne — dostępne z palety Kafelki.
- Scenariusz zaczęty **od pustej mapy** zawiera wyłącznie Twoje dane.
  Scenariusz zaczęty **od oryginalnej mapy** zawiera tę mapę i oryginalne
  teksty misji — to przeróbka cudzej pracy, więc do rozdawania innym lepiej
  zaczynać od pustej.

Szczegóły formatu danych: [`docs/format-notes.md`](docs/format-notes.md).

## Eksport do WarCraft II

**Plik → Eksportuj do WarCraft II…** zapisuje mapę `.pud`, którą otwiera edytor map
WarCraft II (Battle.net Edition). To przekład, nie kopia — gry się różnią:

- teren: woda, trawa, ciemniejsza trawa i las mają odpowiedniki; WarCraft II nie
  pozwala wodzie stykać się z trawą, więc brzegi dostają pas wybrzeża. Na mapie
  128×128 ten pas ma szerokość jednej kratki Warcrafta 1 i nic poza tym się nie
  przesuwa; na 64×64 zabiera więcej lądu;
- ścieżki stają się pasem gołej ziemi, mosty — brodem (mostów tam nie ma), drogi
  są pomijane, mury zostają murami;
- loch staje się „pustkowiem”: skała to góry, klepisko to goła ziemia, bruk i dywan
  to jaśniejsza i ciemniejsza „trawa”;
- jednostki i budynki dostają najbliższe odpowiedniki (jeździec na wilku → ogr,
  nekrolita → ogr-mag, wieża → wieża magów, pająki i skorpiony → szkielety).
  Budynki bywają tam większe (ratusz 4×4): na mapie 64×64 edytor odsuwa to, co się
  nie mieści, na 128×128 wszystko stoi na środku dawnego miejsca;
- gracz 0 jest człowiekiem przy komputerze, pozostali to komputer; złoto i drewno
  są przenoszone. Celów misji, zachowania przeciwnika i tekstów ten format nie ma.

Po zapisie edytor wypisuje, ile pól dróg i mostów oraz ile jednostek nie dało się
przenieść. Opis formatu i jego źródeł: [`docs/pud-notes.md`](docs/pud-notes.md).

## Testy

```
uv run pytest
```

Testy na prawdziwych danych szukają gry w `./game` albo pod ścieżką ze zmiennej
`WAR1EDIT_GAME` i są pomijane, gdy jej nie ma. Nigdy nie zapisują do tego
katalogu. Testy okna wymagają ekranu. Testy zapisu map WarCraft II porównują się
z mapami z Twojej kopii tej gry, jeśli zmienna `WAR1EDIT_WAR2_MAPS` wskazuje jej
katalog `Maps`.

## Paczka dla Windows

PyInstaller buduje paczkę tylko na systemie docelowym, więc to polecenie
trzeba uruchomić **na Windows** (sprawdzone na Windows 11 z Pythonem 3.15.1;
tam też przechodzą wszystkie testy):

```
uv sync
uv run pyinstaller --onefile --windowed --name war1edit --paths src src/war1edit/__main__.py
```

Wynik: `dist\war1edit.exe`. Paczka nie potrzebuje żadnych dodatkowych plików.

---

# war1edit (English)

A scenario editor for **Warcraft: Orcs & Humans** (the DOS version, e.g. from GOG).

The editor ships nothing from the game. It reads terrain tiles, units and
palettes from your own copy of the game, and installs a finished scenario into
one of the 24 campaign slots — after backing up the game's `DATA.WAR`.

## Running

You need [uv](https://docs.astral.sh/uv/). On Linux the editor runs on the system Python (3.12 or newer, with
the `python3-tk` package), because only its Tk draws smooth fonts with full Unicode; where there is no system
Python (e.g. Windows), `uv` fetches the newest one itself. If a `.venv` folder was created earlier on another
Python (ugly, jagged fonts), delete it and run `uv sync` again.

```
uv sync
uv run war1edit
```

1. **Game → Choose game folder…** — the folder holding `WAR.EXE` (`DATA.WAR`
   sits in its `DATA` subfolder).
2. **File → New scenario…** — choose a campaign slot. Start from the slot's
   original map or from an empty one.
3. Tools: **Terrain** (water, woods, land, darker and lighter grass, paths with
   junctions, bridges, ruins; in dungeons earthen floor, rock, paving and the red
   carpet — shores, borders, wood edges, path bends, cave walls and bridge ends take
   care of themselves), **Tiles** (single tiles from the palette), **Decorations**
   (chosen scenery tiles: stones, bushes, craters, the signpost, chests, furniture),
   **Units**, **Roads**, **Walls**, **Passability**, **Select**.
   Undo: Ctrl+Z, redo: Ctrl+Y.
4. **Scenario → Settings…** — each player's gold and lumber, what the player
   may train, build and cast, objectives text, briefing text, camera.
5. **File → Save** — a scenario is a `.w1s` file (JSON) with no game graphics in it.
6. **Game → Install into slot…** — the first install creates
   `DATA.WAR.war1edit-orig`, which the editor never overwrites. Then start the
   game and choose that mission.
7. **Game → Restore slot…** or **Restore original game…** undoes the changes.
8. **File → Export to WarCraft II…** saves the scenario as a `.pud` map (64×64, or
   twice the size, 128×128) — see below.

## Good to know

- **The win condition is built into the game and depends on the slot.** A
  scenario inherits the goal of the slot's original mission (the editor shows
  it). Most slots are "destroy every enemy".
- **Enemy behaviour follows the slot too.** AI parameters and attack routes
  (map coordinates) are copied from the original mission; the editor does not
  change them yet.
- Texts may contain ASCII characters only and may not be longer than the
  longest originals: objectives 39 characters, briefing 629.
- The briefing voice-over stays the original one.
- The game silently drops a building placed on forest or water — the editor
  warns about such cases before installing.
- The Terrain tool learns its rules from the original maps of your game (which
  tiles make a shore, a grass border, a wood edge, a path bend, a bridge), so it
  works in the forest and swamp tilesets. The lightest grass exists in the game only
  inside the lighter one, so the brush lays a band of lighter grass around it.
  Whatever is painted last pushes the earlier terrain back (water over grass, grass
  over a path, and so on).
- Three paths meet in a junction tile; the game has none for four, so the fourth
  arm merely touches the others.
- **Dungeons.** A new dungeon scenario is solid rock. "Earthen floor" digs
  corridors into it (always two cells wide — the game cannot draw narrower ones),
  "rock" fills them in; the ceiling with its stalactites, the sides and the slopes
  take care of themselves. Rock one cell thick gives way: the original maps build
  thin walls of stone, which you place by hand from the Tiles palette and the brush
  leaves alone. Paving and two shades of floor are painted like grass; the red
  carpet lies on paving only, so the brush lays the paving under it.
- **Ruins** (forest and swamp) are ready-made rectangles of 2×2, 2×3, 3×2, 3×3 and
  4×4: one click sets the top left corner. No original map uses these tiles, so
  their place in the tileset (like the list of decorations) is written into the editor.
- **A road on a path.** The game itself turns a path cell under a road into an
  ordinary road tile (checked in the game), so the editor shows the same. The
  "cobbles on a path" tiles of the forest tileset are scenery — use the Tiles palette.
- A scenario started **from an empty map** holds nothing but your own data.
  One started **from the original map** contains that map and the mission's
  original texts — a derivative of someone else's work, so start from an
  empty map for anything you mean to pass on.

Data format details (in Polish): [`docs/format-notes.md`](docs/format-notes.md).

## Export to WarCraft II

**File → Export to WarCraft II…** writes a `.pud` map that the WarCraft II map editor
(Battle.net Edition) opens. It is a translation, not a copy — the games differ:

- terrain: water, grass, darker grass and woods have counterparts; WarCraft II never
  lets water touch grass, so shores get a band of coast. On a 128×128 map that band
  is one Warcraft 1 cell wide and nothing else moves; on 64×64 it takes more land;
- paths become strips of bare earth, bridges become fords (there are no bridges
  there), roads are left out, walls stay walls;
- a dungeon becomes "wasteland": rock is mountains, earthen floor is bare earth,
  paving and carpet are the lighter and darker "grass";
- units and buildings get their nearest counterparts (wolf raider → ogre,
  necrolyte → ogre-mage, tower → mage tower, spiders and scorpions → skeletons).
  Buildings are often bigger there (a town hall is 4×4): on 64×64 the editor moves
  aside what does not fit, on 128×128 everything stands in the middle of its old site;
- player 0 is the person at the computer, the others are computer players; gold and
  lumber carry over. Mission goals, enemy behaviour and texts do not exist in this format.

After saving, the editor says how many road and bridge cells and how many units
could not be carried over. Format notes and sources: [`docs/pud-notes.md`](docs/pud-notes.md).

## Tests

```
uv run pytest
```

Tests on real data look for the game in `./game` or in the folder named by
`WAR1EDIT_GAME` and are skipped without it. They never write to that folder.
Window tests need a display. The tests of the WarCraft II map writer compare against
the maps of your own copy of that game when `WAR1EDIT_WAR2_MAPS` names its `Maps` folder.

## Windows package

PyInstaller only builds for the system it runs on, so run this **on Windows**
(verified on Windows 11 with Python 3.15.1, where the whole test suite passes too):

```
uv sync
uv run pyinstaller --onefile --windowed --name war1edit --paths src src/war1edit/__main__.py
```

Result: `dist\war1edit.exe`. The package needs no extra files.
