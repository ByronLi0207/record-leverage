# Reproduction and evidence

Run `make test` from the repository root with `uv` to install the locked environment and run the package and analysis unit tests. Run `make results` to rebuild the analytical and static outputs, or `make figures` to redraw the figures from the checked-in results. `make browser` checks return-period switching, displayed values, fit warnings, and narrow-screen scrolling. It uses Node.js 22 or later and a local Chrome or Chromium installation, which can be specified with `CHROME_BIN`. `make all` rebuilds the results and runs both checks.

| Evidence | How it is generated |
| --- | --- |
| [Annual input audit](kamloops-summer-maxima.csv) | Hash-check the frozen station member and list every summer with completeness, source flag count and the source date and identifier of each eligible peak. |
| [Case results](case.json) and [model table](case-fits.csv) | Refit with and without the record, compute return levels, support and percentile intervals at a shared reference date, generate shape-wise ranks, calculate the stationary profile, check interval precision across seeds, and add a sensitivity fit at the station-source change. |
| [Two-station external check](EXTERNAL_CHECK.md) and [results](external_check.json) | Verify two pinned CanHomT members, apply the prespecified window and completeness rule, and compare results with simulations conditional on each fitted station shape. |
| [Independent fit check](independent-lmom.csv) | Run `lmoments3` against each full and withheld L-moment model and match parameters, upper endpoints and return levels. Case JSON contains fixed-scale Gumbel and likelihood-profile comparisons as well. |
| [Simulation study](PERFORMANCE.md) and [rate table](simulation_rates.csv) | Run independent seeded reference and evaluation batches, then estimate false-alert and detection rates, fit-failure and support-violation rates, and evaluation Monte Carlo error. |
| [Follow-up study](REVIEW_STUDY.md) and [results](review_study.json) | Compare fixed and redrawn reference banks, paired rounded and continuous samples, and alert rates under common shape grids and support rules. |
| [Calibration scope](CALIBRATION_SCOPE.md) and [results](calibration_scope.json) | Stress-test off-grid shapes and coarse quantization. Compare multiple shapes against maximum, gap and trimmed L-moment maximum baselines with a shared empirical false-alert target. |
| [Interval coverage](INTERVAL_STUDY.md) and [results](interval_study.json) | Fit independent stationary series, then check pointwise return-level coverage and prediction coverage of the simulated shift ranges. |
| [Likelihood interval coverage](MLE_INTERVAL_STUDY.md) and [current results](mle_interval_study.json) | Compare nominal percentile, basic, and median-bias-corrected level intervals under stationary and trend likelihood fits. The study notes link to the archived paired-shift experiment. |
| [Endpoint and station-source checks](STRESS_SCOPE.md) and [results](stress_scope.json) | Contrast endpoint-preserving with additive shocks and refit the station step after adding incompletely observed summers. |
| [Reference-bank checks](reference_quality.csv) and [matched examples](matched_examples.json) | Audit the generated references and save the synthetic samples used to illustrate different shifts at similar record heights. |
| [Figure](simulation.svg) and [simulation summary](study_summary.json) | Generate plots and browser aggregates from computed results. |
| [README figure](../docs/record-leverage.png) | Draw the case return levels from the existing result files. |

The standard rebuild uses the bundled station data and separate fixed seeds for case reference ranks, case bootstrap intervals and simulated validation. The public audit draws a fresh reference unless passed a replay seed. The case uses percentile bootstrap intervals on full-fit estimates and records its draw counts and successful refits. Shape profiles compare observed likelihoods under a stationary model and are descriptive. [Case metadata](case.json) · [Simulation settings and study limits](PERFORMANCE.md) · [Data provenance](../data/README.md)
