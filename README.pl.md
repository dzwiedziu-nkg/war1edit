# war1edit

[English](README.md) · **Polski**

[![Testy](https://github.com/dzwiedziu-nkg/war1edit/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/dzwiedziu-nkg/war1edit/actions/workflows/tests.yml)

Edytor scenariuszy do gry **Warcraft: Orcs & Humans** (1994, wersja DOS). Rysuje mapy grafiką
samej gry, instaluje scenariusz w miejscu jednej z 24 misji kampanii i potrafi wyeksportować go
jako mapę WarCraft II.

> **Potrzebna jest własna kopia gry.** war1edit nie zawiera żadnych danych gry. Kafelki terenu,
> obrazki jednostek i palety są czytane w trakcie działania z pliku `DATA.WAR` Twojej kopii (np.
> wydania GOG), a nic z gry nie trafia ani do tego repozytorium, ani do plików zapisywanych
> przez edytor.

![Edytor ze scenariuszem w lesie](screenshots/editor-terrain-pl.png)

## Co potrafi

- **Inteligentne malowanie terenu.** Maluje się wodę, las, ciemniejszą i jaśniejszą trawę,
  ścieżki, mosty i zgliszcza; brzegi, przejścia, krawędzie lasu, zakręty i rozwidlenia ścieżek
  oraz końce mostów dobierają się same. W lochach drąży się korytarze w litej skale i kładzie
  bruk oraz dywany. Reguły nie są wpisane w program: edytor uczy się ich z oryginalnych map
  Twojej kopii gry.
- **Pojedyncze kafelki i ozdoby.** Cały zestaw kafelków jako paleta oraz krótka lista dekoracji
  (kamienie, krzaki, kratery, drogowskaz, skrzynie, meble).
- **Jednostki, budynki, drogi i mury** dla gracza, trzech graczy komputerowych i strony
  neutralnej; kopalnie złota z ilością złota.
- **Ustawienia scenariusza.** Warunek zwycięstwa (ten ze slotu albo inny, który zna gra),
  początkowe złoto i drewno, to, co gracz może szkolić, budować i rzucać, tekst celów misji,
  tekst odprawy, początkowa pozycja kamery.
- **Trasy ataków przeciwnika**: gdzie zbiera oddziały i którędy maszeruje, z wagą każdej trasy.
- **Zagraj teraz** instaluje scenariusz i od razu przenosi grę w DOSBox-ie do jego misji.
- **Dla twórców map:** minimapa, klawisze 1–9 i 0 dla narzędzi, kopiowanie i wklejanie obszaru
  oraz odbicie całej mapy w poziomie albo w pionie.
- **Warstwa przejezdności** na rzadkie przypadki, gdy chcesz ręcznie ustawić, co gra uzna za
  zablokowane.
- **Instalacja i przywracanie.** Scenariusz zastępuje jedną misję kampanii. Przy pierwszej
  instalacji powstaje kopia zapasowa `DATA.WAR`, której edytor nigdy nie nadpisuje; w każdej
  chwili można z niej przywrócić jedną misję albo całą grę.
- **Zapisy gry.** **Gra → Edytuj zapis gry…** otwiera plik `SAVE?.SAV` gry i zmienia złoto i drewno
  gracza, życie i manę jednostek, tekst celów, odkrywa mapę, a z oznaczeniem „do sprawdzenia”
  także przenosi, usuwa, dodaje i przejmuje jednostki. Szczegóły niżej.
- **Statystyki jednostek.** **Gra → Statystyki jednostek…** zmienia liczby samej gry: życie, pancerz,
  obrażenia, zasięg, widzenie, krok, cenę i czas budowy każdej jednostki i budynku, zasięg i koszt
  many czarów, czas i cenę badań oraz to, ile daje każdy poziom broni i tarcz. Szczegóły niżej.
- **Własne jednostki.** **Gra → Własne jednostki…** robi z dwóch typów jednostek, których gra nie
  używa, jednostki Twojego pomysłu: wygląd i atak wybranej jednostki albo obrazek namalowany
  samodzielnie, własna nazwa i własne liczby.
- **Pakiety kampanii.** **Plik → Eksportuj kampanię…** zapisuje wszystkie zmienione misje zainstalowane
  w grze w jednym pliku `.w1c`, który można udostępnić, a razem z nimi, jeśli chcesz, zmienione
  statystyki i własne jednostki. **Gra → Zainstaluj kampanię…** wyświetla listę slotów, zaznacza
  zmienione misje i pokazuje ostrzeżenia. Po potwierdzeniu instaluje całą kampanię.
- **Eksport do WarCraft II** (`.pud`), w rozmiarze 64×64 albo przeskalowany do 128×128, także
  z bazami w dawnym rozmiarze; na wyeksportowanych mapach da się grać w samym WarCraft II.
- **Import z WarCraft II**: Plik → Importuj z WarCraft II… otwiera mapę `.pud` jako niezapisany scenariusz.
  Dla map leśnych i zimowych wybierz slot leśny, dla bagien — bagienny, a dla pustkowi — loch.
  Mapa 32×32 trafia na środek, 64×64 zachowuje rozmiar, a 96×96 i 128×128 są zmniejszane
  do 64×64. Import przenosi teren, mury, jednostki mające odpowiednik oraz początkowe złoto
  i drewno. W lochach woda zamienia się w nieprzechodnią skałę. Po imporcie edytor podaje
  liczbę pominiętych graczy i jednostek. Teksty celu misji i odprawy pozostają puste.
- Cofanie i ponawianie, powiększenie, interfejs polski i angielski, Linux i Windows.

## Zrzuty ekranu

Trzy pokazane tu scenariusze powstały od zera w edytorze i leżą w katalogu
[`examples/`](examples).

| | |
|---|---|
| ![Loch i paleta Dekoracje](screenshots/editor-dungeon-pl.png) | ![Jednostki](screenshots/editor-units-pl.png) |
| Loch wydrążony w skale, z brukiem, dywanem i ozdobami z palety Dekoracje | Jednostki i budynki w scenariuszu na bagnach |
| ![Ustawienia scenariusza](screenshots/editor-settings-pl.png) | ![Scenariusze w oryginalnej grze](screenshots/in-game.png) |
| Ustawienia scenariusza: zasoby, co gracz może budować, teksty | Te same scenariusze w oryginalnej grze (DOSBox) i odprawa z własnym tekstem |
| ![Trasy ataków przeciwnika](screenshots/editor-routes-pl.png) | ![Wybór warunku zwycięstwa](screenshots/editor-victory-pl.png) |
| Trasy ataków przeciwnika w oryginalnej misji, każda ze swoją wagą | Wybór warunku zwycięstwa |
| ![Zaimportowana mapa WarCraft II](screenshots/editor-import-pl.png) | ![Zwycięstwo od razu](screenshots/in-game-victory.png) |
| Mapa WarCraft II zaimportowana do slotu leśnego | Scenariusz z celem „zniszcz wszystkich wrogów” bez wrogów na mapie, uruchomiony przez Zagraj teraz |

### Eksport do WarCraft II

Po lewej: scenariusz tak, jak pokazuje go war1edit. Po prawej: wyeksportowana mapa otwarta
w edytorze map WarCraft II. Poniższe eksporty mają 128×128, więc jedna kratka Warcrafta 1 to
2×2 pola.

![Scenariusz leśny wyeksportowany do WarCraft II](screenshots/export-forest.png)
![Scenariusz bagienny wyeksportowany do WarCraft II](screenshots/export-swamp.png)
![Loch wyeksportowany do WarCraft II](screenshots/export-dungeon.png)

Ten sam scenariusz leśny wyeksportowany w rozmiarze 64×64. WarCraft II nie pozwala wodzie stykać
się z trawą, więc brzegi dostają pas wybrzeża; przy tym rozmiarze zabiera on sporą część wąskiej
rzeki:

![Scenariusz leśny wyeksportowany w rozmiarze 64x64](screenshots/export-64.png)

Na 128×128 także bazy oddalają się dwukrotnie. Polecenie z bazami w dawnym rozmiarze rysuje każdą
bazę razem, z jej murem i jednostkami w środku (ostatnia misja orków):

![Bazy w dawnym rozmiarze](screenshots/export-compact-bases.png)

Na wyeksportowanych mapach gra się w samym WarCraft II: ta sama misja uruchomiona jako własny
scenariusz i minutę później, gdy atakuje przeciwnik.

![Wyeksportowana mapa w WarCraft II](screenshots/warcraft2-game.png)

WarCraft II nie ma dróg, więc stają się gruzem po zburzonym murze, po którym jednostki chodzą.
Tak wygląda stolica wroga z ostatniej misji orków, w dawnym rozmiarze, w edytorze map WarCraft II:

![Drogi jako gruz po murze](screenshots/warcraft2-roads.png)

## Wymagania

- **Warcraft: Orcs & Humans w wersji DOS**, nabyty legalnie. Edytor powstawał i był sprawdzany
  na wydaniu GOG, uruchamianym w DOSBox-ie. Potrzebny jest katalog, w którym leży `WAR.EXE`
  (plik `DATA.WAR` jest w podkatalogu `DATA`).
- **Python 3.12 lub nowszy** z Tk oraz [uv](https://docs.astral.sh/uv/). Na Linuksie zainstaluj
  pakiet `python3-tk`; edytor używa tam systemowego Pythona, bo tylko jego Tk rysuje wygładzone
  czcionki z polskimi znakami. Na Windows `uv` sam ściąga Pythona.
- Tylko do **Zagraj teraz**: DOSBox — na Windows edytor bierze ten z katalogu gry (wydanie GOG); na
  Linuksie zainstaluj pakiet `dosbox`, a także `xdotool`, żeby edytor mógł przejść w grze do misji.
- Tylko do eksportu: WarCraft II (Battle.net Edition), jeśli chcesz otworzyć wynik.

## Pierwsze kroki

Po wypchnięciu tagu `v<wersja>` zgodnego z wersją w `pyproject.toml` GitHub automatycznie buduje
i publikuje pliki dla Windows i Linuksa x86_64. Pobierz plik dla swojego systemu z [wydań](../../releases).
Windows może zapytać przed uruchomieniem niepodpisanego pliku `.exe`. Na Linuksie nadaj pobranemu
plikowi prawo do uruchomienia poleceniem `chmod +x`. Aby uruchomić edytor ze źródeł:

```
uv sync
uv run war1edit
```

1. Przy pierwszym uruchomieniu edytor pyta o katalog gry: wskaż ten z plikiem `WAR.EXE`. Edytor go
   zapamięta; zmienisz go w **Gra → Wskaż katalog gry…**.
2. Potem przy każdym starcie pojawia się lista misji kampanii: wybierz tę, którą Twój scenariusz
   zastąpi. Zacznij od pustej mapy albo od oryginalnej mapy tej misji. Albo naciśnij **Otwórz
   z pliku…** i wybierz zapisany scenariusz, na przykład jeden z plików z `examples/`. Później to samo
   robią **Plik → Nowy scenariusz…** i **Plik → Otwórz…**.
3. Maluj narzędziami z paska: **Teren**, **Kafelki**, **Dekoracje**, **Jednostki**, **Drogi**,
   **Mury**, **Przejezdność**, **Trasy AI**, **Zaznacz**, **Obszar**. Klawisze **1–9** i **0** wybierają
   je w tej kolejności. Kliknij lub przeciągnij na minimapie, aby przewinąć widok. Prawy przycisk myszy
   wymazuje albo pobiera, zależnie od narzędzia — mówi o tym podpowiedź w panelu bocznym. Cofanie: Ctrl+Z,
   ponawianie: Ctrl+Y.
4. **Scenariusz → Ustawienia…** — warunek zwycięstwa, zasoby, dozwolone jednostki i budynki, teksty.
5. **Plik → Zapisz** — scenariusz to plik `.w1s` (JSON, bez grafik z gry).
6. **Gra → Zainstaluj w slocie…**, potem uruchom grę i zagraj tę misję. Albo **Zagraj teraz** na pasku
   narzędzi: edytor instaluje scenariusz, uruchamia grę w DOSBox-ie i sam przechodzi do tej misji, wpisując to,
   co wpisałby gracz (kod przeskoku poziomów gry); przez te pół minuty do minuty nie klikaj w inne okna.
   Jeśli w slocie jest zmieniona misja, której nie zainstalowało to okno, edytor najpierw zapyta; jeśli
   wpisywanie się przerwie, podpowie, co wpisać ręcznie.
7. **Gra → Przywróć slot…** albo **Przywróć oryginalną grę…** cofa zmiany.

Narzędziem **Obszar** (9) przeciągnij prostokąt lub kliknij jeden narożnik, przewiń mapę i kliknij
drugi z klawiszem **Shift**. Naciśnij **Ctrl+C**, aby skopiować zaznaczenie. Wskaż nowe lewe górne pole
i naciśnij **Ctrl+V**, aby zastąpić w tym miejscu teren, przejezdność, jednostki, drogi i mury.
O przynależności budynku do obszaru decyduje jego lewe górne pole. **Delete** czyści zaznaczony
obszar do zwykłego lądu. Aby uzyskać symetryczną mapę, skopiuj jedną połowę, odbij całą mapę
w menu **Scenariusz** (lewo–prawo lub góra–dół) i wklej skopiowaną połowę na jej dawne miejsce.
Odbicie obejmuje też punkty tras AI, również tych odziedziczonych ze slotu. Części mostów i mebli
w lochach zachowują kolejność. Brzegi, płycizny oraz krawędzie posadzek i ściany w lochach są
dopasowywane do nowego położenia. Mur w lochu zawsze pokazuje lico od południa, więc odbicie
góra–dół rysuje go o jeden rząd wyżej, a blokada przejścia przesuwa się razem z nim. Skrzynia,
półka albo regał stojące pod dalszą ścianą pokoju przechodzą pod ścianę, którą pokój ma po odbiciu
po dalszej stronie (o kilka pól w bok, jeśli na drodze są drzwi), więc zostają w pokoju; gdzie pokój
takiej ściany nie ma, mebel zostaje z tyłu swojego muru. Każde
wklejenie, wyczyszczenie lub odbicie można cofnąć jednym krokiem.

## Strony, ulepszenia i ustawienia kampanii

Otwórz **Scenariusz → Ustawienia…**, aby zmienić te ustawienia. Po wybraniu oryginalnych
wartości scenariusz znów dziedziczy je ze slotu.

- **Strony** pozwalają osobno wybrać rasę gracza i rasę przeciwników. Poziom trudności określa,
  jak często budynki przeciwnika szkolą posiłki i jak duże oddziały zbierają się do ataku.
  Gracz z opcją **Bez strategicznej SI** nie prowadzi gospodarki ani nie wysyła oddziałów do ataku.
  Jego żołnierze nadal walczą z pobliskimi wrogami, a zwycięstwo przez zniszczenie wszystkich
  przeciwników wymaga także zniszczenia jego budynków.
- **Ulepszenia** określają początkowy poziom wyposażenia i poznane zaklęcia każdego z pięciu
  graczy. Jednostki sterowane przez komputer korzystają z zaklęć gracza 1, nawet gdy należą
  do gracza 2 lub 3.
- **Kampania** pozwala wybrać jeden z sześciu utworów na mapę i wskazać, co nastąpi po zwycięstwie.
  Możesz przejść do dowolnej z 24 misji lub zakończyć kampanię. Gra wybiera odprawę według rasy
  gracza kończącego misję i numeru misji docelowej. Jeśli wygrasz ludźmi i przejdziesz do misji
  Orkowie 2, zobaczysz odprawę misji Ludzie 2, po której wczyta się mapa Orkowie 2.

## Edycja zapisu gry

**Gra → Edytuj zapis gry…** otwiera zapisaną grę dla jednego gracza (pliki to `SAVE1.SAV`
i kolejne w katalogu gry) z obrazkiem całej mapy i listą wszystkiego, co na niej
stoi. Kliknij mapę, żeby wybrać jednostkę albo pole. Przed zmianą pliku jego poprzednia wersja
trafia obok jako `SAVE?.SAV.war1edit-before`.

Zmiany bezpieczne, każda sprawdzona wczytaniem w grze:

- złoto i drewno gracza;
- życie jednostki, najwyżej tyle, ile ma jej typ, oraz mana czarodzieja;
- odkrycie całej mapy;
- tekst celów misji, nie dłuższy niż ten, który zastępuje.

Zmiany „do sprawdzenia w grze”. Dotykają kilku miejsc zapisu naraz. Działają na bezczynnych
jednostkach, także bohaterach i stworach, oraz na gotowych budynkach i kopalniach bez zajęcia. Po
zmianie wczytaj zapis i zobacz:

- przeniesienie jednostki albo budynku na wolny teren, albo usunięcie;
- dodanie jednostki, budynku albo kopalni złota dowolnemu graczowi: tego, czego obrazek gra ma
  w tej misji dla tego gracza, poza własnymi jednostkami i dwoma stworami, które sprowadza tylko
  czar (nowa kopalnia ma 10 000 złota i jest niczyja);
- oddanie jednostki albo budynku innemu właścicielowi;
- **Zatrzymaj** dla jednostki, która idzie, atakuje, czaruje albo rąbie drewno: potem da się ją
  zmieniać jak bezczynną;
- inny kafelek i przejezdność pustego pola naturalnego terenu;
- inny warunek zwycięstwa (edytor nie sprawdza, czy da się go spełnić).

Edytor odmawia tego, czego nie umie zrobić czysto: drugiego ratusza dla gracza, robotnika
w kopalni albo w budynku, budynku, który szkoli, bada albo płonie, jednostki, w którą coś jeszcze
celuje. Gra przy wczytaniu zapisu liczy jednostki, jedzenie i budynki od nowa, więc dodana farma
żywi, a dodane koszary szkolą. Każdy rodzaj zmiany wczytano w grze przy ustalaniu reguł (81
zmienionych zapisów w oryginalnym układzie; dwa w układach z łatkami tylko porównano jako pliki),
a zapis zmieniony przez edytor także: budynki dodane graczowi i przeciwnikowi, przeniesiona farma,
dodany rycerz; nowe koszary wyszkoliły piechura.

Otwierane są także gry zapisane z łatkami **Do 712 jednostek** i **Większe poziomy**: ich pliki są
dłuższe, z 712 miejscami na jednostki, i wracają na dysk w tej samej postaci. Nieobsługiwane:
gry sieciowe oraz wszystko, czego zapis nie przechowuje, na przykład rozmiar mapy i statystyki
jednostek. Życie jest ograniczone do wartości z gry, w której katalogu leży zapis (zob. **Statystyki
jednostek** niżej), a gdy jej WAR.EXE nie jest edytorowi znany, do oryginalnych.

## Statystyki jednostek

**Gra → Statystyki jednostek…** pokazuje liczby, które gra trzyma dla swoich jednostek, i pozwala je
zmienić:

- **Jednostki:** życie, pancerz, obrażenia, obrażenia przebijające, zasięg ataku (u strzelających
  i czarujących), widzenie, krok, czas szkolenia, złoto i drewno oraz tempo zaniku przyzwanego stwora.
- **Budynki:** życie, pancerz, widzenie, czas budowy, złoto i drewno; cena drogi i muru.
- **Czary:** zasięg czarów rzucanych w cel i koszt many każdego czaru.
- **Badania:** czas każdego badania i cena badań czarów.
- **Broń i tarcze:** ile daje każdy poziom ulepszenia oraz cena pierwszego i drugiego zakupu
  badania broni, tarcz albo wierzchowców.

Gra trzyma te liczby w swoim programie, `WAR.EXE` (tylko wersja z GOG), tam, gdzie zmieniał je też
edytor jednostek Blizzarda z 1995 roku; tylko krok jednostek siedzi w `DATA.WAR`, razem
z animacjami. Obowiązują więc w całej grze: w każdej misji, w oryginalnej kampanii, u każdego
gracza. Plik scenariusza ich nie przenosi. Plik kampanii może: **Plik → Eksportuj kampanię…** pyta,
czy zapisać w nim zmienione statystyki i własne jednostki, a **Gra → Zainstaluj kampanię…** ustawia
je wtedy w grze odbiorcy razem z misjami, w miejsce statystyk i własnych jednostek, które ta gra
miała. Zmieniona wartość ma
w nawiasie tę, którą gra miała, zanim edytor pierwszy raz ją zmienił; **Oryginalne wartości**
przywraca wszystkie, tak samo jak **Przywróć oryginalną grę…**. Plik z tamtej chwili zostaje obok
jako `WAR.EXE.war1edit-orig`. Pola pod tabelą mają liczby zaznaczonego wiersza; edytor bierze je,
gdy zaznaczysz inny wiersz, naciśniesz **Zmień** albo zatwierdzisz okno.

- Trafienie zabiera obrażenia (plus premia mieczy albo toporów, której nie mają łucznik i włócznik)
  pomniejszone o pancerz celu (plus premia tarczy), nie mniej niż zero, a do tego obrażenia
  przebijające (plus premia strzał albo włóczni u łucznika i włócznika); najwięcej 255. Część
  ciosów chybia. Strzał katapulty liczy się od liczby z wiersza katapulty ludzi, którakolwiek rasa
  strzela, więc tylko ten wiersz ma tę liczbę.
- Czas jest w krokach gry, od 1 do 254: szkolenie albo badanie ustawione na 255 nigdy się nie kończy.
- Widzenie to szerokość i wysokość pola, które jednostka albo budynek odkrywa wokół siebie, gdy
  stoi; rogi są ścięte, a brzeg odkryty w połowie. Gra ma sześć takich kształtów i żadnych innych:
  5, 6, 7, 8, 9 i 11 pól. W marszu każda jednostka odkrywa pas szeroki na 5 pól, jakiekolwiek ma
  widzenie; zmienione widzenie dociera do jednostki z zapisanej gry, gdy ta następnym razem stanie.
- Krok to liczba taktów gry na przejście jednego pola, więc mniej znaczy szybciej: piechur ma 48,
  rycerz 41, katapulta 89. Każdy chód ma swój najszybszy krok, 17 u większości i 26 u jeźdźców;
  edytor mówi o tym, gdy liczba jest za mała. Szybsze wierzchowce odejmują jeźdźcowi 5 i 10 taktów,
  a robotnik niosący złoto albo drewno ma o 8 więcej. Griselda i Garona mają wspólny chód. Własna
  jednostka chodzi tak jak jej wzór.
- Mana to koszt jednego rzucenia, od 0 do 127; żywiołak wody i demon mogą kosztować do 255.
  Przyzwanie kosztuje za każdego stwora, a gra przyzywa do czterech naraz, póki starcza many;
  skorpiony i pająki mają jeden wspólny koszt. Wskrzeszanie kosztuje za każdy podniesiony szkielet.
  Leczenie kosztuje za każdy punkt życia, a gra umie tu liczyć tylko po 1, 3 albo 7 many.
  Dalekowidzenie nie ma zasięgu do zmiany: sięga wszędzie. Komputer rzuca niewidzialność, zbroję,
  wskrzeszanie i chmurę trucizny przy tym samym koszcie, a Medivh przyzywa pająki, gdy tylko go na
  nie stać. Z innymi przyzwaniami komputer czeka jak w oryginalnej grze na 255 many, a deszcz ognia
  zaczyna przy 150.
- Zapisana gra zachowuje życie, które miały jej jednostki i budynki. Gdy maksimum jest teraz
  niższe, pasek wychodzi poza ramkę; notatki Blizzarda nazywają to wadą kosmetyczną.
- W grze sieciowej obaj gracze muszą mieć te same liczby; gra tego nie sprawdza.
- Poza oknem zostają: mana, z którą czarujący zaczyna, i tempo jej odrastania, wyżywienie z farmy,
  złoto i drewno z jednego kursu.
- Sprawdzone w grze przez edytor: zmieniona cena piechura na przycisku koszar, zmienione życie
  budynku, zmieniona cena zamku pokazana i pobrana. Zmieniony koszt każdego czaru: odmowa przy
  jednym punkcie many mniej i pobranie co do punktu, u gracza i u czarujących komputera; każde
  z sześciu widzeń policzone pole po polu, także u budynku i własnej jednostki; krok od 17 do 255
  zmierzony pole po polu, z oboma wierzchowcami i z ładunkiem, prosto i na ukos; gra zapisana
  w połowie kroku idąca dalej nowym krokiem. Zmienione obrażenia, pancerz, zasięg, czasy, cenę
  badania, premię broni i leczenie po 7 many widziano w grze przy rozpoznawaniu tabel.

## Własne jednostki

Gra ma typy jednostek, których nie używa żadna misja. Mają nazwę (wszystkie nazywają się Dragon),
przyciski i życie, ale nie mają obrazka. **Gra → Własne jednostki…** robi z dwóch z nich, typów 20
i 30, jednostki Twojego pomysłu:

- każda bierze wygląd, animacje, dźwięki i atak wybranej jednostki: miecz piechura, strzały
  łucznika, kule ognia czarnoksiężnika, ogra, szkielet, demona i tak dalej;
- każda może zamiast tego nosić obrazek namalowany przez Ciebie (niżej);
- każda ma własną nazwę, do dziesięciu liter bez polskich znaków;
- jej życie, pancerz, obrażenia, zasięg i widzenie zaczynają od liczb wzoru, a zmienia się je
  w **Statystykach jednostek**, gdzie własna jednostka ma swój wiersz;
- trafia na listę jednostek edytora i stawia się ją jak każdą inną, dowolnemu graczowi.

**Własny obrazek.** Obrazek jednostki to zestaw klatek: każda poza chodzenia, walki i umierania,
widziana z pięciu stron. **Zapisz arkusz…** zapisuje klatki, które jednostka pokazuje teraz, jako
jeden plik PNG, po pięć w rzędzie. Przemaluj je w dowolnym programie graficznym i wczytaj
z powrotem przez **Wczytaj arkusz…**; **Jak wzór** wraca do pożyczonego obrazka.

- Arkusz zostawia klatki na swoich miejscach: obrazek musi mieć ten sam rozmiar i tyle samo
  klatek, bo pokazują go animacje wzoru.
- Arkusz ma paletę gry, 256 kolorów, kolor 0 jest przezroczysty. Program, który zachowuje paletę,
  zachowa każdy kolor co do jednego. Z innego obrazka edytor bierze, piksel po pikselu, najbliższy
  z kolorów wyglądających tak samo w misjach leśnych, bagiennych i w lochach, u gracza ludzi
  i orków, a to, co jest więcej niż w połowie przezroczyste, zostawia puste.
- Kolory drużyny gra przemalowuje sama: osiem odcieni czerwieni i osiem błękitu z palety zamienia
  się miejscami u drugiej strony. Maluj nimi oznaczenia jednostki, tak jak ma je wzór, i nic poza tym.
- Portret w panelu zostaje portretem wzoru, tak samo jak to, co po jednostce zostaje, gdy zginie.
- Obrazek siedzi w `DATA.WAR`, za wpisami samej gry. Gra trzyma go w pamięci dwa razy, po razie
  dla każdej strony: dwa obrazki z każdą klatką zamalowaną po brzegi nie zmieściły się w grze,
  która dostała 4 MB, a zmieściły w tej z 5 i z 16 (`memsize` DOSBoxa; GOG ustawia 16).
- Sprawdzone w grze: dwa obrazki naraz, u gracza i u gracza komputerowego, w misji leśnej,
  bagiennej i w lochu: chodzenie, walka, śmierć, kolory drużyny po właściwej stronie; misje
  instalowane potem; zapis gry wczytany po zmianie obrazka i po jego usunięciu.

Tak jak statystyki, definicja siedzi w plikach gry (`WAR.EXE` i `DATA.WAR`), a nie
w scenariuszu. Obowiązuje w każdej misji, a scenariusz z taką jednostką wymaga gry, w której jest
ona zdefiniowana: gdzie indziej edytor ostrzega przed instalacją o nieznanej jednostce. Plik
kampanii może przynieść własne jednostki razem z misjami (patrz **Statystyki jednostek**). Własne
jednostki włączają łatkę **Wszystkie jednostki widoczne w każdej misji**, która zostaje, dopóki
któraś istnieje. **Przywróć oryginalną grę…** je usuwa.

- Własna jednostka ma ruch, stop i atak, rysowane ikonami orków, jakkolwiek wygląda, i głos
  stworów gry.
- Nie szkoli się jej w budynkach i nie potrzebuje jedzenia. Komputer jej nie produkuje; postawiona
  na mapie graczowi komputerowemu pilnuje i atakuje jak inne jego stwory.
- Bierze wygląd i zwykły atak, a nie to, co gra wiąże z numerem oryginału. Jednostka zrobiona
  z łucznika albo włócznika strzela, ale premię daje jej badanie mieczy, nie strzał. Zrobiona
  z czarodzieja miota kule ognia bez many i nie ma czarów. Zrobiona z przyzwanego stwora nie
  zanika. Zrobiona z Lothara nie jest bohaterem dla reguł misji, a zrobiona z żywiołaka ognia nie
  ma jego wybuchu płomieni.
- Zapis gry trzyma jednostkę po numerze typu. Wczytana w grze bez definicji jest niewidzialnym
  Dragonem, a po zmianie wyglądu jednostki stojąca może być rysowana źle, dopóki nie dostanie
  rozkazu ruchu: wygląd zmieniaj między grami, nie w środku jednej.
- Sprawdzone w grze: każdy z 21 wyglądów, u gracza i u gracza komputerowego, w misji ludzi
  i orków: chodzenie, walka z obrażeniami, jakie dają liczby, śmierć, zapis i wczytanie. Nie
  sprawdzano gry sieciowej.
- Trzeci nieużywany typ, 29, zostaje w spokoju: łatka **Przyciski rozkazów dla Medivha** pożycza
  jego przyciski.

## Co trzeba wiedzieć

- **Warunek zwycięstwa.** Domyślnie scenariusz zachowuje cel misji, którą zastępuje (edytor
  pokazuje go przy wyborze slotu). W **Scenariusz → Ustawienia…** można wybrać inny cel, który zna
  gra: zniszcz wszystkie jednostki i budynki graczy 1–3; zbuduj sześć farm i dwa inne budynki;
  doprowadź określoną liczbę bohaterów (Lothara albo Garonę gracza 0) do pól wyjścia, zaznaczonych
  narzędziem Przejezdność; albo dwa ostatnie naraz. Gra czyta to z danych poziomu, co pokazuje jej
  kod, a scenariusz „zniszcz wszystkich” w slocie pierwszej misji został w ten sposób wygrany
  w grze. Dwie zasady zostają w grze niezależnie od wyboru: śmierć Lothara albo Garony to porażka,
  a w slocie Orkowie 6 także utrata wieży ludzi. Tekst celów napisz zgodnie z wyborem.
  Pierwsza zasada działa nawet wtedy, gdy Lothar albo Garona należy do gracza komputerowego: zabij
  go, a przegrasz. Łatka gry **Lothar i Garona komputera mogą zginąć** (Gra → Łatki gry…) zostawia
  tę zasadę tylko dla bohatera gracza i neutralnego jeńca; bez niej edytor ostrzega przed
  instalacją scenariusza, w którym Lothara albo Garonę ma gracz komputerowy.
  Jeśli zachowasz cel misji Ludzie 4 lub Orkowie 8, edytor sprawdzi też bohaterów i pola wyjścia.
- **Trasy AI.** Kod gry potwierdza, że w pierwszym punkcie przeciwnik zbiera oddział do ataku,
  a przez kolejne punkty prowadzi go do celu. W panelu bocznym możesz dodawać i usuwać trasy
  oraz ustawiać ich wagi. Kliknij mapę, żeby dopisać punkt, przeciągnij go, żeby go przesunąć,
  albo kliknij prawym przyciskiem, żeby go usunąć. Gra losuje liczbę od 0 do 99 i sprawdza
  trasy po kolei. Jeśli liczba jest mniejsza lub równa wadze, gra wybiera trasę. W przeciwnym
  razie odejmuje wagę i sprawdza następną trasę. Po dojściu do końca listy wydaje rozkaz
  zastępczy. Zmienionych tras jeszcze nie sprawdzono w pełnej rozgrywce.
- Przy instalacji edytor pomija trasy bez punktów. Cały rozpakowany opis poziomu, łącznie
  z trasami, jednostkami, drogami, murami i tekstem celów, musi się zmieścić w 3000 bajtach.
- Warcraft I wczytuje łącznie do 200 jednostek i budynków, w tym kopalnie. Przy imporcie z
  WarCraft II edytor zachowuje wszystkie rozmieszczone jednostki i podaje, ile trzeba usunąć
  przed instalacją. Łatka gry **Do 712 jednostek** (Gra → Łatki gry…) podnosi limit do 712,
  licząc też jednostki wyszkolone w trakcie gry; na starcie mapa zmieści ich ok. 680, bo opis
  poziomu nadal musi się zmieścić w 3000 bajtach. Gry zapisane z łatką nie wczytają się bez niej
  i odwrotnie, a w grze sieciowej łatkę muszą mieć obie strony. Łatka **Większe poziomy** (włącza
  też łatkę 712 jednostek) pozwala na opis poziomu do 8192 bajtów: tyle wystarczy, by zacząć
  ze wszystkimi 712 obiektami i mnóstwem dróg i murów.
- **Które jednostki gra pokaże.** Gra wczytuje dla gracza 0 obrazki jego rasy, a dla graczy
  komputerowych obrazki rasy wrogów i stworów z lochów. Ogry, szlamy, żywiołaki ognia, rozbójników
  i szkielety można więc postawić na każdej mapie, ale tylko jako jednostki komputera; pająki
  i skorpiony mogą należeć do każdego. Medivh, Lothar, Garona, Griselda i ranny żołnierz są tylko
  w misjach, które ich mają, a obie stolice tylko w obu ostatnich misjach, gdzie gracz może mieć
  stolicę swojej rasy (Stormwind Keep w misji Ludzie 12, Blackrock Spire w Orkowie 12; szkoli
  robotników jak ratusz). Jednostka bez obrazka i tak jest w grze, tyle że niewidzialna: edytor
  ostrzega o tym przed instalacją. **Gra → Łatki gry…** pozwala to zmienić: jedna z łatek zmienia
  kilkadziesiąt bajtów w WAR.EXE (tylko w wersji z GOG), tak że każda jednostka ma obrazek u każdego
  gracza w każdej misji. Oryginalne misje wyglądają jak dotąd. To, czego gra nigdy nie rysowała,
  dostaje kolory swojej strony: jednostki i budynki gracza mają kolor jego rasy (ludzie niebieski,
  orkowie czerwony), a przeciwników ten drugi, niezależnie od ich rasy. Stwory niczyjej rasy (ogr,
  żywiołak ognia) wyglądają jak w oryginale, gdy należą do komputera; własne stwory gracza noszą
  niebieski. Medivh zachowuje swoje kolory po obu stronach. Gra zajmuje wtedy ok. 0,8 MB pamięci
  więcej; poza lochami żywiołak ognia i demon
  mają trochę inne kolory, a stolice na bagnach i w lochach też. Gra załatana przez war1edit 0.3.0,
  który pokazywał każdego przeciwnika w złym kolorze, dostaje obecną łatkę przy najbliższej
  instalacji scenariusza albo po zatwierdzeniu okna **Łatki gry…**. Oryginalny WAR.EXE zostaje obok
  jako `WAR.EXE.war1edit-orig`; łatkę zdejmuje odznaczenie jej albo **Przywróć oryginalną grę…**.
  Łatki działają w każdej grze uruchomionej z tego katalogu, także w kampanii.
- **Zniszczony zamek.** Gracz, który stracił ratusz, może kazać robotnikowi odbudować go w tym
  samym miejscu: budowle zaawansowane, potem „rebuild the town hall” (scenariusz musi zezwalać na
  ratusz). Oryginalna gra stawia tam zawsze zwykły ratusz, także gdy stał tam Stormwind Keep albo
  Blackrock Spire. Z łatką gry **Zamek odbudowuje się jako zamek** po zamku staje zamek rasy
  robotnika, za cenę i w czasie zamku: 2500 złota i 2000 drewna, chyba że **Statystyki jednostek**
  mówią inaczej. Sprawdzone w grze, także z zapisem i wczytaniem po drodze. Łatka musi być włączona,
  póki zamek jeszcze stoi: gra zapisana bez niej po upadku zamku nie wie, co tam stało. Włączaj
  ją i wyłączaj między grami, nie w środku jednej: zapis trzyma znak zamku z czasu, gdy łatka
  działała. Własny test
  gry na przegraną ma na stałe oryginalną cenę ratusza: gracz, któremu zostali sami robotnicy,
  przegrywa poniżej 400 złota albo poniżej 400 drewna, jakiekolwiek są teraz ceny. Mając co najmniej
  tyle, a mniej, niż kosztuje jego zamek, nie zostaje uznany za pokonanego, choć nie odbuduje.
- **Które postacie słuchają rozkazów.** Jako jednostki gracza Lothar i stwory z lochów (ogr, pająk,
  szlam, żywiołak ognia, skorpion, rozbójnik, szkielet, demon) mają przyciski ruchu, stopu i ataku
  jak zwykli żołnierze. Griselda i Garona mają tylko ruch i stop: gra nie ma dla nich ataku. Medivh
  i ranny żołnierz nie mają żadnych przycisków; zaznaczeni razem z jednostką, która je ma, wykonują
  rozkazy grupy. Łatka gry **Przyciski rozkazów dla Medivha** daje Medivhowi zaznaczonemu osobno
  ruch, stop i atak (kulą ognia) oraz dwa czary, które rzuca Medivh komputera, bez wynajdywania
  ich: przyzwanie pająków (60 many za każdego, do czterech naraz) i demona (255, czyli pełny
  pasek). Pokazuje też jego pasek many: na starcie ma 85, a każdy strzał kosztuje 5, jak u innych
  czarodziejów. Chmura trucizny pojawia się, gdy gracz zna ten czar. Bez łatki edytor ostrzega przed
  instalacją scenariusza, w którym gracz 0 ma Medivha albo może uratować neutralnego.
- Czcionka gry nie ma polskich liter, więc przy instalacji tracą one ogonki (ą → a, Ł → L);
  w pliku scenariusza tekst zostaje taki, jak go wpisano. Teksty nie mogą być dłuższe niż
  najdłuższe oryginalne: cele 39 znaków, odprawa 629. Lektor odprawy zostaje oryginalny.
- Przy zmianie slotu wybierz misję z tej samej kampanii (ludzi lub orków) z tym samym zestawem kafelków.
- Budynek postawiony na drzewach albo wodzie gra po cichu pomija; edytor ostrzega przed instalacją.
- Przed instalacją edytor ostrzega, jeśli żaden robotnik danego gracza nie ma dojścia do kopalni
  złota. Jeśli wymaga tego cel misji, sprawdza też, czy jednostki mogą dojść do wroga, a bohaterowie do wyjścia.
- Teren malowany później wypiera wcześniejszy (woda trawę, trawa ścieżkę).
- Trzy ścieżki łączą się kafelkiem rozwidlenia; kafelka dla czterech gra nie ma.
- Tam, gdzie gra rysuje podłoże kilkoma kafelkami (spękana ziemia bagien, bruk w lochu), pędzel,
  **Delete** i nowy pusty scenariusz mieszają je tak jak oryginalne mapy, więc pęknięcia jednego
  kafelka przechodzą w następny.
- **Lochy.** Nowy scenariusz w lochu to lita skała. „Klepisko” drąży korytarze, zawsze na dwie
  kratki, bo węższych gra nie umie narysować; „skała” je zasypuje. Z tego samego powodu znika
  skała o grubości jednej kratki: cienkie ściany oryginalne mapy budują z kamiennych murów —
  stawia się je ręcznie z palety Kafelki, a pędzel ich nie rusza. Czerwony dywan leży tylko na
  bruku, więc pędzel sam go podkłada.
- **Zgliszcza** (las i bagno) to gotowe prostokąty; jedno kliknięcie wskazuje lewy górny róg.
- **Droga na ścieżce.** Gra sama zamienia pole ścieżki pod drogą na zwykły kafelek drogi, więc
  edytor pokazuje to tak samo.
- Scenariusz zaczęty **od pustej mapy** zapisuje współrzędne tras w pliku `.w1s` dopiero po
  edycji trasy. Scenariusz zaczęty **od oryginalnej mapy** zawiera tę mapę i teksty misji,
  których nie wolno Ci rozdawać dalej.

## Eksport do WarCraft II

**Plik → Eksportuj do WarCraft II…** zapisuje mapę `.pud` dla edytora map WarCraft II. To
przekład, nie kopia:

- Woda, trawa, ciemniejsza trawa i las mają odpowiedniki. Brzegi dostają pas wybrzeża: na mapie
  128×128 ma on szerokość jednej kratki Warcrafta 1, a reszta zostaje na swoim miejscu; na 64×64
  zabiera więcej lądu.
- Ścieżki stają się cienkimi liniami gołej ziemi, a mosty brodami. Drogi wyglądają jak gruz po
  zburzonym murze i można po nich chodzić. Mury zostają murami.
- Loch staje się „pustkowiem”: skała to góry, klepisko to goła ziemia, bruk i dywan to jaśniejszy
  i ciemniejszy grunt.
- Jednostki i budynki dostają najbliższe odpowiedniki (jeździec na wilku → ogr, nekrolita →
  ogr-mag, wieża → wieża magów, pająki i skorpiony → szkielety). Budynki bywają tam większe: na
  64×64 edytor odsuwa to, co się nie mieści, na 128×128 wszystko stoi na środku dawnego miejsca.
- Na 128×128 wszystko oddala się od siebie dwukrotnie, także budynki w bazach. Polecenie
  **Eksportuj do WarCraft II (128×128, bazy w dawnym rozmiarze)** zostawia bazy zwarte: ciasna
  grupa budynków jednego gracza (razem z jej kopalnią i jednostkami między budynkami) zachowuje
  swój układ wokół dawnego miejsca i rozsuwa się tylko na tyle, ile wymagają większe budynki
  WarCraft II. Każda baza zachowuje swój mur, nawet gdy styka się on z murem innego gracza.
  Jednostki wewnątrz przesuwają się razem z bazą, a żadna jednostka nie trafia w mur.
- Gracz 0 to człowiek przy komputerze, pozostali to gracze komputerowi; złoto i drewno są
  przenoszone. Celów misji, zachowania przeciwnika i tekstów ten format nie ma.

Po zapisie edytor podaje, ile pól dróg pominięto, ile pól mostów zamieniono na brody oraz ile
jednostek przesunięto lub pominięto. Mapy otwierają się w prawdziwym edytorze map i działają
w samej grze.

## Testy

```
uv run pytest
```

Testy na prawdziwych danych szukają gry w `./game` albo w katalogu ze zmiennej `WAR1EDIT_GAME`
i są pomijane, gdy jej nie ma; nigdy nie zapisują do tego katalogu. Testy okna wymagają ekranu.
Testy zapisu map WarCraft II porównują się z mapami z Twojej kopii tej gry, jeśli zmienna
`WAR1EDIT_WAR2_MAPS` wskazuje jej katalog `Maps`. Testy zapisów gry używają sztucznego zapisu;
zmienna `WAR1EDIT_SAVES` może wskazać katalog z prawdziwymi do porównania.

## Paczka dla Windows

PyInstaller buduje paczkę tylko dla systemu, na którym działa, więc to polecenie trzeba
uruchomić **na Windows**:

```
uv sync
uv run pyinstaller --onefile --windowed --name war1edit --paths src src/war1edit/__main__.py
```

Wynik to `dist\war1edit.exe` — jeden plik, który nie potrzebuje niczego więcej (poza Twoją grą).

## Licencja i uwagi prawne

Copyright © 2026 Michał Niedźwiecki (nkg).

war1edit jest wolnym oprogramowaniem: można go rozpowszechniać i modyfikować na warunkach
[Powszechnej Licencji Publicznej GNU](LICENSE) (GNU GPL) wydanej przez Free Software Foundation,
w wersji 2 tej licencji albo — według uznania — dowolnej późniejszej. Program jest
rozpowszechniany w nadziei, że będzie użyteczny, ale BEZ ŻADNEJ GWARANCJI, nawet domyślnej
gwarancji PRZYDATNOŚCI HANDLOWEJ albo PRZYDATNOŚCI DO OKREŚLONYCH ZASTOSOWAŃ. Wiążący jest
angielski tekst licencji.

war1edit to narzędzie fanowskie. Nie jest powiązane z firmą Blizzard Entertainment ani przez nią
wspierane czy zatwierdzone. *Warcraft*, *Warcraft: Orcs & Humans* i *WarCraft II* są znakami
towarowymi lub zastrzeżonymi znakami towarowymi Blizzard Entertainment, Inc. To repozytorium nie
zawiera plików gry; grafika i dane gry pozostają własnością ich właściciela, a do korzystania
z edytora potrzebna jest legalnie nabyta kopia gry. Zrzuty ekranu pokazują grafikę z własnej
kopii autora, wyłącznie dla ilustracji.

## Podziękowania

Formaty plików udało się rozpracować dzięki temu, co opublikowali inni:
[war1gus](https://github.com/Wargus/war1gus) (`war1tool`) — archiwum `DATA.WAR` i układ poziomu,
oraz [war2tools](https://github.com/war2/war2tools) i specyfikacja PUD Daniela Lemberga
i Alexandra Cecha — mapy WarCraft II. war1edit jest niezależną implementacją; dwie małe tabele
numerów kafelków (który kafelek rysuje który kawałek drogi lub muru) pochodzą z `war1tool`,
udostępnionego na licencji GNU GPL w wersji 2.
