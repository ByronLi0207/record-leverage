# Bootstrap coverage for GEV return levels

The earlier study found that nominal 95% percentile intervals covered the true 50-year return level in 86.9%–90.0% of simulated series. Every missed true level was above its interval. That study used 199 bootstrap draws per fit and also tested paired-shift ranges on independent series. This study compares three ways to form bootstrap level intervals with the revised likelihood fitter. The earlier code and [results](https://github.com/ByronLi0207/record-leverage/blob/e7e0f9337a39e2ad5484cf9021d6e90f8175c481/validation/mle_interval_study.json) are at commit `e7e0f9337a39`.

## Simulation design

The target is the 50-year return level at the case reference year, 2021. The stationary scenario uses the case's stationary likelihood parameters. Both trend scenarios use the complete-summer times measured in decades from 2021, along with the case's trend location, slope and scale. One keeps the fitted shape and the other fixes the generating shape at −0.45. All observations in this experiment are continuous GEV draws. [Case fit](case.json) · [Generating parameters](mle_interval_study.json)

Each scenario uses 160 independent fitting series and 119 parametric bootstrap draws per successful fit. The outer and inner samples use different random streams from the new seed 20261202077. Each independent outer series contributes three intervals from the same refits. Cutoff formulas were fixed before the simulations. The fitter considers the usual starts and the outer fit as an additional candidate for each bootstrap draw. An interval requires at least 90% finite bootstrap statistics. Coverage uses the true generating level. The case itself uses 1,599 bootstrap draws per supported likelihood fit. [Implementation](mle_interval_study.py) · [Case bootstrap](build_case.py)

Let $\hat q$ be the fitted return level and $Q^*(p)$ the empirical $p$-quantile of its bootstrap estimates. Each method uses the same nominal level with $\alpha=0.05$.

- **Percentile** uses $[Q^*(\alpha/2),Q^*(1-\alpha/2)]$.
- **Basic** reflects the percentile bounds about $\hat q$, giving $[2\hat q-Q^*(1-\alpha/2),2\hat q-Q^*(\alpha/2)]$.
- **Median-bias corrected** evaluates the bootstrap quantiles at $\Phi(2z_0+\Phi^{-1}(p))$ for each nominal tail probability $p$, where $\Phi$ is the standard normal CDF. Here $z_0$ is the normal quantile of the fraction of bootstrap estimates below $\hat q$, with ties given half weight. For $B_f$ finite draws, the fraction is bounded between $1/(2B_f)$ and $1-1/(2B_f)$ to keep $z_0$ finite. The acceleration is set to zero. [Efron's bootstrap interval construction](https://doi.org/10.1080/01621459.1987.10478410)

## Results

Coverage and miss directions use trials with finite endpoints and targets. The paired difference compares coverage indicators from the same outer series. Its Monte Carlo standard error uses their sample variation. Results keep the full attempt counts, median interval widths and one-sided misses for every method. [Machine-readable results](mle_interval_study.json)

Every interval was available in all 160 fitting series for each design, with 19,040 finite bootstrap estimates per design. The last column gives the difference from percentile coverage and its paired Monte Carlo standard error, both in percentage points.

| Generating design | Interval | True level covered | MCSE (pp) | Below lower bound | Above upper bound | Median width (°C) | Difference ± MCSE (pp) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stationary case fit | Percentile | 139 / 160 (86.9%) | 2.7 | 0 | 21 | 3.09 | — |
| Stationary case fit | Basic | 141 / 160 (88.1%) | 2.6 | 0 | 19 | 3.09 | +1.25 ± 0.9 |
| Stationary case fit | Median-bias corrected | 139 / 160 (86.9%) | 2.7 | 2 | 19 | 3.22 | 0.00 ± 1.3 |
| Trend case fit | Percentile | 138 / 160 (86.2%) | 2.7 | 1 | 21 | 3.18 | — |
| Trend case fit | Basic | 141 / 160 (88.1%) | 2.6 | 1 | 18 | 3.18 | +1.88 ± 1.4 |
| Trend case fit | Median-bias corrected | 140 / 160 (87.5%) | 2.6 | 1 | 19 | 3.31 | +1.25 ± 0.9 |
| Short-tail trend | Percentile | 144 / 160 (90.0%) | 2.4 | 0 | 16 | 1.46 | — |
| Short-tail trend | Basic | 146 / 160 (91.2%) | 2.2 | 6 | 8 | 1.46 | +1.25 ± 2.3 |
| Short-tail trend | Median-bias corrected | 145 / 160 (90.6%) | 2.3 | 2 | 13 | 1.39 | +0.62 ± 1.4 |

Basic intervals had the highest observed coverage in all three designs, with gains of 1.25–1.88 percentage points and paired standard errors of 0.9–2.3 points. In the short-tail design, reflection reduced the number of true levels above the upper bound from 16 to 8 and added six misses below the lower bound. Median-bias correction led to smaller changes. All nine coverage estimates were below the nominal 95%. The case plot keeps its nominal percentile bars and reports the evidence from these fixed designs separately. The outer sample sizes and the finite inner simulations limit the precision of the comparison, especially for the adjusted tail quantiles.

Run `uv run --locked python -m validation.mle_interval_study` after rebuilding the case. [Reproduction index](README.md)
