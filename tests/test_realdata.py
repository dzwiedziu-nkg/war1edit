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
