# Record Leverage: results and reference

Record Leverage measures how much a record peak changes a fitted return level. Start with the command-line examples to analyze a CSV of peaks or find peaks in daily readings.

## Command-line example

Run these commands from the repository root with the installation environment active. [Installation](../README.md#install) · [Quick start](../README.md#use)

For a flood example, use the [bundled Potomac peaks](case-potomac.md#try-the-bundled-peaks).

### Read the 50-year comparison

The temperature example is Kamloops, British Columbia, whose record of 47.3°C was set in June 2021. The same diagnostic can be used for other block maxima, such as peak river discharge.

The blocks in this example are years. Removing the record lowers the Gumbel 50-year level by 0.67°C. The Gumbel rank of 0.0626 means about 6% of the simulated Gumbel series had a scaled change at least as large. The GEV comparison uses the largest rank across the tested shapes.

The GEV fit to all 70 years puts its upper limit below the 47.3°C record. When either fit excludes an observation used in that fit, treat its comparison and reference rank as descriptive.

### Compare several return periods

The default periods are 20, 50 and 100 blocks.

```sh
record-leverage validation/kamloops-summer-maxima.csv --seed 26012021 --json
```

Use `--period` to list the periods explicitly.

```sh
record-leverage validation/kamloops-summer-maxima.csv \
  --period 20 --period 50 --period 100 --seed 26012021 --json
```

Both commands replay the archived three-period scan. These values come from `periods` in the JSON output.

| `period` | `gumbel_p` | `gev_grid_max_p` | `gev_bonferroni_p` |
| ---: | ---: | ---: | ---: |
| 20.0 | 0.0626 | 0.9063 | 1.0 |
| 50.0 | 0.0626 | 0.9555 | 1.0 |
| 100.0 | 0.0626 | 0.9776 | 1.0 |

The ranks are in each period's `calibration` object. `gev_bonferroni_p` gives the GEV rank adjusted across the requested periods. A single `--period` requests pointwise calibration. The GEV ranks here are descriptive because the fit excludes an observation.

### Prepare a CSV of peaks

For your own data, pass the path to a UTF-8 CSV with unique column names and one row per block in time order. Include at least four finite maxima. At least two distinct values must remain after removing the record.

The default peak column is `maximum_c`. Use `--column` to name a different peak column. Header matching ignores case and surrounding spaces. Use a decimal point. Quote numbers with thousands separators, such as `"1,234.5"`. If the CSV has a `complete_summer` column, set it on every row. Use `TRUE` to include a row and `FALSE` to skip it.

Malformed quotes or extra fields report the record's starting line. The zero-based `record_index` addresses retained maxima, and `record_csv_line` gives the one-based line in the source file. In CLI JSON, `status: "unavailable"` identifies a failed comparison and `status: "descriptive"` identifies a computed comparison with a fitted limit that excludes an observation used in either fit. Both report a reason. [Python API example](#python-api)

### Replay the simulations

Use `--draws` to set the number of simulated series per reference. This run uses 999 draws and replays seed 17.

```sh
record-leverage validation/kamloops-summer-maxima.csv --period 50 --draws 999 --seed 17
```

The output begins with the two fitted levels and their reference ranks.

```text
50-block return levels with and without the record
  Gumbel · L-moments: 43.09 and 42.42, change +0.67
  GEV · L-moments: 41.73 and 40.60, change +1.14 (descriptive only)
    Fit with the record: upper limit 44.2167 excludes at least one observation.
  Reference ranks: Gumbel 0.0660, largest GEV rank 0.9560 (tested shapes -0.45 to 0.45, descriptive only).
```

Each run draws a fresh reference by default. Use `--json` to see its `reference_seed` and pass that value to `--seed` to replay the same reference with the same analysis settings. Large seeds are written as decimal strings so they survive JavaScript JSON parsing. The JSON labels fresh and replayed references in `reference_sampling`.

### Choose text or JSON

The command prints the summary by default. Use `--json` if a script expects the former default JSON format. `--text` also selects the summary. A returned comparison exits with code 0, including comparisons with fit warnings. Invalid input or no computable comparison returns 2.

### See the default options

| Option | Meaning | Default |
| --- | --- | --- |
| `--period` | return period in blocks; may be repeated | 20, 50 and 100 |
| `--column` | name of the column holding the maxima | `maximum_c` |
| `--seed` | fix the random seed of the simulated references | random |
| `--draws` | simulated series per reference | 9999 |
| `--json` | print the full report for scripts or closer inspection | off |

### Find peaks in daily readings

Use `--daily` for one series with one row per date. Dates use `YYYY-MM-DD`. The default columns are `date` and `value`. Use `--date-column` and `--column` to name other columns.

The default block is a calendar year. `--season-months START-END` selects inclusive months, and a season such as `12-2` is labeled by the year it ends. Only values in the selected months are read. Leave missing readings blank. Missing dates and blank values count against coverage over the whole block, including leap days.

`--min-coverage` accepts a fraction greater than 0 and at most 1, and defaults to 1. At least four blocks must pass.

The example treats the synthetic values as daily mean discharge in cubic feet per second and takes the highest daily mean in each February. Annual instantaneous peaks are a separate HYDAT series. The six February maxima illustrate the command and its units. [HYDAT technical documentation](https://www.canada.ca/en/environment-climate-change/services/climate-change/canadian-centre-climate-services/display-download/technical-documentation-hydrometric-archive.html)

```sh
record-leverage examples/daily-river-flow.csv --daily --column flow_cfs --season-months 2-2 --min-coverage 0.9 --period 50 --draws 999 --seed 17
```

```text
50-year return levels with and without the record
  Gumbel · L-moments: 2000.29 and 1724.51, change +275.78
  GEV · L-moments: 2074.16 and 1605.34, change +468.82
  Reference ranks: Gumbel 0.2850, largest GEV rank 0.5190 (tested shapes -0.45 to 0.45).
Record 1780 at examples/daily-river-flow.csv:176, 2024-02-17, block 2024 (6 block maxima).
Daily coverage: 6 of 7 blocks retained (months 2-2, minimum 0.9).
  Excluded block 2021: 18/28 days present.
Ranks count changes at least as large after dividing each series' signed change (with minus without) by its full-fit scale.
The reference assumes independent blocks, a stationary model and a GEV shape on the prespecified grid.
See docs/results.md for how to read the ranks.
```

JSON includes daily coverage counts for each block and the date and CSV line of each retained peak. Ties within a block use the earliest date.

### Write a CSV for several stations

The bundled `examples/annual-river-peaks.csv` has synthetic annual instantaneous discharge peaks in m³/s at two stations. The water year is named for the year in which it ends.

Use `--summary-csv` in scripts that need separate support results for the two fits. For units, source and percent changes, [export a handoff](#export-a-monthly-report-on-annual-peaks) as Markdown or CSV.

```sh
record-leverage examples/annual-river-peaks.csv --column peak_m3s --station-column station --year-column water_year --date-column peak_date --period 50 --draws 99 --seed 17 --summary-csv summary.csv
```

```text
NORTH-FORK, 50-year return level change with the record included. Gumbel +267.13, GEV +433.36.
Record 1684 at examples/annual-river-peaks.csv:25, 2024-06-08, block 2024 (13 block maxima).
WEST-FORK, 50-year return level change with the record included. Gumbel +98.51, GEV +178.07.
Record 581 at examples/annual-river-peaks.csv:20, 2020-11-16, block 2021 (12 block maxima).
WEST-FORK is missing year 2017.
Wrote 4 summary rows to summary.csv.
```

Use one retained row per station and year. If a peak is unavailable, omit its row. With `--year-column`, the summary lists gaps between observed years. The fit uses the observed peaks. A repeated year at the same station is an input error.

The CSV has one row per station, period and model. It includes the sampled years, block count, record location, both return levels, their signed difference, support checks and the reference rank. For GEV the rank is the largest across the tested shapes.

After a successful analysis, the summary replaces an existing regular output file. Use a path separate from the input CSV. The command rejects an output symlink.

Without `--station-column` the file name identifies the series. Map `--year-column` for the annual sample span. For annual peak dates, use `--date-column` with at least one of `--year-column`, `--station-column` or `--summary-csv`. Dates use `YYYY-MM-DD`. When the date and block end year are both mapped, the date must fall in the end year or the preceding calendar year. Peak dates must increase within each station in block end year order. The text summary shows the record's magnitude and source line, with its date and block year when available.

When you run a single-series comparison with `--year-column` and no file export, the text also gives both fitted return levels and their reference ranks. Use `--details` for the full report as JSON.

```sh
record-leverage examples/annual-river-peaks.csv --column peak_m3s --station-column station --year-column water_year --date-column peak_date --period 50 --draws 99 --seed 17 --details
```

### Export a monthly report on annual peaks

The bundled [synthetic input](../examples/monthly-peaks.csv) has 152 peaks in cfs, one per station and water year across three stations. The example leaves out a daily-mean peak at station `00015003` in water year 2015. For a USGS export, [record your screening decisions](case-potomac.md#screen-discharge-qualifiers-before-fitting) before fitting.

Use `--handoff review.md` to share the report in Markdown. Give the input units with `--units` and name or link the data source with `--source`. Convert mixed units before running the command.

```sh
record-leverage examples/monthly-peaks.csv --column 'Peak Flow (cfs)' --station-column station_no \
  --year-column 'Water Year' --date-column 'Peak Date' --period 50 --period 100 \
  --draws 9999 --seed 17 --units cfs --source 'Synthetic annual peak example' --handoff review.md
```

The command prints the percent change farthest from zero and the output path. Station details are in the report.

```text
Largest percent change by magnitude is +43.0283% at 00015002 (GEV, 100 years).
Wrote 12 handoff rows to review.md.
```

These two rows show station `00015002`. Levels are in cfs. Both models use L-moments.

| Station | Return period (years) | Model | With record | Without record | Change (%) | Fit status | Reference rank |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 00015002 | 50 | GEV | 49207.9 | 37211.1 | 32.2398 | OK | 0.3402 |
| 00015002 | 100 | GEV | 65965.7 | 46120.7 | 43.0283 | OK | 0.3468 |

OK means both fits passed the support check. Reference ranks compare the scale-adjusted change with simulated changes under stationary, independent blocks. The GEV reference rank is the largest across the tested shapes.

Use `--handoff review.csv` in the same command to keep the raw changes and record lookup fields in a UTF-8 CSV with a BOM. The first data row holds the shared **Replay settings** as JSON and the seed if it was fixed. Fresh seeds are listed once per station. Columns with no values are left out. In Excel, import **Station** and **Seed** as Text to keep leading zeros and all digits. For the bundled input, match **Station** to `station_no` to look up `Station Name`.

Map the annual peak date column to accept `YYYY-MM-DD`, `M/D/YYYY` (month first), or `YYYY/M/D` in this handoff. The report writes dates as `YYYY-MM-DD`. Headers ignore case and surrounding spaces. Leave empty lines between rows if needed and quote grouped numbers such as `"1,250.5"`.

Change (%) divides the signed change by the level without the record, then multiplies by 100. A zero baseline leaves the percent blank in CSV and shows a dash in Markdown. Replay the same input with the listed periods and settings. If each station has a fresh seed, replay stations separately using their recorded seeds.

### Include qualifiers and screening exclusions

This example uses the bundled [synthetic screened peaks](../examples/screened-river-peaks.csv) and [synthetic exclusion log](../examples/river-peak-exclusions.csv). For your own input, save a [USGS Peaks CSV](https://api.waterdata.usgs.gov/ogcapi/v1/collections/peaks) for discharge (`parameter_code=00060`) and use the two files from the same [screening run](case-potomac.md#screen-discharge-qualifiers-before-fitting). Use the units of the screened input and give the original data source with `--source`.

```sh
record-leverage examples/screened-river-peaks.csv --column peak_flow --station-column station_id \
  --year-column water_year --date-column peak_date --exclusions-csv examples/river-peak-exclusions.csv \
  --period 50 --period 100 --seed 17 --units cfs --source 'Synthetic river peaks' --handoff screened-review.md
```

```text
Largest percent change by magnitude is +17.5532% at DEMO-0012 (GEV, 100 years).
Wrote 16 handoff rows and 2 exclusions to screened-review.md.
```

At a 10% review threshold for the GEV 100-year level, only `DEMO-0012` needs a closer look. The level rises from 18041.1 to 21207.9 cfs with the record. The station note gives the original qualifier.

> - DEMO-0012 has 85 peaks, 1941–2025. Record 28100, year 1960, 1959-11-23, CSV line 107. Qualifier UNKNOWNREGULATION,ESTIMATED.

The report shows both exclusions. The peak values below are in ft^3/s. The Markdown table writes recognized dates as `YYYY-MM-DD` and preserves other date text from the log.

| Station | Water year | Peak date | Peak | Qualifier | Source CSV line |
| --- | --- | --- | --- | --- | --- |
| DEMO-0013 | 2025 | 2025-03-10 | 57500 | DAMFAILURE | 258 |
| DEMO-0014 | 1941 | 1941-03-04 | 44000 | MAXDAILYMEAN | 259 |

The screened peaks need a `qualifiers` column. An empty cell is allowed. The log uses `station_id`, `water_year`, `peak_date`, `peak_flow`, `flow_unit`, `qualifiers`, `source_line`, and `exclusion_reason`. Keep the full log, including exclusions before or after the fitted years. Use a log with just the header when screening kept every peak.

The station notes give the record's qualifier and the line in the screened CSV. The excluded peaks table gives the original source CSV line. **Why excluded** appears for a manual reason or when the triggering codes differ from the full qualifier list. `UNKNOWNREGULATION` means regulation or diversion affected the peak to an unknown degree. [USGS qualifier definitions](https://api.waterdata.usgs.gov/docs/ogcapi/migration/#qualifier-code-mapping)

For a spreadsheet, use `--handoff screened-review.csv`. In Excel, import **Station** and **Seed** as Text. Filter **Row type** to show comparisons or excluded peaks. Each row carries **Data source**. **Units** gives the analysis units on comparisons and the units from the log on exclusions. A comparison gives the **Input file** and **Record CSV line** in the screened input. An exclusion gives the **Source CSV line** in the original export, the date as logged, and the full logged reason.

To replay the analysis, keep the Markdown handoff with the original export, screened input and exclusion log. The Markdown handoff records the replay settings.

### Prioritize peaks for review

Use `--review-list` to list stations whose fitted level changes by at least a chosen percentage when the record is removed. Select `gev` or `gumbel` and one return period in water years. Use the two CSVs from the same [screening run](case-potomac.md#repeat-a-monthly-screening-run) and give the original export name or a stable snapshot ID with `--snapshot`.

This example uses the bundled [synthetic screened peaks](../examples/synthetic-usgs-monthly-peaks.csv), [exclusion log](../examples/synthetic-usgs-monthly-exclusions.csv) and [original snapshot](../examples/synthetic-usgs-monthly-export.csv). The three station IDs and all flows are invented.

```sh
record-leverage examples/synthetic-usgs-monthly-peaks.csv \
  --exclusions-csv examples/synthetic-usgs-monthly-exclusions.csv \
  --source 'Synthetic USGS-style discharge peaks' --snapshot synthetic-usgs-monthly-export.csv \
  --model gev --period 100 --min-change-pct 15 --review-list priority.md
```

```text
2 of 3 screened stations meet the 15% review threshold (GEV, 100 years). Largest change is +28.2791% at USGS-DEMO-002.
Wrote 2 review rows to priority.md.
```

The report gives the model, period, threshold and source above the table. Flows here are in ft^3/s.

| Station ID | Water year | Peak date | Record flow | Original CSV line | With record | Without record | Change (%) | Fit status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USGS-DEMO-002 | 1999 | 1998-11-16 | 7970.9 | 83 | 7444.28 | 5803.19 | 28.2791 | OK |
| USGS-DEMO-001 | 2012 | 2011-11-10 | 23420 | 45 | 25976 | 20998.4 | 23.7046 | OK |

Rows are sorted by the absolute percent change before rounding, with station ID breaking ties. A positive change means the fitted level rose with the record for a positive baseline. The calculation divides the signed change by the level without the record. Each fit uses L-moments. A fit that excludes an observed value is marked **Descriptive only**. The command names stations whose percent change is unavailable, including those with fewer than four peaks or a zero baseline.

Choose `--review-list priority.csv` for a UTF-8 spreadsheet export. Each CSV row carries the units, source, snapshot and comparison settings so it can be forwarded on its own. In Excel, import **Station ID** as Text to keep leading zeros. When the screener includes `source_line`, **Original CSV line** points into the raw export. You can also find a peak with its station ID, water year, date and flow.

Use `station_id`, `water_year`, `peak_date`, `peak_flow`, `flow_unit` and `qualifiers` in the screened CSV. Use one flow unit throughout and leave qualifier values blank if needed. Header case and surrounding spaces are ignored. Dates can be `YYYY-MM-DD`, `M/D/YYYY` (month first) or `YYYY/M/D`. Quote thousands separators, as in `"1,250.5"`, and use a decimal point. If all peaks were kept, use an exclusions CSV with just the header.

### Match a measurement grid

For observations recorded on a known measurement grid, pass `--rounding-quantum`, `--reference-location` and `--reference-scale` together. The location and scale must be known or fixed by the null for the exchangeability argument. Data-fitted nuisance values give a descriptive sensitivity calculation. Set `--rounding-origin` if the grid starts at an offset from zero.

This example uses a grid of 0.1°C and zero offset. The reference location of 40°C and scale of 2°C are illustrative.

```sh
record-leverage validation/kamloops-summer-maxima.csv --period 50 --draws 999 --seed 17 \
  --rounding-quantum 0.1 --rounding-origin 0 --reference-location 40 --reference-scale 2
```

The reference applies the same nearest-bin rule, with half-step ties to even. For the Gumbel rank in this mode, integer cross-products preserve ties between equivalent bin scores. [Exact Gumbel comparison](../paper/note.md) · [Rounding experiments](../validation/CALIBRATION_SCOPE.md)

## Return-level diagnostic

For ordered block maxima, estimate the Gumbel or GEV parameters by L-moments. Remove the largest value, breaking ties by input order, then fit again. The number shown in temperature units is the full-fit return level minus the withheld-fit return level. The calibrated diagnostic divides that signed shift by the full-fit scale. The return level for period `T` is the model quantile at `1 − 1/T`. [Formulas and derivation](../paper/note.md)

In each stationary simulation, find that sample's own maximum and run the same two fits. At a fixed shape the statistic is invariant to location and positive scale changes. With a correct generating shape and a freshly drawn reference independent of the observation, the scores are exchangeable. Count ties in the upper tail and include the observation when computing the rank, `(1 + count(reference scores ≥ observed score)) / (B + 1)`. Unavailable simulated scores count conservatively in the upper tail. A comparison whose score is unavailable has no rank. The score remains defined when a fitted limit excludes an observation, and the CLI reports that comparison and its rank as descriptive. [Calibration proof and assumptions](../paper/note.md)

The maximum rank over a prespecified shape grid controls the test over that finite null family. The preview also reports a Bonferroni rank for inspecting the prespecified return periods as a group. Midpoint simulations probe behavior between the grid points empirically. A result that is typical under a long-tailed reference can still be influential on the temperature scale. [Calibration and detection study](../validation/PERFORMANCE.md)

## Validation

### Kamloops case

The case uses **70 complete summers** and includes the **47.3°C** record in the full fits. All values use the 2021 reference date. Changes use unrounded estimates. The nominal 95% bootstrap intervals for fitted levels and the paired ranges for shifts in new series use 6,399 draws for Gumbel and 1,599 for each likelihood row. Open `docs/index.html` from a checkout to explore the four fits offline. [Case HTML source](index.html) · [Case JSON](../validation/case.json) · [Source and complete-summer rules](../data/README.md)

| 50-year level, °C | All summers | Record withheld | Change | Full-fit interval | Simulated shift range |
| --- | ---: | ---: | ---: | --- | --- |
| Gumbel, L-moments | 43.090 | 42.424 | +0.666 | 41.7–44.6 | 0.2–0.8 |
| GEV, L-moments | 41.733 | 40.597 | +1.137 | Withheld due to fitted support | Withheld |
| GEV, stationary likelihood | 43.084 | 40.562 | +2.522 | 41.3–44.6 | 0.2–1.4 |
| GEV, linear location trend | 43.683 | 41.074 | +2.609 | 41.8–45.3 | 0.2–1.4 |

**The GEV L-moment fit puts its upper endpoint at 44.22°C, below the observed record.** Its change still describes the behavior of that estimator. The likelihood rows require all fitted points to lie in support. Allowing a location step at the 2013 switch in the contributing station changes the 50-year trend-fit shift from **+2.609°C to +3.024°C**. Across five seeds, the Gumbel level interval's upper bound varied by 0.251°C with 1,599 draws and 0.066°C with 6,399 draws. [Case fits, station step and bootstrap checks](../validation/case.json)

The step model uses eight complete post-switch summers, seven after deletion. Treating the observed peaks from three incomplete summers as if they were the true maxima gives a **+2.839°C** shift. Those peaks are lower bounds on the missing seasonal maxima. [Station-source sensitivity](../validation/STRESS_SCOPE.md)

Across the preset shape points the GEV L-moment reference ranks for the 50-year level range from 0.010% to 95.55%. The largest rank is 95.55%, above the nominal 5% threshold. The shift and ranks are descriptive because the full fit excludes the record. The largest rank occurs at shape +0.45, whose stationary log likelihood is 20.19 units below the best constrained fit. The strongest likelihood among the grid points occurs at −0.15, just 0.39 units below the best fit. The profile leaves the prespecified calibration grid intact. [Reference ranks, resolution and profile](../validation/case.json)

### Numerical and simulation checks

- With matched references, stationary false-alert rates stayed near the nominal level, and the default shape grid gave no alerts for the tested short-tailed shocks. [Simulation study](../validation/PERFORMANCE.md) · [Endpoint experiments](../validation/STRESS_SCOPE.md)
- The case fits agree with an independent L-moment implementation. [Independent comparison table](../validation/independent-lmom.csv) · [Core tests](../tests/test_core.py)
- Follow-up studies check reference reuse, tail shape, rounding and interval coverage. [Reference reuse](../validation/REVIEW_STUDY.md) · [Tail shape and rounding](../validation/CALIBRATION_SCOPE.md) · [L-moment intervals](../validation/INTERVAL_STUDY.md) · [Likelihood intervals](../validation/MLE_INTERVAL_STUDY.md)
- The external check applies the diagnostic to two other stations. [External results](../validation/EXTERNAL_CHECK.md) · [Prespecified plan](../validation/EXTERNAL_PLAN.md)
- Run `make browser` to check the case page's period picker, displayed values, fit warnings and narrow-screen table scrolling. [Reproduction index](../validation/README.md)

## Limitations

The exact rank argument averages jointly over the sample and independent reference generation for a fixed window, statistic and on-grid generating shape. Reusing one fixed reference can change the conditional false-alert rate. Searching stations, changing the window after seeing the data, rounding, warming and serial dependence can also change calibration. The main case and two external series describe historical shifts. Power is evaluated in simulations with specified perturbations. Forecasting hazards and attributing changes require separate designs. [Study and stress tests](../validation/PERFORMANCE.md) · [Fixed-reference and rounding checks](../validation/REVIEW_STUDY.md) · [External check](../validation/EXTERNAL_CHECK.md)

## Reproduction

With `uv`, Node.js and Chrome or Chromium available, run `make all`. The lockfile installs the environment and the included, checksum-verified station member supplies the offline data input. The command rebuilds the case, simulation, and static artifacts, then runs the package and browser checks. Set `CHROME_BIN` if the browser executable needs an explicit path. `make results` rebuilds the numerical and static results without launching a browser. [Reproduction and output files](../validation/README.md)

Use `make figures` to redraw the figures from the existing results.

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

`fit_lmom` and `fit_mle` return a fit with `return_level`, `upper_endpoint` and `support_contains` methods. The optional numeric time coordinate in `fit_mle` adds a linear location term. The default return level is at time zero. The likelihood optimizer bounds the shape, compares converged starts including any supplied warm start, and checks the support in standardized coordinates. The public `analyze` call uses the L-moment diagnostic and takes explicit periods, shape points, draws and seed. [Technical note](../paper/note.md)

To match a prespecified measurement grid, pass `measurement=RoundedReference(quantum, location, scale, origin)` to `analyze`. Import `RoundedReference` from `record_leverage`. [Rank and rounding assumptions](../paper/note.md)

To see the effect of selecting the wrong reading in each simulated series, request the demonstration in Python. The deliberately mismatched rank deletes the first observation from each simulated series. The returned `demonstration` marks it as invalid for alerts.

```python
report = analyze(maxima, periods=[50], seed=26012021, include_mismatched=True)
print(report["periods"][0]["demonstration"])
```

## Related work

Extreme-value libraries already fit tails and provide intervals for return levels. Work on event-triggered analysis studies changes when extreme events are included and how to model the selection. Record Leverage packages a narrower diagnostic, the selection-matched, full-scale-normalized deletion shift for a fixed sample. For a fitted Gumbel, its upper-tail rank at the displayed periods equals the rank of the standardized maximum. Re-estimating the GEV shape lets the shift respond to the rest of the tail as well as to record height. The study compares the two diagnostics at the same nominal alert level. [L-moment reference implementation](https://github.com/OpenHydrology/lmoments3) · [Short observational records](https://www.research-collection.ethz.ch/server/api/core/bitstreams/21d5a9ca-0aad-471a-8a45-8a0d9a763325/content) · [Event selection](https://doi.org/10.1016/j.wace.2023.100584) · [Maximum-based goodness of fit](https://hess.copernicus.org/articles/14/1909/2010/)

Prior work also evaluated tail-quantile bias and error after removing the largest heavy-tailed observation. Here the paired shift itself is the statistic, and simulating the deletion rule supplies its reference rank. [Heavy-tail quantile study citation and DOI](https://api.crossref.org/works/10.1623/hysj.53.2.367)
