"""Saved games of the stock DOS game: read, changed and written back. The first tests use a made-up save laid out
as the research describes; the last compare with real saves that the game was seen to load, when they are around."""
import os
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
    for slot in (4, 3, 6, 150):  # on the march, a building, a special character, an empty slot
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
