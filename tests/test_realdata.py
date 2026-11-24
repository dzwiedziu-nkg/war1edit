"""Checks against the user's own DATA.WAR. Skipped when the game is not available."""


def test_archive_decodes_everything(game_blob, game_archive):
    arc = game_archive
    assert len(arc) >= 583
    for i in range(len(arc)):
        arc.get(i)
    assert arc.to_bytes() == game_blob
