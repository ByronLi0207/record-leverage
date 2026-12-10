# record-leverage

For anyone working with yearly or seasonal peaks, how much does the record change a fitted return level? record-leverage fits the data with and without the record and compares the change with simulated series of the same length.

![Four fits show 50-year summer temperature return levels in Kamloops with and without the 2021 record.](docs/record-leverage.png)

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
| Set the draw count and seed | `record-leverage validation/kamloops-summer-maxima.csv --period 50 --draws 999 --seed 17` | [Simulations](docs/results.md#replay-the-simulations) |
| Find seasonal peaks in daily readings | `record-leverage examples/daily-river-flow.csv --daily --column flow_cfs --date-column date --season-months 2-2 --min-coverage 0.9 --period 50 --draws 999 --seed 17` | [Daily readings](docs/results.md#find-peaks-in-daily-readings) |
| Export a monthly report on annual peaks | `record-leverage examples/monthly-peaks.csv --column 'Peak Flow (cfs)' --station-column station_no --year-column 'Water Year' --date-column 'Peak Date' --period 50 --period 100 --seed 17 --units cfs --source 'Synthetic annual peak example' --handoff review.md` | [Monthly report](docs/results.md#export-a-monthly-report-on-annual-peaks) |
| Include qualifiers and screening exclusions | `record-leverage examples/screened-river-peaks.csv --column peak_flow --station-column station_id --year-column water_year --date-column peak_date --exclusions-csv examples/river-peak-exclusions.csv --period 50 --period 100 --seed 17 --units cfs --source 'Synthetic river peaks' --handoff screened-review.md` | [Screened peaks](docs/results.md#include-qualifiers-and-screening-exclusions) |

## Input

- Use a UTF-8 CSV with one row per block in time order.
- Include at least four finite maxima. Two distinct values must remain after removing the record.
- The default peak column is `maximum_c`. For a column named `peak_m3s`, use `--column peak_m3s`. Header matching ignores case and surrounding spaces.
- Use a decimal point. Quote numbers with thousands separators, such as `"1,234.5"`.
- If there is a `complete_summer` column, use `TRUE` to include a row and `FALSE` to skip it.

## Limits

- Use this diagnostic to judge how sensitive a fit is to one observation.
- The simulated references assume independent, stationary blocks.
- GEV calibration applies to the tested shapes.
- A fresh independent simulation reference is needed for the exact rank argument.
- If either fit excludes a point it used, treat the change and rank as descriptive.

## More

- [docs/results.md](docs/results.md): the Kamloops case in full, the simulation checks and the Python interface.
- [Potomac flood peaks](docs/case-potomac.md) show how to check the effect of a record flood.
- [paper/note.md](paper/note.md): the method.
- Open `docs/index.html` in a browser to explore the four Kamloops fits. On macOS, run `open docs/index.html`. [Case HTML source](docs/index.html)

## Tests

Run this from the repository root with [uv](https://docs.astral.sh/uv/) installed. If you used the installation environment above, deactivate it first.

```sh
make test
```

The software uses the MIT license. The temperature data come from Environment and Climate Change Canada's Canadian Homogenized Surface Air Temperatures V3.1 and retain the Open Government Licence – Canada. [Data source and licence](data/README.md)

Developed with AI coding assistants under the author's direction.
