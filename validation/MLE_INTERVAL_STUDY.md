# Likelihood interval coverage at the reference year

This experiment evaluates the 50-year return level at the case reference year, 2021, and the distribution of its estimated change after deleting the largest observation. The stationary scenario uses the archived stationary likelihood fit as the generating model. The two trend scenarios use the complete-summer time coordinates, measured in decades from 2021, and the archived trend location, slope, and scale. The first retains the fitted shape. The short-tail scenario imposes shape −0.45. These are continuous GEV scenarios at one station's design. [Generating fits and design](mle_interval_study.json) · [Station case](case.json)

Each scenario uses 160 independently generated fitting series and 160 separate held-out series. Every fitting series yields up to 199 parametric bootstrap replicates generated from its full fitted model. Starting from seed 20261202076, separate spawned streams supply the fitting, bootstrap, and held-out observations in each scenario. All outer and held-out samples use the same time design within a scenario. [Implementation](mle_interval_study.py)

The nominal 95% percentile interval is checked against the true generating return level. The paired 95% range reselects the maximum within each bootstrap draw, deletes that observation and its time coordinate, and refits. Its target is the signed shift computed in a new held-out series. Both level estimates in a shift use the same reference year. An interval requires at least 90% finite bootstrap statistics, and coverage uses trials with both reported bounds and a finite target. The results retain the number of attempts and both directions of missed targets. [Coverage counts](mle_interval_study.json)

The study uses the same bounded likelihood optimizer as the case. Outer and held-out fits use cold starts. Bootstrap refits start from the fit that generated the draw, with the full-data fit for that draw used to start its withheld fit. The first draw for every outer series is also refitted from cold starts and contributes its cold-start estimates. All 960 checked level or shift estimates agreed within 0.0005°C across the two starting strategies. The case itself uses 1,599 bootstrap draws per supported likelihood fit. This smaller experiment includes variability from a shorter inner simulation. [Starting-value checks](mle_interval_study.json) · [Case bootstrap](build_case.py)

## Coverage by scenario

All 160 fitting series in each scenario produced both intervals and each held-out target was finite. The Monte Carlo standard errors in the table are in percentage points.

| Generating design | True level covered | Held-out shift covered |
| --- | ---: | ---: |
| Stationary case fit, ξ ≈ −0.116 | 139 / 160 (86.9%, MCSE 2.7 pp) | 149 / 160 (93.1%, MCSE 2.0 pp) |
| Trend case fit, ξ ≈ −0.138 | 141 / 160 (88.1%, MCSE 2.6 pp) | 149 / 160 (93.1%, MCSE 2.0 pp) |
| Trend short-tail stress, ξ = −0.45 | 144 / 160 (90.0%, MCSE 2.4 pp) | 149 / 160 (93.1%, MCSE 2.0 pp) |

Every missed true return level was above its fitted interval. The level intervals undercovered in these scenarios, including when the generating and fitted models both used a linear location trend. The paired ranges showed smaller deviations from their nominal coverage. These checks cover the recorded designs, shape values, one reference year, and the displayed pointwise intervals. [Miss directions and evaluation denominators](mle_interval_study.json)

Run `uv run --locked python -m validation.mle_interval_study` after rebuilding the case. [Reproduction index](README.md)
