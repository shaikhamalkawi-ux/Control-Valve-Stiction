# Valve Stiction Reconstruction Lab

## Direct-launch English research lab v2.0

[Open Ghassan_Malkawi Lab](https://shaikhamalkawi-ux.github.io/Control-Valve-Stiction/Ghassan_Malkawi/) — or [download the standalone HTML source](Ghassan_Malkawi/index.html). The updated application adds paired-record transfer, finite-record bounds, a generated-law S/J example, a pressure recurrence calculator and offline archived evidence. Filled Excel examples and a blank template are embedded. The original root application remains unchanged.

## Latest research software and reproducibility extensions

[**Ghassan_Malkawi — source code, tests and aggregate evidence**](Ghassan_Malkawi/README.md). The extensions add measured-record transfer, finite-record information limits, calibration-scenario sensitivity and numerical-normalization diagnostics; third-party raw measurements and private review documents are not redistributed. The original app remains unchanged. See the extension README for source requirements and limitations.

One HTML file for comparing nine methods on an ordered valve-command and stem-position record. The interface is English-only. A numerical example and two Excel downloads are embedded in the HTML, so they do not require a server or internet connection.

## Open and use

Open the [published application](https://shaikhamalkawi-ux.github.io/Control-Valve-Stiction/) directly, or use the standalone file below. See [R3 browser verification](R3_BROWSER_QA.md) for the checks completed and the local-file testing limit.

1. Download [`index.html`](index.html) using GitHub's **Download raw file** button. Keep the `.html` extension and open the file in a current Chrome or Edge browser.
2. Click **Try the example**. The app loads the generated example and compares all nine models.
3. For your own measurements, click **Download Excel template**, fill the first sheet, save it as `.xlsx`, and choose that file in the app. Then click **Compare all 9 models**.
4. Inspect the plots and separate errors for command and position. Download the results or use **Print / save PDF**.

The Excel example is also available as [`valve_example.xlsx`](valve_example.xlsx), and the blank input form as [`valve_data_template.xlsx`](valve_data_template.xlsx). Both can be downloaded from inside the standalone HTML. The filled example contains 201 simulated observations, not measurements from a physical valve.


## Input format

| Header | Meaning | Requirement |
|---|---|---|
| `Time` | Elapsed time in seconds | Strictly increasing numbers |
| `OP` | Controller command to the valve | Synchronized with the position channel |
| `MV` | Independently measured valve stem position | Do not substitute process variable PV or a command tag merely named MV |

Use 60–1,000 consecutive paired rows. Keep headers in row 1 of the first Excel sheet. Use numbers rather than formulas; the reader rejects formula cells to avoid stale cached results. Leave missing values identifiable and resolve them before analysis; the app does not silently replace them with zeros. CSV, tab-delimited text and pasting three columns from Excel are also supported. The example uses percentage points of valve span; imported position errors use the supplied position units. Files over 10 MB are rejected.

## What the results establish

The app reconstructs two recorded coordinates from known sample order. It compares interpolation, a missing middle segment, or extrapolation at a record's ends. It does not identify a causal command-to-position model, diagnose physical stiction, certify safety, or tune a controller. A good fit to one declared split is not evidence of industrial superiority.

The nine methods are FCM6–TS, SC9–TS, SC16–TS, ANFIS9–TS, linear interpolation, not-a-knot cubic spline, PCHIP, fifth-degree polynomial regression, and a cubic regression spline with seven interior knots. All methods share the same training/test split and use training-channel ranges for normalization. The random browser split uses a deterministic LCG shuffle; it is different from the Python PCG64 split registry. The app displays a single split, not the paper's ten-repeat average.

ANFIS uses a fixed 90-iteration Nelder–Mead budget. This is not a convergence guarantee. The separate Python diagnostic with budgets of 90, 250 and 1000 retained every run; all 30 nominal random fits stopped at the iteration limit, and the fuzzy ranking changed. See `diagnostics/anfis_budget_diagnostic_summary.csv`. No diagnostic budget was selected from held-out performance to replace the declared benchmark.

The JavaScript and Python engines are compared on the same synthetic inputs and splits by `test_browser_engine.py`. All 36 R3 comparisons pass the same 1e-6 absolute combined-NRMSE tolerance, including the endpoints. The largest recorded difference is 2.995e-7. R3 harmonizes the browser Gaussian denominator with the Python reference (sum plus machine epsilon); the earlier browser release used a different extrapolation convention. This is implementation agreement within declared tolerances, not bitwise equivalence or experimental validation. See the numerical-method note in `CHANGELOG.md`.

## Reproduce the public numerical work

Python 3.12/3.13 and Node.js 22 were used. Install the declared Python dependencies, then run:

```sh
python -m pip install -r requirements.txt
python generate_example.py --output generated_example.csv
python audit.py generated_example.csv results
python -m unittest -v test_browser_engine test_nominal_scaler_isolation
python audit_anfis_budget.py generated_example.csv budget_results
```

`generate_example.py` creates an 801-row simulation. Repeated cycles are not independent experiments. The HTML/Excel example is a single 201-point cycle.

To rebuild the standalone HTML after editing its readable components:

```sh
python build_app.py
```

This embeds `engine.js` and the two supplied Excel workbooks in `app_shell.html`. Only the Python standard library is required for this build. `index.html` remains usable by itself.

`supplementary.py` and `make_figures.py` contain additional conditioning, archived-fit and external-data workflows. They require the exact separately obtained original and external archives, which are not included here. `supplementary.py INPUT_DIRECTORY RESULT_DIRECTORY` follows `audit.py`; `make_figures.py INPUT_CSV RESULT_DIRECTORY FIGURE_DIRECTORY` uses those outputs. The public synthetic checks do not require private files.

## Sources and rights

The independently written software and generated examples in this repository are released under the [MIT license](LICENSE). This grant does not cover original coauthor archives, manuscripts, peer-review documents, third-party papers, or third-party measurements. Those materials are not bundled. A source's public availability is not, by itself, permission to redistribute its contents.

- Choudhury et al. (2005), *Modelling valve stiction*: https://doi.org/10.1016/j.conengprac.2004.05.005.
- Dambros et al. (2021), industrial control-loop datasets and SISO Viewer: https://doi.org/10.1016/j.compchemeng.2020.107198.
- DAMADICS source: https://iair.mchtr.pw.edu.pl/Damadics.
- SACAC process-loop repository: https://sacac.org.za/resources/.

The example generator is an independent implementation of the specified benchmark law. Its simulated outputs must not be described as acquired industrial data. A genuine physical-stiction evaluation requires provenance, synchronized command and measured position, independent fault evidence, and permission for the intended use.

Version 1.1 / R3, English-only interface update, 10 December 2026. See [CHANGELOG.md](CHANGELOG.md) for corrections and limits.
