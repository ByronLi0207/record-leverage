# record-leverage

For anyone working with yearly or seasonal peaks, how much does the record change a fitted return level? record-leverage fits the data with and without the record and compares the change with simulated series of the same length.

The temperature example is Kamloops, British Columbia, whose record of 47.3°C was set in June 2021. The same diagnostic can be used for other block maxima, such as peak river discharge.

## Install

On macOS or Linux, use a shell where `python3` selects Python 3.11 or newer.

```sh
git clone https://github.com/ByronLi0207/record-leverage
cd record-leverage
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

## Use

For your own data, pass the path to a UTF-8 CSV. Use one row per block in time order and at least four finite maxima. At least two distinct values must remain after removing the record.

The default peak column is `maximum_c`. Header matching ignores case and surrounding spaces. Quote numbers with thousands separators, such as `"1,234.5"`. If the CSV has a `complete_summer` column, set it to `TRUE` for rows to include and `FALSE` for rows to skip.

Run the examples from the repository root with the environment active.

```sh
record-leverage validation/kamloops-summer-maxima.csv --period 50 --seed 26012021
```

```text
50-block return levels with and without the record
  Gumbel · L-moments: 43.09 and 42.42, change +0.67
  GEV · L-moments: 41.73 and 40.60, change +1.14 (descriptive only)
    Fit with the record: upper limit 44.2167 excludes at least one observation.
  Reference ranks: Gumbel 0.0626, largest GEV rank 0.9555 (tested shapes -0.45 to 0.45, descriptive only).
Record 47.3 at validation/kamloops-summer-maxima.csv:72 (70 block maxima).
Ranks count changes at least as large after dividing each series' signed change (with minus without) by its full-fit scale.
The reference assumes independent blocks, a stationary model and a GEV shape on the prespecified grid.
See docs/results.md for how to read the ranks.
```

The blocks in this example are years, and the levels and raw changes are in °C. The Gumbel rank of 0.0626 compares the scaled change with records removed from simulated Gumbel series. The GEV comparison uses the largest rank across the tested shapes.

The GEV fit to all 70 years puts its upper limit below the 47.3°C record. When either fit excludes an observation used in that fit, treat its comparison and reference rank as descriptive.

| Option | Meaning | Default |
| --- | --- | --- |
| `--period` | return period in blocks; may be repeated | 20, 50 and 100 |
| `--column` | name of the column holding the maxima | `maximum_c` |
| `--seed` | fix the random seed of the simulated references | random |
| `--draws` | simulated series per reference | 9999 |
| `--json` | print the full report for scripts or closer inspection | off |

The command prints the summary by default. Use `--json` if a script expects the former default JSON format. `--text` also selects the summary. A returned comparison exits with code 0, including comparisons with fit warnings. Invalid input or no computable comparison returns 2.

![50-year return level for Kamloops with and without the 2021 record, for four fitting methods.](docs/record-leverage.png)

## Daily input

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

## Annual peaks and summary CSV

The example uses synthetic annual instantaneous discharge peaks in m³/s at two stations. The water year is named for the year in which it ends.

Run this from the cloned repository root.

```sh
record-leverage examples/annual-river-peaks.csv --column peak_m3s --station-column station --year-column water_year --date-column peak_date --period 50 --draws 99 --seed 17 --summary-csv summary.csv
```

```text
NORTH-FORK, 50-year return level change with the record included. Gumbel +267.13, GEV +433.359.
WEST-FORK, 50-year return level change with the record included. Gumbel +98.5149, GEV +178.072.
WEST-FORK is missing year 2017.
Wrote 4 summary rows to summary.csv.
```

Use one retained row per station and year. Gaps are listed and the fit uses the observed peaks. A repeated year at the same station is an input error.

The CSV has one row per station, period and model. It includes the sampled years, block count, record location, both return levels, their signed difference, support checks and the reference rank. For GEV the rank is the largest across the tested shapes.

Without `--station-column` the file name identifies the series. Map `--year-column` for the annual sample span and `--date-column` for ISO peak dates. The record's source row is always included. Use `--details` for the full JSON report.

## Limits

- Use this diagnostic to judge how sensitive a fit is to one observation.
- The simulated references assume independent, stationary blocks. GEV calibration applies to the tested shapes. A fresh independent simulation reference is needed for the exact rank argument.

## More

- [docs/results.md](docs/results.md): the Kamloops case in full, the simulation checks and the Python interface.
- [paper/note.md](paper/note.md): the method.
- [docs/index.html](docs/index.html): the case as a page, which runs from a local copy.

## Tests

Run this from the repository root with [uv](https://docs.astral.sh/uv/) installed. If you used the installation environment above, deactivate it first.

```sh
make test
```

The software uses the MIT license. The temperature data come from Environment and Climate Change Canada's Canadian Homogenized Surface Air Temperatures V3.1 and retain the Open Government Licence – Canada. [Data source and licence](data/README.md)

Developed with AI coding assistants under the author's direction.
