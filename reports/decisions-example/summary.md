# Numerical comparison report

Overall: **FAIL**

This result applies only to the recorded inputs, implementation, and tolerances.

| Comparison | Result | Mismatches | Max absolute error | Max relative error |
| --- | --- | ---: | ---: | ---: |
| Changed call within tolerance | PASS | 0 | 1.999999957313925e-10 | 3.999999922627849e-09 |
| Numerical miss with equal calls | FAIL | 2 | 0.009999999999999953 | 0.050000000000000044 |

IDs outside tolerance:

- Numerical miss with equal calls: f2, f5

Errors summarize finite pairs only. Matching NaNs and signed infinities
are counted separately in JSON. Relative error at a zero reference is 0
for exact equality and Infinity otherwise. n/a means no finite pairs.

## Decisions

A call is a value strictly below the threshold. These results do not depend on
the numerical tolerances. Only the required parts set the overall status.

| Comparison | Result | Threshold | Compared | Reference calls | Candidate calls | Reference only | Candidate only | Required |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Changed call within tolerance | FAIL | 0.05 | 5 | 3 | 2 | 1 | 0 | numerical, decisions |
| Numerical miss with equal calls | PASS | 0.05 | 6 | 3 | 3 | 0 | 0 | numerical, decisions |

### Changed call within tolerance

- reference only: f3
- candidate only: none
- excluded missing: f6
- one sided missing: none

| Source | Side | Nearest value | IDs |
| --- | --- | ---: | --- |
| reference | below | 0.0499999999 | f2, f3 |
| reference | at or above | 0.05 | f4 |
| candidate | below | 0.0499999999 | f2 |
| candidate | at or above | 0.05 | f4 |

### Numerical miss with equal calls

- reference only: none
- candidate only: none
- excluded missing: none
- one sided missing: none

| Source | Side | Nearest value | IDs |
| --- | --- | ---: | --- |
| reference | below | 0.02 | f2, f3 |
| reference | at or above | 0.3 | f4 |
| candidate | below | 0.021 | f2 |
| candidate | at or above | 0.3 | f4 |

## Reproduction metadata

```json
{
  "reference": {
    "origin": "Hand-written synthetic values. No R package or statistical method produced them.",
    "versions": {
      "reference": "none (synthetic)",
      "candidate": "none (synthetic)"
    },
    "sha256": {
      "settings.json": "c9fc1db92b46f0a73007fe29d020e0eeae5ef983442c07352ea29dd1871bf6b9",
      "reference.csv": "d5039c7a8d331f47af169ac7c1cddd32a3a124298750682de6d850805236b3db",
      "candidate.csv": "58a27cdfa95869c5f57e169955ae87f5b0454b8178c1f0479c2d94e6075f3781"
    }
  },
  "settings": {
    "provenance": "provenance.json",
    "reference": "reference.csv",
    "candidate": "candidate.csv",
    "id_column": "id",
    "rationale": "Hand-picked values that separate the two kinds of failure. The tolerance is not a recommendation.",
    "comparisons": [
      {
        "name": "Changed call within tolerance",
        "reference_column": "changed_call",
        "candidate_column": "changed_call",
        "threshold": 0.05,
        "missing": "exclude_matching",
        "tolerance": {
          "atol": 1e-08,
          "rtol": 0.0
        },
        "required": [
          "numerical",
          "decisions"
        ]
      },
      {
        "name": "Numerical miss with equal calls",
        "reference_column": "numerical_miss",
        "candidate_column": "numerical_miss",
        "threshold": 0.05,
        "missing": "reject",
        "tolerance": {
          "atol": 1e-08,
          "rtol": 0.0
        },
        "required": [
          "numerical",
          "decisions"
        ]
      }
    ]
  },
  "python_version": "3.11.18",
  "numpy_version": "2.4.6",
  "decisions_sha256": "6026c2bc885c6bbd118786044fba2efd72622fdd14db198240181188e907b586",
  "comparator_sha256": "2cb19ddb4c176262ed2b61c94e7f4581611020855a9a16945b676c9b56a323a2"
}
```
