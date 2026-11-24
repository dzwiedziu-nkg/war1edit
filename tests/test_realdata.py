"""Checks against the user's own DATA.WAR. Skipped when the game is not available."""


def test_archive_decodes_everything(game_blob, game_archive):
    arc = game_archive
    assert len(arc) >= 583
    for i in range(len(arc)):
        arc.get(i)
    assert arc.to_bytes() == game_blob


def test_all_levels_roundtrip(game_archive):
    from war1edit.level import (briefing_entry, build_briefing, build_info, build_passable,
                                build_terrain, read_level, refs)
    from war1edit.scenario import SLOTS
    for slot in SLOTS:
        s = read_level(game_archive, slot)
        info = game_archive.get(slot)
        assert build_info(info, s) == info, slot
        assert build_terrain(s) == game_archive.get(refs(info).terrain), slot
        assert build_passable(s) == game_archive.get(refs(info).passable), slot
        assert build_briefing(s) == game_archive.get(briefing_entry(slot)), slot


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
    from war1edit.level import read_level
    found = {}
    for slot in range(117, 141):
        a = Assets.load(game_archive, game_archive.get(slot))
        keys = [key for key, _ in check(read_level(game_archive, slot), a.footprints)]
        if keys:
            found[slot] = keys
    # the original maps have a handful of quirks: two overlapping units, four units placed inside walls or trees
    assert found == {124: ["warn.on_blocked"], 130: ["warn.overlap"], 132: ["warn.on_blocked"],
                     134: ["warn.overlap"], 138: ["warn.on_blocked", "warn.on_blocked"]}


def _terrains(game_archive):
    from war1edit.install import original_levels
    from war1edit.terrain import Terrain
    return [Terrain.learn(original_levels(game_archive, tileset)) for tileset in range(3)]


def test_terrain_rules_of_the_real_tilesets(game_archive):
    forest, swamp, dungeon = _terrains(game_archive)
    assert forest.kinds == ("land", "water", "ground:119", "ground:122", "ground:168", "forest", "path", "bridge")
    assert swamp.kinds == ("land", "water", "ground:209", "ground:257", "forest", "path", "bridge")
    assert dungeon.kinds == ("land",)  # no lakes or woods down there, and its walls follow no simple rule
    assert (forest.land, forest.water, swamp.land, swamp.water) == (109, 164, 103, 213)
    for terrain in (forest, swamp):  # every shore shape but the two diagonal ones, as before the grass shades
        assert len([shape for shape in terrain.plain if set(shape) <= {0, 1}]) == 14
    assert (forest.forest[255], swamp.forest[255]) == (94, 95)
    # lighter grass (119) and dark grass (168) lie in plain land; the lightest (122) only inside the lighter
    assert forest.inside == {1: 0, forest.corners[119][0]: 0, forest.corners[168][0]: 0,
                             forest.corners[122][0]: forest.corners[119][0]}
    assert swamp.land_tiles == {102, 103, 107, 108}  # four textures of one ground
    assert [forest.paths[sides] for sides in (10, 5, 3, 9, 6, 12)] == [197, 203, 209, 206, 207, 208]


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
    for tileset, terrain in enumerate(_terrains(game_archive)[:2]):
        s, rng = Scenario.blank(117 + tileset, tileset, terrain.land), random.Random(3)
        kinds = [kind for kind in terrain.kinds if kind != "bridge"]
        for _ in range(900):
            terrain.paint(s, rng.randrange(64), rng.randrange(64), rng.choice(kinds))
        assert {tile for tile in s.tiles if tile in terrain.path_links} and terrain.water in s.tiles
        c = terrain.corners
        for y in range(64):
            for x in range(63):
                a, b = c[s.tiles[y * 64 + x]], c[s.tiles[y * 64 + x + 1]]
                assert (a[1], a[3]) == (b[0], b[2]), (tileset, x, y)
        for y in range(63):
            for x in range(64):
                a, b = c[s.tiles[y * 64 + x]], c[s.tiles[(y + 1) * 64 + x]]
                assert (a[2], a[3]) == (b[0], b[1]), (tileset, x, y)
        assert all((flag == 0x80) == (terrain.usual_flag[tile] == 0x80) for tile, flag in zip(s.tiles, s.flags))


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
