# record-leverage

When a series of yearly maxima contains one record-breaking year, how much of the fitted return level comes from that single year? record-leverage refits the extreme-value model without the record, reports the change, and compares it with the changes that series of the same length produce by chance.

The temperature example is Kamloops, British Columbia, whose record of 47.3°C was set in June 2021. The same diagnostic can be used for other block maxima, such as peak river discharge.

## Install

Use Python 3.11 or newer. On macOS or Linux, use a shell where `python3` selects that Python.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install git+https://github.com/ByronLi0207/record-leverage
```

## Use

For your own data, pass the path to a UTF-8 CSV. Use one row per block in time order and at least four finite maxima. At least two distinct values must remain after removing the record.

The default peak column is `maximum_c`. Header matching ignores case and surrounding spaces. Quote numbers with thousands separators, such as `"1,234.5"`. If the CSV has a `complete_summer` column, set it to `TRUE` for rows to include and `FALSE` for rows to skip.

The example CSVs are in the repository. To run the examples, leave the environment active and clone the repository.

```sh
git clone https://github.com/ByronLi0207/record-leverage
cd record-leverage
```

```sh
record-leverage validation/kamloops-summer-maxima.csv --period 50 --seed 26012021 --text
```

```text
70 block maxima. The record is 47.3 (line 72 of the file).
50-block return level, with the record and without it:
  Gumbel · L-moments: 43.09 and 42.42, change +0.67
  GEV · L-moments: 41.73 and 40.60, change +1.14  [fitted upper limit is below the record]
  Share of simulated series of this length with a change at least as large:
    Gumbel reference 0.0626; GEV references 0.0001 to 0.9555 over shapes -0.45 to 0.45
```

The blocks in this example are years. If the data followed a Gumbel distribution, about 6% of series this long would show a change this large when their own record is removed. The GEV diagnostic uses the largest rank across the shape grid, so it raises no alert here.

The note in brackets is a warning about the fit itself: the L-moment GEV fit to all 70 years has an upper limit of 44.22°C, below the observed record.

| Option | Meaning | Default |
| --- | --- | --- |
| `--period` | return period in blocks; may be repeated | 20, 50 and 100 |
| `--column` | name of the column holding the maxima | `maximum_c` |
| `--seed` | fix the random seed of the simulated references | random |
| `--draws` | simulated series per reference | 9999 |
| `--text` | print the summary above instead of JSON | |

Without `--text` the command prints JSON with fitted parameters, reference ranks, and reasons for unavailable fits.

![50-year return level for Kamloops with and without the 2021 record, for four fitting methods.](docs/record-leverage.png)

## Daily input

Use `--daily` for one series with one row per date. Dates use `YYYY-MM-DD`. The default columns are `date` and `value`. Use `--date-column` and `--column` to name other columns.

The default block is a calendar year. `--season-months START-END` selects inclusive months, and a season such as `12-2` is labeled by the year it ends. Only values in the selected months are read. Leave missing readings blank. Missing dates and blank values count against coverage over the whole block, including leap days.

`--min-coverage` accepts a fraction greater than 0 and at most 1, and defaults to 1. At least four blocks must pass. The example contains synthetic daily river discharge in cubic feet per second.

```sh
record-leverage examples/daily-river-flow.csv --daily --column flow_cfs --season-months 2-2 --min-coverage 0.9 --period 50 --draws 999 --seed 17 --text
```

```text
Daily coverage: 6 of 7 blocks retained (months 2-2, minimum 0.9).
  Excluded block 2021: 18/28 days present.
6 block maxima. The record is 1780 (line 176 of the file, 2024-02-17, block 2024).
50-year return level, with the record and without it:
  Gumbel · L-moments: 2000.29 and 1724.51, change +275.78
  GEV · L-moments: 2074.16 and 1605.34, change +468.82
  Share of simulated series of this length with a change at least as large:
    Gumbel reference 0.2850; GEV references 0.0600 to 0.5190 over shapes -0.45 to 0.45
```

JSON includes daily coverage counts for each block and the date and CSV line of each retained peak. Ties within a block use the earliest date.

## Limits

- This is a diagnostic of how sensitive a fit is to one observation. It does not say what caused the record or what future records will be.
- The simulated references are stationary Gumbel and GEV series with the shape on a fixed grid. A trend in the data is not part of the reference.
- The blocks are treated as independent.

## More

- [docs/results.md](docs/results.md): the Kamloops case in full, the simulation checks and the Python interface.
- [paper/note.md](paper/note.md): the method.
- [docs/index.html](docs/index.html): the case as a page, which runs from a local copy.

## Tests

Run this from the repository root with [uv](https://docs.astral.sh/uv/) installed. If you used the installation environment above, deactivate it first.

```sh
make test
```

MIT license. The temperature data are from Environment and Climate Change Canada. See [data/README.md](data/README.md).

Developed with AI coding assistants under the author's direction.
