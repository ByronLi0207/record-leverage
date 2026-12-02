# Record Leverage: Record-deletion diagnostics for heat extremes

![Estimated changes in Kamloops 50-year heat return levels when the 2021 record is included](docs/record-leverage.png)

<sub>Figure 1. Full and record-withheld fits. Gray bars show pointwise 95% bootstrap intervals. The GEV L-moment fit excludes the observed record from its support.</sub>

Record Leverage measures how much the hottest observed summer changes a fitted heat return level. In 6,000 simulated Gumbel series, the **50-year** diagnostic at a nominal 5% level gave **4.87%** false alerts with a fixed reference that reselected the hottest summer. The deliberately mismatched fixed reference deleted an arbitrary summer and gave **99.55%**. [Interactive case](docs/index.html) · [Simulation study](validation/PERFORMANCE.md)

## Installation

```sh
uv sync --locked
```

## Command-line example

```sh
uv run --locked record-leverage validation/kamloops-summer-maxima.csv --period 50
```

The CSV accepts one finite block maximum per row in the named column, ordered by time, with unique column names. When `complete_summer` is present, provide a valid flag on every row. Malformed quoted records report their starting line. The zero-based `record_index` addresses retained maxima, and `record_csv_line` gives the one-based line in the source file. A failed model reports `status: "unavailable"` and a reason. Repeat `--period` for prespecified periods. [Python API example](#python-api)

Each run draws a fresh reference by default and returns its `reference_seed`. Pass that value to `--seed` to replay the same reference with the same analysis settings. Large seeds are written as decimal strings so they survive JavaScript JSON parsing. The JSON labels fresh and replayed references in `reference_sampling`. `--show-mismatched` adds a separate `demonstration` object labeled `valid_for_alerts: false`.

For observations recorded on a known measurement grid, pass `--rounding-quantum`, `--reference-location` and `--reference-scale` together. Pass `--rounding-origin` when the grid is offset from zero. The reference draws apply the same nearest-bin rule, with ties to even. The location and scale must be known or fixed by the null for the exchangeability argument. Data-fitted nuisance values give a descriptive sensitivity calculation. [Rounding assumptions and experiments](validation/CALIBRATION_SCOPE.md)

Open `docs/index.html` from a checkout to explore the case offline.

## Return-level diagnostic

For ordered block maxima, estimate the Gumbel or GEV parameters by L-moments. Remove the largest value, breaking ties by input order, then fit again. The number shown in temperature units is the full-fit return level minus the withheld-fit return level. The calibrated diagnostic divides that signed shift by the full-fit scale. The return level for period `T` is the model quantile at `1 − 1/T`. [Formulas and derivation](paper/note.md)

In each stationary simulation, find that sample's own maximum and run the same two fits. At a fixed shape the statistic is invariant to location and positive scale changes. With a correct generating shape and a freshly drawn reference independent of the observation, the scores are exchangeable. Count ties in the upper tail and include the observation when computing the rank, `(1 + count(reference scores ≥ observed score)) / (B + 1)`. Invalid simulated scores count conservatively in the upper tail. An invalid observed fit prevents an alert for its model. [Calibration proof and assumptions](paper/note.md)

The maximum rank over a prespecified shape grid controls the test over that finite null family. The preview also reports a Bonferroni rank for inspecting the prespecified return periods as a group. Midpoint simulations probe behavior between the grid points empirically. A result that is typical under a long-tailed reference can still be influential on the temperature scale. [Calibration and detection study](validation/PERFORMANCE.md)

## Validation

### Kamloops case

The case uses **70 complete summers** and includes the **47.3°C** record in the full fits. All values use the 2021 reference date. Changes use unrounded estimates. The nominal 95% bootstrap intervals for fitted levels and the paired ranges for shifts in new series use 6,399 draws for Gumbel and 1,599 for each likelihood row. [Case JSON](validation/case.json) · [Source and complete-summer rules](data/README.md)

| 50-year level, °C | All summers | Record withheld | Change | Full-fit interval | Simulated shift range |
| --- | ---: | ---: | ---: | --- | --- |
| Gumbel, L-moments | 43.090 | 42.424 | +0.666 | 41.7–44.6 | 0.2–0.8 |
| GEV, L-moments | 41.733 | 40.597 | +1.137 | Withheld due to fitted support | Withheld |
| GEV, stationary likelihood | 43.084 | 40.562 | +2.522 | 41.3–44.6 | 0.2–1.4 |
| GEV, linear location trend | 43.683 | 41.074 | +2.609 | 41.8–45.3 | 0.2–1.4 |

**The GEV L-moment fit puts its upper endpoint at 44.22°C, below the observed record.** Its change still describes the behavior of that estimator. The likelihood rows require all fitted points to lie in support. Allowing a location step at the 2013 switch in the contributing station changes the 50-year trend-fit shift from **+2.609°C to +3.024°C**. Across five seeds, the Gumbel level interval's upper bound varied by 0.251°C with 1,599 draws and 0.066°C with 6,399 draws. [Case fits, station step and bootstrap checks](validation/case.json)

The step model uses eight complete post-switch summers, seven after deletion. Treating the observed peaks from three incomplete summers as if they were the true maxima gives a **+2.839°C** shift. Those peaks are lower bounds on the missing seasonal maxima. [Station-source sensitivity](validation/STRESS_SCOPE.md)

Across the preset shape points the GEV L-moment reference ranks for the 50-year level range from **0.010% to 95.55%**. The largest rank is **95.55%**, so the fixed-grid procedure gives no alert at the 5% level. The largest rank occurs at shape +0.45, whose stationary log likelihood is 20.19 units below the best constrained fit. The strongest likelihood among the grid points occurs at −0.15, just 0.39 units below the best fit. The profile is descriptive and leaves the prespecified calibration grid intact. [Reference ranks, resolution and profile](validation/case.json)

### Numerical and simulation checks

- The package fits agree with the independent `lmoments3` implementation across **28** parameters, endpoints and return levels in the public case. The largest absolute difference is **1.68 × 10⁻⁶**. Core tests also check the fitted-Gumbel identity, the known-scale Gumbel identity, positivity of supported fits and likelihood calculations against an independent numerical implementation. [Independent comparison table](validation/independent-lmom.csv) · [Core tests](tests/test_core.py)
- Known-shape stationary GEV false-alert rates were **4.40%–5.27%** across shapes and periods. The additive four-scale shock produced **0/6,000** shift alerts with the default grid. With the known shape, the shift alerted in 5,263 trials (87.72%), with a fitted-support conflict in **1,572** of those alerts. The shock crossed the generating endpoint in 5,089 trials. In 24,000 new trials where shortening the gap to that endpoint kept every observation within support, the known-shape shift and standardized maximum alerted **8.64%** and **9.84%**, respectively, for the three-quarter contraction. [Default and known-shape results](validation/PERFORMANCE.md) · [Endpoint experiments](validation/STRESS_SCOPE.md)
- The former fixed bank gave **5.511%** false alerts for Gumbel and **5.430%** for GEV at the positive grid edge, at a nominal 5%. The follow-up compares redrawn banks and rounded samples. After targeting comparable worst-case false-alert rates across the tested shapes, the shift, maximum and gap each gave **0/24,000** alerts at both tested shock sizes, including with a recalibrated support gate. [Follow-up simulation results](validation/REVIEW_STUDY.md)
- At the off-grid shape +0.49, the default grid's false-alert rate was **7.270%** for the archived bank and **6.472%** for a separate bank. The extended grid, rounded-reference experiments and a trimmed L-moment maximum comparison quantify the effects of tail shape and measurement resolution. [Calibration scope](validation/CALIBRATION_SCOPE.md)
- In three stationary L-moment settings, the displayed level intervals covered **92.2%–95.5%** and simulated ranges covered independent shifts **83.6%–93.0%** of the time. In three likelihood settings, including two trends, the nominal 95% level intervals covered **86.9%–90.0%** of the time. [L-moment coverage](validation/INTERVAL_STUDY.md) · [Likelihood coverage](validation/MLE_INTERVAL_STUDY.md)
- The static browser renders values generated by the package. The parity check compares charts, ranks, the support warning, and control states to independently loaded result files. [Browser check](validation/browser-check.json) · [Reproduction index](validation/README.md)

## Limitations

The exact rank argument averages jointly over the sample and independent reference generation for a fixed window, statistic and on-grid generating shape. Reusing one fixed reference can change the conditional false-alert rate. Searching stations, changing the window after seeing the data, rounding, warming and serial dependence can also change calibration. The historical case covers one station. Forecasting hazards and attributing changes require separate designs. [Study and stress tests](validation/PERFORMANCE.md) · [Fixed-reference and rounding checks](validation/REVIEW_STUDY.md)

## Reproduction

With `uv`, Node.js and Chrome or Chromium available, run `make all`. The lockfile installs the environment and the included, checksum-verified station member supplies the offline data input. The command rebuilds the case, simulation, and static artifacts, then runs the package and browser checks. Set `CHROME_BIN` if the browser executable needs an explicit path. `make results` rebuilds the numerical and static results without launching a browser. [Reproduction and output files](validation/README.md)

The project figures can also be regenerated from the validated results using `make figures`. [Portfolio cover](docs/cover.png)

## Python API

```python
from pathlib import Path

from record_leverage import analyze
from record_leverage.data import read_sample

maxima = read_sample(Path("validation/kamloops-summer-maxima.csv"), "maximum_c")
report = analyze(maxima, periods=[50])
for row in report["periods"][0]["models"]:
    print(row["label"], row["delta"], row["support_ok"])
```

`fit_lmom` and `fit_mle` return a fit with `return_level`, `upper_endpoint` and `support_contains` methods. The optional numeric time coordinate in `fit_mle` adds a linear location term. The default return level is at time zero. The likelihood optimizer bounds the shape and checks every fitted observation against the support. The public `analyze` call uses the L-moment diagnostic and takes explicit periods, shape points, draws and seed. [Technical note](paper/note.md)

To match a prespecified measurement grid, pass `measurement=RoundedReference(quantum, location, scale, origin)` to `analyze`. Import `RoundedReference` from `record_leverage`. [Rank and rounding assumptions](paper/note.md)

## Related work

Extreme-value libraries already fit tails and provide intervals for return levels. Work on event-triggered analysis studies changes when extreme events are included and how to model the selection. Record Leverage packages a narrower diagnostic, the selection-matched, full-scale-normalized deletion shift for a fixed sample. For a fitted Gumbel, its upper-tail rank at the displayed periods equals the rank of the standardized maximum. Re-estimating the GEV shape lets the shift respond to the rest of the tail as well as to record height. The study compares the two diagnostics at the same nominal alert level. [L-moment reference implementation](https://github.com/OpenHydrology/lmoments3) · [Short observational records](https://www.research-collection.ethz.ch/server/api/core/bitstreams/21d5a9ca-0aad-471a-8a45-8a0d9a763325/content) · [Event selection](https://doi.org/10.1016/j.wace.2023.100584) · [Maximum-based goodness of fit](https://hess.copernicus.org/articles/14/1909/2010/)

Prior work also evaluated tail-quantile bias and error after removing the largest heavy-tailed observation. Here the paired shift itself is the statistic, and simulating the deletion rule supplies its reference rank. [Heavy-tail quantile study citation and DOI](https://api.crossref.org/works/10.1623/hysj.53.2.367)

## Citation and license

[Software license](LICENSE) · [Data license and credit](data/README.md) · [Citation](CITATION.cff) · [Changelog](CHANGELOG.md)
