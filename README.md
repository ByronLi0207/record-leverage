# Record Leverage: Record-deletion diagnostics for heat extremes

![Estimated changes in Kamloops 50-year heat return levels when the 2021 record is included](docs/record-leverage.png)

<sub>Figure 1. Full and record-withheld fits on a shared temperature scale. Gray bars show pointwise 95% bootstrap intervals for the full fits where available.</sub>

Record Leverage measures how much the hottest observed summer changes a fitted heat return level and compares that shift with a reference that reselects the hottest summer in each simulated series. In an independent Gumbel experiment at a nominal 5% level, the matched reference produced **4.87%** false alerts. Deleting an arbitrary summer in the reference raised the false-alert rate to **99.55%**. [Interactive case](docs/index.html) · [Simulation study](validation/PERFORMANCE.md)

## Installation

```sh
uv sync --locked
```

## Command-line example

```sh
uv run --locked record-leverage validation/kamloops-summer-maxima.csv --period 50
```

The CSV accepts one finite block maximum per row in the named column, ordered by time. With a different column, pass `--column NAME`. The output includes the selected record index, two sets of fitted parameters, full and record-withheld estimates, support checks and reference ranks. Repeat `--period` for a prespecified group of return periods. Use `--help` for the complete argument list. [Python API examples](#python-api)

Open `docs/index.html` from a checkout to explore the case offline.

## Return-level diagnostic

For ordered block maxima, estimate the Gumbel or GEV parameters by L-moments. Remove the largest value, breaking ties by input order, then fit again. The number shown in temperature units is the full-fit return level minus the withheld-fit return level. The calibrated diagnostic divides that signed shift by the full-fit scale. The return level for period `T` is the model quantile at `1 − 1/T`. [Formulas and derivation](paper/note.md)

In each stationary simulation, find that sample's own maximum and run the same two fits. At a fixed shape the statistic is invariant to location and positive scale changes. Under independent sampling and a correct generating shape, the observed score and the simulated scores are exchangeable. Count ties in the upper tail and include the observation when computing the rank, `(1 + count(reference scores ≥ observed score)) / (B + 1)`. Invalid simulated scores count conservatively in the upper tail. An invalid observed fit prevents an alert. [Calibration proof and assumptions](paper/note.md)

The maximum rank over a prespecified shape grid controls the test over that finite null family. The preview also reports a Bonferroni rank for inspecting the prespecified return periods as a group. Midpoint simulations probe behavior between the grid points empirically. A result that is typical under a long-tailed reference can still be influential on the temperature scale. [Calibration and detection study](validation/PERFORMANCE.md)

## Validation

### Kamloops case

The fixed case uses **70 complete summers** from the homogenized station series. The **47.3°C** record is included in the full fits. All values in the table use the same 2021 reference date. Change is calculated from unrounded estimates before rounding the display. Intervals are pointwise 95% parametric bootstrap intervals for the full-fit level, conditional on the row's fitted model. [Case JSON](validation/case.json) · [Source and complete-summer rules](data/README.md)

| 50-year level, °C | All summers | Record withheld | Change | Full-fit interval |
| --- | ---: | ---: | ---: | --- |
| Gumbel, L-moments | 43.090 | 42.424 | +0.666 | 41.727–44.514 |
| GEV, L-moments | 41.733 | 40.597 | +1.137 | Withheld due to fitted support |
| GEV, stationary likelihood | 43.084 | 40.562 | +2.522 | 41.104–44.772 |
| GEV, linear location trend | 43.683 | 41.074 | +2.609 | 41.866–45.168 |

**The GEV L-moment fit puts its upper endpoint at 44.22°C, below the observed record.** Its change still describes the behavior of that estimator. Use the likelihood rows to inspect what happens when the fitting procedure requires all sample points to lie in support. The fitted trend row is a sensitivity analysis at the common reference time. The intervals remain conditional on each model, and model choice, trends outside the analysis window and serial dependence remain uncertainty sources. [Case fit and profile evidence](validation/case.json)

Across the preset shape points the GEV L-moment reference ranks for the 50-year level range from **0.010% to 95.55%**. The largest rank is **95.55%**, so the fixed-grid procedure gives no alert at the 5% level. The largest rank occurs at shape +0.45, whose stationary log likelihood is 20.19 units below the best constrained fit. The strongest likelihood among the grid points occurs at −0.15, just 0.39 units below the best fit. The profile is descriptive and leaves the prespecified calibration grid intact. [Reference ranks, resolution and profile](validation/case.json)

### Numerical and simulation checks

- The package fits agree with the independent `lmoments3` implementation across **28** parameters, endpoints and return levels in the public case. The largest absolute difference is **1.68 × 10⁻⁶**. Core tests also check the fitted-Gumbel identity, the known-scale Gumbel identity, positivity of supported fits and likelihood calculations against an independent numerical implementation. [Independent comparison table](validation/independent-lmom.csv) · [Core tests](tests/test_core.py)
- Known-shape stationary GEV false-alert rates were **4.40%–5.27%** across the tested shapes and periods. With a fixed-year four-scale shock in the short-tailed experiment, the known-shape 50-year shift alerted **87.72%** of the time, compared with **85.67%** for the standardized maximum and **86.60%** for the top-two gap. The broad grid produced **0/6,000** alerts even under the largest tested shock, illustrating the power cost of broad shape protection. [Rate table and Monte Carlo error](validation/simulation_rates.csv) · [Study design and limits](validation/PERFORMANCE.md)
- The static browser renders values generated by the package. The parity check compares charts, ranks, the support warning, and control states to independently loaded result files. [Browser check](validation/browser-check.json) · [Reproduction index](validation/README.md)

## Limitations

The exact rank argument applies to a fixed window, statistic and generating shape. Searching stations, changing the time window after seeing the data, rounded observations, warming or serial dependence can change the reference distribution. The experiments quantify specific departures. This is a historical model diagnostic for a station series. Forecasting future heat hazards and climate attribution require their own designs. [Study and stress tests](validation/PERFORMANCE.md)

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

## Related work

Extreme-value libraries already fit tails and provide intervals for return levels. Work on event-triggered analysis studies changes when extreme events are included and how to model the selection. Record Leverage packages a narrower diagnostic, the selection-matched, full-scale-normalized deletion shift for a fixed sample. For a fitted Gumbel, its upper-tail rank at the displayed periods equals the rank of the standardized maximum. Re-estimating the GEV shape lets the shift respond to the rest of the tail as well as to record height. The study compares the two diagnostics at the same nominal alert level. [L-moment reference implementation](https://github.com/OpenHydrology/lmoments3) · [Short observational records](https://www.research-collection.ethz.ch/server/api/core/bitstreams/21d5a9ca-0aad-471a-8a45-8a0d9a763325/content) · [Event selection](https://doi.org/10.1016/j.wace.2023.100584) · [Maximum-based goodness of fit](https://hess.copernicus.org/articles/14/1909/2010/)

Prior work also evaluated tail-quantile bias and error after removing the largest heavy-tailed observation. Here the paired shift itself is the statistic, and simulating the deletion rule supplies its reference rank. [Heavy-tail quantile study citation and DOI](https://api.crossref.org/works/10.1623/hysj.53.2.367)

## Citation and license

[Software license](LICENSE) · [Data license and credit](data/README.md) · [Citation](CITATION.cff) · [Changelog](CHANGELOG.md)
