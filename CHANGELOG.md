# Changes

## English-only application update — 10 December 2026

- Removed the Arabic language switch and all Arabic interface strings. The page now opens in English regardless of browser locale.
- Updated the app shell and standalone built index together; the nine-model engine and both embedded Excel workbooks are unchanged.
- Updated the README to use English only. This is a presentation-only release, not a scientific revision.

## R3 / application 1.1 — 10 December 2026

- Added English/Arabic controls and a one-click example comparison.
- Embedded a numeric Excel example and a blank Excel template in the standalone HTML. Downloading them does not depend on a network connection.
- Added clearer definitions of Time, OP and measured stem position MV. Rejected Excel formulas to avoid silently reading stale cached values. Added support for CR-only CSV line endings.
- Preserved the nine models, declared splits and 90-iteration browser ANFIS budget. Harmonized Gaussian-weight normalization with the existing Python reference and tightened all demo comparison tolerances to 1e-6.
- Fixed a nominal-normalization defect in `supplementary.py`: per-window external scalers no longer carry over into the later nominal static or frozen-model calculations. Public regression tests check isolation from preceding external scaler values.
- Added the complete predeclared 90/250/1000-iteration diagnostic. All outcomes and optimizer termination states are retained. The main comparison remains the declared 90-iteration protocol.
- Added an explicit MIT license for newly written software and generated examples. Third-party data and original private materials remain outside that grant.

### Numerical corrections

The nominal static polynomial and TS16 position NRMSE values change from 0.018397 and 0.018256 to 0.023771 and 0.023568. Their complete loss of loop area remains. The nominal frozen ANFIS position NRMSE changes from 0.002725 to 0.002756; the remaining affected entries are recorded in the accompanying diagnostic CSVs. The main common-split random, contiguous-block and noise calculations use their own scalers and are unchanged by this fix.

The corrected nominal-reference outputs are invariant to two preceding external scaler states, and they match the independently saved full-fit calculation to floating-point precision. This is focused verification of a real defect, not a claim of newly rerunning every industrial dataset.

### Numerical-method note

R2 used log-shifted Gaussian normalization in the browser, while Python used a denominator with added machine epsilon. This was a semantic extrapolation difference, not merely rounding. R3 changes only the browser to match the retained research convention. All 36 identical-input/split comparisons now pass a single 1e-6 combined-NRMSE tolerance; the maximum is 2.995e-7. Python research results are unchanged by this browser correction. The test does not establish universal agreement for arbitrary uploaded data or convergence of the optimizer.

### Scientific scope

Recorded-trajectory reconstruction, causal input-to-position prediction and physical-stiction detection are separate tasks. A synthetic example, a paired industrial record without a verified sticky-valve label, or a static calibration lookup does not by itself establish all three. The interface reports the reconstruction task only.
