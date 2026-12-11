# record-leverage

For anyone working with yearly or seasonal peaks, how much does the record change a fitted return level? record-leverage fits the data with and without the record and compares the change with simulated series of the same length.

[Open the Kamloops example](https://byronli0207.github.io/record-leverage/).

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

If you have [uv](https://docs.astral.sh/uv/), you can run the command without a separate install. uv picks a suitable Python.

```sh
uvx --from git+https://github.com/ByronLi0207/record-leverage record-leverage --help
```

## Use

Run the examples from the repository root with the environment active.

A block is a time span, such as a year or season, represented by its highest reading.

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

See [how to read the 50-year comparison](docs/results.md#read-the-50-year-comparison).

## More commands

Run these commands from the cloned repository root with the installation environment active.

| Task | Command | Guide |
| --- | --- | --- |
| Compare return periods in JSON | `record-leverage validation/kamloops-summer-maxima.csv --seed 26012021 --json` | [Several periods](docs/results.md#compare-several-return-periods) |
| Check the Potomac record flood | `record-leverage examples/potomac-peaks.csv --column peak_cfs --period 50 --seed 17` | [Potomac flood peaks](docs/case-potomac.md#try-the-bundled-peaks) |

See the [multi-station handoff with a screening log](docs/results.md#include-qualifiers-and-screening-exclusions), the [prioritized peak review list](docs/results.md#prioritize-peaks-for-review), the [station coverage receipt](docs/results.md#save-a-station-coverage-receipt) and the [expected station roster](docs/results.md#check-coverage-against-an-expected-station-roster).

The [usage guide](docs/results.md#command-line-example) has full commands and sample output.

## Input

Use a UTF-8 CSV with one row per block in time order. [Input rules](docs/results.md#prepare-a-csv-of-peaks)

## Limits

The simulated references assume independent, stationary blocks. [Calibration limits](docs/results.md#limitations)

## More

- [Full Kamloops case](docs/results.md#kamloops-case), [simulation checks](docs/results.md#numerical-and-simulation-checks) and [Python API](docs/results.md#python-api).
- [Method](paper/note.md).
- Open `docs/index.html` in a browser to explore the four Kamloops fits. On macOS, run `open docs/index.html`. [Case HTML source](docs/index.html)

## Tests

Run this from the repository root with [uv](https://docs.astral.sh/uv/) installed. If you used the installation environment above, deactivate it first.

```sh
make test
```

The software uses the MIT license. The temperature data come from Environment and Climate Change Canada's Canadian Homogenized Surface Air Temperatures V3.1 and retain the Open Government Licence – Canada. [Data source and licence](data/README.md)

Developed with AI coding assistants under the author's direction.
