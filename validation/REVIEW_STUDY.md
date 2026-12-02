# Calibration checks after review

Every trial uses 70 annual blocks and the prespecified 50-year deletion statistic. The maximum and top-two gap use the full-fit scale, with the full-fit location subtracted from the maximum. Counts include every attempted trial. Monte Carlo standard errors (MCSE) and Wilson intervals in the [machine-readable results](review_study.json) describe evaluation error conditional on each simulated reference bank. The bank-average MCSE uses independent banks as the units.

## The former fixed bank

The earlier CLI reused a 9,999-draw bank generated from seed 26012021. To measure its conditional size at a nominal 5%, we evaluated it on 160,000 independent samples per model. We then drew 24 independent banks per model and evaluated each bank on 6,000 new samples. Each GEV bank uses shared uniforms across its seven shape points, as in the former CLI.

| D50 rule and generating model | Former fixed bank | Average across 24 independent banks | Range across banks |
|:--|--:|--:|--:|
| Gumbel, matched deletion | 8,817 / 160,000 (5.511%) | 4.958% | 4.233–5.700% |
| GEV, seven-shape envelope at ξ = +0.45 | 8,688 / 160,000 (5.430%) | 4.962% | 4.333–5.783% |

The fixed-bank MCSE is 0.057 percentage points for each rule. The bank-average MCSE is 0.079 points for Gumbel and 0.073 points for the GEV envelope. At ξ = +0.45, this study's GEV envelope and known-shape decisions coincided across all 25 banks. The ranges include evaluation noise.

For a continuous pointwise score with no failures, the 5% rank rule rejects when the observed score strictly exceeds the 9,500th ordered reference score. On the probability scale of the null score this cutoff has a Beta(9500, 500) distribution, so the conditional rejection probability across random banks has a Beta(500, 9500) distribution. Its mean is 5% and its standard deviation is 0.218 percentage points. Exchangeability of the observed score and reference scores gives the marginal rank guarantee, with ties counted against rejection. Reusing a particular bank conditions on that bank's cutoff. The fixed-seed results document the previous default and also apply to a workflow that reuses that seed.

## Rounding to a tenth of a degree

Kamloops has 38 distinct values among 70 complete-summer maxima. We generated paired continuous and nearest-0.1°C rounded samples at the station's full L-moment location and scale (36.789°C and 1.615°C for Gumbel, 37.016°C and 1.965°C for GEV). The comparisons share underlying draws within each reference or evaluation set. The 9,999 reference samples per shape and 60,000 evaluation samples per scenario use independent random streams.

| Observed values | Reference values | Gumbel matched | GEV matched, ξ = −0.30 | GEV envelope, ξ = +0.45 |
|:--|:--|--:|--:|--:|
| Continuous | Continuous | 5.112% | 5.055% | 4.792% |
| Rounded | Continuous | 5.108% | 5.100% | 4.792% |
| Rounded | Rounded at the same location and scale | 5.120% | 5.210% | 4.793% |

Holding the continuous reference bank fixed, rounding the observations changed the alert rate by −0.003 percentage points for Gumbel (paired MCSE 0.012 points), +0.045 for the known short-tailed GEV (0.025 points), and 0.000 at the positive edge of the GEV envelope (0.004 points). These runs quantify the effect for the three specified generating models at the station's fitted locations and scales. Matching the rounding rule requires specifying those parameters relative to the rounding grid.

## Short-tailed shocks and fitted support

The original simulation used samples from GEV ξ = −0.30 and added four or six generating-scale units to one fixed block before selecting the maximum. A support conflict means a finite full-sample L-moment fit puts at least one observed value outside its support. The support-valid counts use all attempted draws as the denominator.

| Known-shape rule at +4 | Any alert | Alert with valid full-fit support | Support conflict among alerts |
|:--|--:|--:|--:|
| D50 | 5,263 / 6,000 (87.7%) | 3,691 / 6,000 (61.5%) | 1,572 / 5,263 (29.9%) |
| Standardized maximum | 5,140 / 6,000 (85.7%) | 3,635 / 6,000 (60.6%) | 1,505 / 5,140 (29.3%) |
| Standardized gap | 5,196 / 6,000 (86.6%) | 3,597 / 6,000 (60.0%) | 1,599 / 5,196 (30.8%) |

Applying the same seven-shape maximum-of-ranks calibration to each statistic yielded 0 / 6,000 alerts for D50, the maximum and the gap at either +4 or +6. The per-rate 95% Wilson upper bound is 0.064% for zero alerts in 6,000 trials. The results show that the grid rule has little sensitivity to these particular short-tail shocks.

## Empirical size matching across shapes

For each statistic we picked the most stringent of the 5% upper-tail cutoffs fitted separately to 30,000 null samples per shape. The 13 training shapes span −0.45 to +0.45 in steps of 0.075. A second calibration requires full-fit support before alerting. It sets ineligible training scores below all finite scores and keeps every attempted trial in the denominator. The support gate is an experimental comparison and does not change the CLI diagnostic.

Independent evaluation used 24,000 null samples per shape at all 13 training shapes and 12 additional interval midpoints. The table reports the largest observed null rate in each comparison. All six maxima occurred at ξ = +0.45, with MCSE 0.14 percentage points per rate.

| Calibration | D50 | Standardized maximum | Standardized gap |
|:--|--:|--:|--:|
| All finite scores | 4.69% | 4.67% | 4.70% |
| Recalibrated with a full-fit support gate | 4.83% | 4.89% | 5.02% |

At ξ = −0.30, all three rules produced 0 / 24,000 alerts under the null and under each of the +4 and +6 shocks, with either grid calibration. The per-rate 95% Wilson upper bound is 0.016% for zero alerts in 24,000 trials. Calibrating only at the known ξ = −0.30 gave held-out null rates of 5.02–5.18% across the statistics, or 4.98–5.26% with the recalibrated support gate. After the +4 shock, the known-shape support-gated rules alerted in 63.1% (D50), 62.0% (maximum) and 62.0% (gap) of all attempts. The similar worst-case sizes across the finite shape set leave a substantial loss of sensitivity at the short-tailed shape.

The empirical grid comparison targets approximately equal worst-case size over the tested shapes. The maximum of the held-out point estimates is descriptive. The extra shape points provide finite checks, and exact calibration over a continuous shape interval remains open. The subsequent study tests an upper-trim-one L-moment baseline and additional shapes. External validation requires prespecified stations and windows. [Calibration scope](CALIBRATION_SCOPE.md)

## Reproduce

From the repository root, run `uv run --locked python -m validation.review_study`. The new experiments use seed 2026120201 with separate streams for references and evaluation. The original shock comparison reconstructs the existing seed 20261202 and its draw order.

[Study code](review_study.py) · [Results with counts, MCSE and intervals](review_study.json) · [Original simulation design](PERFORMANCE.md)
