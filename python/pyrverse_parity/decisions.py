"""Compare adjusted probabilities, keeping numerical and decision results apart."""

import argparse
import csv
import hashlib
import json
import platform
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .compare import Tolerance, _compare, _numeric
from .report import write_reports

MISSING_POLICIES = ("reject", "exclude_matching")
REQUIREMENTS = ("numerical", "decisions")


def _nearest(values: NDArray[np.float64], ids: list[str], threshold: float) -> dict[str, Any]:
    """The closest value on each side of a strict threshold, with every tied ID."""
    sides = {}
    for side, mask, pick in (
        ("below", values < threshold, np.max),
        ("at_or_above", values >= threshold, np.min),
    ):
        if not mask.any():
            sides[side] = None
            continue
        value = float(pick(values[mask]))
        sides[side] = {"value": value, "ids": [ids[i] for i in np.flatnonzero(values == value)]}
    return sides


def compare_decisions(
    reference: ArrayLike,
    candidate: ArrayLike,
    *,
    reference_ids: Sequence[str],
    candidate_ids: Sequence[str],
    name: str,
    threshold: float,
    tolerance: Tolerance,
    missing: str = "reject",
) -> dict[str, Any]:
    """Compare probabilities numerically and as calls at ``value < threshold``.

    IDs must be unique and in the same order. Probabilities must be finite and
    in [0, 1]. ``missing="reject"`` raises for any NaN. ``"exclude_matching"``
    leaves out rows that are NaN on both sides and lists them, and fails the
    decision comparison for rows that are NaN on one side only.
    """
    ids = list(reference_ids)
    if any(not isinstance(i, str) for i in (*ids, *candidate_ids)):
        raise TypeError("IDs must be strings")
    if len(set(ids)) != len(ids):
        raise ValueError("IDs must be unique")
    if ids != list(candidate_ids):
        raise ValueError("Reference and candidate IDs must match in the same order")
    if missing not in MISSING_POLICIES:
        raise ValueError(f"missing must be one of {MISSING_POLICIES}")
    if isinstance(threshold, bool) or not 0 < threshold <= 1:
        raise ValueError("threshold must be in (0, 1]")
    ref, got = _numeric(reference), _numeric(candidate)
    if ref.shape != (len(ids),) or got.shape != (len(ids),):
        raise ValueError("Probabilities must be one-dimensional with one value per ID")
    for values in (ref, got):
        present = values[~np.isnan(values)]
        if np.any((present < 0) | (present > 1)):
            raise ValueError("Probabilities must be finite and in [0, 1]")
    gone_ref, gone_got = np.isnan(ref), np.isnan(got)
    if missing == "reject" and np.any(gone_ref | gone_got):
        raise ValueError("Missing probabilities are rejected by the missing-value policy")

    def named(mask: NDArray[np.bool_]) -> list[str]:
        return [ids[i] for i in np.flatnonzero(mask)]

    # The missing-value policy replaces equal_nan, so a one-sided NaN always fails.
    policy = Tolerance(tolerance.atol, tolerance.rtol, missing == "exclude_matching")
    numerical, bad = _compare(ref, got, name=name, tolerance=policy)
    numerical["failed_ids"] = named(bad)
    used = ~(gone_ref | gone_got)
    ref_calls, got_calls = used & (ref < threshold), used & (got < threshold)
    kept = named(used)
    decisions = {
        "name": name,
        "rule": "value < threshold",
        "threshold": float(threshold),
        "missing": missing,
        "compared": len(kept),
        "excluded_missing_ids": named(gone_ref & gone_got),
        "one_sided_missing_ids": named(gone_ref ^ gone_got),
        "reference_calls": int(ref_calls.sum()),
        "candidate_calls": int(got_calls.sum()),
        "reference_only_ids": named(ref_calls & ~got_calls),
        "candidate_only_ids": named(got_calls & ~ref_calls),
        "nearest": {
            "reference": _nearest(ref[used], kept, threshold),
            "candidate": _nearest(got[used], kept, threshold),
        },
    }
    decisions["passed"] = not any(
        decisions[k] for k in ("one_sided_missing_ids", "reference_only_ids", "candidate_only_ids")
    )
    if not kept:
        decisions["note"] = "no compared probabilities: no decision evidence"
    return {"name": name, "numerical": numerical, "decisions": decisions}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _column(path: Path, id_column: str, column: str) -> tuple[list[str], list[float]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        absent = {id_column, column} - set(reader.fieldnames or [])
        if absent:
            raise ValueError(f"{path.name} lacks columns: {sorted(absent)}")
        rows = list(reader)
    values = [float("nan") if row[column] in ("", "NA") else float(row[column]) for row in rows]
    return [row[id_column] for row in rows], values


def run_decisions(settings_path: Path, output: Path) -> dict[str, Any]:
    """Check the recorded evidence, run every comparison and write both reports.

    Paths in the settings are relative to the settings file. The provenance must
    name upstream versions and hash the settings, reference and candidate files.
    """
    folder = settings_path.parent
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    provenance = json.loads((folder / settings["provenance"]).read_text(encoding="utf-8"))
    for field in ("origin", "versions", "sha256"):
        if not provenance.get(field):
            raise ValueError(f"Provenance must record {field}")
    needed = {settings_path.name, settings["reference"], settings["candidate"]}
    if needed - provenance["sha256"].keys():
        raise ValueError(
            f"Provenance has no hash for {sorted(needed - provenance['sha256'].keys())}"
        )
    for path, expected in provenance["sha256"].items():
        if _sha256(folder / path) != expected:
            raise ValueError(f"Stale evidence, hash mismatch: {path}")
    if not settings["comparisons"]:
        raise ValueError("Settings must list at least one comparison")

    results, failed = [], False
    for item in settings["comparisons"]:
        required = item.get("required", list(REQUIREMENTS))
        if not required or set(required) - set(REQUIREMENTS):
            raise ValueError(f"required must name one or more of {REQUIREMENTS}")
        ids, reference = _column(
            folder / settings["reference"], settings["id_column"], item["reference_column"]
        )
        candidate_ids, candidate = _column(
            folder / settings["candidate"], settings["id_column"], item["candidate_column"]
        )
        result = compare_decisions(
            reference,
            candidate,
            reference_ids=ids,
            candidate_ids=candidate_ids,
            name=item["name"],
            threshold=item["threshold"],
            tolerance=Tolerance(**item["tolerance"]),
            missing=item["missing"],
        )
        result["required"] = required
        failed |= any(not result[part]["passed"] for part in required)
        results.append(result)
    source = Path(__file__)
    report = {
        "schema_version": 1,
        "status": "fail" if failed else "pass",
        "metadata": {
            "reference": provenance,
            "settings": settings,
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
            "decisions_sha256": _sha256(source),
            "comparator_sha256": _sha256(source.with_name("compare.py")),
        },
        "comparisons": [r["numerical"] for r in results],
        "decisions": [{**r["decisions"], "required": r["required"]} for r in results],
    }
    write_reports(report, output)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path, help="Comparison settings in JSON")
    parser.add_argument("--output", type=Path, default=Path("reports/latest"))
    args = parser.parse_args()
    report = run_decisions(args.settings.resolve(), args.output.resolve())
    print(f"{report['status'].upper()}: {args.output / 'summary.md'}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
