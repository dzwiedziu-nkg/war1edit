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
