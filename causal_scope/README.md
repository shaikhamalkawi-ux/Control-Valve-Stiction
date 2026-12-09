# Causal scope and data-source audit

This folder contains independently written review calculations and synthetic outputs. It contains no private manuscript, reviewer correspondence, industrial raw data, or third-party PDFs.

## Run

```bash
python -m pip install numpy
python causal_scope_probe.py results
```

The script is self-contained; it regenerates its nominal synthetic trajectory and calibrates the existing project's state-law reference. It does not download files or require the internal project archive. The update law follows the Choudhury reference used in the project, with the declared initial condition at a lower reversal. Reference: <https://doi.org/10.1016/j.conengprac.2004.05.005>.

## What the calculation establishes

The nominal samples identify `D=(S-J)/2=1` but permit a finite interval of S values. Its midpoint `S=2.94930047494`, `J=0.94930047494` agrees exactly with the regenerated nominal trajectory. The true generating pair is `S=3,J=1`.

The targeted demand `[30,32.99,40,30]` at 0.25-s intervals produces:

| Demand (% span) | True position | Midpoint-reference position |
| --- | --- | --- |
| 30.00 | 31.00 | 31.00 |
| 32.99 | 31.00 | 31.99 |
| 40.00 | 39.00 | 39.00 |
| 30.00 | 39.00 | 39.00 |

At the second sample, a 2.99-point demand excursion exceeds the fitted threshold but not the true threshold. The position error is **0.99 percentage points of valve span**. This probe was deliberately selected after inspecting the nominal admissible interval. It is a counterexample to unrestricted transfer, not a blind test benchmark or physical validation.

The second calculation appends two different future sequences to the same four-sample past. The state-law outputs on that past remain unchanged (`max change=0`). In contrast, the retrospective coordinate `index/(N-1)` changes when the total record length changes. A declared prescribed phase can be known in advance; a normalized index based on an unknown final record length generally cannot.

No new causal fuzzy predictor is implemented or claimed. The calculation explains why known-phase reconstruction, a causal state update, and identification from finite data are separate questions.

## Data-source catalog

`source_admission_catalog.csv` records inspected candidates, source links, channel suitability, evidence limits, and licensing evidence. A field named `MV` is not sufficient: its documented physical meaning must be actual valve position. For the StictionGPT source, the inspected headers describe that field as controller output. For the open electric-valve supplement, the inspected arrays are aperture–flow lookup curves. Neither is a substitute for synchronized command/actual-position records.

The catalog states what was verified, not an exhaustive claim that no suitable dataset exists. Download availability and an open-source software license do not automatically establish raw-data redistribution rights. The current public release contains source links and independently generated examples only.

## Files

- `causal_scope_probe.py`: standalone synthetic calculation.
- `results/causal_threshold_counterexample.csv`: all four probe points.
- `results/causal_prefix_and_phase_check.csv`: same-past/different-future check and retrospective phase values.
- `results/causal_scope_summary.json`: complete input sequences, fitted interval, and results.
- `source_admission_catalog.csv`: source admission and rights evidence.

Audit date: 10 December 2026, Asia/Dubai.
