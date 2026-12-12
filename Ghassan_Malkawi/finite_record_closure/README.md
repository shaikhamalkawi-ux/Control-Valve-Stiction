# Finite-record reconstruction and transfer diagnostics

[Download executable code and aggregate evidence (ZIP)](56H7_R47_Reproducibility_Code_and_Aggregates.zip). SHA-256: `86e967f3c1f79f80b4ac7714a09e5d07075730e5388734cf5d8dc6dc1a0d3aac`.

The archive includes the source-only reproduction pipeline, pinned dependencies, generated data, matched transfer score ledgers, fixed RBF nested-information diagnostics, alignment-dependent common-output floors, gap and initialization checks, and figure reproduction code. Obtain original Marques V1 and V4 inputs separately from the source URLs listed in the archive README. A raw-source rerun reproduced the five aggregate result families, and a separate aggregate replay reproduced the 40-case score table. No third-party raw sensor data or private manuscripts are redistributed.

| Method | Mean source hold-out RMSE (mm) | Mean matched target RMSE (mm) |
|---|---:|---:|
| Linear interpolation | 0.1180 | 3.5932 |
| RBF phase | 2.0168 | 4.5624 |
| + Command summary | 0.6977 | 3.7381 |
| + Command history | 0.6367 | 3.7067 |
| + Measured pressure | 0.3171 | 3.7112 |

The linear reference uses 201 source knots; the nested RBF estimator uses 17 fitted coefficients. Target pressure is contemporaneously measured; no target stem observations enter fitting. Eight directed cases involve two valves, and all errors use the same 200 matched non-training indices. The common-vector floor changes from 2.810 to 2.017 mm under alternative command-only alignment. These are retrospective record-conditioned diagnostics, not evidence of prospective causal prediction, independent physical stiction validation or a universal model ranking.

The existing standalone English web application remains unchanged.

## Program-level pressure effect (final interpretation update)

The original 40-case score ledger and replay ZIP above are unchanged. [Case-level diagnostics](pressure_by_case.csv) and [summary](pressure_summary.json) quantify the net sum of source-RMSE reductions when adding measured pressure to command history. The two `ident_wn` directions account for 98.96% of that net sum; the other six cases have a 2.01% mean reduction. Target errors change in opposite directions for `ident_wn`. Among the five methods in this diagnostic, the linear reference attains the minimum source error in seven cases and target error in two. This is post-hoc descriptive aggregation, not additional training, prospective validation, or a revised primary comparison.

Reproduce using only Python's standard library and the unchanged public ZIP:

```sh
unzip 56H7_R47_Reproducibility_Code_and_Aggregates.zip -d replay
python pressure_concentration.py replay/closure_evidence/matched_case_scores_40.csv pressure_check
```

All eight directed cases remain in the primary comparison. Source and target measurements are not redistributed.
