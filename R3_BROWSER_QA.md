# R3 application verification

Pre-deployment verification, 10 December 2026:

- JavaScript syntax checks passed for the engine and user interface.
- Both embedded XLSX files match the separately supplied workbooks byte for byte.
- Excel numeric values, headers, workbook structure and saved styling checks passed.
- There are no external script or stylesheet dependencies in index.html.
- Rebuilding index.html from app_shell.html, engine.js and the two Excel files produces identical bytes.
- All 36 same-input/split browser-engine versus Python comparisons passed at a common 1e-6 tolerance. Largest combined-NRMSE difference: 2.995e-7.
- Four numerical and scaler-isolation unit tests passed.

Interactive browser and file-download checks will be recorded after deployment. These entries do not claim that the current UI has already been tested in a browser.
