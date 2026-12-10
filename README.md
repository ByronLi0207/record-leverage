# record-leverage

For anyone working with yearly or seasonal peaks, how much does the record change a fitted return level? record-leverage fits the data with and without the record and compares the change with simulated series of the same length.

![50-year return level for Kamloops with and without the 2021 record, for four fitting methods.](docs/record-leverage.png)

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

Each block is one year, and the Gumbel 50-year level falls by 0.67°C when you remove the record.
About 6% of the simulated Gumbel series had a scaled change at least as large.
The GEV fit puts its upper limit below the record, so its change and rank are descriptive.

## More commands

| Task | Command | Guide |
| --- | --- | --- |
| Compare several return periods in JSON | `record-leverage validation/kamloops-summer-maxima.csv --period 20 --period 50 --period 100 --seed 26012021 --json` | [Several periods](docs/results.md#compare-several-return-periods) |
| Name the peak column | `record-leverage validation/kamloops-summer-maxima.csv --column maximum_c --period 50 --seed 26012021` | [Peak column](docs/results.md#prepare-a-csv-of-peaks) |
| Set the draw count and seed | `record-leverage validation/kamloops-summer-maxima.csv --period 50 --draws 999 --seed 17` | [Simulations](docs/results.md#replay-the-simulations) |
| Ask for the short text report | `record-leverage validation/kamloops-summer-maxima.csv --period 50 --seed 26012021 --text` | [Text and JSON](docs/results.md#choose-text-or-json) |
| Find seasonal peaks in daily readings | `record-leverage examples/daily-river-flow.csv --daily --column flow_cfs --date-column date --season-months 2-2 --min-coverage 0.9 --period 50 --draws 999 --seed 17` | [Daily readings](docs/results.md#find-peaks-in-daily-readings) |
| Write one CSV for several stations | `record-leverage examples/annual-river-peaks.csv --column peak_m3s --station-column station --year-column water_year --date-column peak_date --period 50 --draws 99 --seed 17 --summary-csv summary.csv` | [Station summaries](docs/results.md#write-a-csv-for-several-stations) |
| Read the full station reports as JSON | `record-leverage examples/annual-river-peaks.csv --column peak_m3s --station-column station --period 50 --draws 99 --seed 17 --details` | [Station JSON](docs/results.md#write-a-csv-for-several-stations) |
| Match a measurement grid | `record-leverage validation/kamloops-summer-maxima.csv --period 50 --draws 999 --seed 17 --rounding-quantum 0.1 --rounding-origin 0 --reference-location 40 --reference-scale 2` | [Measurement grid](docs/results.md#match-a-measurement-grid) |

## Input

- Use a UTF-8 CSV with one row per block in time order.
- Include at least four finite maxima. Two distinct values must remain after removing the record.
- The default peak column is `maximum_c`. Header matching ignores case and surrounding spaces.
- Quote numbers with thousands separators, such as `"1,234.5"`.
- If there is a `complete_summer` column, use `TRUE` to include a row and `FALSE` to skip it.

## Limits

- Use this diagnostic to judge how sensitive a fit is to one observation.
- The simulated references assume independent, stationary blocks.
- GEV calibration applies to the tested shapes.
- A fresh independent simulation reference is needed for the exact rank argument.
- If either fit excludes a point it used, treat the change and rank as descriptive.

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
