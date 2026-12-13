# Control-valve stiction reconstruction — reproducibility extensions

**[Finite-record reconstruction and transfer diagnostics — reproducibility update](finite_record_closure/README.md)**


Research software entry point: **Ghassan_Malkawi**. This is a repository access label, not a change to manuscript authorship or an assertion of sole authorship. The original [nine-method application](https://shaikhamalkawi-ux.github.io/Control-Valve-Stiction/) remains unchanged. The **[Ghassan_Malkawi standalone research lab](https://shaikhamalkawi-ux.github.io/Control-Valve-Stiction/Ghassan_Malkawi/)** opens directly into the application. Its visible page heading and browser title are the manuscript title, *Offline Reconstruction of Control-Valve Stiction Hysteresis: Fuzzy and Conventional Methods and Cross-Valve Transfer Limits*. The repository path remains unchanged.

This package extends the existing nine-method offline reconstruction demonstrator with separately executable finite-record diagnostics. It is research software, not an accepted manuscript or a control/deployment certification. The comparisons are retrospective and depend on known record order. The public code and generated/derived aggregate diagnostics do not contain original third-party sensor traces, individual measured observations, private manuscripts, peer reviews, or correspondence. Generated outputs from measured data may include individual observations: **keep them local and do not commit them**.

## Standalone research lab v2.0 — direct launch

Download [`index.html`](index.html) as a raw file and open it in a current Chrome or Edge browser. No additional installation or internet connection is required for local analysis. The HTML contains the engine, synthetic workbooks and archived aggregate tables. Data chosen in the browser is processed locally; do not commit user-supplied readings.

- **Compare nine models:** one-click synthetic example or import a numeric XLSX/CSV file; compare held-out points, gaps and endpoint extrapolation; export separate position and command errors.
- **Compare two records:** import two files with the same `Time`, `OP`, `MV` header, matching Time/OP and common units; select a source anchor budget; fit all nine models separately in both directions. The program evaluates the same frozen source model over the source and target grids, calculates the equal-weight common-output floor d/2 and retrospective directed triangle bounds, and displays the peak local two-record minimax error. It rejects mismatched inputs instead of resampling. This browser protocol uses its declared anchor budget and the existing JavaScript fit routines; it is not an exact rerun of the Python measured-record benchmark.
- **Explore mathematical limits:** a source-law S/J replay with fixed D=1 and a new command probe; an illustrative pressure recurrence calculator. Neither estimates physical stiction or sensor calibration.
- **View research evidence:** searchable, offline copies of nine archived CSV tables (V1 transfer, shared-output floors, directed triangle checks, V4 phase information, calibration scenarios, fixed-coefficient guard and simulated operating scenarios). Exported CSV bytes are preserved. Source-dependent 8-sigma and pressure-fit analyses remain in the Python scripts and require the separately obtained source archives.

The app includes a filled 201-row Excel example, a blank Excel template, and a second filled synthetic workbook (same Time/OP, S=5/J=1) for the paired example. Use the first worksheet with numeric values only. All workbooks are embedded and downloadable even offline. Source A uses S=3/J=1. The examples are simulated, not measured valves.

Rebuild and check from the repository root:

```sh
python Ghassan_Malkawi/build_web_app.py --check
node --test Ghassan_Malkawi/web/test_research_tools.js
```

The builder reuses the original engine byte-for-byte except for exposing its two existing fitting functions in the new HTML; no fitting equations or optimizer budgets are changed. The old root app remains intact. Optional browser test: `python Ghassan_Malkawi/web/test_browser.py` with Playwright and system Chromium installed. The local QA ran 25 checks on the exact standalone HTML content in an offline Chromium context (direct `file://` navigation was blocked by the managed environment). This verified workers, XLSX downloads and round-trip imports, export bytes, the pair alignment gate, mathematical demonstrations and mobile width. It does not certify a particular user's browser policy or reproduce new physical experiments. See `web/BROWSER_QA.json`.

## Reproducibility map

| Component | Script | Released evidence |
|---|---|---|
| Model-generated benchmark and common reconstruction engine | `code/R3_audit_unmodified.py` | `evidence/nominal_generator.csv` (synthetic) |
| Matched-command cross-valve transfer, 9 models, two directions and two anchor protocols | `code/run_g02.py` | `evidence/transfer_scores_160.csv` (144 matched scores + 16 descriptive controls; initial individual stem observations omitted) |
| Exact shared-output RMSE floor; directed triangle inequalities | `code/source_condition_bound.py`, `code/verify_finite_record_proofs.py` | `evidence/shared_output_floors.csv`, `evidence/directed_triangle_144.csv` |
| Phase-aligned measured-record reconstruction and minimax diameter | `code/run_marques_holdcycle.py`, `code/independent_qa.py` | `evidence/v4_model_summary.csv`, `evidence/v4_path_information_limits.csv` |
| Synthetic finite-grid S/J ambiguity and equal-phase counterexamples | `code/verify_finite_record_proofs.py` | `evidence/archived_proof_summary.json` |
| Same-coefficient normalization sensitivity | `code/audit_weight_guard.py` | `evidence/weight_guard_diagnostic.csv`, `evidence/weight_guard_summary.json` |
| Unverified stroke/scale scenario sensitivity | `code/g05_calibration_sensitivity.py`, `code/run_calibration_scenarios_portable.py` | `evidence/dense_calibration_scenario_288_model_scores.csv`, `evidence/dense_calibration_scenario_32_group_winners.csv` |
| Source-defined 8-sigma onset and pressure-gain conversion | `code/g07_source_onset_audit.py`, `code/g09_correct_source_gain_replay.py` | Code only; source inputs and local results excluded |
| Exploratory equal-information-set state-feature ablation | `code/source_only_state_ablation.py` | Code only; distinct information-set scenario, not a causal estimator |
| Prior simulated operating-condition scores | `evidence/simulated_operating_condition_scores.csv` | Historical simulation results; separate protocol from matched-valve transfer |

## Run the public checks (no external data needed)

Python 3.13.5 was used for the archived scientific replay; the pinned numerical stack is supplied. Do not use Python `-O`: the archived numerical code uses assertions as evidence gates.

```sh
cd Ghassan_Malkawi
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The public tests verify synthetic behavior and consistency of the archived aggregate score ledgers. They do not establish new physical validation or repeat all source-data runs. Public release portability edits only change command-line paths, the local ledger input interface, the removal of raw single-observation fields from the shared comparison ledger, and documentation. The scientific kernels and declared scenarios remain unchanged.

## Reproduce measured-record diagnostics locally

Obtain the original source inputs separately and comply with source terms. The V1 and V4 records are different versions and must not be pooled as independent valve experiments. The programs check source file SHA-256 identities. Never execute downloaded third-party binaries. Download the source from the publisher; the archive is not redistributed here.

- Marques, F. G. (2019), *Diaphragm control valve model estimation—algorithms and experimental data*, V1: https://doi.org/10.17632/y7jkjt9jjf.1. `Experimental Data.zip` SHA-256: `5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47`.
- Marques, F. G., same dataset, V4: https://doi.org/10.17632/y7jkjt9jjf.4. Use the two original graphite CSVs with the hashes in `run_marques_holdcycle.py`.
- Marques and Garcia (2020), *Parameter estimation and performance comparison of friction models for pneumatic valves*: https://doi.org/10.1016/j.conengprac.2020.104629.
- Choudhury et al. (2005), *Modelling valve stiction*: https://doi.org/10.1016/j.conengprac.2004.05.005.

```sh
# Start inside Ghassan_Malkawi. Create inputs/ and keep outputs/ local.
python code/run_g02.py --source 'inputs/Experimental Data.zip' --out outputs/v1_transfer
python code/source_condition_bound.py --v1 'inputs/Experimental Data.zip' --g02-results outputs/v1_transfer/CROSS_VALVE_NINE_MODELS_PER_FOLD.csv --out outputs/bounds
python code/run_marques_holdcycle.py --data inputs/v4 --output outputs/v4
python code/verify_finite_record_proofs.py --v1 'inputs/Experimental Data.zip' --bounds outputs/bounds/EXACT_MATCHED_COMMAND_HARDWARE_BLIND_BOUNDS.csv --v4-predictions outputs/v4/model_cycle_predictions.csv --replay outputs/v1_transfer/CROSS_VALVE_NINE_MODELS_PER_FOLD.csv --out outputs/proofs
python code/audit_weight_guard.py --source 'inputs/Experimental Data.zip' --out outputs/normalization
python code/g05_calibration_sensitivity.py --v1 'inputs/Experimental Data.zip' --out outputs/scales
python code/run_calibration_scenarios_portable.py --source 'inputs/Experimental Data.zip' --code-dir code --baseline evidence/transfer_scores_160.csv --out outputs/calibration
python code/run_marques_holdcycle.py --data inputs/v4 --output outputs/v4_repeat
python code/independent_qa.py --data inputs/v4 --results outputs/v4 --replay outputs/v4_repeat --out outputs/v4_qa.json
# For the source-defined onset and pressure gain, obtain all four original V1 archives named and hashed in the scripts:
python code/g07_source_onset_audit.py --root inputs --out outputs/onset
python code/g09_correct_source_gain_replay.py --root inputs --out outputs/pressure_gain
# Exploratory diagnostic, not a principal result:
python code/source_only_state_ablation.py --source 'inputs/Experimental Data.zip' --out outputs/state_ablation
```

## Interpretation and rights

The shared-output floor concerns equal weighting and an unrestricted common prediction on aligned records. A midpoint witness uses both observed records and is not an executable source-only predictor. The directed RMSE bounds are retrospective; the inter-record difference requires target measurements. The S/J interval is conditional on the generated law, initial state and grid, not a physical confidence interval. The normalization diagnostic reuses fitted coefficients and does not retrain the model. PTFE scaling scenarios are unverified hypothetical conversions, not sensor calibration. Source-defined movement thresholds and pressure proxies do not constitute independent physical event labels. The V4 cycle records are from one valve, not independent valve experiments. Retrospective fit errors do not establish online prediction, physical stiction detection, or control safety. Failed/negative findings and comparator controls are retained; no universal model superiority is asserted.

The repository's [MIT license](../LICENSE) applies to independently written code and generated examples only; it does not license third-party source archives, raw recordings or publisher artwork. The CSVs under `evidence/` are author-derived aggregate results except for the explicitly identified synthetic example. Do not treat the private manuscript as released. Generative AI assisted script preparation and analysis documentation; human author approval of the research article is separate from software-release checks.
