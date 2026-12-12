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