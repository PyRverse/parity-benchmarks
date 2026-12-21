import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pyrverse_parity import Tolerance, compare_decisions
from pyrverse_parity.decisions import run_decisions

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/decisions"


def check(reference, candidate, *, atol=0.0, threshold=0.05, ids=None, other=None, **options):
    ids = ids or [f"f{i}" for i in range(len(reference))]
    result = compare_decisions(
        reference,
        candidate,
        reference_ids=ids,
        candidate_ids=other or ids,
        name="test",
        threshold=threshold,
        tolerance=Tolerance(atol, 0.0),
        **options,
    )
    return result["numerical"], result["decisions"]


def test_equality_at_the_threshold_is_not_a_call():
    _, decisions = check([0.05, 0.01], [0.05, 0.01])
    assert decisions["passed"] and decisions["reference_calls"] == 1
    assert decisions["nearest"]["reference"]["at_or_above"] == {"value": 0.05, "ids": ["f0"]}
    _, decisions = check([0.05], [0.049])
    assert decisions["candidate_only_ids"] == ["f0"] and not decisions["passed"]


def test_nearest_values_list_every_tied_id():
    _, decisions = check([0.04, 0.04, 0.01, 0.06, 0.06], [0.04, 0.03, 0.01, 0.07, 0.06])
    nearest = decisions["nearest"]
    assert nearest["reference"] == {
        "below": {"value": 0.04, "ids": ["f0", "f1"]},
        "at_or_above": {"value": 0.06, "ids": ["f3", "f4"]},
    }
    assert nearest["candidate"]["below"]["ids"] == ["f0"]


def test_empty_rejection_set_and_empty_input():
    _, decisions = check([0.5, 1.0], [0.5, 1.0])
    assert decisions["passed"] and decisions["reference_calls"] == 0
    assert decisions["nearest"]["reference"]["below"] is None
    _, decisions = check([], [])
    assert decisions["passed"] and "no decision evidence" in decisions["note"]


def test_numerical_and_decision_results_are_independent():
    numerical, decisions = check([0.0499999999], [0.0500000001], atol=1e-8)
    assert numerical["passed"] and not decisions["passed"]
    assert decisions["reference_only_ids"] == ["f0"]
    numerical, decisions = check([0.01, 0.5], [0.02, 0.5], atol=1e-8)
    assert not numerical["passed"] and decisions["passed"]
    assert numerical["failed_ids"] == ["f0"]
    assert numerical["max_absolute_error"] == pytest.approx(0.01)


def test_every_failed_id_is_reported():
    numerical, _ = check([0.1] * 15, [0.2] * 15)
    assert len(numerical["failed_ids"]) == 15 and len(numerical["examples"]) == 10


def test_missing_value_policies():
    nan = float("nan")
    with pytest.raises(ValueError, match="Missing"):
        check([nan], [nan])
    numerical, decisions = check([nan, 0.01], [nan, 0.01], missing="exclude_matching")
    assert numerical["passed"] and decisions["passed"]
    assert decisions["compared"] == 1 and decisions["excluded_missing_ids"] == ["f0"]
    numerical, decisions = check([nan, 0.01], [0.9, 0.01], missing="exclude_matching")
    assert not numerical["passed"] and not decisions["passed"]
    assert decisions["one_sided_missing_ids"] == ["f0"]


@pytest.mark.parametrize(
    "options,message",
    [
        ({"ids": ["a", "b"], "other": ["b", "a"]}, "same order"),
        ({"ids": ["a", "a"]}, "unique"),
        ({"threshold": 0}, "threshold"),
        ({"threshold": float("nan")}, "threshold"),
        ({"missing": "ignore"}, "missing"),
    ],
)
def test_invalid_settings(options, message):
    with pytest.raises(ValueError, match=message):
        check([0.1, 0.2], [0.1, 0.2], **options)


@pytest.mark.parametrize("value", [-0.1, 1.1, float("inf")])
def test_probabilities_outside_the_unit_interval(value):
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        check([value], [0.5])
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        check([0.5], [value])


def test_example_separates_both_failures(tmp_path):
    report = run_decisions(EXAMPLE / "settings.json", tmp_path)
    assert report["status"] == "fail"
    assert [c["passed"] for c in report["comparisons"]] == [True, False]
    assert [d["passed"] for d in report["decisions"]] == [False, True]
    assert report["metadata"]["reference"]["versions"]
    markdown = (tmp_path / "summary.md").read_text()
    assert "## Decisions" in markdown
    assert "- Numerical miss with equal calls: f2, f5" in markdown
    archived = json.loads((ROOT / "reports/decisions-example/report.json").read_text())
    for part in ("status", "comparisons", "decisions"):
        assert json.loads((tmp_path / "report.json").read_text())[part] == archived[part]


def edited(tmp_path, change):
    """Copy the example, edit its settings and record the new hash."""
    from hashlib import sha256

    folder = tmp_path / "copy"
    shutil.copytree(EXAMPLE, folder)
    path, provenance = folder / "settings.json", folder / "provenance.json"
    settings = json.loads(path.read_text())
    change(settings)
    path.write_text(json.dumps(settings))
    record = json.loads(provenance.read_text())
    record["sha256"]["settings.json"] = sha256(path.read_bytes()).hexdigest()
    provenance.write_text(json.dumps(record))
    return path


def test_only_required_parts_set_the_status(tmp_path):
    def relax(settings):
        settings["comparisons"][0]["required"] = ["numerical"]
        settings["comparisons"][1]["required"] = ["decisions"]

    report = run_decisions(edited(tmp_path, relax), tmp_path / "out")
    assert report["status"] == "pass"
    assert not report["decisions"][0]["passed"] and not report["comparisons"][1]["passed"]


@pytest.mark.parametrize("name", ["settings.json", "reference.csv", "candidate.csv"])
def test_stale_evidence_is_rejected(tmp_path, name):
    folder = tmp_path / "copy"
    shutil.copytree(EXAMPLE, folder)
    with (folder / name).open("a") as handle:
        handle.write("\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        run_decisions(folder / "settings.json", tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("field", ["origin", "versions", "sha256"])
def test_incomplete_provenance_is_rejected(tmp_path, field):
    path = edited(tmp_path, lambda settings: None)
    provenance = path.with_name("provenance.json")
    record = json.loads(provenance.read_text())
    del record[field]
    provenance.write_text(json.dumps(record))
    with pytest.raises(ValueError, match=field):
        run_decisions(path, tmp_path / "out")


def test_unhashed_file_is_rejected(tmp_path):
    path = edited(tmp_path, lambda settings: None)
    provenance = path.with_name("provenance.json")
    record = json.loads(provenance.read_text())
    del record["sha256"]["candidate.csv"]
    provenance.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="no hash"):
        run_decisions(path, tmp_path / "out")


@pytest.mark.parametrize("required,code", [(["numerical", "decisions"], 1), (["numerical"], 0)])
def test_command_exit_status(tmp_path, required, code):
    def one(settings):
        settings["comparisons"] = settings["comparisons"][:1]
        settings["comparisons"][0]["required"] = required

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyrverse_parity.decisions",
            str(edited(tmp_path, one)),
            "--output",
            str(tmp_path / "out"),
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "python")},
    )
    assert completed.returncode == code, completed.stderr
