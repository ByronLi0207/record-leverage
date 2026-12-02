# Calibration and detection study

Run `uv run --locked python validation/study.py` from the repository root. This regenerates the [rate table](simulation_rates.csv), [reference diagnostics](reference_quality.csv), [example samples](matched_examples.json), [summary used by the demo](study_summary.json), and [figure](simulation.svg). The default settings use seed `20261202`, samples of 70 maxima, 8,191 reference draws and 6,000 independent evaluation trials per generating shape. The reference bank stays fixed within the evaluation. Each pointwise Monte Carlo rank therefore has a minimum of 1/8,192, about 0.0122%. The seed and parameters are in the summary.

## Design

- **Stationary null.** Simulate unit-scale, zero-location GEV samples at the seven reference shapes from −0.45 to +0.45 in steps of 0.15 and at their six midpoints. Fit both the full and record-deleted samples using L-moments. Compute the signed, full-scale-normalized shifts for the 20-, 50-, and 100-year levels for each sample. Compare to a matched reference at the true shape, the largest pointwise rank across the seven grid shapes, and a descriptive plug-in reference obtained by rounding the fitted full-sample shape to the nearest grid point. The matched reference at each midpoint is a benchmark. Midpoint samples are outside the grid procedure’s finite-sample guarantee. The rate table includes a Bonferroni-adjusted scan across the three periods.
- **Competing diagnostics.** Compare the deletion shifts with the standardized sample maximum, `(max − fitted location) / fitted scale`, and the difference between the two highest values divided by fitted scale. All scores use the same samples, the respective right-tail ranks, and a nominal 5% cutoff. A separate Gumbel experiment runs the main two-parameter L-moment estimator with a matched reference and a deliberately mismatched reference that deletes a fixed first row from each simulated sample. Its evaluation still deletes the largest value.
- **One-year shifts.** Under a short-tailed background with shape −0.30, add 1, 2, 4, or 6 scale units to the same prespecified year in each nominally stationary series. The shifted year is eligible for selection alongside every other year. Reuse the same stationary base draws across shift magnitudes. The table records how often the shifted year became the maximum. These magnitudes describe the simulation’s standardized scale.
- **Warming and dependence.** Add a linear location trend of two scale units from the first to the last block to the same short-tailed base sample. Separately, use a stationary Gaussian AR(1) copula with latent correlation 0.55 and transform its marginals to the same short-tailed GEV. Continue to use the stationary independent reference for both scenarios. These are stress tests of the reference assumptions.

A smaller rank means a larger statistic relative to its null reference. A numerical failure leaves the observed diagnostic unavailable and contributes a non-alert to the denominator. An unavailable simulated diagnostic stays in the reference bank as an upper-tail count. The reference and evaluation tables count fit failures and support violations separately, including the corresponding record-deleted fits. An L-moment fit with a support violation still yields a numerical diagnostic and is counted as fitted. Its fitted tail has an explicit adequacy problem.

The rate denominator is the number of attempted evaluation trials. `mcse` is the binomial standard error of the alert proportion with the reference bank held fixed. Wilson intervals show evaluation uncertainty even when the simulation produces zero alerts. Paired diagnostic differences use the per-trial difference between the two alert indicators and report its standard error divided by the square root of the number of trials. These errors describe evaluation noise. Finite reference-bank variation is shared by the trials and excluded from these errors.

## Results

On stationary samples under the matched generating shape, all three GEV deletion-shift alert rates ranged from **4.40% to 5.27%** across the tested shapes. In the Gumbel control, matched record selection gave **4.87%** alerts (292/6,000, MCSE 0.28 percentage points). Arbitrary-year deletion in the reference gave **99.55%** (5,973/6,000, MCSE 0.09 percentage points). This contrast isolates a mismatch between the analysis and the way its reference is simulated. It does not compare two valid diagnostics. [Summary and rates](study_summary.json)

| Short-tailed case, shape −0.30 | 50-year deletion shift | Standardized maximum | Top-two gap |
| --- | ---: | ---: | ---: |
| Stationary, no added heat | 4.55% | 4.28% | 4.75% |
| Add 2 scale units to one prespecified year | 24.05% | 22.43% | 22.82% |
| Add 4 scale units to one prespecified year | 87.72% | 85.67% | 86.60% |
| Add 6 scale units to one prespecified year | 99.97% | 99.92% | 99.95% |

These rates use the matched **known-shape** reference. At the four-scale perturbation, the shift’s paired advantage was **2.05 percentage points** over the maximum (paired MCSE 0.21 points) and **1.12 points** over the top-two gap (paired MCSE 0.29 points). These are scenario-specific differences at the same nominal alert threshold. Under the broad finite-grid envelope, the 50-year diagnostic produced **0 alerts in 6,000 trials** even at the six-scale perturbation. That is an empirical illustration of the cost of protecting against all the specified tail shapes. [Rates, failures, and MC error](simulation_rates.csv)

Under the matched-shape stationary reference, adding the warming trend gave **9.25%** 50-year alerts (MCSE 0.37 points), compared with **4.55%** (MCSE 0.27 points) for the same base draws. The latent AR(1) scenario gave **4.90%** (MCSE 0.28 points). The widening under this one warming design illustrates that a diagnostic alert alone cannot separate a record shock from a process change. The six off-grid midpoint experiments probe this setup empirically. They do not establish continuous-shape error control. [Full study results](simulation_rates.csv)

All evaluated D50 fits produced finite values. For iid shape −0.45, **797/6,000** full L-moment fits put at least one observation outside fitted support. The numerical result and fitted support answer different questions. [Evaluation rate and support table](simulation_rates.csv) · [Reference-bank diagnostics](reference_quality.csv)

![Stationary alert rates by GEV shape and single-year detection across three diagnostics](simulation.svg)

## Two similar records

An illustrative search through the short-tailed stationary evaluation trials selected two samples within 0.05 scale units on all three matching variables (raw maximum, standardized maximum, standardized top-two gap), with both full-sample fits covering their observations. The pair maximizes the 50-year shift difference among matches where the deletion test changes alert status and the two baseline tests stay above the threshold. The examples are deliberately selected to show why similar records can lead to different fitted tail changes. [Samples and full precision scores](matched_examples.json)

| Example | Raw record | Standardized maximum | Top-two gap | Shape before → after deletion | 50-year shift | Known-shape p for shift |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Smaller shift | 2.927 | 3.178 | 0.303 | −0.086 → −0.105 | 0.184 | 0.182 |
| Larger shift | 2.905 | 3.129 | 0.299 | −0.263 → −0.318 | 0.238 | 0.037 |

The scales above are dimensionless. These two examples use the matched known-shape reference and show estimator behavior in two synthetic samples. The rate table supplies the broader experiment for any performance comparison.
