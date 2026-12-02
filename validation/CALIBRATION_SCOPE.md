# Calibration scope and shock comparisons

These experiments use 70 independent blocks and the one-sided 50-year deletion diagnostic at a nominal 5% level. Simulation counts, per-rate Monte Carlo standard errors (MCSEs), pointwise Wilson intervals, and paired differences are in the [machine-readable results](calibration_scope.json). Evaluation uncertainty is conditional on the simulated banks. Rates from different banks describe separate realizations of reference uncertainty. The [repeated-bank study](REVIEW_STUDY.md) describes its effect at specified null shapes.

Within each experiment, reference and evaluation streams are distinct. Comparisons reuse evaluation trials deliberately across methods, across the two shape grids, and before and after rounding or perturbation. An earlier version used the same seed root for this study and the stationary L-moment coverage study, which overlapped two families of child streams across the studies. The current coverage study uses a separate seed root. [Coverage experiment](INTERVAL_STUDY.md)

## The edge of the shape grid

We evaluated the CLI's seven-point grid from −0.45 to +0.45 and a sensitivity grid that adds −0.49 and +0.49. Each bank used 9,999 reference samples per shape and shared uniforms across its shapes. The archived bank used seed 26012021. A separate independently simulated bank and all evaluation samples use separate streams from seed 2026120202. For each of 17 generating shapes, 60,000 fresh observations were tested against both grids and both banks. The most stringent reference cutoff came from +0.45 for both default banks and +0.49 for both extended banks.

| Generating shape | Default, archived | Default, independent | Extended, archived | Extended, independent |
|:--|--:|--:|--:|--:|
| +0.45 | 5.510% | 4.888% | 3.908% | 3.382% |
| +0.49 | 7.270% | 6.472% | 5.380% | 4.692% |
| +0.50 | 7.882% | 7.078% | 5.847% | 5.173% |

At +0.49, the default-grid MCSEs are 0.106 and 0.100 percentage points for the archived and independent banks. Both reproduce elevated false alerts outside the default grid. Adding ±0.49 raises each bank's cutoff and reduces empirical false alerts in this sweep. The default grid stays fixed in the public audit. Finite-sample control applies at a predeclared generating shape on the grid when averaging over the observation and a fresh reference. These empirical rates do not establish control throughout an interval, and +0.50 remains outside the sensitivity grid.

## Rounding resolution and alignment

The Gumbel experiment uses 9,999 reference samples and 50,000 evaluation samples from separate streams of seed 52614. Every row below reuses the same continuous trials. For a location-standardized, unit-scale draw $X$, the recorded bin is the nearest integer to $X/r+\phi$, where $r$ is the measurement quantum divided by the scale and $\phi$ is the position of the location within one measurement step. The physical Kamloops calculation uses the fitted Gumbel location 36.789°C, scale 1.615°C, and 0.1°C rounding to multiples of that quantum. The actual ratio is 0.06193 and phase is 0.89391. The synthetic coarse case uses $r=3.333$ across four chosen alignments.

| Rounding in the observed sample | Continuous reference | Reference rounded with the same rule |
|:--|--:|--:|
| None | 4.944% | — |
| Kamloops, 0.1°C | 4.926% | 4.928% |
| Coarse, phase 0 | 35.234% | 3.554% |
| Coarse, phase 0.25 | 3.384% | 4.804% |
| Coarse, phase 0.50 | 0.772% | 5.448% |
| Coarse, phase 0.75 | 24.196% | 4.792% |

At phase 0 in the coarse experiment, the mismatched calculation alerted in 17,617 of 50,000 trials (MCSE 0.214 percentage points). The matched calculation alerted in 1,777 (MCSE 0.083 points). Matching the measurement process requires its quantum and the location and scale relative to the rounding grid. At a known fixed measurement model, the independent observation and rounded reference share the same score distribution. Using the weak upper-tail comparison preserves the conservative treatment of ties. The rounded Gumbel calculation uses the 50-year score's order-equivalent maximum form $[nM-\sum_i X_i]/[\sum_{i<j}|X_i-X_j|]$ to preserve exact equal ratios under the modest integer bin counts in these tests. Constant record-withheld samples have unavailable scores. Rounding behavior for other generating models and measured scales is application-specific. [Gumbel ranking derivation](../paper/note.md) · [Previous Gumbel and GEV checks](REVIEW_STUDY.md)

## Comparable false-alert budgets and a trimmed maximum

Alongside the deletion shift, the ordinary standardized maximum, and top-two gap, we tested a maximum standardized by upper-trim-one L-moments. Using order statistics from independent conceptual pairs and triples, its location is $\lambda_1^{(0,1)}=E[X_{1:2}]$ and its scale is $\lambda_2^{(0,1)}=(E[X_{2:3}]-E[X_{1:3}])/2$. The sample estimates average these kernels over all pairs or triples using order-statistic weights. The score is $(M-\hat\lambda_1^{(0,1)})/\hat\lambda_2^{(0,1)}$ when the scale is positive. This score standardizes the maximum without fitting a tail shape. [Original trimmed L-moment definition](https://doi.org/10.1016/S0167-9473(02)00250-5) · [Check against explicit pair and triple averages](../tests/test_calibration_scope.py)

Each rule used the most stringent 5% upper-tail cutoff across 13 training shapes (30,000 trials each). Independent evaluation used 24,000 trials per shape at those shapes and 12 additional midpoints. The worst observed null rates were 4.78% for the deletion shift, 4.81% for the ordinary maximum, 4.75% for the gap, and 4.78% for the trimmed maximum. All four maxima occurred at +0.45 (MCSEs about 0.14 percentage points). The shared target compares the worst tested false-alert rate, while null rates at a particular shape can still differ. The shape-specific comparison in the [result file](calibration_scope.json) uses cutoffs trained at the known generating shape and independent trials.

We added four or six generating-scale units to one fixed block before reselecting the sample maximum. The rates use identical data across all four scores and preserve the full attempted denominators. The finite-grid results below include zero-shock rows to show the local null budgets.

| Generating shape | Shock in scale units | Deletion shift | Ordinary maximum | Top-two gap | Trimmed maximum |
|:--|--:|--:|--:|--:|--:|
| −0.30 or 0.00 | 0, +4, or +6 | 0/24,000 each | 0/24,000 each | 0/24,000 each | 0/24,000 each |
| +0.30 | 0 | 0.70% | 0.49% | 0.64% | 0.51% |
| +0.30 | +4 | 0.62% | 0.45% | 0.59% | 0.48% |
| +0.30 | +6 | 0.57% | 0.45% | 0.54% | 0.45% |
| +0.45 | 0 | 4.78% | 4.81% | 4.75% | 4.78% |
| +0.45 | +4 | 4.50% | 4.50% | 4.50% | 4.51% |
| +0.45 | +6 | 4.34% | 4.43% | 4.39% | 4.38% |

The per-rate 95% Wilson upper bound for 0/24,000 is 0.016%. With the known short-tailed shape −0.30, the +4 shock raised alert rates to 87.73% for the deletion shift and 86.35% for the trimmed maximum, whose unshocked rates were 4.92% and 4.91%. Across the two positively shaped examples, all four finite-grid alert rates decreased under these fixed-block shocks. This stress profile shows that comparable worst-case size can coexist with weak or decreasing alert rates even for the alternative score. These experiments cover named shapes and one shock placement, and external validation requires independently prespecified stations and windows.

## Reproduce

From the repository root, run `uv run --locked python -m validation.calibration_scope` after generating `validation/case.json`. The output stores attempted and rejected counts, MCSEs, Wilson intervals, and cutoffs for the finite-grid comparisons. [Runner](calibration_scope.py) · [Results](calibration_scope.json)
