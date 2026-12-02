# Coverage of return levels and simulated shift ranges

The case reports two intervals in degrees Celsius. The level interval is the 2.5th to 97.5th percentile of full-sample refits under the fitted full model. The paired range takes the same percentiles of the signed shift within each simulated series. For every replicate, select its own maximum, delete that row, and refit at the same reference time. For a trend model the simulation keeps the observed time coordinates and deletes the selected observation's time along with its value. Pairing preserves the dependence between the fits. The paired range describes shifts in another series under the fitted model and has no confidence-interval interpretation for the already observed shift. [Case intervals](case-fits.csv) · [Implementation](build_case.py)

Both intervals are suppressed if the original full-sample fit excludes an observation from its support. Each interval needs at least 90% finite bootstrap results. A failure of a simulated withheld refit affects the paired range alone. A finite L-moment refit is counted even if it has its own fitted support conflict. The case uses 6,399 draws for the Gumbel L-moment row and 1,599 per supported likelihood row. Across five seeds, the span of the Gumbel 50-year upper level bound was 0.251°C with 1,599 draws and 0.066°C with 6,399. [Seed checks, counts and bounds](case.json)

## Simulation design

In each scenario, draw 1,200 independent fitting series of 70 annual maxima and 1,200 independent held-out series from the same model at location zero and unit scale. Generate 799 parametric draws per fit. The level check asks whether the interval contains the true 50-year return level. The paired-range check asks whether it contains the shift computed on the independent held-out series. The same support rule as in the case governs display. The table uses displayed intervals for the denominator and reports evaluation Monte Carlo standard errors (MCSE) in percentage points. Seed 2026120203 is reserved for this study. Each scenario spawns separate streams for fitting, bootstrap, and held-out samples. [Settings and results](interval_study.json)

| Generating model and fitted estimator | Intervals displayed / attempted | True level covered | Held-out shift covered |
| --- | ---: | ---: | ---: |
| Gumbel, Gumbel L-moments | 1,200 / 1,200 | 1,129 / 1,200 (94.1%, MCSE 0.68 pp) | 1,116 / 1,200 (93.0%, MCSE 0.74 pp) |
| GEV ξ = −0.30, GEV L-moments | 1,137 / 1,200 | 1,086 / 1,137 (95.5%, MCSE 0.61 pp) | 950 / 1,137 (83.6%, MCSE 1.10 pp) |
| GEV ξ = +0.30, GEV L-moments | 1,197 / 1,200 | 1,104 / 1,197 (92.2%, MCSE 0.77 pp) | 1,056 / 1,197 (88.2%, MCSE 0.93 pp) |

Several checks fall below the nominal 95%. The short-tail paired range covered a held-out shift in 79.17% of all attempts when absent ranges are included in the denominator. More inner replicates reduce quantile simulation error. The coverage findings also reflect fitting unknown parameters and, for GEV, uncertainty about the tail shape. A separate check uses stationary and trend likelihood fits. Both experiments generate continuous observations. [Machine-readable results](interval_study.json) · [Likelihood coverage](MLE_INTERVAL_STUDY.md)

Run `uv run --locked python -m validation.interval_study` from the repository root or use `make all`. [Simulation code](interval_study.py)
