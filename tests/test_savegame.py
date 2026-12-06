"""Saved games of the stock DOS game: read, changed and written back. The first tests use a made-up save laid out
as the research describes; the last compare with real saves that the game was seen to load, when they are around."""
import json
import os
import random
import struct
from pathlib import Path

import pytest

from war1edit.install import InstallError
from war1edit.savegame import SIZE, Save, checksum

LEVEL, FLAGS, GRID, FOG, POOL = 0x5AA, 0x3362, 0x5362, 0x9362, 0xB362
TILES, FREE = 0x1362, 0xFFFFFFFF


def test_a_save_reads_and_writes_back_byte_for_byte(fake_save):
    save = Save(fake_save)
    assert save.to_bytes() == fake_save
    assert (save.name, save.slot, save.race, save.gold, save.lumber) == ("test", 117, 0, 1000, 400)
    assert save.objectives == "destroy\nall" and save.victory == (0x42 & 0x97, 0)
    assert [(u.slot, u.type, u.owner, u.x, u.y, u.hp, u.mana) for u in save.units()] == [
        (0, 0, 0, 10, 10, 60, None), (1, 10, 0, 12, 10, 40, 85), (2, 8, 1, 20, 20, 60, None),
        (3, 32, 1, 30, 30, 400, None), (4, 0, 0, 40, 40, 60, None), (5, 1, 1, 22, 20, 60, None),
        (6, 14, 0, 14, 10, 150, 85)]
    assert save.tiles[0] == 5 and save.flags[9 * 64 + 9] == 0x80 and save.flags[10 * 64 + 10] == 0


@pytest.mark.parametrize("damage, key", [
    (lambda b: b + bytes(115226 - SIZE), "err.save_format"),  # as long as a patched game's, marked as stock
    (lambda b: b[:-1], "err.save_format"),
    (lambda b: b[:0x28] + b"WarX" + b[0x2C:], "err.save_format"),
    (lambda b: b[:0x2C] + b"\x42" + b[0x2D:], "err.save_format"),
    (lambda b: b[:0x2E] + b"\x01" + b[0x2F:], "err.save_format"),  # a two-player game
    (lambda b: b[:-4] + bytes([b[-4] ^ 1]) + b[-3:], "err.save_format"),  # the checksum no longer fits
    (lambda b: b[:LEVEL + 0x84] + b"\x02" + b[LEVEL + 0x85:], "err.save_format"),  # a race the game does not have
])
def test_anything_but_a_stock_single_player_save_is_refused(fake_save, damage, key):
    with pytest.raises(InstallError) as refusal:
        Save(damage(fake_save))
    assert refusal.value.key == key


def test_gold_lumber_hit_points_and_mana(fake_save):
    save = Save(fake_save)
    save.set_resources(4567, 2345)
    save.set_hp(0, 23)
    save.set_mana(1, 199)
    save.set_mana(6, 255)  # Medivh is a caster too
    again = Save(save.to_bytes())  # the checksum fits again
    assert (again.gold, again.lumber) == (4567, 2345)
    assert [(u.hp, u.mana) for u in again.units()][:2] == [(23, None), (40, 199)]
    changed = [i for i, (a, b) in enumerate(zip(fake_save, again.to_bytes())) if a != b]
    assert set(changed) <= {0x20, 0x21, 0x22, 0x23, LEVEL + 0x5C, LEVEL + 0x5D, LEVEL + 0x70, LEVEL + 0x71,
                            POOL + 0x16, POOL + 92 + 0x1A, POOL + 6 * 92 + 0x1A}
    for change in (lambda: save.set_hp(0, 61), lambda: save.set_hp(0, 0), lambda: save.set_mana(0, 10),
                   lambda: save.set_mana(1, 256), lambda: save.set_hp(3, 100), lambda: save.set_hp(99, 5),
                   lambda: save.set_resources(-1, 0)):
        with pytest.raises(InstallError):
            change()


def test_the_whole_map_becomes_explored_for_the_player_only(fake_save):
    save = Save(fake_save)
    save.reveal()
    fog = struct.unpack_from("<4096H", save.to_bytes(), FOG)
    assert set(fog) == {0x0A00}


def test_objectives_are_replaced_in_place_and_cannot_grow(fake_save):
    save = Save(fake_save)
    save.set_objectives("Hold farm")
    assert Save(save.to_bytes()).objectives == "Hold farm"
    at = LEVEL + struct.unpack_from("<H", fake_save, LEVEL + 0x94)[0]
    assert save.to_bytes()[at:at + 12] == b"Hold farm\0l\0"  # the rest of the old text stays behind the new end
    with pytest.raises(InstallError) as refusal:
        save.set_objectives("destroy them all")
    assert refusal.value.key == "err.save_text" and refusal.value.details["limit"] == 11


def test_an_idle_unit_moves_with_its_cell_and_its_mark_on_the_map(fake_save):
    save = Save(fake_save)
    save.move(0, 11, 12)
    out = save.to_bytes()
    assert [(u.x, u.y) for u in save.units()][0] == (11, 12)
    def at(layout, offset):
        return struct.unpack_from(layout, out, offset)

    assert at("<HH", POOL) == (176, 192) and at("<HH", POOL + 0x3E) == (11, 12)
    old, new = 10 * 64 + 10, 12 * 64 + 11
    assert (at("<I", GRID + 4 * old), at("<I", GRID + 4 * new)) == ((FREE,), (0,))
    assert (at("<H", FLAGS + 2 * old), at("<H", FLAGS + 2 * new)) == ((0,), (0x100,))
    for x, y in ((12, 10), (9, 9), (10, 9), (64, 0), (30, 31)):  # a unit, a tree, a road, off the map, a farm
        with pytest.raises(InstallError) as refusal:
            save.move(0, x, y)
        assert refusal.value.key == "err.save_cell"
    for slot in (4, 150):  # on the march, an empty slot
        with pytest.raises(InstallError) as refusal:
            save.move(slot, 50, 50)
        assert refusal.value.key in ("err.save_busy", "err.save_unit")
    assert save.to_bytes() == out  # a refused change changes nothing


def test_a_unit_another_one_remembers_is_left_alone(fake_save):
    data = bytearray(fake_save)
    struct.pack_into("<I", data, POOL + 5 * 92 + 0x52, 0 * 92)  # the grunt's target is the footman in slot 0
    struct.pack_into("<I", data, 0x20, checksum(data))
    save = Save(bytes(data))
    for change in (lambda: save.move(0, 11, 12), lambda: save.remove(0)):
        with pytest.raises(InstallError) as refusal:
            change()
        assert refusal.value.key == "err.save_busy"


def test_a_unit_is_removed_and_its_slot_is_free_for_a_new_one(fake_save, save_unit):
    save = Save(fake_save)
    save.remove(0)
    assert [u.slot for u in save.units()] == [1, 2, 3, 4, 5, 6]
    out = save.to_bytes()
    assert struct.unpack_from("<I", out, GRID + 4 * (10 * 64 + 10))[0] == FREE
    assert out[POOL:POOL + 92] == bytes(16) + b"\x01" + bytes(75)
    assert save.add_unit(12, 11, 11) == 0  # a cleric, in the first free slot
    cleric = save.units()[0]
    assert (cleric.type, cleric.owner, cleric.x, cleric.y, cleric.hp, cleric.mana) == (12, 0, 11, 11, 40, 85)
    added, expected = save.to_bytes()[POOL:POOL + 92], bytes(save_unit(12, 0, 11, 11, 40))
    assert added[:4] + added[6:] == expected[:4] + expected[6:]  # all but where its idle animation starts
    assert struct.unpack_from("<H", added, 4)[0] == 1559
    for kind, x, y, key in ((1, 5, 5, "err.save_kind"), (14, 5, 5, "err.save_kind"), (0, 12, 10, "err.save_cell")):
        with pytest.raises(InstallError) as refusal:
            save.add_unit(kind, x, y)  # an orc for a human player, a character, an occupied cell
        assert refusal.value.key == key


def test_a_full_pool_takes_no_new_unit(fake_save):
    data = bytearray(fake_save)
    for slot in range(7, 200):
        struct.pack_into("<H", data, POOL + 92 * slot + 0x10, 0x200)  # kept by the game, not free
    struct.pack_into("<I", data, 0x20, checksum(data))
    with pytest.raises(InstallError) as refusal:
        Save(bytes(data)).add_unit(0, 5, 5)
    assert refusal.value.key == "err.save_full"


def test_an_enemy_unit_or_farm_of_the_players_race_changes_sides(fake_save):
    save = Save(fake_save)
    save.take_over(2)
    save.take_over(3)
    out = save.to_bytes()
    assert [(u.slot, u.owner) for u in save.units()][2:4] == [(2, 0), (3, 0)]
    assert out[POOL + 2 * 92 + 0x1D] == 17 and out[POOL + 3 * 92 + 0x1D] == 65  # the player's picture of each
    assert struct.unpack_from("<H", out, POOL + 2 * 92 + 0x10)[0] == 0x480
    assert struct.unpack_from("<H", out, POOL + 3 * 92 + 0x4A)[0] == 0  # the computer's building timer
    assert {struct.unpack_from("<H", out, FLAGS + 2 * ((30 + dy) * 64 + 30 + dx))[0]
            for dx in (0, 1) for dy in (0, 1)} == {0x1200}
    for slot in (0, 5, 2):  # the player's own, an orc for a human player, taken over already
        with pytest.raises(InstallError) as refusal:
            save.take_over(slot)
        assert refusal.value.key == "err.save_owner"


def test_a_free_natural_cell_gets_another_tile_and_passability(fake_save):
    save = Save(fake_save)
    save.set_cell(5, 6, 20, 0x40, 30)  # the tileset has 30 tiles
    out = save.to_bytes()
    cell = 6 * 64 + 5
    assert struct.unpack_from("<H", out, TILES + 2 * cell)[0] == 0xF800 | 20  # the upper bits are the game's
    assert struct.unpack_from("<H", out, FLAGS + 2 * cell)[0] == 0x40 and save.tiles[cell] == 20
    for x, y, tile, flag in ((10, 10, 5, 0), (10, 9, 5, 0), (5, 5, 30, 0), (5, 5, 5, 0x01), (5, 5, 5, 0x100)):
        with pytest.raises(InstallError) as refusal:
            save.set_cell(x, y, tile, flag, 30)  # under a unit, on a road, no such tile, bits that are not terrain
        assert refusal.value.key == "err.save_terrain"


def test_the_victory_rule_changes_and_the_computers_bits_stay(fake_save):
    save = Save(fake_save)
    save.set_victory(4, 2)
    out = save.to_bytes()
    assert struct.unpack_from("<H", out, LEVEL + 0x8E)[0] == 0x44  # 0x40 was there: the computer's
    assert struct.unpack_from("<H", out, LEVEL + 0x92)[0] == 2
    assert save.victory == (4, 2)
    with pytest.raises(InstallError):
        save.set_victory(3, 0)


REAL = Path(os.environ.get("WAR1EDIT_SAVES", Path(__file__).parent.parent / "docs" / "saves"))
real = pytest.mark.skipif(not (REAL / "base.sav").exists(), reason="no real saves: set WAR1EDIT_SAVES")


@real
def test_real_saves_round_trip():
    for name in ("base", "h6", "caster", "smith", "prior-orc2", "prior-victory", "research-funds"):
        blob = (REAL / f"{name}.sav").read_bytes()
        save = Save(blob)
        assert save.to_bytes() == blob, name
        assert all(0 <= u.x < 64 and 0 <= u.y < 64 and u.hp > 0 for u in save.units()), name
    assert (Save((REAL / "base.sav").read_bytes()).slot, Save((REAL / "h6.sav").read_bytes()).slot) == (117, 127)


@real
def test_changes_come_out_as_the_files_the_game_was_seen_to_load():
    """The research (docs/save-notes.md) loaded each of these in DOSBox and looked at the game's memory."""
    def changed(source, change):
        save = Save((REAL / f"{source}.sav").read_bytes())
        change(save)
        return save.to_bytes()

    def shore(save):
        save.set_cell(38, 20, save.tiles[58], 0x40, 311)
        save.reveal()

    for result, source, change in (
            ("A", "base", lambda s: s.set_resources(4567, 2345)),
            ("C", "base", lambda s: s.move(6, 38, 20)),
            ("D-remove", "base", lambda s: s.remove(6)),
            ("D-add", "base", lambda s: s.add_unit(10, 38, 20)),
            ("F", "base", shore),
            ("B-owner", "h6", lambda s: s.take_over(55)),
            ("E", "h6", lambda s: s.take_over(36)),
            ("G-text", "base", lambda s: s.set_objectives("Hold farm")),
            ("G-only", "base", lambda s: s.set_victory(4, 0)),
            ("B-hp", "caster", lambda s: (s.set_hp(18, 23), s.set_mana(18, 199)))):
        assert changed(source, change) == (REAL / f"{result}.sav").read_bytes(), result


def _resealed(data) -> bytes:
    struct.pack_into("<I", data, 0x20, checksum(data))
    return bytes(data)


def test_a_change_refused_half_way_leaves_every_byte_as_it_was(fake_save):
    save = Save(fake_save)

    def both():
        save.set_hp(1, 23)
        save.set_mana(1, 256)

    for change in (lambda: save.together(both), lambda: save.add_unit(0.0, 5, 5), lambda: save.set_hp(0, 59.0)):
        with pytest.raises(Exception):
            change()
        assert save.to_bytes() == fake_save


def test_cells_off_the_map_are_never_taken_for_cells_on_it(fake_save):
    save = Save(fake_save)
    with pytest.raises(InstallError) as refusal:
        save.move(0, 74, 9)  # 9 * 64 + 74 is the footman's own cell
    assert refusal.value.key == "err.save_cell" and save.to_bytes() == fake_save


def test_a_free_slot_something_still_points_at_is_not_reused(fake_save):
    data = bytearray(fake_save)
    struct.pack_into("<I", data, POOL + 5 * 92 + 0x52, 7 * 92)  # the grunt's target is slot 7, the first free one
    save = Save(_resealed(data))
    with pytest.raises(InstallError) as refusal:
        save.add_unit(0, 5, 5)
    assert refusal.value.key == "err.save_odd" and save.to_bytes() == _resealed(data)


def test_a_record_with_an_owner_the_game_does_not_have_is_not_listed(fake_save):
    data = bytearray(fake_save)
    data[POOL + 0x1E] = 5
    assert [u.slot for u in Save(_resealed(data)).units()] == [1, 2, 3, 4, 5, 6]


@pytest.mark.parametrize("offset", [0, 0xCA, 3000, 2999])
def test_a_save_without_a_text_of_its_own_gets_none(fake_save, offset):
    data = bytearray(fake_save)
    # 0: the game's built-in text; 0xCA: inside the header, where the next mission is; the others: past the level
    struct.pack_into("<H", data, LEVEL + 0x94, offset)
    data[LEVEL + 2999] = 0x41
    save = Save(_resealed(data))
    assert save.objectives == ""
    for text in ("", "Z"):
        with pytest.raises(InstallError) as refusal:
            save.set_objectives(text)
        assert refusal.value.key == "err.save_text" and save.to_bytes() == _resealed(data)


def test_a_game_with_a_victory_rule_of_another_kind_keeps_it(fake_save):
    data = bytearray(fake_save)
    data[LEVEL + 0x8E] |= 0x20  # the two-sided rule of a custom game goes before the others
    save = Save(_resealed(data))
    with pytest.raises(InstallError) as refusal:
        save.set_victory(2, 0)
    assert refusal.value.key == "err.save_victory"


PATCHED = {"units": (3000, 712, b"\x44\x00", 115226), "level": (8192, 712, b"\x44\x01", 120418)}


@pytest.mark.parametrize("patches", ["units", "level"])
def test_a_save_of_a_patched_game_is_read_and_changed_like_a_stock_one(fake_save, fake_saves, patches):
    level, slots, version, size = PATCHED[patches]
    blob = fake_saves(level, slots, version)
    assert len(blob) == size and Save(blob).to_bytes() == blob
    results = []
    for data in (blob, fake_save):  # the same changes to both: all that differs is where things are in the file
        save = Save(data)
        save.set_resources(4567, 2345)
        save.set_hp(0, 23)
        save.set_objectives("Hold farm")
        save.set_victory(4, 2)
        save.reveal()
        save.move(0, 11, 12)
        save.take_over(2)
        save.take_over(3)
        save.remove(5)
        save.set_cell(5, 6, 20, 0x40, 30)
        assert save.add_unit(12, 11, 11) == 5
        again = Save(save.to_bytes())
        results.append((again.name, again.slot, again.race, again.gold, again.lumber, again.objectives, again.victory,
                        again.units(), again.tiles, again.flags))
    assert results[0] == results[1] and results[0][3:7] == (4567, 2345, "Hold farm", (4, 2))


def test_the_last_of_712_slots_is_used_like_the_first(fake_saves):
    level, slots, version, size = PATCHED["units"]
    data = bytearray(fake_saves(level, slots, version))
    pool = size - 3800 - 92 * slots
    for slot in range(7, 711):
        struct.pack_into("<H", data, pool + 92 * slot + 0x10, 0x200)  # kept by the game, not free
    save = Save(_resealed(data))
    assert save.add_unit(0, 5, 5) == 711
    save.move(711, 6, 5)
    save.set_hp(711, 7)
    last = Save(save.to_bytes()).units()[-1]
    assert (last.slot, last.x, last.y, last.hp) == (711, 6, 5, 7)
    with pytest.raises(InstallError) as refusal:
        save.add_unit(0, 7, 7)
    assert refusal.value.key == "err.save_full"


@pytest.mark.parametrize("size, version", [(115226, b"\x44\x01"), (120418, b"\x44\x00"), (120418, b"\x43\x00")])
def test_a_size_that_does_not_go_with_its_format_is_refused(fake_saves, size, version):
    level, slots, _, _ = PATCHED["units" if size == 115226 else "level"]
    with pytest.raises(InstallError) as refusal:
        Save(fake_saves(level, slots, version))
    assert refusal.value.key == "err.save_format"


@real
def test_real_saves_of_patched_games_round_trip_and_crossed_ones_are_refused():
    for name, units in (("units-pool", 402), ("units-full", 712), ("level-full", 712), ("level-route", 712)):
        blob = (REAL / f"{name}.sav").read_bytes()
        save = Save(blob)
        assert save.to_bytes() == blob, name
        assert len(save.units()) == units, name
        assert all(0 <= u.x < 64 and 0 <= u.y < 64 for u in save.units()), name
    for name in ("crossed-short", "crossed-long"):  # the game refuses these two as well
        with pytest.raises(InstallError):
            Save((REAL / f"{name}.sav").read_bytes())


def test_hit_points_follow_the_numbers_of_the_game_the_save_is_from(fake_save):
    from war1edit.savegame import MAX_HP
    footman = next(u for u in Save(fake_save).units() if u.type == 0 and u.owner == 0)
    with pytest.raises(InstallError):
        Save(fake_save).set_hp(footman.slot, 75)
    changed = Save(fake_save, max_hp=[75, *MAX_HP[1:]])  # a game whose footman was given 75
    changed.set_hp(footman.slot, 75)
    assert next(u for u in changed.units() if u.slot == footman.slot).hp == 75
    with pytest.raises(InstallError):
        changed.set_hp(footman.slot, 76)
    broken = Save(fake_save, max_hp=[0, *MAX_HP[1:]])  # a game file with no hit points for him: the stock number
    broken.set_hp(footman.slot, 60)
    with pytest.raises(InstallError):
        broken.set_hp(footman.slot, 61)


def test_every_save_edit_matches_its_evidence_file():
    directory = os.environ.get("WAR1EDIT_SAVES2")
    if not directory or not Path(directory).is_dir():
        pytest.skip("set WAR1EDIT_SAVES2 to replay the save edit recipes")
    directory = Path(directory)
    recipes = json.loads((directory / "recipes.json").read_text())
    for name, recipe in recipes.items():
        save = Save((directory / (recipe["parent"] + ".sav")).read_bytes())
        edits = {"move": save.move, "remove": save.remove, "add_unit": save.add_unit,
                 "add_building": save.add_building, "change_owner": save.set_owner, "take_ownership": save.take_over,
                 "change_type": save.change_type, "make_idle": save.make_idle, "request_job_cancel": save.cancel_job,
                 "release_worker": save.release_worker, "resources": save.set_resources}
        for op, args, kwargs in recipe["steps"]:
            if op in ("setup_word", "setup_byte"):
                struct.pack_into("<H" if op == "setup_word" else "<B", save._raw, *args)
            elif op == "vitals":
                for field, value in kwargs.items():
                    {"hp": save.set_hp, "mana": save.set_mana}[field](*args, value)
            else:
                edits[op](*args, **kwargs)
        assert save.to_bytes() == (directory / (name + ".sav")).read_bytes(), name


STATE, EFFECTS = LEVEL + 3000, POOL + 200 * 92


def edited(save, *fields):
    """Prepare a synthetic game state that would normally arise during play."""
    data = bytearray(save.to_bytes())
    for fmt, offset, *values in fields:
        struct.pack_into("<" + fmt, data, offset, *values)
    return Save(_resealed(data))


def refused(save, key, change, *args, **kwargs):
    before = save.to_bytes()
    with pytest.raises(InstallError) as refusal:
        change(*args, **kwargs)
    assert refusal.value.key == "err.save_" + key
    assert save.to_bytes() == before


def test_timed_summon_and_computer_catapult(fake_save):
    save = Save(fake_save)
    slot = save.add_unit(21, 3, 3, owner=3, summoned=True)
    save.move(slot, 3, 4)
    save.set_owner(slot, 2)
    at = POOL + slot * 92
    out = save.to_bytes()
    assert struct.unpack_from("<HH", out, at + 0x10) == (0x80, 4)
    assert (out[at + 0x1A], out[at + 0x48], out[at + 0x1D]) == (255, 45, 42)
    save.remove(slot)
    assert save.add_unit(5, 3, 3, 1) == slot
    assert struct.unpack_from("<H", save.to_bytes(), at + 0x10)[0] == 0x80
    save = edited(save, ("H", STATE + 6, 0x8D))
    assert save.add_unit(5, 5, 5, 1) == slot + 1
    assert struct.unpack_from("<H", save.to_bytes(), at + 92 + 0x10)[0] == 0x480


def test_rescuing_a_wounded_captive(fake_save):
    save = edited(Save(fake_save), ("H", STATE + 6, 0x7D))
    slot = save.add_unit(16, 3, 4, 4)
    save.move(slot, 4, 4)
    assert save.units()[-1].hp == 5
    save.set_owner(slot, 0)
    out = save.to_bytes()
    at = POOL + 92 * slot
    assert out[at + 0x1B:at + 0x20] == bytes((8, 8, 17, 0, 2))
    assert out[at + 0x46] == 16 and out[LEVEL + 0xDA] & 1
    assert struct.unpack_from("<5H", out, STATE + 0xD8) == (65535,) * 5
    assert struct.unpack_from("<I", out, STATE + 0xCE)[0] == 1


@pytest.mark.parametrize("kind, owner, summoned", [
    (20, 1, False), (29, 1, False), (30, 0, False), (19, 0, False), (15, 0, False), (14, 1, False),
    (0, 0, True), (31, 4, True), (32, 0, False), (1.0, 1, False),
])
def test_unit_requires_stock_art_and_a_supported_summon(fake_save, kind, owner, summoned):
    save = Save(fake_save)
    refused(save, "kind", save.add_unit, kind, 2, 2, owner, summoned=summoned)


def test_buildings_mines_and_retained_sites(fake_save):
    save = Save(fake_save)
    slot = save.add_building(45, 60, 62, owner=1)
    save.move(slot, 61, 62)  # a kennel is three cells wide and only two deep
    save.set_owner(slot, 3)
    refused(save, "cell", save.move, slot, 62, 62)
    save.remove(slot)
    assert save.add_building(50, 5, 5, gold=321) == slot
    save.set_owner(slot, 2)
    save.move(slot, 6, 6)
    assert struct.unpack_from("<I", save.to_bytes(), POOL + slot * 92 + 0x54)[0] == 321
    refused(save, "owner", save.set_owner, slot, 0)
    for gold in (None, 0, -1, 2**31):
        refused(save, "gold", save.add_building, 50, 2, 2, gold=gold)
    refused(save, "gold", save.add_building, 32, 2, 2, gold=100)
    refused(save, "kind", save.add_building, 48, 2, 2)
    refused(save, "owner", save.add_building, 32, 2, 2, owner=5)
    ruin = POOL + (slot + 1) * 92
    save = edited(save, ("H", ruin + 0x10, 0x200), ("B", ruin + 0x1B, 32), ("HH", ruin + 10, 3, 3),
                  ("I", ruin + 0x3A, FREE), ("I", ruin + 0x46, FREE), ("I", ruin + 0x58, FREE))
    refused(save, "cell", save.add_building, 34, 1, 1)
    refused(save, "unit", save.remove, slot + 1)
    refused(save, "cell", save.add_building, 32, 9, 8)


def test_hall_sites_and_worker_dependencies(fake_save):
    save = edited(Save(fake_save), ("H", LEVEL + 0x86, 0))
    slot = save.add_building(40, 2, 2)
    refused(save, "hall", save.add_building, 40, 5, 5)
    save.set_owner(slot, 1)
    save.move(slot, 3, 4)
    out = save.to_bytes()
    assert struct.unpack_from("<HH", out, STATE + 0xEC) == (2, 2)
    for offset in (0xEC, 0x90, 0xA4):
        assert struct.unpack_from("<HH", out, STATE + offset + 4) == (3, 4)
    worker = save.add_unit(2, 7, 7, 1)
    busy = edited(save, ("H", POOL + worker * 92 + 0x12, 1))
    refused(busy, "hall", busy.remove, slot)
    save.remove(slot)
    assert save.to_bytes()[STATE:STATE + 512] == out[STATE:STATE + 512]


def test_type_replacement_keeps_the_slot_and_rolls_back_a_larger_footprint(fake_save):
    save = Save(fake_save, max_hp=(75,) * 32)
    save.remove(0)
    save.change_type(1, 0)
    assert (save.units()[0].slot, save.units()[0].hp) == (1, 75)
    slot = save.add_building(32, 5, 5)
    other = save.add_unit(0, 7, 7)
    refused(save, "cell", save.change_type, slot, 34)
    save.remove(other)
    save.change_type(slot, 34)
    building = next(u for u in save.units() if u.slot == slot)
    assert (building.type, building.hp) == (34, 800)
    refused(save, "kind", save.change_type, slot, 0)
    refused(save, "kind", save.change_type, slot, 50)
    refused(save, "kind", save.change_type, 1, 20)


@pytest.mark.parametrize("slot, order, follow, harvest", [(4, 3, 31, 0), (0, 6, 31, 0), (1, 19, 31, 0),
                                                          (7, 3, 10, 0x80), (7, 10, 31, 0x40)])
def test_stop_field_orders_preserves_spells_and_snaps_to_the_grid(fake_save, slot, order, follow, harvest):
    save = Save(fake_save)
    save.add_unit(2, 2, 2)
    at = POOL + slot * 92
    save = edited(save, ("3B", at + 31, order, 2 if order == 19 else 31, follow), ("H", at, 55),
                  ("I", at + 0x52, 3 * 92), ("H", at + 0x36, 27), ("B", at + 0x49, harvest),
                  ("B", at + 0x22, 7), ("B", at + 0x4C, 4))
    save.make_idle(slot)
    out = save.to_bytes()
    x, y = struct.unpack_from("<HH", out, at + 10)
    assert struct.unpack_from("<HH", out, at) == (16 * x, 16 * y)
    assert out[at + 31:at + 34] == bytes((2, 31, 31))
    assert out[at + 0x22:at + 0x36] == bytes(20) and out[at + 0x4C:at + 0x52] == bytes(6)
    save.move(slot, 4, 4)
    assert save.to_bytes()[at + 0x36] == 27 and save.to_bytes()[at + 0x49] == 0
    refused(save, "busy", save.change_type, slot, 12)


@pytest.mark.parametrize("offset, fmt, value", [(0x12, "H", 1), (0x14, "H", 1), (0x20, "B", 3),
                                               (0x21, "B", 2), (0x42, "I", 92), (0x49, "B", 0xA0),
                                               (0x0E, "B", 0x10), (0x10, "H", 0x488), (0x16, "H", 0)])
def test_unsettled_field_orders_are_refused(fake_save, offset, fmt, value):
    save = edited(Save(fake_save), (fmt, POOL + 4 * 92 + offset, value))
    refused(save, "busy", save.make_idle, 4)


@pytest.mark.parametrize("fmt, offset, value", [
    ("I", GRID, 1), ("I", GRID, 7 * 92), ("I", GRID + 4 * 650, FREE),
    ("I", POOL + 0x42, 7 * 92), ("I", POOL + 0x52, 200 * 92),
    ("I", POOL + 3 * 92 + 0x46, 50), ("I", POOL + 3 * 92 + 0x58, 38),
    ("B", POOL + 0x1E, 5), ("B", POOL + 0x1B, 52),
])
def test_dangling_references_roll_back_a_change_elsewhere_on_the_map(fake_save, fmt, offset, value):
    save = edited(Save(fake_save), (fmt, offset, value))
    refused(save, "odd", save.add_unit, 0, 60, 60)
    save.set_resources(1, 2)  # what touches no reference is not held up by the oddity
    assert (save.gold, save.lumber) == (1, 2)


def test_effect_source_and_target_are_references_including_slot_zero(fake_save):
    save = edited(Save(fake_save), ("B", EFFECTS + 1, 0), ("II", EFFECTS + 0x1E, 4 * 92, 0))
    refused(save, "busy", save.make_idle, 4)
    refused(save, "busy", save.remove, 0)
    for field in (0x1E, 0x22):
        broken = edited(save, ("I", EFFECTS + field, 8 * 92))
        refused(broken, "odd", broken.add_unit, 0, 60, 60)


def worker_inside(save, mine):
    host = save.add_building(50, 5, 5, gold=321) if mine else save.add_building(40, 5, 5)
    slot = save.add_unit(2, 4, 5)
    at, building = POOL + 92 * slot, POOL + 92 * host
    cell = 5 * 64 + 4
    return edited(save, ("HH", at + 10, 5, 5), ("H", at + 0x10, 0x488), ("B", at + 0x49, 0xB8 if mine else 0x10),
                  ("3B", at + 31, 13, 31 if mine else 9, 31), ("I", at + 0x52, 92 * host),
                  ("I", at + 0x42, 92 * host if mine else FREE), ("I", GRID + 4 * cell, FREE),
                  ("H", FLAGS + 2 * cell, 0), ("H", building + 0x10, 0x480 if mine else 0x400),
                  ("B", building + 0x4E, 0 if mine else 1), ("H", STATE + 0x1C, 0 if mine else 1))


@pytest.mark.parametrize("mine", [False, True])
def test_release_only_the_attached_worker_onto_the_perimeter(fake_save, mine):
    save = worker_inside(Save(fake_save), mine)
    at, host = POOL + 8 * 92, POOL + 7 * 92
    refused(save, "busy", save.remove, 7)
    refused(save, "busy", save.make_idle, 8)
    refused(save, "cell", save.release_worker, 8, 5, 5)
    refused(save, "cell", save.release_worker, 8, 3, 5)
    save.release_worker(8, 4, 5)
    out = save.to_bytes()
    assert out[at + 0x49] == (0xA0 if mine else 0)
    assert struct.unpack_from("<I", out, at + 0x42)[0] == struct.unpack_from("<I", out, at + 0x52)[0] == FREE
    assert out[host + 0x4E] == 0 and save.gold == 1000 and out[STATE + 0x1C] == (0 if mine else 1)
    assert struct.unpack_from("<I", out, host + 0x54)[0] == (321 if mine else 0)
    save.move(8, 2, 2)
    if mine:
        refused(save, "cargo", save.change_type, 8, 0)
        refused(save, "cargo", save.set_owner, 8, 1)


@pytest.mark.parametrize("mine, who, offset, fmt, value", [
    (True, 8, 0x1F, "B", 9), (True, 8, 0x49, "B", 0xA0), (True, 8, 0x42, "I", FREE),
    (True, 8, 0x52, "I", FREE), (True, 8, 0x52, "I", 0), (True, 8, 0x10, "H", 0x480),
    (True, 8, 0x0A, "H", 6), (True, 7, 0x4E, "B", 1), (False, 7, 0x1E, "B", 1),
    (False, 7, 0x10, "H", 0x480), (False, 7, 0x4E, "B", 2), (False, 8, 0x21, "B", 9),
])
def test_other_worker_and_host_phases_are_refused(fake_save, mine, who, offset, fmt, value):
    save = worker_inside(Save(fake_save), mine)
    if who == 7 and offset == 0x1E:
        save = edited(save, *(("H", FLAGS + 2 * (y * 64 + x), 0xA00) for y in range(5, 8) for x in range(5, 8)))
    save = edited(save, (fmt, POOL + who * 92 + offset, value))
    refused(save, "worker", save.release_worker, 8, 4, 5)


def test_second_hidden_builder_blocks_release(fake_save):
    save = worker_inside(Save(fake_save), False)
    save = edited(save, ("H", POOL + 0x10, 0x488), ("I", POOL + 0x52, 7 * 92))
    refused(save, "worker", save.release_worker, 8, 4, 5)


def active_job(save, research):
    slot = save.add_building(46 if research else 34, 3, 3)
    at = POOL + slot * 92
    return edited(save, ("B", at + 0x1F, 16 if research else 15), ("B", at + 0x0E, 0x10),
                  ("B", at + 0x3E, 1 if research else 0), ("I", at + 0x46, 5 if research else FREE),
                  ("B", LEVEL + 9, 0x80 if research else 0), ("H", STATE + 8, 0 if research else 1))


@pytest.mark.parametrize("research", [False, True])
def test_job_cancellation_requests_the_game_to_settle_the_job(fake_save, research):
    save = active_job(Save(fake_save), research)
    at = POOL + 7 * 92
    before = bytearray(save.to_bytes())
    before[at + 0x0E] |= 0x20
    save.cancel_job(7)
    assert save.to_bytes() == _resealed(before)
    refused(save, "busy", save.move, 7, 2, 2)
    save = edited(save, ("B", at + 0x0E, 0), ("B", at + 31, 2), ("B", LEVEL + 9, 0), ("H", STATE + 8, 0))
    save.move(7, 2, 2)
    assert save.to_bytes()[at + 0x3E] == (1 if research else 0)


@pytest.mark.parametrize("research, field, fmt, value", [
    (False, STATE + 8, "H", 0), (False, POOL + 7 * 92 + 0x20, "B", 15),
    (False, POOL + 7 * 92 + 0x3E, "B", 14), (False, POOL + 7 * 92 + 0x1E, "B", 1),
    (True, LEVEL + 9, "B", 0), (True, POOL + 7 * 92 + 0x46, "I", 6),
])
def test_inconsistent_or_queued_job_is_refused(fake_save, research, field, fmt, value):
    save = edited(active_job(Save(fake_save), research), (fmt, field, value))
    refused(save, "job", save.cancel_job, 7)


def assert_grid_and_references(data, units, sizes):
    expected = [FREE] * 4096
    marks = [0] * 4096
    allocated = {u.slot * 92 for u in units}
    for u in units:
        at = POOL + 92 * u.slot
        for field in ((0x3A, 0x42, 0x52) if u.type < 32 else (0x3A,)):
            ref = struct.unpack_from("<I", data, at + field)[0]
            assert ref == FREE or ref in allocated
        if u.type >= 32:
            fire = struct.unpack_from("<I", data, at + 0x58)[0]
            assert fire == FREE or fire % 38 == 0 and fire < 3800 and not data[EFFECTS + fire + 1] & 1
        if data[at + 0x10] & 8:
            continue
        w, h = sizes.get(u.type, (1, 1))
        assert u.x + w <= 64 and u.y + h <= 64
        for dy in range(h):
            for dx in range(w):
                cell = (u.y + dy) * 64 + u.x + dx
                assert expected[cell] == FREE
                expected[cell] = u.slot * 92
                marks[cell] = 0x100 if u.type < 32 else (0x1200, 0xA00, 0xA00, 0xA00, 0x200)[u.owner]
    assert tuple(expected) == struct.unpack_from("<4096I", data, GRID)
    assert marks == [word & 0x1B00 for word in struct.unpack_from("<4096H", data, FLAGS)]
    for at in range(EFFECTS, len(data), 38):
        if not data[at + 1] & 1:
            assert all(ref == FREE or ref in allocated for ref in struct.unpack_from("<II", data, at + 0x1E))


def test_edit_sequences_preserve_the_grid_and_all_references(fake_save):
    rng = random.Random(1994)
    starts = [Save(fake_save), active_job(Save(fake_save), True), worker_inside(Save(fake_save), True),
              worker_inside(Save(fake_save), False),
              edited(Save(fake_save), ("B", EFFECTS + 1, 0), ("II", EFFECTS + 0x1E, 4 * 92, 0))]
    starts = [s.to_bytes() for s in starts]
    sizes = {32: (2, 2), 34: (3, 3), 40: (3, 3), 45: (3, 2), 46: (2, 2), 50: (3, 3)}
    for seq in range(220):
        before = starts[seq % len(starts)]
        save = Save(before)
        for step in range(10):
            slots = [u.slot for u in save.units()]
            slot = rng.choice(slots + [8])
            x, y = rng.randrange(3, 10), rng.randrange(3, 10)
            owner = rng.randrange(5)
            kind = rng.choice([32, 34, 40, 45, 50])
            unit = rng.choice([0, 1, 21, 24, 31])
            change, *args = rng.choice([
                (save.move, slot, x, y), (save.remove, slot), (save.add_unit, unit, x, y, owner),
                (save.add_building, kind, x, y, None, 100 if kind == 50 else None), (save.set_owner, slot, owner),
                (save.change_type, slot, rng.choice([0, 21, 32, 34])), (save.make_idle, 4), (save.cancel_job, 7),
                (save.release_worker, 8, x, y), (save.set_hp, slot, rng.randrange(1, 65))])
            try:
                change(*args)
            except InstallError as exc:
                assert exc.key.startswith("err.save_") and save.to_bytes() == before, (seq, step)
            out = save.to_bytes()
            assert struct.unpack_from("<I", out, 0x20)[0] == checksum(out)
            save = Save(out)
            assert save.to_bytes() == out
            assert_grid_and_references(out, save.units(), sizes)
            before = out


def test_a_settled_research_pointer_belongs_to_its_owner(fake_save):
    save = edited(Save(fake_save), ("H", LEVEL + 0x86, 0))
    slot = save.add_building(46, 2, 2)
    at = POOL + 92 * slot
    save = edited(save, ("I", at + 0x46, 5), ("B", at + 0x3E, 1), ("B", at + 0x1A, 220))
    for offset, value in ((LEVEL + 9, 0x80), (at + 0x3E, 0)):
        busy = edited(save, ("B", offset, value))
        refused(busy, "job", busy.remove, slot)
    save.set_owner(slot, 3)
    out = save.to_bytes()
    assert out[at + 0x1A] == 0 and out[at + 0x3E:at + 0x46] == bytes(8)
    assert struct.unpack_from("<I", out, at + 0x46)[0] == FREE


@pytest.mark.parametrize("kind, mission, race", [(14, 0x85, 1), (15, 0x7D, 0), (16, 0x7D, 0),
                                                (17, 0x7E, 0), (18, 0x86, 1)])
def test_heroes_can_move_change_owner_and_be_erased_in_their_missions(fake_save, kind, mission, race):
    save = edited(Save(fake_save), ("H", STATE + 6, mission), ("HH", LEVEL + 0x84, race, race))
    slot = save.add_unit(kind, 5, 5, 1)
    save.take_over(slot)
    save.move(slot, 6, 6)
    u = save.units()[-1]
    assert (u.type, u.owner, u.x, u.y, u.mana) == (kind, 0, 6, 6, 85 if kind == 14 else None)
    save.remove(slot)
    assert slot not in [u.slot for u in save.units()]


@pytest.mark.parametrize("kind", [19, 21, 22, 23, 24, 25, 26, 27, 28, 31])
def test_computer_creature_placements_use_the_first_sprite_and_keep_their_lifetime(fake_save, kind):
    save = edited(Save(fake_save), ("H", LEVEL + 0x86, 0 if kind == 31 else 1))
    timed = kind in (21, 24, 26, 28, 31)
    slot = save.add_unit(kind, 3, 3, 1, summoned=timed)
    at = POOL + slot * 92
    if timed:
        save = edited(save, ("B", at + 0x1A, 123), ("B", at + 0x48, 7))
    save.set_owner(slot, 2)
    save.move(slot, 4, 4)
    out = save.to_bytes()
    assert out[at + 0x1D] == 2 * kind
    assert (out[at + 0x1A], out[at + 0x48], out[at + 0x12]) == ((123, 7, 4) if timed else (0, 0, 8))
    save.remove(slot)


def test_larger_buildings_keep_the_road_and_use_the_callers_building_hp(fake_save):
    from war1edit.savegame import MAX_HP
    save = edited(Save(fake_save), ("H", STATE + 6, 0x8D), ("H", FLAGS + 2 * (60 * 64 + 60), 1))
    save = Save(save.to_bytes(), (*MAX_HP, *([400] * 16), 4321))
    slot = save.add_building(48, 60, 60)
    assert save.units()[-1].hp == 4321
    assert struct.unpack_from("<H", save.to_bytes(), FLAGS + 2 * (60 * 64 + 60))[0] == 0x1201
    refused(save, "cell", save.move, slot, 60, 61)
    save.move(slot, 59, 59)
    save.remove(slot)
    assert struct.unpack_from("<H", save.to_bytes(), FLAGS + 2 * (60 * 64 + 60))[0] == 1


def test_free_records_and_effects_may_keep_stale_bytes(fake_save):
    save = edited(Save(fake_save), ("I", POOL + 7 * 92 + 0x52, 555), ("I", EFFECTS + 0x22, 11))
    save.set_hp(0, 1)
    assert save.add_unit(0, 2, 2) == 7


def test_transfer_to_an_owner_with_a_pending_hall_is_refused(fake_save):
    save = edited(Save(fake_save), ("H", LEVEL + 0x86, 0))
    slot = save.add_building(40, 2, 2)
    other = save.add_building(40, 5, 5, 1)
    save = edited(save, ("H", POOL + other * 92 + 0x10, 0x400))
    refused(save, "hall", save.set_owner, slot, 1)
    refused(save, "busy", save.remove, other)


def test_captive_transfer_and_ownership_changes_require_matching_art(fake_save):
    save = edited(Save(fake_save), ("H", LEVEL + 0x86, 0))
    captive = save.add_unit(0, 2, 2, 4)
    refused(save, "owner", save.set_owner, captive, 1)
    refused(save, "owner", save.set_owner, 0, 4)
    refused(save, "kind", save.change_type, captive, 2)
    refused(save, "owner", save.set_owner, 0, 0.0)


def test_a_building_on_fire_or_with_an_attached_worker_cannot_be_moved(fake_save):
    at = POOL + 3 * 92
    save = edited(Save(fake_save), ("B", EFFECTS + 1, 0), ("II", EFFECTS + 0x1E, FREE, FREE), ("I", at + 0x58, 0))
    refused(save, "busy", save.move, 3, 2, 2)
    save = edited(save, ("I", at + 0x58, FREE), ("B", at + 0x4E, 1))
    refused(save, "busy", save.move, 3, 2, 2)


def test_hidden_workers_never_also_occupy_grid_cells(fake_save):
    save = edited(worker_inside(Save(fake_save), True), ("I", GRID, 8 * 92))
    refused(save, "odd", save.release_worker, 8, 4, 5)
    refused(save, "odd", save.add_unit, 0, 60, 60)


def test_an_explicit_slot_must_be_free_and_in_the_pool(fake_save):
    save = Save(fake_save)
    for slot in (-1, 0, 200):
        refused(save, "full", save.add_building, 32, 2, 2, slot=slot)


def test_an_invalid_value_is_reported_as_a_save_error(fake_save):
    save = Save(fake_save)
    refused(save, "value", save.set_resources, 1.0, 0)
    refused(save, "terrain", save.set_cell, 2, 2, 0.5, 0, 30)
    refused(save, "objectives", save.set_objectives, "😀")


def test_save_fields_require_values_that_fit_their_storage(fake_save):
    with pytest.raises(InstallError) as refusal:
        Save(fake_save, max_hp=(65536,))
    assert refusal.value.key == "err.save_value"
    save = Save(fake_save)
    refused(save, "terrain", save.set_cell, 2, 2, 2048, 0, 2049)


def test_a_save_that_was_odd_already_still_takes_a_plain_change(fake_save):
    import struct
    from war1edit.savegame import checksum
    odd = bytearray(fake_save)
    grid = 0x5AA + 3000 + 512 + 2 * 2 * 4096
    struct.pack_into("<I", odd, grid + 4 * (63 * 64 + 63), 92 * 150)  # a cell that names an empty slot
    struct.pack_into("<I", odd, 0x20, checksum(odd))
    save = Save(bytes(odd))
    save.set_resources(1234, 567)  # the oddity is the game's own, not this change's: nothing to roll back
    assert (save.gold, save.lumber) == (1234, 567)


def test_a_unit_whose_picture_only_a_patched_game_has_moves_and_is_added_there(fake_save):
    stock = Save(fake_save)
    archer = next(u for u in stock.units() if u.type == 8 and u.owner == 1)  # a human archer of the orc opponent
    stock.move(archer.slot, 21, 21)  # he is there already, whatever drew him
    with pytest.raises(InstallError):
        stock.add_unit(19, 5, 5, 0)  # an ogre of the player's: the stock game has no picture of one
    patched = Save(fake_save, every_picture=True)
    patched.add_unit(19, 5, 5, 0)
    assert (19, 0, 5, 5) in {(u.type, u.owner, u.x, u.y) for u in patched.units()}
