"""Checks on the generated Power BI project that do not need Power BI."""
import base64
import csv
import json
import re
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TMDL = (ROOT / "powerbi/EmailExperiment.SemanticModel/definition/tables/Experiment.tmdl").read_text()
VISUALS = [json.loads(p.read_text()) for p in ROOT.glob("powerbi/EmailExperiment.Report/definition/pages/*/visuals/*/visual.json")]


def names(kind):
    return {a or b for a, b in re.findall(rf"^\t{kind} (?:'([^']+)'|(\w+))", TMDL, re.M)}


def embedded_rows():
    packed = re.search(r'FromText\("([^"]+)"', TMDL).group(1)
    return json.loads(zlib.decompress(base64.b64decode(packed), -15))


def fields(node):
    if isinstance(node, dict):
        for kind in ("Measure", "Column"):
            if kind in node and "Property" in node[kind]:
                yield kind, node[kind]["Property"]
        for value in node.values():
            yield from fields(value)
    elif isinstance(node, list):
        for value in node:
            yield from fields(value)


def test_visuals_only_use_fields_in_the_model():
    known = {"Measure": names("measure"), "Column": names("column")}
    used = set(fields(VISUALS))
    assert used and all(name in known[kind] for kind, name in used)


def test_dax_only_uses_fields_in_the_model():
    dax = TMDL.split("\tpartition")[0]
    assert set(re.findall(r"Experiment\[([^\]]+)\]", dax)) <= names("column")
    assert set(re.findall(r"(?<!Experiment)\[([^\]]+)\]", dax)) <= names("measure")


def test_visuals_fit_the_page_without_overlapping():
    boxes = [(v["name"], v["position"]) for v in VISUALS]
    for i, (name, a) in enumerate(boxes):
        assert a["x"] + a["width"] <= 1296 and a["y"] + a["height"] <= 720, name
        for other, b in boxes[i + 1:]:
            apart = (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                     or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"])
            assert apart, f"{name} overlaps {other}"


def test_embedded_data_gives_the_same_answers_as_the_analysis():
    """Repeat the DAX arithmetic on the rows stored in the model."""
    with open(ROOT / "outputs/tables/comparisons.csv", newline="") as f:
        expected = {r["treatment"]: r for r in csv.DictReader(f) if r["baseline"] == "Control"}
    totals = {}
    for row in embedded_rows():
        totals[row[0]] = [a + b for a, b in zip(totals.get(row[0], [0] * 5), row[6:])]
    assert sum(t[0] for t in totals.values()) == 64000

    def arm(name):
        n, _, buyers, revenue, squared = totals[name]
        p, mean, z = buyers / n, revenue / n, 1.959964
        half = z * (p * (1 - p) / n + z**2 / (4 * n**2)) ** 0.5
        centre, scale = p + z**2 / (2 * n), 1 + z**2 / n
        return p, (centre - half) / scale, (centre + half) / scale, mean, (squared - n * mean**2) / (n - 1) / n

    p0, low0, high0, mean0, var0 = arm("Control")
    for name, row in expected.items():
        p, low, high, mean, var = arm(name)
        lift, revenue = p - p0, mean - mean0
        assert lift == pytest.approx(float(row["conversion_lift"]))
        assert lift - ((p - low) ** 2 + (high0 - p0) ** 2) ** 0.5 == pytest.approx(float(row["lift_low"]))
        assert lift + ((high - p) ** 2 + (p0 - low0) ** 2) ** 0.5 == pytest.approx(float(row["lift_high"]))
        assert revenue == pytest.approx(float(row["revenue_lift"]))
        assert revenue - 1.959964 * (var + var0) ** 0.5 == pytest.approx(float(row["revenue_low"]), abs=1e-4)
