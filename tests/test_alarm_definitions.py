"""Datatype-level alarm definitions cost nothing and are not reported as a gap.

The alarmdef_* captures read the same with 0 to 16 member alarms, any message length,
at v35, v38 and on an L9, and the same as their control with no definition at 1, 4 and
16 tags of the type. Real v38 exports carry stock P_PID definitions whether or not the
program uses P_PID.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from l5x_memory_analyzer.sizing.constants import load_memory_model
from l5x_memory_analyzer.sizing.coverage import audit_coverage

GEN = Path()  # set by _regenerated: the batch is rebuilt from its generator
MODEL = load_memory_model()
_gen = pytest.mark.usefixtures("_regenerated")


@pytest.fixture(scope="module")
def _regenerated(regenerate):
    global GEN
    GEN = regenerate("gen_alarm_definitions") / "alarmdefs"


def _gaps(name: str):
    root = ET.parse(GEN / f"{name}.L5X").getroot()
    return [g for g in audit_coverage(root, MODEL.logic_instructions.weights)
            if g.kind == "alarm_definition"]


@_gen
@pytest.mark.parametrize("name", [
    "alarmdef_l81_v35_d1_m01", "alarmdef_l81_v35_d1_m08", "alarmdef_l81_v35_d08_m1",
    "alarmdef_l81_v35_d1_m00",
])
def test_definitions_are_not_reported(name):
    """Measured free (the alarmdef_* captures), so not an unpriced gap."""
    assert _gaps(name) == []
