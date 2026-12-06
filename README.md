# war1edit

**English** · [Polski](README.pl.md)

[![Tests](https://github.com/dzwiedziu-nkg/war1edit/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/dzwiedziu-nkg/war1edit/actions/workflows/tests.yml)

A scenario editor for **Warcraft: Orcs & Humans** (1994, DOS version). It draws maps with the
game's own graphics, installs your scenario into one of the 24 campaign missions, and can export
it as a WarCraft II map.

> **You need your own copy of the game.** war1edit contains no game data. Terrain tiles, unit
> pictures and palettes are read at run time from the `DATA.WAR` file of your copy (for example
> the GOG release), and nothing from the game is stored in this repository or in the files the
> editor saves.

![The editor with a forest scenario](screenshots/editor-terrain-en.png)

## What it does

- **Smart terrain painting.** Paint water, woods, darker and lighter grass, paths, bridges and
  ruins; shores, borders, wood edges, path bends and junctions and bridge ends take care of
  themselves. In dungeons you dig corridors into solid rock and lay paving and carpets. The rules
  are not built in: the editor learns them from the original maps of your copy of the game.
- **Single tiles and scenery.** The whole tileset as a palette, plus a short list of decorations
  (stones, bushes, craters, the signpost, chests, furniture).
- **Units, buildings, roads and walls** for the player, three computer players and the neutral
  side; gold mines with the amount of gold in them.
- **Scenario settings.** The victory condition (the slot's own, or another one the game knows),
  starting gold and lumber, what the player may train, build and cast, the objectives text, the
  briefing text, the starting camera position.
- **The enemy's attack routes**: where its groups gather and which way they march, with the weight
  of each route.
- **Play now** installs the scenario and takes the game in DOSBox straight to its mission.
- **For map makers:** a minimap, keys 1–9 and 0 for the tools, copy and paste of an area, and the
  whole map mirrored left to right or top to bottom.
- **Passability layer** for the rare cases where you want to set by hand what the game treats
  as blocked.
- **Install and restore.** A scenario replaces one campaign mission. The first install makes a
  backup of `DATA.WAR` that is never overwritten; one mission or the whole game can be restored
  from it at any time.
- **Saved games.** **Game → Edit saved game…** opens a `SAVE?.SAV` of the game and changes the
  player's gold and lumber, units' hit points and mana, the objectives text, reveals the map, and,
  marked "to be checked", moves, removes, adds or takes over units and more. See below.
- **Unit statistics.** **Game → Unit statistics…** changes the numbers of the game itself: hit
  points, armour, damage, range, sight, walking pace, price and time to build of every unit and
  building, the range and mana cost of spells, the time and price of research, and what each level
  of weapons and shields adds. See below.
- **Custom units.** **Game → Custom units…** turns two unit types the game never uses into units of
  your own: the look and the attack of a unit you choose or a picture you painted yourself, a name,
  and numbers of their own.
- **Campaign packs.** **File → Export campaign…** bundles all modified missions from your game
  into one shareable `.w1c` file, together with the changed statistics and the custom units if you
  want them to go along. **Game → Install campaign…** lists the destination slots, marks modified
  missions and shows warnings. Confirm once to install the whole pack.
- **Export to WarCraft II** (`.pud`), at 64×64 or scaled to 128×128, with bases kept at their
  own size if you like; the maps play in WarCraft II itself.
- **Import from WarCraft II**: File → Import from WarCraft II… opens a `.pud` as an unsaved scenario.
  Choose a forest slot for forest or winter maps, a swamp slot for swamp, or a dungeon slot for
  wasteland. A 32×32 map is centered, a 64×64 map keeps its size, and 96×96 and 128×128 maps are
  scaled to fit. Terrain, walls, matching units and starting gold and lumber carry over. In
  dungeons, water becomes rock so it stays impassable. The import reports omitted players and
  units. Objectives and briefing start empty.
- Undo and redo, zoom, Polish and English interface, Linux and Windows.

## Screenshots

The three scenarios shown here were made from scratch with the editor and are in
[`examples/`](examples).

| | |
|---|---|
| ![Dungeon and the Decorations palette](screenshots/editor-dungeon-en.png) | ![Units](screenshots/editor-units-en.png) |
| A dungeon dug into rock, with paving, a carpet and scenery from the Decorations palette | Units and buildings in a swamp scenario |
| ![Scenario settings](screenshots/editor-settings-en.png) | ![The scenarios in the original game](screenshots/in-game.png) |
| Scenario settings: resources, what the player may build, texts | The same scenarios running in the original game (DOSBox), and a briefing with its own text |
| ![The enemy's attack routes](screenshots/editor-routes-en.png) | ![Choosing the victory condition](screenshots/editor-victory-en.png) |
| The enemy's attack routes of an original mission, each with its weight | Choosing the victory condition |
| ![A WarCraft II map imported](screenshots/editor-import-en.png) | ![Won at once](screenshots/in-game-victory.png) |
| A WarCraft II map imported into a forest slot | A scenario whose goal is to destroy every enemy, with no enemies on the map, started with Play now |

### Export to WarCraft II

Left: the scenario as war1edit shows it. Right: the exported map opened in the WarCraft II Map
Editor. The exports below are 128×128, so one Warcraft 1 cell becomes 2×2 tiles.

![Forest scenario exported to WarCraft II](screenshots/export-forest.png)
![Swamp scenario exported to WarCraft II](screenshots/export-swamp.png)
![Dungeon scenario exported to WarCraft II](screenshots/export-dungeon.png)

The same forest scenario exported at 64×64. WarCraft II never lets water touch grass, so shores
get a band of coast; at this size the band takes a good part of a narrow river:

![Forest scenario exported at 64x64](screenshots/export-64.png)

At 128×128 every base also moves twice as far apart. The command that keeps bases at their own
size draws each base together, with its wall and the units inside it (the last orc mission):

![Bases kept at their own size](screenshots/export-compact-bases.png)

The exported maps play in WarCraft II itself: the same mission, started as a custom scenario, and
a minute later, when the enemy attacks.

![An exported map in WarCraft II](screenshots/warcraft2-game.png)

WarCraft II has no roads, so they become the rubble a destroyed wall leaves, which units walk on.
Here is the enemy capital of the last orc mission, kept at its own size, in the WarCraft II Map Editor:

![Roads as wall rubble](screenshots/warcraft2-roads.png)

## Requirements

- **Warcraft: Orcs & Humans, DOS version**, legally obtained. Developed and tested with the GOG
  release, played in DOSBox. The editor needs the folder that holds `WAR.EXE` (`DATA.WAR` sits in
  its `DATA` subfolder).
- **Python 3.12 or newer** with Tk, and [uv](https://docs.astral.sh/uv/). On Linux install the
  `python3-tk` package; the editor uses the system Python there, because only its Tk draws smooth
  fonts. On Windows `uv` fetches Python by itself.
- For **Play now** only: DOSBox — on Windows the one in the GOG game folder is used; on Linux install the
  `dosbox` package, and `xdotool` so that the editor can take the game to the mission.
- For the export only: WarCraft II (Battle.net Edition) if you want to open the result.

## Getting started

Pushing a `v<version>` tag that matches `pyproject.toml` automatically builds and publishes the
Windows and Linux x86_64 binaries. Download the file for your system from the [releases](../../releases).
Windows may ask before running the unsigned `.exe`. On Linux, run `chmod +x` on the downloaded file.
To run from source:

```
uv sync
uv run war1edit
```

1. On its first start the editor asks for the game folder: point at the one with `WAR.EXE`. It
   remembers the folder; **Game → Choose game folder…** changes it.
2. Every start then shows the list of campaign missions: choose the one your scenario will replace.
   Start from an empty map or from the mission's original map. Or press **Open from file…** for a
   saved scenario, such as one of the files in `examples/`. Later, **File → New scenario…** and
   **File → Open…** do the same.
3. Paint with the tools on the toolbar: **Terrain**, **Tiles**, **Decorations**, **Units**,
   **Roads**, **Walls**, **Passability**, **AI routes**, **Select**, **Area**. Keys **1–9** and **0**
   select them in that order. Click or drag on the minimap to scroll. The right mouse button erases
   or picks up, depending on the tool; the hint in the side panel says which. Undo is Ctrl+Z, redo Ctrl+Y.
4. **Scenario → Settings…** for the victory condition, resources, allowed units and buildings, and the texts.
5. **File → Save** writes a `.w1s` file (JSON, no game graphics in it).
6. **Game → Install into slot…**, then start the game and play that mission. Or **Play now** on the
   toolbar: the editor installs the scenario, starts the game in DOSBox and takes it to that mission by typing
   what a player would (the game's level-skip cheat); do not click other windows for that half minute to a
   minute. If the slot holds a changed mission this window did not install, the editor asks first; if typing
   stops, it tells you what to type by hand.
7. **Game → Restore slot…** or **Restore original game…** puts things back.

With **Area** (9), drag a rectangle or click one corner, scroll, and **Shift+click** the other.
Press **Ctrl+C** to copy. Point at the new top-left cell and press
**Ctrl+V** to replace the terrain, passability, units, roads and walls there. Buildings belong to
the cell at their top left. **Delete** clears the selected area to plain land. For a symmetric map,
copy one side, mirror the whole map left–right or top–bottom from **Scenario**, then paste the
original side back. Mirroring also reflects AI waypoints, including those inherited from the slot.
Bridges and dungeon furniture keep their pieces together. Shores, shallows, dungeon floors and
walls are fitted to the side they now face. A dungeon wall always shows its face to the south, so a
top–bottom mirror draws it one row higher, and what blocks the way there moves with it. A chest,
shelf or bookcase standing against the far wall of a room goes to the wall the room then has at
its far side (a few cells aside if a door is in its way), so it stays inside the room; where the
room has no such wall, it stays at the back of its own wall.
Each paste, clear or mirror takes one undo step.

## Sides, upgrades and campaign settings

Open **Scenario → Settings…** to edit these settings. Choosing the slot’s original values makes
the scenario inherit them again.

- **Sides** sets the player’s race and the opponents’ race independently. Easy, Normal and Hard
  change how often enemy buildings train reinforcements and how many troops gather for an attack.
  An owner set to **No strategic AI** runs no economy and sends no attacks. Its soldiers still
  fight nearby enemies, and its buildings still count toward a destroy-all victory.
- **Upgrades** sets starting equipment tiers and learned spells for each of the five owners.
  Computer casters use player 1’s spells, even when they belong to player 2 or 3.
- **Campaign** selects one of six map music tracks and what follows victory. Choose any of the
  24 missions or end the campaign. The next briefing uses the outgoing player’s race and the
  destination’s mission number. Winning as Humans and linking to Orcs 2 plays the Humans 2
  briefing before loading the Orcs 2 map.

## Editing a saved game

**Game → Edit saved game…** opens a saved game for one player (the files are `SAVE1.SAV` and so on
in the game folder) with a picture of the whole map and a list of
everything on it. Click the map to choose a unit or a cell. Before the file is changed, its previous version is
put beside it as `SAVE?.SAV.war1edit-before`.

Safe changes, each seen to load in the game:

- the player's gold and lumber;
- a unit's hit points, up to the most its kind has, and a caster's mana;
- the whole map explored;
- the objectives text, no longer than the text it replaces.

Changes "to be checked in the game". They touch several places of the save at once. They work
on idle units, heroes and creatures included, and on finished buildings and gold mines with no job
in hand. Load the save afterwards and look:

- move a unit or a building to free ground, or remove it;
- add a unit, a building or a gold mine, for any player: whatever the game has a picture of in
  that mission for that player, apart from custom units and the two creatures only a spell brings
  (a new mine holds 10,000 gold and is nobody's);
- give a unit or a building to another owner;
- **Stop** a unit that walks, attacks, casts or cuts wood, so that it can be changed like an idle one;
- another tile and passability for an empty cell of natural ground;
- another victory condition (the editor does not check that it can be met).

The editor refuses what it cannot do cleanly: a second hall for a player, a worker inside a mine
or a building, a building that trains, researches or burns, a unit something else still aims at.
The game counts units, food and buildings anew when it loads a save, so an added farm feeds and an
added barracks trains. Each kind of change was loaded in the game while the rules were worked out
(81 changed saves of the stock layout; two of the patched layouts were only compared as files), and
a save changed through the editor was loaded too: buildings added for the player and the opponent,
a farm moved, a knight added; the new barracks trained a footman.

Games saved with the patches **Up to 712 units** and **Bigger levels** are opened as well: their
files are longer, with 712 places for units, and are written back in the same form. Not
supported: network games, and anything a save does not hold, such as the map's size or the
units' statistics. Hit points are limited to those of the game the save lies in (see **Unit
statistics** below), or to the original ones when its WAR.EXE is not one the editor knows.

## Unit statistics

**Game → Unit statistics…** shows the numbers the game keeps for its units and lets you change them:

- **Units:** hit points, armour, damage, piercing damage, attack range (for those who shoot or cast),
  sight, walking pace, time to train, gold and lumber, and how fast a summoned creature decays.
- **Buildings:** hit points, armour, sight, time to build, gold and lumber; the price of a road and
  a wall.
- **Spells:** the range of the spells cast at a target, and the mana each spell costs.
- **Research:** the time of each research and the price of the spell researches.
- **Weapons and shields:** what each level of the upgrade adds, and the price of the first and the
  second purchase of a weapon, shield or mount research.

The game keeps these numbers in its program, `WAR.EXE` (the GOG version only), where Blizzard's own
unit editor of 1995 changed them too; the pace of the walks alone is kept in `DATA.WAR`, with the
animations. So they hold for the whole game: every mission, the original campaign, every player. A
scenario file does not carry them. A campaign file can: **File → Export campaign…** asks whether the
changed statistics and the custom units go into the file, and **Game → Install campaign…** then
sets them in the player's game together with the missions, in place of the statistics and custom
units that game had. A changed value shows in
brackets the one the game had before the editor first changed it; **Original values** brings them
all back, and so does **Restore original game…**. The file as it was then stays beside the game's
as `WAR.EXE.war1edit-orig`. The fields under a table hold the numbers of the chosen row; they are
taken when you choose another row, press **Set** or accept the dialog.

- A hit takes the damage (plus the bonus of swords or axes, which the archer and the spearman do
  not get) less the target's armour (plus the shield bonus), no less than nothing, and on top of
  it the piercing damage (plus the bonus of arrows or spears for the archer and the spearman); 255
  at most. Some hits miss. A catapult's shot is counted from the number in the human catapult's
  row, whichever race fired it, so that row alone has the number.
- A time is in the game's own steps, 1 to 254: a training or a research set to 255 never ends.
- Sight is the width and height of what a unit or building uncovers around itself while it stands;
  the corners are cut and the edge cells half lit. The game has six such shapes and no others: 5,
  6, 7, 8, 9 and 11 cells. On the march every unit uncovers a path 5 cells wide, whatever its
  sight; a changed sight reaches a unit of a saved game when it next stands still.
- Pace is the number of the game's ticks one cell of walking takes, so less is faster: a footman
  has 48, a knight 41, a catapult 89. Each walk has a fastest pace, 17 for most and 26 for the
  riders; the editor says so when a number is too small. Faster mounts take 5 and 10 ticks off a
  rider's pace, and a worker carrying gold or lumber takes 8 more. Griselda and Garona share one
  walk. A custom unit walks as the unit it is made from.
- Mana is what one cast costs, 0 to 127; the water elemental and the daemon may cost up to 255. A
  summons costs for each creature, and the game summons up to four at once while the mana lasts;
  scorpions and spiders have one cost between them. Raise dead costs for each skeleton raised.
  Healing costs by the hit point, and the game can only count 1, 3 or 7 mana for one. Far seeing
  has no range to change: it reaches anywhere. The computer casts invisibility, unholy armor,
  raise dead and the cloud of poison at the same cost, and Medivh summons spiders as soon as he can
  pay for them. With the other summons the computer waits for 255 mana as in the original game,
  and it starts a rain of fire at 150.
- A saved game keeps the hit points its units and buildings had. Where the maximum is now lower,
  the bar runs past its frame; Blizzard's notes call it a cosmetic flaw.
- In a network game both players need the same numbers; the game does not check that.
- Not in the dialog: the mana a caster starts with and how fast it grows back, what a farm feeds,
  gold and lumber per trip.
- Seen in the game through the editor: a footman's changed price on the barracks' button, a
  building's changed hit points, a castle's changed price shown and charged. Every spell's changed
  cost refused at one mana less and paid to the point, by the player and by computer casters;
  each of the six sights counted cell by cell, also for a building and a custom unit; paces from
  17 to 255 timed cell by cell, with both mounts and with a load, straight and diagonal; a game
  saved in the middle of a step going on at the new pace. Changed damage, armour, range, times,
  the price of a research, the weapon bonus and a healing cost of 7 were seen in the game while
  the tables were mapped.

## Custom units

The game has unit types that no mission uses. They have a name (all are called Dragon), buttons and
hit points, but no picture. **Game → Custom units…** turns two of them, types 20 and 30, into units
of your own:

- each takes the look, the animations, the sounds and the attack of a unit you choose: a footman's
  sword, an archer's arrows, a warlock's fireballs, an ogre, a skeleton, a daemon and so on;
- each can wear a picture you painted yourself instead (see below);
- each has a name of its own, up to ten plain letters;
- its hit points, armour, damage, range and sight start as that unit's and are changed in **Unit
  statistics**, where a custom unit has its row;
- it joins the editor's list of units and is placed like any other, for any player.

**A picture of its own.** A unit's picture is a set of frames: every pose of walking, fighting and
dying, seen from five sides. **Save the sheet…** writes the frames the unit shows now as one PNG,
five to a row. Paint over them in any painting program and take the result back with **Load a
sheet…**; **As the donor** returns to the borrowed picture.

- The sheet keeps the frames where they are: the picture has to stay as big, with as many frames,
  because the animations of the unit it is made from show it.
- The sheet has the game's palette of 256 colours, colour 0 see-through. A program that keeps the
  palette keeps every colour exactly. Of any other picture the editor takes, pixel by pixel, the
  nearest of the colours that look alike in forest, swamp and dungeon missions and for a human and
  an orc player, and leaves empty what is more than half transparent.
- The game repaints the team's colours itself: eight shades of red and eight of blue in the
  palette change places for the other side. Paint the unit's markings in them, as the unit it is
  made from has them, and nothing else.
- The portrait in the panel stays that of the unit it is made from, and so does what it leaves
  behind when it dies.
- The picture is kept in `DATA.WAR`, after the game's own entries. The game holds it in memory
  twice, once for each side: two pictures with every frame painted to the edges did not fit a
  game given 4 MB, and did fit one with 5 or 16 (DOSBox's `memsize`; GOG sets 16).
- Seen in the game: two pictures at once, for the player and for a computer player, in a forest,
  a swamp and a dungeon mission: walking, fighting, dying, the team's colours the right way round;
  missions installed afterwards; a saved game loaded after the picture was changed and after it
  was taken away.

Like the statistics, the definition lives in the game's files (`WAR.EXE` and `DATA.WAR`), not in
the scenario. It holds in every mission, and a scenario with such a unit needs a game where the
unit is defined: elsewhere the editor warns about an unknown unit before installing. A campaign
file can bring the custom units along with its missions (see **Unit statistics**).
Custom units switch on the patch **Every unit visible in every mission**, which stays on while one
exists. **Restore original game…** takes them away.

- A custom unit has Move, Stop and Attack, drawn with the orcs' icons whatever it looks like, and
  the voice of the game's creatures.
- It is not trained in buildings and needs no food. The computer does not produce it; one placed
  on the map for a computer player guards and attacks like that player's other creatures.
- It takes the look and the plain attack, not what the game ties to the original's number. A unit
  made from an archer or a spearman shoots arrows, but its bonus comes from sword research, not
  arrow research. One made from a caster throws fireballs without mana and has no spells. One made
  from a summoned creature does not fade away. One made from Lothar is no hero to the mission's
  rules, and one made from the fire elemental lacks its burst of flame.
- A saved game holds the unit by its type. Loaded in a game without the definition it is an
  invisible Dragon, and after the unit was given another look a standing one can be drawn wrongly
  until it is ordered to move: change the look between games, not in the middle of one.
- Seen in the game: every one of the 21 looks, for the player and for a computer player, in a
  human and an orc mission: walking, fighting with the damage its numbers give, dying, saving and
  loading. Not tried: a network game.
- The third unused type, 29, is left alone: the patch **Command buttons for Medivh** borrows its
  buttons.

## Good to know

- **Victory condition.** By default a scenario keeps the goal of the mission it replaces (the
  editor shows it when you choose a slot). In **Scenario → Settings…** you can choose another one
  the game knows: destroy every unit and building of players 1–3; build six farms and two more
  buildings; bring a number of heroes (player 0's Lothar or Garona) to exit cells, marked with the
  Passability tool; or both of the last two. The game reads this from the level data, as its own
  code shows, and a destroy-all scenario in the first mission slot was won in the game this way.
  Two rules stay in the game whatever you choose: the death of Lothar or Garona loses the mission,
  and in the Orcs 6 slot so does the loss of a human tower. Write the objectives text to match.
  The first rule holds even for a Lothar or Garona of a computer player: kill him and you lose.
  The game patch **The computer's Lothar and Garona may die** (Game → Game patches…) keeps the
  rule for the player's own hero and a neutral captive only; without it the editor warns before
  installing a scenario where a computer player has a Lothar or a Garona.
  If you keep the Humans 4 or Orcs 8 goal, the editor also checks for heroes and marked exits.
- **AI routes.** The game code confirms that the first point is a rally point for an enemy
  attack and the rest are waypoints. Add or remove routes and set their weights in the side
  panel. Click the map to append a point, drag to move it, or right-click to remove it.
  The game rolls 0–99 and checks routes in order. If the remaining roll is at most the weight,
  it picks that route. Otherwise it subtracts the weight and continues, using a fallback order
  if it reaches the end. Edited routes have yet to be tried in a full game.
- Installation omits routes with no points. The whole decoded level description, including
  routes, units, roads, walls and objective text, must fit in 3,000 bytes.
- Warcraft I can load 200 units and buildings in total, including mines. A WarCraft II import
  keeps every unit it placed and reports how many to remove before installation. The game patch
  **Up to 712 units** (Game → Game patches…) raises the limit to 712, counting units trained
  during play; a map can start with about 680 of them, as the level description must still fit in
  3,000 bytes. Games saved with the patch do not load without it, and the other way round; in a
  network game both sides need it. The patch **Bigger levels** (it brings the 712 units patch with
  it) lets a level description take 8,192 bytes, enough to start with all 712 objects and plenty
  of roads and walls.
- **Which units the game can show.** The game loads the pictures of player 0's race for player 0,
  and those of the enemy race plus the dungeon creatures for the computer players. So ogres,
  slimes, fire elementals, brigands and skeletons can stand on any map, but only as the computer's;
  spiders and scorpions can be anyone's. Medivh, Lothar, Garona, Griselda and the wounded soldier
  exist only in the missions that have them, and the two capitals only in both last missions, where
  the player can have the capital of his own race (Stormwind Keep in Humans 12, Blackrock Spire in
  Orcs 12; it trains workers like a town hall). A unit without a picture is still in the game,
  invisible: the editor warns about it before installing. **Game → Game patches…** can lift this
  rule: a patch changes a few dozen bytes of WAR.EXE (the GOG version only) so that every unit has
  its picture for every player in every mission. The original missions look as before. What the
  game never drew gets its side's colours: the player's units and buildings are in the colour of his
  race (humans blue, orcs red) and the opponents' in the other one, whichever race they are. Creatures
  of neither race (ogre, fire elemental) look as in the original when they are the computer's; the
  player's own wear blue. Medivh keeps his own colours on either side. The patch takes about 0.8 MB
  more memory; outside dungeons the
  fire elemental and the daemon come out a little off-colour, and so do the capitals in swamps and
  dungeons. A game patched by war1edit 0.3.0, which showed every opponent in the wrong colour, gets
  the present patch the next time the editor installs a scenario or you accept **Game patches…**.
  The original WAR.EXE stays beside it as `WAR.EXE.war1edit-orig`; unticking a patch or
  **Restore original game…** takes it off. The patches work in every game started from that
  folder, the campaign included.
- **A destroyed castle.** A player who has lost his hall can have a worker rebuild it on the same
  spot: build advanced structure, then rebuild the town hall (the scenario must allow the Town
  Hall). The original game always raises a plain Town Hall there, even where a Stormwind Keep or a
  Blackrock Spire stood. With the game patch **A castle is rebuilt as a castle** a castle of the
  worker's race follows a castle, at a castle's price and time: 2,500 gold and 2,000 lumber unless
  **Unit statistics** say otherwise. Seen in the game, also after saving and loading in between.
  The patch has to be on while the castle still stands: a game saved without it after the castle
  fell does not know what stood there. Switch it on or off between games, not in the middle of
  one: a saved game keeps the mark of a castle from the time the patch was on. The game's own test for a lost game is fixed at a Town
  Hall's original price: a player left with workers alone loses below 400 gold or below 400 lumber,
  whatever the prices are now. With at least that much and less than his castle costs he is not
  declared defeated, though he cannot rebuild.
- **Which characters take orders.** As the player's units, Lothar and the dungeon creatures (ogre,
  spider, slime, fire elemental, scorpion, brigand, skeleton, daemon) have the buttons Move, Stop
  and Attack like any soldier. Griselda and Garona have Move and Stop only: the game has no attack
  for them. Medivh and the wounded soldier have no buttons at all; selected together with a unit
  that has them, they follow the group's orders. The game patch **Command buttons for Medivh**
  gives a Medivh selected alone Move, Stop and Attack (a fireball), and the two spells the
  computer's Medivh casts, with no research needed: Summon Spiders (60 mana for each spider, up to
  four at a time) and Summon Daemon (255, a full bar). It also shows his magic bar: he starts with
  85, and every shot costs 5, as with other casters. Cloud of Poison appears when the player knows
  that spell. Without the patch the editor warns before installing a scenario where player 0 has a
  Medivh or can rescue a neutral one.
- The game's font has plain letters only, so accented letters in the texts lose their marks when
  the scenario is installed (ą → a, Ł → L). Texts are no longer than the longest originals: 39
  characters for objectives, 629 for the briefing. The briefing voice-over stays the original one.
- When changing slots, choose one in the same campaign (Human or Orc) with the same tileset.
- The game silently drops a building placed on trees or water; the editor warns before installing.
- Before installing, the editor warns if none of a player's workers can reach a gold mine. It also
  checks for a route to an enemy or a hero's route to an exit when the victory condition calls for it.
- Whatever is painted last pushes earlier terrain back (water over grass, grass over a path).
- Three paths meet in a junction tile; the game has no tile for four.
- Where the game draws a ground with several tiles (the cracked earth of the swamp, the paving
  of a dungeon), the brush, **Delete** and a new blank scenario mix them the way the original maps
  do, so the cracks of one tile run on into the next.
- **Dungeons.** A new dungeon scenario is solid rock. "Earthen floor" digs corridors, always two
  cells wide, because the game cannot draw narrower ones; "rock" fills them in. Rock one cell
  thick gives way for the same reason: the original maps build thin walls of stone, which you
  place by hand from the Tiles palette and the brush leaves alone. The red carpet lies on paving
  only, so the brush lays the paving under it.
- **Ruins** (forest and swamp) are ready-made rectangles; one click sets the top left corner.
- **A road on a path.** The game itself turns a path cell under a road into an ordinary road tile,
  so the editor shows the same.
- A scenario started **from an empty map** saves the slot's route coordinates in the `.w1s` file
  only after you edit a route. One started **from an original map** contains that map and the
  mission's texts, which are not yours to pass on.

## Export to WarCraft II

**File → Export to WarCraft II…** writes a `.pud` map for the WarCraft II Map Editor. It is a
translation, not a copy:

- Water, grass, darker grass and woods have counterparts. Shores get a band of coast: on a
  128×128 map it is one Warcraft 1 cell wide and everything else stays where it was; on 64×64
  it takes more land.
- Paths become thin lines of bare earth, bridges become fords (there are no bridges there),
  roads become walkable wall rubble, and walls stay walls.
- A dungeon becomes "wasteland": rock is mountains, earthen floor is bare earth, paving and
  carpet are the lighter and darker ground.
- Units and buildings get their nearest counterparts (wolf raider → ogre, necrolyte → ogre-mage,
  tower → mage tower, spiders and scorpions → skeletons). Buildings are often bigger there: on
  64×64 the editor moves aside what does not fit, on 128×128 everything stands in the middle of
  its old site.
- On 128×128 everything moves twice as far apart, bases included. The command
  **Export to WarCraft II (128×128, bases keep their size)** keeps each base compact instead:
  a tight group of one player's buildings (with its gold mine and the units among them) keeps its
  layout around where it stood, spread only as much as the bigger WarCraft II buildings need.
  Each base keeps its own wall, even where two players' walls touch. The units inside come along,
  and no unit ends up in a wall.
- Player 0 is the person at the computer, the others are computer players; gold and lumber carry
  over. Mission goals, enemy behaviour and texts do not exist in this format.

After saving, the editor reports skipped road cells, bridge cells turned into fords, and units
moved or left out. The maps open in the real Map Editor and play in the game itself.

## Tests

```
uv run pytest
```

Tests that need real data look for the game in `./game` or in the folder named by
`WAR1EDIT_GAME` and are skipped without it; they never write to that folder. Window tests need a
display. The tests of the WarCraft II map writer compare against the maps of your own copy of
that game when `WAR1EDIT_WAR2_MAPS` names its `Maps` folder. The tests of saved games use a
made-up save; `WAR1EDIT_SAVES` can name a folder of real ones to compare with.

## Windows package

PyInstaller builds only for the system it runs on, so run this **on Windows**:

```
uv sync
uv run pyinstaller --onefile --windowed --name war1edit --paths src src/war1edit/__main__.py
```

The result is `dist\war1edit.exe`, a single file that needs nothing else (besides your game).

## Licence and legal notes

Copyright © 2026 Michał Niedźwiecki (nkg).

war1edit is free software: you can redistribute it and/or modify it under the terms of the
[GNU General Public License](LICENSE) as published by the Free Software Foundation, either
version 2 of the License, or (at your option) any later version. It is distributed in the hope
that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

war1edit is a fan-made tool. It is not affiliated with, endorsed by or supported by Blizzard
Entertainment. *Warcraft*, *Warcraft: Orcs & Humans* and *WarCraft II* are trademarks or
registered trademarks of Blizzard Entertainment, Inc. This repository contains no game files; the
game's graphics and data remain the property of their owner, and you need a legally obtained copy
of the game to use the editor. The screenshots show graphics from the author's own copy, for
illustration only.

## Acknowledgements

The file formats were worked out with the help of what others have published:
[war1gus](https://github.com/Wargus/war1gus) (`war1tool`) for the `DATA.WAR` archive and the level
layout, and [war2tools](https://github.com/war2/war2tools) and the PUD specification by Daniel
Lemberg and Alexander Cech for WarCraft II maps. war1edit is an independent implementation; two
small tables of tile numbers (which tile draws which piece of road or wall) follow `war1tool`,
which is published under the GNU GPL version 2.
