# R3 application verification

Verified on 10 December 2026 (Asia/Dubai). Application code commit: `d36f70aa81aef20060d9fd807f8dbe6fbf512f90`. This record concerns implementation and usability; it is not physical validation of valve-stiction prediction.

## Numerical and build checks

- JavaScript syntax checks passed for the engine and user interface.
- Both embedded XLSX files match the separately supplied workbooks byte for byte.
- Excel numeric values, headers, workbook structure and saved styling checks passed.
- The HTML has no external script, stylesheet, font, or data dependency. Its worker and Excel examples are embedded.
- Rebuilding the standalone file from the readable shell, engine and Excel files produced identical bytes.
- All 36 same-input/split browser-engine versus Python comparisons passed a common 1e-6 absolute combined-NRMSE tolerance. Largest difference: 2.995e-7. This is a tested-case tolerance, not a universal bound.
- Four numerical and scaler-isolation unit tests passed locally and in GitHub Actions.
- GitHub Actions numerical checks and Pages deployment completed successfully for the application commit above.

## Interactive checks on the published application

URL: https://shaikhamalkawi-ux.github.io/Control-Valve-Stiction/

- The page loaded with the example and the three-step workflow.
- **Try the example** evaluated 9/9 methods on 201 samples with 141 training and 60 test samples. For this browser split, PCHIP's combined NRMSE displayed as 0.000157. This is not the manuscript's ten-repeat mean.
- Switching to Arabic translated the main workflow, buttons, table headings and scope explanation. Model names and some technical details remain in English.
- Both Excel download buttons produced complete files. Their bytes matched the release files exactly (example 11,066 bytes; blank template 8,072 bytes).
- The downloaded example was reimported after restoring its `.xlsx` filename, then evaluated successfully: 9/9 methods, 201 rows, and the same displayed random-split results as the embedded example. The automation download store initially substituted an extensionless UUID filename; that first import was correctly rejected as an invalid text input. No workbook content was altered.
- Selecting the middle-segment hold-out and comparing again evaluated 9/9 methods. Cubic spline had the lowest combined error for that split (displayed 0.012314).
- Results CSV, held-out estimates CSV, and text-report downloads completed. The results file contained nine model rows; the estimates file contained 540 rows (9 methods x 60 held-out samples). The text report recorded the actual split indices and training ranges.
- The Arabic result plots and download controls were visually inspected in the browser.

## Verification boundaries

The cloud browser permits only HTTP/HTTPS navigation and rejected a `file://` navigation to the standalone HTML. No workaround was used. Consequently, this release has live-browser behavioral checks plus a verified self-contained build, but this session does not claim a completed double-click/offline browser acceptance test. The file is designed to open directly in a current Chrome or Edge browser; Excel import uses the browser's native decompression API.

Print-dialog behavior and mobile layout were not newly exercised in R3. Earlier R2 checks, where retained, are explicitly historical. Extension-internal console errors are not application test failures; the observed calculations and exports above completed.

## Workbook fingerprints

- `valve_example.xlsx`: `4b35895fce935e77a3e71a6e514940eb2fe98fe471438acb4d1b8c2d24aa53f8`
- `valve_data_template.xlsx`: `b2fc807508791f7b9b606615e078e2f3f3c494450c45393220880bc08ec40314`
