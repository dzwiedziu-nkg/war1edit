"""The game's rules as one thing: the numbers in WAR.EXE with the pace of the walks in DATA.WAR, written
together on a copy of the user's game."""
import shutil

import pytest

from war1edit import custom, rules
from war1edit.archive import Archive
from war1edit.custom import Custom
from war1edit.install import InstallError, backup_path, find_data_war


@pytest.fixture
def game(game_dir, tmp_path):
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    return copy / "WAR.EXE", find_data_war(copy)


def entries(data_war):
    arc = Archive.from_bytes(data_war.read_bytes())
    return [arc.get(i) for i in range(len(arc))]


def test_the_numbers_of_the_game_come_with_the_pace_of_its_walks(game):
    exe, data_war = game
    numbers = rules.read(exe, data_war)
    assert numbers["walk"][0] == 48 and numbers["hp"][0] == 60 and rules.originals(exe, data_war) == numbers
    assert not backup_path(data_war).exists() and not backup_path(exe).exists()  # looking changes nothing


def test_a_pace_and_a_number_are_written_together_and_taken_back_together(game):
    exe, data_war = game
    stock, archive = exe.read_bytes(), data_war.read_bytes()
    seen = rules.read(exe, data_war)
    numbers = {key: list(column) for key, column in seen.items()}
    numbers["walk"][0], numbers["hp"][0] = 30, 70
    rules.write(exe, data_war, numbers, seen)
    assert rules.read(exe, data_war) == numbers and rules.originals(exe, data_war) == seen
    assert backup_path(data_war).read_bytes() == archive and backup_path(exe).read_bytes() == stock
    rules.write(exe, data_war, None)
    assert exe.read_bytes() == stock and entries(data_war) == entries(backup_path(data_war))


def test_a_pace_alone_leaves_the_program_file_alone(game):
    exe, data_war = game
    numbers = rules.read(exe, data_war)
    numbers["walk"][1] = 40
    rules.write(exe, data_war, numbers)
    assert rules.read(exe, data_war)["walk"][1] == 40 and not backup_path(exe).exists()


def test_a_pace_the_walk_cannot_take_stops_the_change_before_anything_is_written(game):
    exe, data_war = game
    before = exe.read_bytes(), data_war.read_bytes()
    numbers = rules.read(exe, data_war)
    numbers["walk"][6], numbers["hp"][0] = 5, 70
    with pytest.raises(InstallError):
        rules.write(exe, data_war, numbers)
    assert (exe.read_bytes(), data_war.read_bytes()) == before


def test_an_archive_that_cannot_be_written_leaves_the_program_file_as_it_was(game, monkeypatch):
    exe, data_war = game
    before = exe.read_bytes(), data_war.read_bytes()
    numbers = rules.read(exe, data_war)
    numbers["walk"][0], numbers["hp"][0] = 30, 70

    def fail(*args, **kwargs):  # the disk is full, and stays full while the editor goes back
        for module in ("install", "patch", "custom"):
            monkeypatch.setattr(f"war1edit.{module}._replace_file", fail)
        raise InstallError("err.io", path=data_war, reason="disk full")
    monkeypatch.setattr("war1edit.rules.write_archive", fail)
    with pytest.raises(InstallError):
        rules.write(exe, data_war, numbers)
    assert (exe.read_bytes(), data_war.read_bytes()) == before
    assert not backup_path(exe).exists() and not backup_path(data_war).exists()  # nor a first copy of a change undone


def test_a_pace_another_window_changed_meanwhile_is_not_overwritten(game):
    exe, data_war = game
    seen = rules.read(exe, data_war)
    other = {key: list(column) for key, column in seen.items()}
    other["walk"][0] = 30
    rules.write(exe, data_war, other)
    mine = {key: list(column) for key, column in seen.items()}
    mine["walk"][1] = 60
    with pytest.raises(InstallError) as refused:
        rules.write(exe, data_war, mine, seen)
    assert refused.value.key == "err.exe_changed" and rules.read(exe, data_war) == other


def test_a_custom_unit_walks_as_the_unit_it_is_made_from_and_the_games_own_pace_is_that_units(game):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    numbers = rules.read(exe, data_war)
    assert numbers["walk"][20] == numbers["walk"][6] == 41
    numbers["walk"][6] = 30
    rules.write(exe, data_war, numbers)
    assert rules.read(exe, data_war)["walk"][20] == 30 and rules.originals(exe, data_war)["walk"][20] == 41
    rules.write(exe, data_war, None)  # the game's own numbers: the knight's walk again, the unit still there
    assert rules.read(exe, data_war)["walk"][6] == 41 and custom.read(exe, data_war) == {20: Custom("Lancer", 6)}
    assert rules.read(exe, data_war)["walk"][19] == 48  # and the ogre's is not touched for the unused type's sake


# --- the rules as a document that goes with a campaign ---------------------------------------------------------

def repainted(data_war, tmp_path, donor):
    """A picture for a unit made from this donor, painted the way an author does it: on the saved sheet."""
    from PIL import Image
    arc = Archive.from_bytes(data_war.read_bytes())
    custom.save_sheet(tmp_path / "sheet.png", arc, Custom("any", donor))
    with Image.open(tmp_path / "sheet.png") as sheet:
        sheet.load()
    sheet.putpixel((0, 0), 250)
    sheet.save(tmp_path / "sheet.png")
    return custom.load_sheet(tmp_path / "sheet.png", arc, donor)


def test_the_rules_of_one_game_make_another_game_alike(game, tmp_path):
    import json
    exe, data_war = game
    assert rules.pack(exe, data_war) is None  # the game as sold: nothing to carry
    shutil.copytree(exe.parent, tmp_path / "other")
    other_exe, other_war = tmp_path / "other" / "WAR.EXE", find_data_war(tmp_path / "other")
    lancer = repainted(data_war, tmp_path, 6)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer), 30: Custom("Bones", 27)})
    numbers = rules.read(exe, data_war)
    for key, i, value in (("hp", 0, 75), ("walk", 6, 30), ("mana", 26, 20), ("sight", 40, 11), ("gold", 52, 20),
                          ("hp", 20, 99), ("sight", 30, 9)):
        numbers[key][i] = value
    rules.write(exe, data_war, numbers)
    doc = rules.pack(exe, data_war)
    assert doc["numbers"] == {"hp": {"0": 75}, "walk": {"6": 30}, "mana": {"26": 20}, "sight": {"40": 11},
                              "gold": {"52": 20}}
    assert doc["custom"]["20"]["name"] == "Lancer" and doc["custom"]["20"]["numbers"]["hp"] == 99
    assert "picture" in doc["custom"]["20"] and "picture" not in doc["custom"]["30"]
    assert rules.summary(doc) == (5, [("Lancer", 6), ("Bones", 27)])
    # the other game has changes of its own: they give way
    custom.write(other_exe, other_war, {20: Custom("Old", 19)})
    theirs = rules.read(other_exe, other_war)
    theirs["hp"][1], theirs["walk"][0] = 99, 30
    rules.write(other_exe, other_war, theirs)
    rules.apply(other_exe, other_war, json.loads(json.dumps(doc)))  # as it comes out of a file
    assert rules.read(other_exe, other_war) == rules.read(exe, data_war)
    assert custom.read(other_exe, other_war) == custom.read(exe, data_war) and rules.pack(other_exe, other_war) == doc
    rules.apply(other_exe, other_war, {})  # a campaign with the game's own rules: back to them
    assert rules.pack(other_exe, other_war) is None and custom.read(other_exe, other_war) == {}


@pytest.mark.parametrize("doc", [
    {"numbers": {"walk": {"6": 5}}, "custom": {"20": {"name": "Lancer", "donor": 6, "numbers": {
        "hp": 90, "armor": 5, "damage": 13, "piercing": 1, "range": 1, "sight": 7}}}},  # no knight walks that fast
    {"numbers": {"nope": {"0": 1}}}, {"numbers": {"hp": {"99": 1}}}, {"numbers": {"hp": {"0": "75"}}},
    {"numbers": {"hp": {"zero": 75}}}, {"numbers": {"name": {"0": 65}}}, {"numbers": {"hp": {"20": 75}}},
    {"numbers": []}, {"custom": {"21": {"name": "Odd", "donor": 6, "numbers": {}}}},
    {"custom": {"20": {"name": "Odd", "donor": 6}}}, {"custom": {"20": {"name": 5, "donor": 6, "numbers": {}}}},
    {"custom": {"20": {"name": "Odd", "donor": 6, "picture": "***", "numbers": {
        "hp": 90, "armor": 5, "damage": 13, "piercing": 1, "range": 1, "sight": 7}}}},
    {"numbers": {"hp": {"0": 0}}}, {"numbers": {"sight": {"0": 10}}}, {"later": 1}, [], "rules"])
def test_rules_that_cannot_be_had_leave_the_game_as_it_was(game, doc):
    exe, data_war = game
    custom.write(exe, data_war, {30: Custom("Bones", 27)})
    before = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError):
        rules.apply(exe, data_war, doc)
    assert (exe.read_bytes(), data_war.read_bytes()) == before


def test_rules_go_back_when_what_was_to_follow_them_fails(game):
    exe, data_war = game
    custom.write(exe, data_war, {30: Custom("Bones", 27)})
    before = exe.read_bytes(), data_war.read_bytes()

    def missions():
        assert rules.read(exe, data_war)["hp"][0] == 75  # the rules are in when the missions are written
        raise ValueError("a mission that does not fit")
    with pytest.raises(ValueError):
        rules.apply(exe, data_war, {"numbers": {"hp": {"0": 75}, "walk": {"0": 30}}}, missions)
    assert (exe.read_bytes(), data_war.read_bytes()) == before


def test_a_copy_beside_the_game_without_its_walks_is_said_not_taken_for_no_change(game):
    exe, data_war = game
    numbers = rules.read(exe, data_war)
    numbers["walk"][0] = 30
    rules.write(exe, data_war, numbers)
    kept = Archive.from_bytes(backup_path(data_war).read_bytes())
    whole = kept.get(212)
    for damaged in (b"", whole[:64], whole[:-1]):  # empty; the list of the types and no walks; cut short
        kept.put(212, damaged)
        backup_path(data_war).write_bytes(kept.to_bytes())
        for attempt in (lambda: rules.originals(exe, data_war), lambda: rules.pack(exe, data_war),
                        lambda: rules.write(exe, data_war, None)):
            with pytest.raises(InstallError) as refused:
                attempt()
            assert refused.value.key == "err.backup_damaged"


def test_rules_are_not_packed_without_a_picture_the_program_file_asks_for(game, tmp_path):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Lancer", 6, repainted(data_war, tmp_path, 6))})
    assert "picture" in rules.pack(exe, data_war)["custom"]["20"]
    arc = Archive.from_bytes(data_war.read_bytes())
    arc.raw.append(arc.raw[0])  # somebody else's entry after the editor's: the pictures are not the editor's to read
    data_war.write_bytes(arc.to_bytes())
    assert custom.read(exe, data_war)[20].sprite is None  # the dialogs go on with the donor's
    with pytest.raises(InstallError):
        rules.pack(exe, data_war)  # a file for others does not: the unit would arrive without its picture
