# Reproduction and evidence

Run `make all` from the repository root with `uv`, Node.js 22 or later, and Chrome or Chromium. The command installs the locked environment, rebuilds all analytical and static outputs, runs the tests, and executes the browser comparison. The browser checker recognizes `CHROME_BIN` and common browser installations. `make results` stops after numerical and static generation. `make figures` draws the statistical figures from the checked-in results. `make test` runs the package and analysis unit tests, and `make browser` repeats the static parity check on the built result.

| Evidence | How it is generated |
| --- | --- |
| [Annual input audit](kamloops-summer-maxima.csv) | Hash-check the frozen station member and list every summer with completeness, source flag count and the source date and identifier of each eligible peak. |
| [Case results](case.json) and [model table](case-fits.csv) | Refit with and without the record, compute return levels, support and percentile intervals at a shared reference date, generate shape-wise ranks, calculate the stationary profile, check interval precision across seeds, and add a sensitivity fit at the station-source change. |
| [Independent fit check](independent-lmom.csv) | Run `lmoments3` against each full and withheld L-moment model and match parameters, upper endpoints and return levels. Case JSON contains fixed-scale Gumbel and likelihood-profile comparisons as well. |
| [Simulation study](PERFORMANCE.md) and [rate table](simulation_rates.csv) | Run independent seeded reference and evaluation batches, then estimate false-alert and detection rates, fit-failure and support-violation rates, and evaluation Monte Carlo error. |
| [Follow-up study](REVIEW_STUDY.md) and [results](review_study.json) | Compare fixed and redrawn reference banks, paired rounded and continuous samples, and alert rates under common shape grids and support rules. |
| [Calibration scope](CALIBRATION_SCOPE.md) and [results](calibration_scope.json) | Stress-test off-grid shapes and coarse quantization. Compare multiple shapes against maximum, gap and trimmed L-moment maximum baselines with a shared empirical false-alert target. |
| [Interval coverage](INTERVAL_STUDY.md) and [results](interval_study.json) | Fit independent stationary series, then check pointwise return-level coverage and prediction coverage of the simulated shift ranges. |
| [Likelihood interval coverage](MLE_INTERVAL_STUDY.md) | Check return-level and paired shift coverage under stationary and trend likelihood fits with independent simulated series. |
| [Endpoint and station-source checks](STRESS_SCOPE.md) and [results](stress_scope.json) | Contrast endpoint-preserving with additive shocks and refit the station step after adding incompletely observed summers. |
| [Reference-bank checks](reference_quality.csv) and [matched examples](matched_examples.json) | Audit the generated references and save the synthetic samples used to illustrate different shifts at similar record heights. |
| [Figure](simulation.svg) and [simulation summary](study_summary.json) | Generate plots and browser aggregates from computed results. |
| [README figure](../docs/record-leverage.png) and [cover](../docs/cover.png) | Draw the case estimates and simulation false-alert rates from the existing result files using the local figure style. |
| [Browser parity](browser-check.json) | Load the static page in a fresh headless browser, verify the package outputs against the rendered data and test keyboard controls, local navigation and a narrow viewport. |

The standard rebuild uses the bundled station data and separate fixed seeds for case reference ranks, case bootstrap intervals and simulated validation. The public audit draws a fresh reference unless passed a replay seed. The case uses percentile bootstrap intervals on full-fit estimates and records its draw counts and successful refits. Shape profiles compare observed likelihoods under a stationary model and are descriptive. [Case metadata](case.json) · [Simulation settings and study limits](PERFORMANCE.md) · [Data provenance](../data/README.md)
