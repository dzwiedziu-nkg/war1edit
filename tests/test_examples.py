"""The scenarios shipped as examples must stay readable by the editor."""
from pathlib import Path

import pytest

from war1edit.scenario import Scenario

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.w1s"))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda path: path.name)
def test_example_scenario_loads(path):
    s = Scenario.from_bytes(path.read_bytes())
    s.validate()
    assert s.units and not s.objectives.isspace()


def test_there_are_examples():
    assert len(EXAMPLES) == 3
