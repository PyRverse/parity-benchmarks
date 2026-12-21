"""Strict JSON and Markdown exports of the same comparison results."""

import json
import math
from pathlib import Path
from typing import Any


def json_safe(value: Any) -> Any:
    """Represent non-finite diagnostic numbers with strings, never invalid JSON tokens."""
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def _cell(value: Any) -> str:
    if value is None:
        return "n/a"
    return str(value).replace("|", "\\|").replace("\n", " ")


def _ids(values: list[str]) -> str:
    return ", ".join(_cell(v) for v in values) or "none"


def _decision_lines(decisions: list[dict[str, Any]]) -> list[str]:
    """Render decision results apart from the numerical table."""
    lines = [
        "",
        "## Decisions",
        "",
        "A call is a value strictly below the threshold. These results do not depend on",
        "the numerical tolerances. Only the required parts set the overall status.",
        "",
        "| Comparison | Result | Threshold | Compared | Reference calls | Candidate calls "
        "| Reference only | Candidate only | Required |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in decisions:
        cells = [
            row["name"],
            "PASS" if row["passed"] else "FAIL",
            row["threshold"],
            row["compared"],
            row["reference_calls"],
            row["candidate_calls"],
            len(row["reference_only_ids"]),
            len(row["candidate_only_ids"]),
            ", ".join(row["required"]),
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    for row in decisions:
        lines += ["", f"### {_cell(row['name'])}", ""]
        for key in (
            "reference_only_ids",
            "candidate_only_ids",
            "excluded_missing_ids",
            "one_sided_missing_ids",
        ):
            lines.append(f"- {key.removesuffix('_ids').replace('_', ' ')}: {_ids(row[key])}")
        lines += ["", "| Source | Side | Nearest value | IDs |", "| --- | --- | ---: | --- |"]
        for source, sides in row["nearest"].items():
            for side, found in sides.items():
                value, ids = (found["value"], _ids(found["ids"])) if found else (None, "none")
                lines.append(f"| {source} | {side.replace('_', ' ')} | {_cell(value)} | {ids} |")
        if row.get("note"):
            lines += ["", row["note"]]
    return lines


def write_reports(report: dict[str, Any], output: Path) -> tuple[Path, Path]:
    """Write report.json and summary.md, creating the requested output directory."""
    output.mkdir(parents=True, exist_ok=True)
    safe = json_safe(report)
    json_path, markdown_path = output / "report.json", output / "summary.md"
    json_path.write_text(
        json.dumps(safe, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# Numerical comparison report",
        "",
        f"Overall: **{safe['status'].upper()}**",
        "",
        "This result applies only to the recorded inputs, implementation, and tolerances.",
        "",
        "| Comparison | Result | Mismatches | Max absolute error | Max relative error |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    failures: list[str] = []
    for result in safe["comparisons"]:
        for row in result.get("columns", [result]):
            cells = [
                row["name"],
                "PASS" if row["passed"] else "FAIL",
                row.get("mismatches"),
                row.get("max_absolute_error"),
                row.get("max_relative_error"),
            ]
            lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
        if result.get("failed_ids"):
            failures.append(f"- {_cell(result['name'])}: {_ids(result['failed_ids'])}")
        if not result["passed"] and result.get("reason"):
            lines.extend(["", f"Failure: {_cell(result['reason'])}"])
    if failures:
        lines.extend(["", "IDs outside tolerance:", "", *failures])
    lines.extend(
        [
            "",
            "Errors summarize finite pairs only. Matching NaNs and signed infinities",
            "are counted separately in JSON. Relative error at a zero reference is 0",
            "for exact equality and Infinity otherwise. n/a means no finite pairs.",
        ]
    )
    if safe.get("decisions"):
        lines.extend(_decision_lines(safe["decisions"]))
    lines.extend(
        [
            "",
            "## Reproduction metadata",
            "",
            "```json",
            json.dumps(safe.get("metadata", {}), indent=2, allow_nan=False),
            "```",
            "",
        ]
    )
    markdown_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return json_path, markdown_path
