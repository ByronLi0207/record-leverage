# Record Leverage: results and reference

Record Leverage measures how much a record peak changes a fitted return level. Start with the command-line examples to analyze a CSV of peaks or find peaks in daily readings.

A block is a time span, such as a year or season, represented by its highest reading. A return level is a threshold the fitted model expects the block peak to exceed once per return period on average.

## Command-line example

Run these commands from the repository root with the installation environment active. See [installation](../README.md#install) and the [quick start](../README.md#use).

For a flood example, use the [bundled Potomac peaks](case-potomac.md#try-the-bundled-peaks).

Another worked case measures how much [Hurricane Harvey's daily rainfall at Houston](case-houston.md) moves a fitted level.

A third worked case asks the same of [the 1966 Venice flood in yearly sea level maxima](case-venice.md).

### Read the 50-year comparison

The temperature example is Kamloops, British Columbia, whose record of 47.3°C was set in June 2021. The same diagnostic can be used for other block maxima, such as peak river discharge.

The blocks in this example are years. Removing the record lowers the Gumbel 50-year level by 0.67°C. The Gumbel rank of 0.0626 means about 6% of the simulated Gumbel series had a scaled change at least as large. To get the scaled change, the tool divides the change by the scale of the fit with the record. The scale measures how spread out the peaks are in that model. The generalized extreme value (GEV) comparison uses the largest rank across the tested tail shapes.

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

Both commands give the same result. They use the same periods and the same seed.

Find the return levels and fitted parameters in `periods[].models[]` in the JSON output. For station reports, look under `stations[].periods[].models[]`.

| Fit | Return level | Fitted parameters |
| --- | --- | --- |
| Record included | `before` | `parameters_before` |
| Record removed | `after` | `parameters_after` |

`delta` is `before` minus `after`, in the original data units. In this example, the 20-block Gumbel return level is about 41.59°C with the record and 41.07°C with it removed.

Each period's `calibration` object lists its ranks.

| `period` | `gumbel_p` | `gev_grid_max_p` | `gev_bonferroni_p` |
| ---: | ---: | ---: | ---: |
| 20.0 | 0.0626 | 0.9063 | 1.0 |
| 50.0 | 0.0626 | 0.9555 | 1.0 |
| 100.0 | 0.0626 | 0.9776 | 1.0 |

The same `gev_bonferroni_p` appears for every period. It adjusts the smallest available GEV rank for the number of periods requested. With one `--period`, it equals that period's GEV rank. Here the GEV ranks are descriptive because the fit with the record puts its upper limit below the record.

### Prepare a CSV of peaks

For your own data, pass the path to a UTF-8 CSV with unique column names and one row per block in time order. Include at least four finite maxima. At least two distinct values must remain after removing the record.

The default peak column is `maximum_c`. If it is absent and `--column` is omitted, a single rainfall header such as `Max 24h Rain (mm)` or `Maximum 24 h Rainfall (mm)` is recognized. Header matching ignores case and surrounding spaces. Use a decimal point. Quote numbers with thousands separators, such as `"1,234.5"`. In a `complete_summer` column, use `TRUE` or `PASS` to include a row and `FALSE` or `FAIL` to skip it.

Use `--drop-missing` to skip blank peak cells and list their source CSV lines and any mapped years. Rows flagged `FALSE` or `FAIL` are excluded before blank peaks are counted. In this synthetic rainfall export, the 1993 peak is blank and the separate `Flag` column carries an `M`.

```sh
record-leverage examples/annual-rainfall-peaks.csv --drop-missing --year-column Year \
  --period 100 --draws 9999 --seed 17
```

```text
  Record raises the 100-year level by 14.3 mm (12.3%, Gumbel). 0.39% of simulated Gumbel series had at least this much scale-adjusted change.
Input columns: peak 'Max 24h Rain (mm)', year 'Year'.
Skipped 1 blank peak: year 1993 (CSV line 20).
```

For a spreadsheet export with semicolon delimiters and decimal commas, pass `--decimal-comma` with a CSV of block maxima. Use ungrouped numbers such as `1234,5`. The Markdown handoff records the input format for replay.

```sh
record-leverage examples/orchard-rainfall-decimal-comma.csv --decimal-comma --year-column Year \
  --period 20 --draws 9999 --seed 17 --units mm --source 'Synthetic orchard rainfall export' \
  --handoff orchard-weekly.md
```

```text
Largest percent change by magnitude is +15.3526% at orchard-rainfall-decimal-comma.csv (GEV, 20 years).
Wrote 2 handoff rows to orchard-weekly.md.
```

If a CSV row has broken quotes or extra fields, the error gives the line where the row starts. In JSON, `record_csv_line` gives the starting line of the record peak's row, counting from 1. `record_index` gives its position among the peaks kept, counting from 0.

A `status` of `unavailable` means the tool could not compute the comparison. With `descriptive`, the tool computed the comparison and at least one peak falls outside the range allowed by the fit that used it. Use the comparison and rank to describe how the fit behaved. Both statuses come with a reason. [Python API example](#python-api)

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

By default, each run uses a fresh set of simulations. Use `--json` to find the `reference_seed`. Pass it to `--seed` with the same analysis settings to replay those simulations. The `reference_sampling` field shows whether the seed was fresh or fixed.

### Choose text or JSON

The command prints a text summary. Add `--json` to get the full report in JSON for scripts. The command exits with code 0 when it returns a comparison, even with fit warnings. It exits with code 2 if the input is invalid or no comparison can be computed.

The single-series text summary gives the Gumbel change in the peak units and as a percentage of the level without the record when that level is positive. Supply `--units` if needed. The simulated share uses signed, scale-adjusted changes from valid Gumbel simulations.

### See the default options

| Option | Meaning | Default |
| --- | --- | --- |
| `--period` | return period in blocks; may be repeated | 20, 50 and 100 |
| `--column` | name of the column holding the maxima | `maximum_c` |
| `--seed` | fix the random seed of the simulated references | random |
| `--draws` | simulated series per reference | 9999 |
| `--json` | print the full report for scripts or closer inspection | off |

### Find peaks in daily readings

Use `--daily` for one series with one row per date. Dates use `YYYY-MM-DD` by default. Use `--date-format mdy` for month-first `M/D/YYYY` dates. The default columns are `date` and `value`. Use `--date-column` and `--column` to name other columns.

The default block is a calendar year. `--season-months START-END` selects inclusive months, and a season such as `12-2` is labeled by the year it ends. Only values in the selected months are read. Leave missing readings blank. Missing dates and blank values count against coverage over the whole block, including leap days.

`--min-coverage` accepts a fraction greater than 0 and at most 1, and defaults to 1. At least four blocks must pass.

The example file contains synthetic daily mean discharge in cubic feet per second. The command takes the highest daily mean in each February that meets the coverage requirement. Annual instantaneous peaks are a separate HYDAT series. [HYDAT technical documentation](https://www.canada.ca/en/environment-climate-change/services/climate-change/canadian-centre-climate-services/display-download/technical-documentation-hydrometric-archive.html)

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

Use `--daily --decimal-comma` to read a semicolon-delimited daily export with ungrouped values such as `10,94`. This synthetic wave log tracks daily maximum significant wave height in meters, and the handoff preserves the input format for replay.

```sh
record-leverage examples/winter-wave-daily.csv --daily --decimal-comma --date-column Date --column 'VHM0 (m)' \
  --season-months 12-2 --min-coverage 0.95 --period 20 --draws 9999 --seed 17 --units m \
  --source 'Synthetic offshore wind wave log' --handoff winter-weekly.md
```

```text
Largest percent change by magnitude is +25.4865% at winter-wave-daily.csv (GEV, 20 years).
Wrote 2 handoff rows to winter-weekly.md.
```

If a daily export uses a missing marker, pass `--missing-value` to count matching cells as unobserved days. Matching uses the cell text after trimming surrounding spaces, and the marker is recorded for replay.

```sh
record-leverage examples/airport-july-tmax.csv --daily --column tmax_c --missing-value=-9999 \
  --season-months 7-7 --min-coverage 0.95 --period 20 --draws 9999 --seed 17 --units C \
  --source 'Synthetic airport daily maximum temperatures' --handoff airport-weekly.md
```

```text
Daily coverage: 6 of 8 blocks retained.
- Excluded block 2020: 28/31 days present.
- Excluded block 2021: 29/31 days present.
```

For a single CDEC station and daily sensor, use `--date-format ymd-hm` with `DATE TIME` for the nominal day, `VALUE` for the reading and `--missing-value=---` for gaps. This synthetic sensor 3 export compares April snow water equivalent maxima in inches. [CDEC snow data query guide](https://data.ca.gov/%40california-department-of-water-resources/california-snow-data/r/eea4a363-8771-49ba-aee1-b586218573cc)

```sh
mkdir -p .work
record-leverage examples/spring-snow-water.csv --daily --date-format ymd-hm --date-column 'DATE TIME' \
  --column VALUE --missing-value=--- --season-months 4-4 --min-coverage 0.95 \
  --period 10 --draws 9999 --seed 17 --units in --source 'Synthetic CDEC daily snow-water export' \
  --handoff .work/spring-snow-weekly.md
```

```text
Largest percent change by magnitude is +22.2251% at spring-snow-water.csv (Gumbel, 10 years).
Wrote 2 handoff rows to .work/spring-snow-weekly.md.
```

For the NOAA daily high-tide flooding CSV, map `day` and `maxWL` and select month-first dates. A Markdown handoff records how many blocks passed and the observed and expected day counts for every excluded block. [NOAA daily flood count CSV documentation](https://api.tidesandcurrents.noaa.gov/dpapi/prod/#htf)

```sh
curl -fsSL 'https://api.tidesandcurrents.noaa.gov/dpapi/prod/webapi/htf/htf_daily.csv?station=8638610&start_date=20170115&end_date=20261020&datum=mllw&units=metric' -o tide-flood-daily.csv
record-leverage tide-flood-daily.csv --daily --date-column day --column maxWL --date-format mdy \
  --min-coverage 0.98 --period 50 --draws 9999 --seed 17 --units 'm MLLW' \
  --source 'NOAA CO-OPS station 8638610' --handoff weekly-tide.md
```

```text
Largest percent change by magnitude is +3.23618% at tide-flood-daily.csv (Gumbel, 50 years).
Wrote 2 handoff rows to weekly-tide.md.
```

**Coverage in `weekly-tide.md`**

```text
Daily coverage: 8 of 10 blocks retained.
- Excluded block 2017: 351/365 days present.
- Excluded block 2026: 293/365 days present.
```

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

Use one retained row per station and year. If a peak is unavailable, omit its row or leave the peak blank and pass `--drop-missing`. With `--year-column`, the summary lists gaps between observed years. The fit uses the observed peaks. A repeated year at the same station is an input error.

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

With `--drop-missing`, the Markdown handoff lists skipped blank peaks by source CSV line, with the station and year when present. For a handoff CSV without a screening log, find these locations under **Dropped blank peaks** in **Replay settings**.

```sh
record-leverage examples/substation-bank-peaks.csv --column 'Peak Demand (MW)' --station-column 'Bank ID' \
  --year-column Year --date-column 'Peak Date' --period 10 --draws 9999 --seed 17 \
  --units MW --source 'Synthetic substation bank annual peak demand' --drop-missing --handoff bank-weekly.md
```

```markdown
Skipped 3 blank peaks with `--drop-missing`.

- CSV line 2, station 0007, year 2013.
- CSV line 14, station 0007, year 2025.
- CSV line 21, station 0011, year 2019.
```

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

| Station ID | Water year | Peak date | Record flow | Original CSV line | Record qualifiers | Return level with record | Return level without record | Change (%) | Fit status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USGS-DEMO-002 | 1999 | 1998-11-16 | 7970.9 | 83 |  | 7444.28 | 5803.19 | 28.2791 | Support check passed |
| USGS-DEMO-001 | 2012 | 2011-11-10 | 23420 | 45 | ESTIMATED | 25976 | 20998.4 | 23.7046 | Support check passed |

Rows are sorted by the absolute percent change before rounding, with station ID breaking ties. A positive change means the fitted level rose with the record for a positive baseline. The calculation divides the signed change by the level without the record. Each fit uses L-moments. **Support check passed** means both fits cover the observations they used. A fit that excludes an observed value is marked **Descriptive only**. The command names stations whose percent change is unavailable, including those with fewer than four peaks or a zero baseline.

Choose `--review-list priority.csv` for a UTF-8 spreadsheet export. Each CSV row carries the units, source, snapshot and comparison settings so it can be forwarded on its own. In Excel, import **Station ID** as Text to keep leading zeros. When the screener includes `source_line`, **Original CSV line** points into the raw export. You can also find a peak with its station ID, water year, date and flow. **Record qualifiers** carries the codes from the retained record row. The CSV skips that column when every listed record has a blank qualifier.

Use `station_id`, `water_year`, `peak_date`, `peak_flow`, `flow_unit` and `qualifiers` in the screened CSV. Use one flow unit throughout and leave qualifier values blank if needed. Header case and surrounding spaces are ignored. Dates can be `YYYY-MM-DD`, `M/D/YYYY` (month first) or `YYYY/M/D`. Quote thousands separators, as in `"1,250.5"`, and use a decimal point. If all peaks were kept, use an exclusions CSV with just the header.

### Save a station coverage receipt

Use `--review-coverage` to archive one row for every station in the screened peaks or the exclusion log. The receipt keeps stations below the review threshold and stations without enough data for a fit.

This example uses the same invented USGS-style data as the review list. The 30% threshold leaves no station on the review list.

```sh
record-leverage examples/synthetic-usgs-monthly-peaks.csv \
  --exclusions-csv examples/synthetic-usgs-monthly-exclusions.csv \
  --source 'Synthetic USGS-style discharge peaks' --snapshot synthetic-usgs-monthly-export.csv \
  --model gev --period 100 --min-change-pct 30 --review-coverage coverage.md
```

```text
0 of 3 screened stations meet the 30% review threshold (GEV, 100 years).
Wrote 3 coverage rows to coverage.md.
```

| Station ID | Peaks kept | Missing water years | Peaks excluded | Change (%) | Review status |
| --- | --- | --- | --- | --- | --- |
| USGS-DEMO-001 | 34 | None | 1 | 23.7046 | Below threshold |
| USGS-DEMO-002 | 33 | 2007 | 1 | 28.2791 | Below threshold |
| USGS-DEMO-003 | 34 | None | 0 | 8.14214 | Below threshold |

Missing years are gaps from a station's first retained water year through its last. The exclusion count includes every row logged for that station, even outside that span. A station with no retained peaks shows **Unavailable** for missing years and review status. A station qualifies for **Review** when the absolute percent change reaches the threshold. The status adds **descriptive only** when a fit excludes an observation it used.

The Markdown receipt lists the data source, input files, version and settings above the table. Choose `--review-coverage coverage.csv` for a UTF-8 spreadsheet export. Each row carries the original snapshot, units, model, return period and review threshold. Keep the accompanying `coverage.csv.provenance.json` with the spreadsheet. It records the data source, original snapshot, input file names (including the roster when used) and Record Leverage version. In Excel, import **Station ID** as Text to keep leading zeros.

### Check coverage against an expected station roster

Use `--station-roster` with `--review-coverage` for a monthly sign-off. The [example station roster](../examples/synthetic-usgs-signoff-stations.csv) lists eight invented stations for water years 1976 through 2025. The [example export](../examples/synthetic-usgs-signoff-export.csv) contains 296 synthetic discharge records in cubic feet per second. For your own data, you can save a [USGS Peaks export](https://api.waterdata.usgs.gov/ogcapi/v1/collections/peaks) for discharge (`parameter_code=00060`) as a local CSV.

```sh
python examples/screen-usgs-peaks.py examples/synthetic-usgs-signoff-export.csv \
  --through-water-year 2025 --exclude-qualifier HISTORIC --exclude-qualifier MAXDAILYMEAN \
  --include-source-lines --analysis-csv signoff-peaks.csv --exclusions-csv signoff-exclusions.csv
record-leverage signoff-peaks.csv --exclusions-csv signoff-exclusions.csv \
  --source 'Synthetic USGS-style discharge peaks' --snapshot synthetic-usgs-signoff-export.csv \
  --station-roster examples/synthetic-usgs-signoff-stations.csv \
  --model gev --period 100 --min-change-pct 15 --review-coverage signoff-coverage.md
```

```text
Kept 285 peaks and excluded 11.
Wrote analysis to signoff-peaks.csv and exclusions to signoff-exclusions.csv.
Complete coverage at 1 of 8 expected stations. Station-years missing: 105. Station-years with only excluded records: 10.
4 of 8 expected stations meet the 15% review threshold (GEV, 100 years). Largest change is +43.0476% at USGS-SIGNOFF-003.
Wrote 8 coverage rows to signoff-coverage.md.
```

The receipt includes these rows.

| Station ID | Station name | Expected water years | Peaks kept | Missing water years | Excluded water years | Coverage status | Change (%) | Review status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USGS-SIGNOFF-005 | Demo Creek at Old Ford | 1976-2025 | 44 | 1976, 2014, 2025 | 1977, 2000, 2024 | Incomplete | 20.3495 | Review |
| USGS-SIGNOFF-007 | Demo Creek at South Gate | 1976-2025 | 0 | 1976-1987, 1990, 1992-2017, 2020-2025 | 1988-1989, 1991, 2018-2019 | Only excluded records | — | Unavailable |
| USGS-SIGNOFF-008 | Demo Creek at Valley Road | 1976-2025 | 0 | 1976-2025 | None | No records | — | Unavailable |

Use one roster row per station with `station_id`, `station_name`, `expected_start_wy` and `expected_end_wy`. Use the original station ID and include both ends of each station's review window. The receipt follows roster order. It counts and fits retained peaks within each station's window and reports how many input rows fall outside the roster or its windows.

A missing year has no record in either input. An excluded year has at least one logged exclusion and no retained peak. If a water year has both, the retained peak counts toward coverage. **Complete** means every expected water year has a retained peak.

Use `--review-coverage signoff-coverage.csv` for a spreadsheet. It carries the run settings on each row, so a filtered station row keeps its context. Keep `signoff-coverage.csv.provenance.json` with it to retain the source and file names. Import **Station ID** as Text in Excel to preserve leading zeros.

### Match a measurement grid

If your readings are rounded to a known step, pass `--rounding-quantum`, `--reference-location` and `--reference-scale` together. Set `--rounding-origin` if the grid starts at an offset from zero. The rank test requires the location and scale specified in advance by the reference model. If you estimate those values from the same readings, use the rank as a sensitivity check.

This example uses a grid of 0.1°C and zero offset. The reference location of 40°C and scale of 2°C are illustrative.

```sh
record-leverage validation/kamloops-summer-maxima.csv --period 50 --draws 999 --seed 17 \
  --rounding-quantum 0.1 --rounding-origin 0 --reference-location 40 --reference-scale 2
```

The simulations round to the nearest grid point, with halfway values going to the even-numbered step from the origin. See the [exact Gumbel comparison](../paper/note.md) and the [rounding experiments](../validation/CALIBRATION_SCOPE.md).

## Return-level diagnostic

For ordered block maxima, estimate the Gumbel or GEV parameters by L-moments. Remove the largest value, breaking ties by input order, then fit again. The number shown in temperature units is the full-fit return level minus the withheld-fit return level. The calibrated diagnostic divides that signed shift by the full-fit scale. The return level for period `T` is the model quantile at `1 − 1/T`. [Formulas and derivation](../paper/note.md)

The tool simulates series of the same length from reference models whose distributions stay the same over time. For each series, it fits the model with and without that series' own largest value and computes the same scaled change. The reference rank is `(1 + count(reference scores ≥ observed score)) / (B + 1)`, where `B` is the number of simulations. It counts ties and includes your series in both the numerator and denominator.

Simulations without a score also count in the numerator. If your series has no score, the tool gives no rank. When a peak falls outside its fitted model's range, the tool labels the comparison and rank as descriptive. [Calibration proof and assumptions](../paper/note.md)

A small rank means few simulations produced a scaled change as large as yours. For GEV, the tool simulates each preset tail shape and reports the largest rank. The guarantee applies at those individual shape values. A change that is common in the simulations can still matter in the original units. [Calibration and detection study](../validation/PERFORMANCE.md)

## Validation

### Kamloops case

The case uses **70 complete summers** and includes the **47.3°C** record in the full fits. All values use the 2021 reference date. Changes use unrounded estimates. Full-fit return-level intervals use the 2.5th and 97.5th bootstrap percentiles, for a nominal level of 95%. Paired ranges use the same percentiles of shifts in new series simulated from the full fit. The case uses 6,399 bootstrap draws for Gumbel and 1,599 for each likelihood fit. Open `docs/index.html` from a checkout to explore the four fits offline. [Case HTML source](index.html), [case JSON](../validation/case.json) and [source and complete-summer rules](../data/README.md).

| 50-year level, °C | All summers | Record withheld | Change | Full-fit interval | Simulated shift range |
| --- | ---: | ---: | ---: | --- | --- |
| Gumbel, L-moments | 43.090 | 42.424 | +0.666 | 41.7–44.6 | 0.2–0.8 |
| GEV, L-moments | 41.733 | 40.597 | +1.137 | Withheld due to fitted support | Withheld |
| GEV, stationary likelihood | 43.084 | 40.562 | +2.522 | 41.3–44.6 | 0.2–1.4 |
| GEV, linear location trend | 43.683 | 41.074 | +2.609 | 41.8–45.3 | 0.2–1.4 |

Among displayed L-moment percentile intervals, the true 50-year level was covered in 1,129 of 1,200 Gumbel series (94.1%), 1,086 of 1,137 GEV series at ξ = −0.30 (95.5%), and 1,104 of 1,197 GEV series at ξ = +0.30 (92.2%). The study used 1,200 series per design and 799 bootstrap draws per fit. [L-moment interval study](../validation/INTERVAL_STUDY.md)

In simulations, GEV likelihood percentile intervals covered the true 50-year level in 86–90% of series across three designs. The true level was above the upper bound in 58 of 59 misses. The study used the stationary and trend case fits and a short-tail trend variant, with 160 series per design and 119 bootstrap draws per fit. [Likelihood interval study](../validation/MLE_INTERVAL_STUDY.md)

The coverage estimates apply to the study settings, which used fewer bootstrap draws than the reported case intervals.

**The GEV L-moment fit puts its upper endpoint at 44.22°C, below the observed record.** Its change still describes the behavior of that estimator. The likelihood rows require all fitted points to lie in support. Allowing a location step at the 2013 switch in the contributing station changes the 50-year trend-fit shift from **+2.609°C to +3.024°C**. Across five seeds, the Gumbel level interval's upper bound varied by 0.251°C with 1,599 draws and 0.066°C with 6,399 draws. [Case fits, station step and bootstrap checks](../validation/case.json)

The step model uses eight complete post-switch summers, seven after deletion. Treating the observed peaks from three incomplete summers as if they were the true maxima gives a **+2.839°C** shift. Those peaks are lower bounds on the missing seasonal maxima. [Station-source sensitivity](../validation/STRESS_SCOPE.md)

Across the preset shape points the GEV L-moment reference ranks for the 50-year level range from 0.010% to 95.55%. The largest rank is 95.55%, above the nominal 5% threshold. The shift and ranks are descriptive because the full fit excludes the record. The largest rank occurs at shape +0.45, whose stationary log likelihood is 20.19 units below the best constrained fit. The strongest likelihood among the grid points occurs at −0.15, just 0.39 units below the best fit. [Reference ranks, resolution and profile](../validation/case.json)

### Numerical and simulation checks

- With matched references, stationary false-alert rates stayed near the nominal level, and the default shape grid gave no alerts for the tested short-tailed shocks. [Simulation study](../validation/PERFORMANCE.md) and [endpoint experiments](../validation/STRESS_SCOPE.md).
- The case fits agree with an independent L-moment implementation. [Independent comparison table](../validation/independent-lmom.csv) and [core tests](../tests/test_core.py).
- Follow-up studies check [reference reuse](../validation/REVIEW_STUDY.md), [tail shape and rounding](../validation/CALIBRATION_SCOPE.md), and coverage for [L-moment intervals](../validation/INTERVAL_STUDY.md) and [likelihood intervals](../validation/MLE_INTERVAL_STUDY.md).
- The external check applies the diagnostic to two other stations. [External results](../validation/EXTERNAL_CHECK.md) and [prespecified plan](../validation/EXTERNAL_PLAN.md).
- Run `make browser` to check the case page's period picker, displayed values, fit warnings and narrow-screen table scrolling. [Reproduction index](../validation/README.md)

## Limitations

The test controls false alerts under a few conditions. Choose the station, time window and return periods in advance. The peaks must be independent and follow the same Gumbel or GEV distribution over time. For GEV, the true tail shape must be one of the tested shapes. The guarantee applies when the tool draws fresh simulations independently of the observed peaks.

Reusing a fixed set of simulations can change how often small ranks occur. So can searching across stations, changing the window after seeing the data, rounding readings, warming and year-to-year dependence. The main case and two external series describe historical shifts. The simulations measure how often the test flags the specific changes they impose. Forecasting hazards and attributing changes require separate study designs. [Study and stress tests](../validation/PERFORMANCE.md), [fixed-reference and rounding checks](../validation/REVIEW_STUDY.md) and [external check](../validation/EXTERNAL_CHECK.md).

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

`fit_lmom` and `fit_mle` return a fit with `return_level`, `upper_endpoint` and `support_contains` methods. The optional numeric time coordinate in `fit_mle` adds a linear location term. The default return level is at time zero. The `analyze` function uses the L-moment diagnostic and takes explicit periods, shape points, draws and seed. [Technical note](../paper/note.md)

To match a prespecified measurement grid, pass `measurement=RoundedReference(quantum, location, scale, origin)` to `analyze`. Import `RoundedReference` from `record_leverage`. [Rank and rounding assumptions](../paper/note.md)

To see the effect of selecting the wrong reading in each simulated series, request the demonstration in Python. The deliberately mismatched rank deletes the first observation from each simulated series. The returned `demonstration` marks it as invalid for alerts.

```python
report = analyze(maxima, periods=[50], seed=26012021, include_mismatched=True)
print(report["periods"][0]["demonstration"])
```

## Related work

Extreme-value libraries already fit tails and provide intervals for return levels. Work on event-triggered analysis studies changes when extreme events are included and how to model the selection. Record Leverage measures how far the fitted level moves when you remove the record. It divides the signed change by the scale of the fit with the record and compares it with simulations that each remove their own largest value. For a fitted Gumbel, its upper-tail rank at the displayed periods equals the rank of the standardized maximum. Re-estimating the GEV shape lets the shift respond to the rest of the tail as well as to record height. The study compares the two diagnostics at the same nominal alert level. [L-moment reference implementation](https://github.com/OpenHydrology/lmoments3), [short observational records](https://www.research-collection.ethz.ch/server/api/core/bitstreams/21d5a9ca-0aad-471a-8a45-8a0d9a763325/content), [event selection](https://doi.org/10.1016/j.wace.2023.100584) and [maximum-based goodness of fit](https://hess.copernicus.org/articles/14/1909/2010/).

Prior work also evaluated tail-quantile bias and error after removing the largest heavy-tailed observation. Here the paired shift itself is the statistic, and simulating the deletion rule supplies its reference rank. [Heavy-tail quantile study citation and DOI](https://api.crossref.org/works/10.1623/hysj.53.2.367)
