"""Checks against the user's own DATA.WAR. Skipped when the game is not available."""


def test_archive_decodes_everything(game_blob, game_archive):
    arc = game_archive
    assert len(arc) >= 583
    for i in range(len(arc)):
        arc.get(i)
    assert arc.to_bytes() == game_blob


def test_all_levels_roundtrip(game_archive):
    from dataclasses import replace
    from war1edit.level import (briefing_entry, build_briefing, build_info, build_passable,
                                build_terrain, read_level, refs)
    from war1edit.scenario import SLOTS
    sizes = {slot: len(game_archive.get(slot)) for slot in SLOTS}
    assert max(sizes.values()) < 3000, sizes
    counts = []
    for slot in SLOTS:
        s = read_level(game_archive, slot)
        info = game_archive.get(slot)
        assert build_info(info, s) == info, slot
        assert build_info(info, replace(s, routes=None)) == info, slot
        counts.append([len(route.points) for route in s.routes])
        assert build_terrain(s) == game_archive.get(refs(info).terrain), slot
        assert build_passable(s) == game_archive.get(refs(info).passable), slot
        assert build_briefing(s) == game_archive.get(briefing_entry(slot)), slot
    assert [slot for slot, routes in zip(SLOTS, counts) if not routes] == [117, 119, 123, 131]
    assert sum(map(len, counts)) == 48 and sum(map(sum, counts)) == 198


def test_tilesets_match_notes(game_archive):
    from war1edit.level import tileset_of
    forest = {117, 119, 125, 127, 129, 122, 128, 136, 138, 140}
    dungeon = {123, 124, 131, 132}
    for slot in range(117, 141):
        expected = 0 if slot in forest else 2 if slot in dungeon else 1
        assert tileset_of(game_archive.get(slot)) == expected, slot


def test_text_limits_come_from_the_originals(game_archive):
    from war1edit.level import BRIEFING_MAX, OBJECTIVES_MAX, read_level
    levels = [read_level(game_archive, slot) for slot in range(117, 141)]
    assert max(len(s.objectives) for s in levels) == OBJECTIVES_MAX
    assert max(len(s.briefing) for s in levels) == BRIEFING_MAX


def test_graphics_cover_every_original_level(game_archive):
    from war1edit.gfx import Assets, render_map
    from war1edit.level import read_level
    for slot in range(117, 141):
        s = read_level(game_archive, slot)
        a = Assets.load(game_archive, game_archive.get(slot))
        assert max(s.tiles) < len(a.tiles), slot
        assert {u.type for u in s.units} <= set(a.sprites), slot
        assert render_map(s, a).size == (1024, 1024)


def test_install_into_a_copy_of_the_real_game(game_dir, game_blob, tmp_path):
    from war1edit.archive import Archive
    from war1edit.install import find_data_war, install, restore_all, slot_infos
    from war1edit.level import read_level
    from war1edit.scenario import Unit
    path = tmp_path / "DATA.WAR"
    path.write_bytes(game_blob)
    before = Archive.from_bytes(game_blob)
    s = read_level(before, 121)
    s.routes[-1].points[-1] = (13, 37)
    s.routes[-1].points.append((9, 21))
    s.units.append(Unit(1, 1, 0, 0))
    s.objectives, s.allowed = "a new goal", 0x3
    install(path, s)
    after = Archive.from_bytes(path.read_bytes())
    assert read_level(after, 121) == s
    assert sum(after.raw[i] != before.raw[i] for i in range(len(after))) <= 4
    assert [i.slot for i in slot_infos(path) if i.modified] == [121]
    restore_all(path)
    assert path.read_bytes() == game_blob
    assert find_data_war(game_dir).read_bytes() == game_blob  # the real game was never touched


def test_original_levels_raise_almost_no_warnings(game_archive):
    from war1edit.gfx import Assets
    from war1edit.install import check
    from war1edit.level import races, read_level, victory_rule
    found = {}
    for slot in range(117, 141):
        info = game_archive.get(slot)
        a = Assets.load(game_archive, info)  # every unit of the originals has its picture: nothing is invisible
        keys = [key for key, _ in check(read_level(game_archive, slot), a.footprints, victory_rule(info), races(info))]
        assert {"warn.unreachable_mine", "warn.unreachable_enemies", "warn.unreachable_exit"}.isdisjoint(keys), (slot, keys)
        if keys:
            found[slot] = keys
    # Two overlaps, four units inside walls or trees, and both rescue missions start with a captive hero.
    assert found == {123: ["warn.no_heroes"], 124: ["warn.on_blocked"], 130: ["warn.overlap"],
                     132: ["warn.on_blocked", "warn.no_heroes"],
                     134: ["warn.overlap"], 138: ["warn.on_blocked", "warn.on_blocked"]}


def _terrains(game_archive):
    from war1edit.install import original_levels
    from war1edit.terrain import Terrain
    return [Terrain.learn(original_levels(game_archive, tileset)) for tileset in range(3)]


def test_terrain_rules_of_the_real_tilesets(game_archive):
    forest, swamp, dungeon = _terrains(game_archive)
    ruins = ("ruin:2x2", "ruin:2x3", "ruin:3x2", "ruin:3x3", "ruin:4x4")
    assert forest.kinds == ("land", "water", "ground:119", "ground:122", "ground:168", "forest", "path", "bridge", *ruins)
    assert swamp.kinds == ("land", "water", "ground:209", "ground:257", "forest", "path", "bridge", *ruins)
    # no lakes or woods down there: earthen floor in three shades, paving (75), the red carpet (144) and solid rock
    assert dungeon.kinds == ("land", "ground:75", "ground:109", "ground:144", "ground:172", "rock")
    assert dungeon.inside[dungeon.corners[144][0]] == dungeon.corners[75][0]  # the carpet lies on paving only
    assert (dungeon.land, dungeon.rock[0], dungeon.water) == (106, 52, None)
    assert {54, 55, 159, 206} <= dungeon.rock_tiles and not {64, 65, 66, 51} & dungeon.rock_tiles  # stone walls are built
    assert {69, 70} <= dungeon.foot_tiles and not {88, 89} & dungeon.foot_tiles  # ... and so are their shadows
    assert (forest.land, forest.water, swamp.land, swamp.water) == (109, 164, 103, 213)
    for terrain in (forest, swamp):  # every shore shape but the two diagonal ones, as before the grass shades
        assert len([shape for shape in terrain.plain if set(shape) <= {0, 1}]) == 14
    assert (forest.forest[255], swamp.forest[255]) == (94, 95)
    # lighter grass (119) and dark grass (168) lie in plain land; the lightest (122) only inside the lighter
    assert forest.inside == {1: 0, forest.corners[119][0]: 0, forest.corners[168][0]: 0,
                             forest.corners[122][0]: forest.corners[119][0]}
    assert swamp.land_tiles == {102, 103, 107, 108}  # four textures of one ground
    assert [forest.paths[sides] for sides in (10, 5, 3, 9, 6, 12)] == [197, 203, 209, 206, 207, 208]
    # where three paths meet (north 1, west 2, south 4, east 8); the signpost (248) is no piece of a path
    assert [forest.paths[sides] for sides in (7, 11, 13, 14)] == [213, 212, 210, 214] and 248 not in forest.path_links
    assert [swamp.paths[sides] for sides in (7, 11, 13, 14)] == [131, 130, 117, 129]


def test_the_brush_mostly_chooses_what_the_original_mappers_chose(game_archive):
    from war1edit.install import original_levels
    for tileset, terrain in enumerate(_terrains(game_archive)[:2]):
        same = total = 0
        for s in original_levels(game_archive, tileset):
            for y in range(64):
                for x in range(64):
                    shape = terrain._shape(s, x, y)
                    if shape and 1 in shape and s.flags[y * 64 + x] != 0x80:  # shores and open water
                        total += 1
                        same += terrain._pick(shape, terrain._neighbours(s, x, y)) == s.tiles[y * 64 + x]
        assert same > 0.85 * total > 1000, (tileset, same, total)


def test_real_bridges_come_out_like_the_originals(game_archive):
    from war1edit.scenario import Scenario
    forest = _terrains(game_archive)[0]

    def laid(x1, y1, x2, y2, w, h):
        s = Scenario.blank(117, 0, 109)
        assert forest.bridge(s, x1, y1, x2, y2)
        return [[s.tiles[(19 + r) * 64 + 10 + c] for c in range(w)] for r in range(h)]

    assert laid(10, 20, 17, 20, 8, 3) == [[256, 257, 258, 258, 259, 259, 260, 261],
                                          [275, 284, 285, 285, 307, 288, 286, 280],
                                          [293, 294, 295, 295, 296, 296, 297, 298]]
    assert laid(10, 20, 15, 20, 6, 3) == [[256, 257, 258, 259, 260, 261], [275, 284, 285, 288, 286, 280],
                                          [293, 294, 295, 296, 297, 298]]
    assert laid(11, 19, 11, 25, 3, 7) == [[252, 254, 255], [262, 263, 264], [272, 273, 274], [281, 282, 283],
                                          [290, 291, 292], [299, 301, 302], [308, 309, 310]]


def test_a_painted_landscape_fits_together(game_archive):
    import random
    from war1edit.scenario import Scenario
    from war1edit.terrain import RUIN_TILES
    for tileset, terrain in enumerate(_terrains(game_archive)[:2]):
        s, rng = Scenario.blank(117 + tileset, tileset, terrain.land), random.Random(3)
        kinds = [kind for kind in terrain.kinds if kind != "bridge"]
        for _ in range(900):
            terrain.paint(s, rng.randrange(64), rng.randrange(64), rng.choice(kinds))
        assert {tile for tile in s.tiles if tile in terrain.path_links} and terrain.water in s.tiles
        assert any(RUIN_TILES[tileset] <= tile < RUIN_TILES[tileset] + 9 for tile in s.tiles)
        c = terrain.corners
        for y in range(64):
            for x in range(63):
                a, b = c[s.tiles[y * 64 + x]], c[s.tiles[y * 64 + x + 1]]
                assert (a[1], a[3]) == (b[0], b[2]), (tileset, x, y)
        for y in range(63):
            for x in range(64):
                a, b = c[s.tiles[y * 64 + x]], c[s.tiles[(y + 1) * 64 + x]]
                assert (a[2], a[3]) == (b[0], b[1]), (tileset, x, y)
        assert all((flag == 0x80) == (terrain.usual_flag.get(tile) == 0x80) for tile, flag in zip(s.tiles, s.flags))


def test_real_woods_never_show_their_inside_at_an_edge(game_archive):
    """One click or a thin stroke must not leave bare 'inside of the wood' tiles next to open ground."""
    import random
    from war1edit.scenario import Scenario
    for tileset, terrain in enumerate(_terrains(game_archive)[:2]):
        s, rng = Scenario.blank(117 + tileset, tileset, terrain.land), random.Random(11)
        terrain.paint(s, 5, 5, "forest")
        for x in range(10, 20):
            terrain.paint(s, x, 30, "forest")
        for _ in range(400):
            terrain.paint(s, rng.randrange(64), rng.randrange(64), rng.choice(("forest", "forest", "land", "water")))
        inside = terrain.forest[255]
        for y in range(1, 63):
            for x in range(1, 63):
                if s.tiles[y * 64 + x] == inside:
                    assert all(s.flags[(y + dy) * 64 + x + dx] == 0x80 for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1))), (tileset, x, y)


def test_editing_beside_an_original_shore_keeps_its_shallows(game_archive):
    from war1edit.level import read_level
    forest = _terrains(game_archive)[0]
    s = read_level(game_archive, 117)
    assert s.tiles[28 * 64 + 47] == 143  # a lighter water tile the mapper put by the shore
    for x, y in ((49, 28), (50, 28), (50, 27)):
        forest.paint(s, x, y, "land")
    assert s.tiles[28 * 64 + 47] == 143


def test_a_cave_dug_with_the_brush_is_drawn_with_cave_tiles(game_archive):
    from war1edit.scenario import Scenario
    dungeon = _terrains(game_archive)[2]
    s = Scenario.blank(123, 2, dungeon.rock[0], 0x80)
    for x, y in [(x, y) for y in range(10, 16) for x in range(10, 20)] + [(x, 12) for x in range(20, 30)]:
        dungeon.paint(s, x, y, "land")
    opened = {(i % 64, i // 64) for i, flag in enumerate(s.flags) if flag == 0}
    assert opened == {(x, y) for y in range(10, 16) for x in range(10, 20)} | {(x, y) for y in (12, 13) for x in range(20, 30)}
    assert all(s.tiles[9 * 64 + x] in (54, 55) and s.tiles[10 * 64 + x] in (69, 70) for x in range(11, 19))  # the north wall
    assert all(tile in dungeon.rock_tiles for tile, flag in zip(s.tiles, s.flags) if flag == 0x80)
    assert all(tile == 106 or tile in dungeon.foot_tiles for tile, flag in zip(s.tiles, s.flags) if flag == 0)
    for x, y in sorted(opened):
        dungeon.paint(s, x, y, "rock")
    assert s == Scenario.blank(123, 2, dungeon.rock[0], 0x80)


def test_tables_of_ruins_and_decorations_fit_the_tilesets(game_archive):
    from PIL import ImageStat
    from war1edit.gfx import DECORATIONS, Assets
    from war1edit.level import tileset_of
    from war1edit.terrain import RUIN_TILES
    terrains = _terrains(game_archive)
    for tileset in range(3):
        slot = next(slot for slot in range(117, 141) if tileset_of(game_archive.get(slot)) == tileset)
        tiles = Assets.load(game_archive, game_archive.get(slot)).tiles
        chosen = DECORATIONS[tileset]
        assert len(set(chosen)) == len(chosen) > 10 and max(chosen) < len(tiles)
        terrain = terrains[tileset]
        assert not set(chosen) & (terrain.land_tiles | set(terrain.grounds.values()) | set(terrain.path_links))
        assert not set(chosen) & (terrain.rock_tiles | terrain.foot_tiles)  # or the cave brush would sweep them away
        if RUIN_TILES[tileset] is not None:  # burnt ground is dark: every ruin tile is darker than plain land
            dark = lambda tile: ImageStat.Stat(tiles[tile].convert("L")).mean[0]
            assert all(dark(RUIN_TILES[tileset] + part) < dark(terrain.land) for part in range(9))
            assert dark(RUIN_TILES[tileset] + 4) == min(dark(RUIN_TILES[tileset] + part) for part in range(9))  # the middle


def test_every_original_level_exports_to_warcraft_2(game_archive):
    import struct
    from test_export import road_reaches
    from war1edit.scenario import expand
    from collections import Counter
    from war1edit import pud
    from war1edit.export import export_pud
    from war1edit.gfx import Assets
    from war1edit.level import read_level, tileset_of
    terrains, assets = _terrains(game_archive), {}
    for slot in range(117, 141):
        tileset = tileset_of(game_archive.get(slot))
        if tileset not in assets:
            assets[tileset] = Assets.load(game_archive, game_archive.get(slot))
        s = read_level(game_archive, slot)
        spread = None
        for scale, compact in ((1, False), (2, False), (2, True)):
            data, notes = export_pud(s, terrains[tileset], assets[tileset].tiles, assets[tileset].footprints, scale, compact)
            sections = pud.parse_pud(data)
            tiles = struct.unpack(f"<{(64 * scale) ** 2}H", sections["MTXM"])
            assert all(pud.tile_corners(tile) or tile in pud.RUBBLE_TILES or pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles), slot
            if slot == 117:  # Humans 1 has a road junction beside its farm and town hall
                roads = expand(s.roads)
                assert len(roads) == 11
                if compact:  # the hall covers the four cells of the east branch
                    expected = {(82, y) for y in range(40, 47)}
                else:
                    expected = {(x * scale + dx, y * scale + dy) for x, y in roads for dy in range(scale) for dx in range(scale)}
                assert notes["roads"] == (4 if compact else 0)
                size = 64 * scale
                assert {(i % size, i // size) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES} == expected
            if slot == 140 and compact:  # Orcs 12: (49,28) outside the capital adjoins (49,29) in its gate
                rubble = {(i % 128, i // 128) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES}
                assert road_reaches(rubble, (99, 57), (100, 70), 16)
            if scale == 2 and not compact:
                spread = (sections["UNIT"], sum(pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles))
            elif compact:  # bases move closer together with their walls, and no piece of wall is lost on the way
                walls = sum(pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles)
                assert len(expand(s.walls)) <= walls <= spread[1] and (sections["UNIT"] != spread[0]) == (tileset < 2), slot
            units = [struct.unpack_from("<HHBBH", sections["UNIT"], i) for i in range(0, len(sections["UNIT"]), 8)]
            assert len(units) >= len(s.units) - notes["dropped"] + 1 and (scale == 1 or notes["moved"] <= (len(s.units) // 5 if compact else 2)), (slot, scale, notes)
            # twice the size leaves room for all; a base kept at its own size nudges a few of the units among its buildings
            if tileset < 2:  # the land of every outdoor level is mostly grass, with water and woods where they were
                kinds = Counter(kind for tile in tiles for kind in (pud.tile_corners(tile) or ()))
                assert kinds[pud.LIGHT_GRASS] > kinds[pud.LIGHT_COAST] > 0 and kinds[pud.FOREST] > 0, (slot, kinds)


def test_the_capital_in_the_last_missions_stays_together(game_archive):
    import struct
    from war1edit import pud
    from war1edit.export import _bases, export_pud
    from war1edit.gfx import FIRST_BUILDING, Assets
    from war1edit.level import read_level
    from war1edit.scenario import GOLD_MINE
    for slot in (139, 140):  # the enemy capital, player 3, with Stormwind Keep or Blackrock Spire
        s, assets = read_level(game_archive, slot), Assets.load(game_archive, game_archive.get(slot))
        capital = {i for i, u in enumerate(s.units) if u.player == 3 and FIRST_BUILDING <= u.type < GOLD_MINE}
        assert [len(capital & set(base)) for base, _, _ in _bases(s, assets.footprints, ()) if capital & set(base)] == [len(capital)]
        width = []
        for compact in (False, True):
            data, notes = export_pud(s, _terrains(game_archive)[s.tileset], assets.tiles, assets.footprints, 2, compact)
            unit = pud.parse_pud(data)["UNIT"]
            xs = [x for x, y, kind, player, _ in (struct.unpack_from("<HHBBH", unit, i) for i in range(0, len(unit), 8))
                  if player == 3 and kind in pud.UNIT_SIZE and pud.UNIT_SIZE[kind][0] > 1]
            width.append(max(xs) - min(xs))
        assert width[1] < width[0] * 0.8, (slot, width)  # kept at its own size, not spread out twice as wide


def test_a_scenario_can_choose_its_own_victory(game_archive):
    """The game reads the mission's goal from the level description (word 0x8E; 0x92 counts heroes to bring out)."""
    import struct
    from dataclasses import replace
    from war1edit.level import build_info, read_level
    template = game_archive.get(119)  # Humans 2: "destroy every enemy" plus the AI timing bit, 0x42
    s = read_level(game_archive, 119)
    assert struct.unpack_from("<H", template, 0x8E)[0] == 0x42
    word = lambda info: struct.unpack_from("<2H", info, 0x8E)[0]
    assert build_info(template, s) == template  # None: the slot's own goal, byte for byte
    assert word(build_info(template, replace(s, victory=1))) == 0x41  # build: the AI bit stays
    rescue = build_info(template, replace(s, victory=6, heroes=2))
    assert word(rescue) == 0x46 and struct.unpack_from("<H", rescue, 0x92)[0] == 2


def test_inherited_rescue_goals(game_archive):
    from war1edit.install import check
    from war1edit.level import read_level, victory_rule
    for slot, goal in ((123, 4), (132, 6)):  # Humans 4 and Orcs 8
        s = read_level(game_archive, slot)
        rule = victory_rule(game_archive.get(slot))
        assert s.victory is None and rule == (goal, 1)
        hero = next(u for u in s.units if u.type in (15, 18))
        assert hero.player == 4  # a captive at the start of the original mission
        s.units = [hero]
        assert ("warn.no_heroes", {"n": 1}) in check(s, {}, rule)
        hero.player = 0
        assert check(s, {}, rule) == []
        s.flags = [flag & ~0x20 for flag in s.flags]
        assert check(s, {}, rule) == [("warn.no_exit", {})]
