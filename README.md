# Valve Stiction Reconstruction Lab

A browser-based, offline research demonstrator for comparing fuzzy and conventional **known-coordinate trajectory reconstruction** methods. It is not an online stem-position predictor, a validated stiction detector, a safety assessment, or a valve controller.

## Start in three steps
1. Download [index.html](index.html) (use GitHub's download/raw-file button) and open it in a current desktop browser, or use GitHub Pages once enabled.
2. Click **Compare all 9 models** for the built-in numerical example. Alternatively import a CSV, a plain `.xlsx` first-sheet table, or paste three numeric columns from Excel.
3. Inspect the combined and valve-position errors, switch between the models, and download the results, held-out estimates or text report. Use Print / save PDF for a printable report.

Your file is processed inside your browser. There is no analysis server, telemetry, or upload of measurement values. The standalone HTML contains its own numerical engine and can be used without network access. Local-file restrictions in a particular managed browser may require a normal web server. Data: 60–1,000 ordered, paired samples; headers `Time, OP, MV`; strictly increasing time; finite numeric values; both training channels must vary. `OP` means controller demand and `MV` means independently measured valve stem position. The built-in example is purely simulated; imported data are not automatically established as fault-confirmed.

## Methods
Four Gaussian Takagi–Sugeno models (FCM6, SC9, SC16, ANFIS9) and five conventional methods: linear interpolation, not-a-knot cubic spline, PCHIP, fifth-degree polynomial regression, and fixed seven-interior-knot cubic regression spline. The app uses one random or contiguous 70/30 split; the random split is a JavaScript LCG shuffle, not the Python PCG64 registry. Normalization uses the training ranges only. A chronological block split is retrospective; end blocks require extrapolation. Model-specific rank deficiency and non-finite values produce a HOLD. No model is assumed best.

The browser uses native floating-point algorithms, consequent ridge 1e-8, and 90 Nelder–Mead iterations for ANFIS. Its calculations were compared with the independent Python/SciPy implementation using exactly the same input and split (36 model/protocol comparisons). See `browser_reference_comparison.csv` and `test_browser_engine.py`. End-block extrapolation is especially condition-sensitive; agreement is numerical, not bitwise. The browser's single-split values must not be confused with a ten-repeat research protocol. No real-fault detection or industrial prediction validation is claimed.

## Reproduce the synthetic numerical audit
Python 3.13 and Node.js 22 were used.
```sh
python -m pip install -r requirements.txt
python generate_example.py --output generated_example.csv
python audit.py generated_example.csv results
python -m unittest -v test_browser_engine
```
`generate_example.py` creates a new 801-row model-generated numerical record from the stated demand/state law. The browser demo is its own 201-point synthetic cycle; the data in `synthetic_example.csv` are newly generated, not industrial sensor observations.

Additional source-admission/conditioning/external comparison and figure scripts (`supplementary.py`, `make_figures.py`) are included as independent analysis code. These require the exact separately acquired original submission and source archives, which are NOT distributed here. `supplementary.py INPUT_DIRECTORY RESULT_DIRECTORY` expects the original archive and external datasets under their source filenames and should be run after `audit.py` on an authorized copy of the original benchmark. `make_figures.py INPUT_CSV RESULT_DIRECTORY FIGURE_DIRECTORY` requires those audit outputs. The public synthetic-only audit and browser tests run independently. The original MATLAB source, original author archive, full industrial measurement datasets, review correspondence, manuscript, and third-party PDFs are not distributed.

## Sources and redistribution
- Choudhury et al. (2005), *Modelling valve stiction*, https://doi.org/10.1016/j.conengprac.2004.05.005.
- Dambros et al. (2021), industrial control-loop datasets and SISO Viewer: https://doi.org/10.1016/j.compchemeng.2020.107198.
- DAMADICS source: https://iair.mchtr.pw.edu.pl/Damadics.
- Industrial control-loop repository: https://sacac.org.za/resources/.

This public repository makes newly written analysis and demonstration files available for inspection and download. Third-party raw data must be obtained from their source and used under the relevant terms. Public repository visibility is not a grant of a third-party data or code license. Formal software licensing and release of original coauthor materials remain subject to the rights holders' authorization.

## Files
- `index.html`: standalone application.
- `engine.js`: browser numerical implementation.
- `synthetic_example.csv`, `csv_template.csv`: generated example and blank header template.
- `audit.py`, `generate_example.py`: independently runnable Python synthetic audit.
- `supplementary.py`, `make_figures.py`: additional audit workflows requiring authorized input archives.
- `test_browser_engine.py`, `browser_reference_comparison.csv`, `browser_qa.txt`: verification.

Version: public demonstrator 1.0. Research use only.
