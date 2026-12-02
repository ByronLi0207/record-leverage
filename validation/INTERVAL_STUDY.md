# Coverage of return levels and simulated shift ranges

The case reports two intervals in degrees Celsius. The level interval is the 2.5th to 97.5th percentile of full-sample refits under the fitted full model. The paired range takes the same percentiles of the signed shift within each simulated series. For every replicate, select its own maximum, delete that row, and refit at the same reference time. For a trend model the simulation keeps the observed time coordinates and deletes the selected observation's time along with its value. Pairing preserves the dependence between the fits. The paired range describes shifts in another series under the fitted model and has no confidence-interval interpretation for the already observed shift. [Case intervals](case-fits.csv) · [Implementation](build_case.py)

Both intervals are suppressed if the original full-sample fit excludes an observation from its support. Each interval needs at least 90% finite bootstrap results. A failure of a simulated withheld refit affects the paired range alone. A finite L-moment refit is counted even if it has its own fitted support conflict. The case uses 6,399 draws for the Gumbel L-moment row and 1,599 per supported likelihood row. Across five seeds, the span of the Gumbel 50-year upper level bound was 0.251°C with 1,599 draws and 0.066°C with 6,399. [Seed checks, counts and bounds](case.json)

## Simulation design

In each scenario, draw 1,200 independent fitting series of 70 annual maxima and 1,200 independent held-out series from the same model at location zero and unit scale. Generate 799 parametric draws per fit. The level check asks whether the interval contains the true 50-year return level. The paired-range check asks whether it contains the shift computed on the independent held-out series. The same support rule as in the case governs display. The table uses displayed intervals for the denominator and reports evaluation Monte Carlo standard errors (MCSE) in percentage points. Full attempt and display counts are retained in the machine-readable result. [Settings and results](interval_study.json)

| Generating model and fitted estimator | Intervals displayed / attempted | True level covered | Held-out shift covered |
| --- | ---: | ---: | ---: |
| Gumbel, Gumbel L-moments | 1,200 / 1,200 | 1,123 / 1,200 (93.6%, MCSE 0.71 pp) | 1,111 / 1,200 (92.6%, MCSE 0.76 pp) |
| GEV ξ = −0.30, GEV L-moments | 1,151 / 1,200 | 1,093 / 1,151 (95.0%, MCSE 0.64 pp) | 975 / 1,151 (84.7%, MCSE 1.06 pp) |
| GEV ξ = +0.30, GEV L-moments | 1,199 / 1,200 | 1,076 / 1,199 (89.7%, MCSE 0.88 pp) | 1,072 / 1,199 (89.4%, MCSE 0.89 pp) |

Several checks fall below the nominal 95%. The short-tail paired range covered a held-out shift in 81.25% of all attempts when absent ranges are included in the denominator. More inner replicates reduce quantile simulation error. The coverage findings also reflect fitting unknown parameters and, for GEV, uncertainty about the tail shape. The coverage experiment represents stationary continuous L-moment fits at the three specified settings. Likelihood fits, time trends, and rounded data require separate coverage experiments. [Machine-readable results](interval_study.json)

Run `uv run --locked python -m validation.interval_study` from the repository root or use `make all`. [Simulation code](interval_study.py)
