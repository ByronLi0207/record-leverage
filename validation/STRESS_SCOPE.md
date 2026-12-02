# Short-tailed shocks and missing summers

## Shock size within a finite upper endpoint

The original simulation adds four generating-scale units to one fixed block in a sample of 70 independent GEV observations. It uses shape −0.30, unit scale, zero location, and upper endpoint 3.3333. This perturbation can move an observation outside the generating distribution's support. The replay retains the archived draws, fits the same L-moment deletion and comparison statistics, and reselects the maximum after the perturbation. An endpoint crossing is evaluated against the fixed generating model. A fitted-support conflict occurs when the full-sample L-moment fit excludes an observation. An observation can cross the generating endpoint even if a refit includes it in its support. [Original simulation](PERFORMANCE.md) · [Counts and uncertainty](stress_scope.json)

An endpoint-preserving alternative changes the same block from its value $x$ to $x+r(U-x)$, with fixed upper endpoint $U$ and $r=0.50$ or $0.75$. It retains a continuous distribution on the original support and reduces the remaining distance to the endpoint by the stated fraction. All statistics use the same observations and the same perturbation in each paired trial. The original replay uses 6,000 trials and the original reference bank. A second experiment uses a new reference bank and 24,000 independent trials. Both calibrate each statistic at nominal 5% with 8,191 reference draws per shape. The added experiment uses distinct child streams for reference generation and evaluation. [Simulation code](stress_scope.py)

| Evaluation sample and perturbation | Outside generating support | Known-shape D50 alerts | Known-shape maximum alerts | Default-grid D50 alerts |
| --- | ---: | ---: | ---: | ---: |
| Original, no perturbation | 0 / 6,000 | 273 / 6,000 (4.55%) | 257 / 6,000 (4.28%) | 0 / 6,000 |
| Original, add four scale units | 5,089 / 6,000 (84.82%) | 5,263 / 6,000 (87.72%) | 5,140 / 6,000 (85.67%) | 0 / 6,000 |
| Original, close half the gap | 0 / 6,000 | 222 / 6,000 (3.70%) | 237 / 6,000 (3.95%) | 0 / 6,000 |
| Original, close three quarters of the gap | 0 / 6,000 | 463 / 6,000 (7.72%) | 499 / 6,000 (8.32%) | 0 / 6,000 |
| Independent, no perturbation | 0 / 24,000 | 1,259 / 24,000 (5.25%) | 1,368 / 24,000 (5.70%) | 0 / 24,000 |
| Independent, add four scale units | 20,080 / 24,000 (83.67%) | 21,033 / 24,000 (87.64%) | 20,630 / 24,000 (85.96%) | 0 / 24,000 |
| Independent, close half the gap | 0 / 24,000 | 1,064 / 24,000 (4.43%) | 1,214 / 24,000 (5.06%) | 0 / 24,000 |
| Independent, close three quarters of the gap | 0 / 24,000 | 2,074 / 24,000 (8.64%) | 2,361 / 24,000 (9.84%) | 0 / 24,000 |

In the original additive case, **1,572 of 5,263** known-shape D50 alerts (29.9%) coincided with a fitted-support conflict. For the three-quarter endpoint contraction, the known-shape D50 minus maximum alert rate was −0.60 percentage points (paired MCSE 0.25 points) in the replay and −1.20 points (paired MCSE 0.13 points) with the independent bank. The unperturbed rates show each statistic's conditional false-alert rate. These comparisons use a common nominal level and retain the conditional differences in actual null rates. The machine-readable output includes the top-two gap, all fitted-support subdivisions, paired differences, and per-rate Wilson intervals. The largest per-rate 95% Wilson upper bounds for the zero counts are 0.064% in the replay and 0.016% in the independent experiment. This study concerns a fixed block, a specified short-tailed generator, and two endpoint-preserving alternatives. [Full simulation output](stress_scope.json)

### Known-shape comparison at a common training budget

A separate run uses 59,999 reference series and 24,000 independent evaluation series at the same generating shape. Each statistic targets a 5% upper tail and has exactly 2,999 strict exceedances in the training bank. The unperturbed and perturbed evaluation rows use the same trials. The two evaluation null rates are empirical estimates for this reference bank. [Thresholds, paired differences and Monte Carlo errors](stress_scope.json)

| Evaluation perturbation | D50 alerts | Standardized maximum alerts |
| --- | ---: | ---: |
| None | 1,214 / 24,000 (5.06%) | 1,174 / 24,000 (4.89%) |
| Close half the gap | 995 / 24,000 (4.15%) | 1,059 / 24,000 (4.41%) |
| Close three quarters of the gap | 1,941 / 24,000 (8.09%) | 2,009 / 24,000 (8.37%) |

At the three-quarter contraction, the gain over each rule's own unperturbed rate is 0.45 percentage points smaller for D50 (paired MCSE 0.14 points). This comparison uses the known short-tailed generating shape. Its paired uncertainty conditions on the training bank. [Machine-readable results](stress_scope.json)

## Incomplete summer peaks at the station-source change

The archived Kamloops case uses complete summers. Its 2013 source-step model uses eight complete summers at or after the switch. Seven remain after withholding the 2021 record. The sensitivity analysis keeps those data and adds the largest available-day observation from each of the three incomplete summers. Each additional peak is a lower bound on its true summer maximum. The model treats these three available-day values as exact in this scenario, so the change measures sensitivity to that treatment. [Source data and flags](../data/README.md) · [Season coverage audit](kamloops-summer-maxima.csv)

| Added summer | Available days | Observed peak, °C | Peak date |
| --- | ---: | ---: | --- |
| 2019 | 89 | 36.5 | 2019-08-07 |
| 2020 | 90 | 37.9 | 2020-08-16 |
| 2022 | 89 | 39.3 | 2022-07-30 |

With those three observations, the fitted 50-year shift for the trend with a station-source step falls from **+3.024°C** to **+2.839°C** at the common 2021 reference time. The post-switch counts become eleven before and ten after withholding the record. The original maximum is selected in both samples. Unknown daily maxima and an independently validated station change model would require additional evidence. [Fitted parameters and all periods](stress_scope.json)

## Reproduce

From the repository root, run `uv run --locked python -m validation.stress_scope`. The script verifies the frozen station member before reusing the same source-step fitter as the primary case. [Code](stress_scope.py)
