# Designing a meaningful comparison

The comparator checks `abs(actual - reference) <= atol + rtol * abs(reference)`.
The reference is deliberately the scale for relative tolerance. Choose tolerances
before inspecting a candidate's failures, based on floating-point precision,
conditioning, output scale, and scientific consequences. Record a rationale for
every comparison; one threshold cannot validate all statistical methods.

Exact shapes are required. Tables match columns by name and require identical row
order and unique row IDs; align deliberately before comparing. The current API is
for real numeric columns only and compares in float64. Integer inputs must be exactly
representable as float64; otherwise the comparator raises `ValueError` before
comparison, including for mixed Python lists of integers and floats. For example,
`2**53 + 1` is rejected, while `2**53 + 2` remains representable. Pass original
integer values: rounding that occurred before this API was called cannot be
recovered. Check categorical data and large integer counts requiring exact arithmetic
with a separate comparator; floating-point inputs follow the float64 precision contract.

Matching signed infinities pass. A finite/infinite pair or opposite infinities fails.
NaNs match only with `equal_nan=True`; check why missing results occurred before
using that setting. Empty arrays pass structurally and provide no numerical evidence.
R distinguishes `NA` from `NaN`; the example deliberately collapses both to NumPy NaN
and therefore does not test that distinction.

Reports include maximum absolute and relative errors over finite pairs and counts
of non-finite matches. At a zero reference, relative error is zero for equality and
infinite otherwise. JSON encodes non-finite diagnostics as strings `"NaN"`,
`"Infinity"`, or `"-Infinity"`; `null` means no finite error summary exists. Up to ten
failed positions are retained, with a total mismatch count. Extreme absolute errors
can overflow to Infinity; scaled comparisons still avoid accepting an overflowed
difference solely because its tolerance also overflowed.

## Adjusted probabilities and decisions

`compare_decisions` is optional. `compare_arrays`, `compare_tables` and their exit
behavior are unchanged. It needs:

- unique string IDs in the same order on both sides;
- finite probabilities in [0, 1];
- a threshold in (0, 1], applied as `value < threshold`, so a value equal to it is
  not a call;
- a missing-value policy. `reject` raises for any missing value.
  `exclude_matching` leaves out and lists rows missing on both sides. A row missing
  on one side fails both comparisons.

Invalid input raises `ValueError` rather than producing a report. The numerical
result lists every ID outside tolerance and the maximum errors. The decision
result lists calls made by only one side and the nearest value on each side of the
threshold with all tied IDs. Read the nearest values before treating equal calls
as strong evidence: if none lies close to the threshold, the calls were barely
tested.

`pyrverse-parity-decisions SETTINGS` reads two CSV files. Empty cells and `NA` are
missing. The [example settings](../examples/decisions/settings.json) show every
field. `required` names the parts, `numerical`, `decisions` or both (the default),
that set the overall status and exit code. A failed optional part is still shown.

The provenance file must record an origin, upstream versions and SHA-256 hashes of
the settings, reference and candidate files. A changed or unlisted file stops the
run before any report is written. The hashes detect changes. They do not prove who
produced a file or that the versions are correct. No R is needed.

## Further checks

For actual scientific methods, also evaluate:

- P-values, adjusted p-values, confidence intervals, effect sizes, and decisions near
  meaningful cutoffs, including behavior around numerical zero.
- Convergence flags, iteration limits, warnings, singular fits, and invalid inputs.
- Missing-data handling, rank deficiency, constant variables, empty groups, and
  unequal group sizes.
- Randomness, seeds, BLAS/LAPACK and optimizer differences, stochastic distributions,
  permutation invariance, and scientifically justified metamorphic properties.
- Realistic and adversarial datasets, upstream examples, and independent analytical
  results where available. Respect data privacy and redistribution rights.

This example has no p-values, model fit, stochastic algorithm, or runtime performance
benchmark. Passing its twelve cases supports only its documented arithmetic scope.
