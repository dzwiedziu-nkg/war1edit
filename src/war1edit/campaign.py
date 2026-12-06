"""Several scenarios in one campaign file, each for its own slot; with them, if the author wants, the rules of
the game they are meant for (rules.py): changed numbers and custom units."""
import json

from .i18n import t
from .scenario import Scenario, ScenarioError

# a file that carries rules has a version earlier editors refuse: better than the missions without their rules
FORMAT, VERSION, WITH_RULES = "war1edit-campaign", 1, 2


def check_slots(scenarios: list[Scenario]) -> None:
    if not scenarios:
        raise ScenarioError(t("err.campaign_empty"))
    if len({s.slot for s in scenarios}) != len(scenarios):
        raise ScenarioError(t("err.campaign_duplicate"))


def pack(scenarios: list[Scenario], rules: dict | None = None) -> bytes:
    for s in scenarios:
        s.validate()
    check_slots(scenarios)
    doc = {"format": FORMAT, "version": WITH_RULES if rules else VERSION,
           "scenarios": [s.to_dict() for s in scenarios], **({"rules": rules} if rules else {})}
    return json.dumps(doc).encode("utf-8")


def _doc(data: bytes) -> dict:
    try:
        doc = json.loads(data.decode("utf-8-sig"))
    except ValueError:
        raise ScenarioError(t("err.campaign_file")) from None
    if (not isinstance(doc, dict) or doc.get("format") != FORMAT or type(doc.get("version")) is not int
            or doc["version"] not in (VERSION, WITH_RULES) or not isinstance(doc.get("scenarios"), list)):
        raise ScenarioError(t("err.campaign_file"))
    rules = doc.get("rules")  # a file of the version that carries rules carries them, and no other does
    if (doc["version"] == WITH_RULES) != ("rules" in doc) or "rules" in doc and not (isinstance(rules, dict) and rules):
        raise ScenarioError(t("err.campaign_file"))
    return doc


def unpack(data: bytes) -> list[Scenario]:
    scenarios = [Scenario.from_dict(item) for item in _doc(data)["scenarios"]]
    check_slots(scenarios)
    return scenarios


def unpack_rules(data: bytes) -> dict | None:
    """The rules that came with the scenarios, as rules.pack made them; None for a file of scenarios alone."""
    return _doc(data).get("rules")
