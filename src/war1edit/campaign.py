"""Several scenarios in one campaign file, each for its own slot."""
import json

from .i18n import t
from .scenario import Scenario, ScenarioError

FORMAT, VERSION = "war1edit-campaign", 1


def check_slots(scenarios: list[Scenario]) -> None:
    if not scenarios:
        raise ScenarioError(t("err.campaign_empty"))
    if len({s.slot for s in scenarios}) != len(scenarios):
        raise ScenarioError(t("err.campaign_duplicate"))


def pack(scenarios: list[Scenario]) -> bytes:
    for s in scenarios:
        s.validate()
    check_slots(scenarios)
    doc = {"format": FORMAT, "version": VERSION, "scenarios": [s.to_dict() for s in scenarios]}
    return json.dumps(doc).encode("utf-8")


def unpack(data: bytes) -> list[Scenario]:
    try:
        doc = json.loads(data.decode("utf-8-sig"))
    except ValueError:
        raise ScenarioError(t("err.campaign_file")) from None
    if (not isinstance(doc, dict) or doc.get("format") != FORMAT or type(doc.get("version")) is not int
            or doc["version"] != VERSION or not isinstance(doc.get("scenarios"), list)):
        raise ScenarioError(t("err.campaign_file"))
    scenarios = [Scenario.from_dict(item) for item in doc["scenarios"]]
    check_slots(scenarios)
    return scenarios
