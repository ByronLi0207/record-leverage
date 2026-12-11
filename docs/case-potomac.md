# How much does the Potomac record flood change the fitted level?

A flood-frequency analyst may want to know how much one flood moves a fitted return level.
This case uses USGS annual maximum instantaneous discharge at the Potomac River at Point of Rocks, Maryland (USGS-01638500). [Station data](https://waterdata.usgs.gov/monitoring-location/USGS-01638500/)

The sample covers water years 1895–2025. It excludes the 1889 peak, which predates systematic collection. The water year ends in September. Discharge is in cubic feet per second (cfs). [USGS station study](https://pubs.usgs.gov/sir/2017/5038/sir20175038.pdf) · [Water year definition](https://api.waterdata.usgs.gov/download)

Downloaded 2026-12-10 from the USGS Peaks API. The USGS data are in the U.S. public domain. [Reuse policy](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) · [Prepared CSV](../examples/potomac-peaks.csv)

## Try the bundled peaks

Run this from the cloned repository root with the [installation environment](../README.md#install) active. The levels are in cfs and each block is one water year.

```sh
record-leverage examples/potomac-peaks.csv --column peak_cfs --period 50 --seed 17
```

The output begins with the fitted levels and identifies the record.

```text
50-block return levels with and without the record
  Gumbel · L-moments: 281085.61 and 267278.73, change +13806.89
  GEV · L-moments: 315847.55 and 290250.51, change +25597.04
  Reference ranks: Gumbel 0.0302, largest GEV rank 0.8998 (tested shapes -0.45 to 0.45).
Record 480000 at examples/potomac-peaks.csv:43 (131 block maxima).
```

Use the full example below to include dates and water years in a CSV summary.

## Prepare the peaks

After [installing the tool](../README.md#install), keep the environment active and work in an empty directory. Fetch discharge, then keep the systematic water years and sort them by year.

```sh
curl -fL 'https://api.waterdata.usgs.gov/ogcapi/v1/collections/peaks/items?monitoring_location_id=USGS-01638500&parameter_code=00060&limit=250&f=csv' -o potomac-usgs.csv
python3 - <<'PY'
import csv
with open("potomac-usgs.csv", newline="", encoding="utf-8-sig") as source:
    rows = sorted(csv.DictReader(source), key=lambda row: int(row["water_year"]))
with open("potomac-peaks.csv", "w", newline="", encoding="utf-8") as target:
    writer = csv.writer(target, lineterminator="\n")
    writer.writerow(("water_year", "peak_date", "peak_cfs"))
    for row in rows:
        if 1895 <= int(row["water_year"]) <= 2025:
            writer.writerow((row["water_year"], row["time"], row["value"]))
PY
```

## Run the comparison

```sh
record-leverage potomac-peaks.csv --column peak_cfs --year-column water_year --date-column peak_date \
  --period 50 --seed 17 --summary-csv potomac-summary.csv
cut -d, -f13-16,20 potomac-summary.csv
```

```text
potomac-peaks.csv, 50-year return level change with the record included. Gumbel +13806.89, GEV +25597.04.
Record 480000 at potomac-peaks.csv:43, 1936-03-19, block 1936 (131 block maxima).
Wrote 2 summary rows to potomac-summary.csv.
model,return_level_with_record,return_level_without_record,difference,reference_proportion
gumbel-lmom,281085.6123113883,267278.72557075537,13806.886740632941,0.0302
gev-lmom,315847.54981714574,290250.50968468573,25597.040132460043,0.8998
```

The record line identifies the flood that was left out of the second fit. Including it raises both fitted levels. The CSV gives both levels and the change in cfs.

The Gumbel reference rank is `0.0302`. The largest rank across the tested GEV shapes is `0.8998`. A scale-adjusted shift this large is uncommon under the Gumbel reference and common under at least one tested GEV shape. The seed replays the simulations. [How to read the ranks](results.md#return-level-diagnostic)

The comparison assumes independent years and stationary flows. Choosing a design discharge and using floods outside the systematic record require a separate flood-frequency analysis. [Bulletin 17C](https://pubs.usgs.gov/tm/04/b05/tm4b5.pdf)

## Screen discharge qualifiers before fitting

For an instantaneous peak review, one possible rule is to exclude records marked `MAXDAILYMEAN`. This code marks a maximum daily mean. An `ESTIMATED` flag alone stays in this example. Choose the rule for your analysis before fitting. [USGS qualifier definitions](https://api.waterdata.usgs.gov/docs/ogcapi/migration/#qualifier-code-mapping)

Run from the repository root with the environment active. The [synthetic export](../examples/synthetic-usgs-peaks.csv) uses USGS field names and invented station data. For your own file, download `/peaks` discharge CSV data with `parameter_code=00060` as above. Repeat `--exclude-qualifier` to add codes.

```sh
python3 examples/screen-usgs-peaks.py examples/synthetic-usgs-peaks.csv \
  --exclude-qualifier MAXDAILYMEAN --analysis-csv peaks.csv --exclusions-csv screening-log.csv
```

```text
Kept 5 peaks and excluded 1.
Wrote analysis to peaks.csv and exclusions to screening-log.csv.
```

Both files keep the station ID, water year, original flow unit, and every source qualifier. The log also records the source row and the exclusion reason.

```csv
station_id,water_year,peak_date,peak_flow,flow_unit,qualifiers,source_line,exclusion_reason
DEMO-0001,2015,2015-09-29,1060,ft^3/s,"ESTIMATED,MAXDAILYMEAN",4,Excluded qualifier: MAXDAILYMEAN
```

```sh
record-leverage peaks.csv --column peak_flow --station-column station_id --year-column water_year \
  --date-column peak_date --period 50 --draws 99 --seed 17
```

The fit prints `DEMO-0001 is missing year 2015.` Use the station ID and water year to find the reason in `screening-log.csv`.

For a reviewed export with no qualifier exclusions, use `--keep-all-qualifiers` in place of `--exclude-qualifier`. The script keeps the qualifiers on the retained peaks and writes a header-only log for the station coverage receipt.

```sh
python3 examples/screen-usgs-peaks.py examples/archive-peak-export.csv \
  --keep-all-qualifiers --include-source-lines --analysis-csv archived-peaks.csv \
  --exclusions-csv archive-exclusions.csv
record-leverage archived-peaks.csv --exclusions-csv archive-exclusions.csv \
  --source 'Synthetic approved discharge archive' --snapshot archive-peak-export.csv \
  --model gumbel --period 20 --min-change-pct 10 --review-coverage archive-weekly.md
```

```text
Kept 13 peaks and excluded 0.
Wrote analysis to archived-peaks.csv and exclusions to archive-exclusions.csv.
1 of 2 screened stations meets the 10% review threshold (Gumbel, 20 years). Largest change is +15.5593% at 00081004.
Wrote 2 coverage rows to archive-weekly.md.
```

## Repeat a monthly screening run

Run this block from the repository root with the installation environment active.
It uses a [synthetic USGS export](../examples/synthetic-usgs-monthly-export.csv).
For your own review, set `snapshot` to the saved discharge CSV and keep that file for lookup.

```sh
(
  set -e
  snapshot=examples/synthetic-usgs-monthly-export.csv
  cutoff=2025
  out=.work/monthly-flood-review

  mkdir -p "$out"
  python3 examples/screen-usgs-peaks.py "$snapshot" --through-water-year "$cutoff" \
    --exclude-qualifier HISTORIC --exclude-qualifier MAXDAILYMEAN --include-source-lines \
    --analysis-csv "$out/peaks.csv" --exclusions-csv "$out/screening-log.csv"

  for format in md csv; do
    record-leverage "$out/peaks.csv" --column peak_flow --station-column station_id \
      --year-column water_year --date-column peak_date --exclusions-csv "$out/screening-log.csv" \
      --period 50 --period 100 --draws 9999 --seed 17 --units 'ft^3/s' \
      --source "$snapshot (water years through $cutoff)" --handoff "$out/flood-review.$format"
  done
)
```

The example keeps 101 peaks and logs two qualifier exclusions. Water years after 2025 stay outside
the review. Both screened files give the original CSV line. Each handoff gives 12 fits and the
two exclusions.

## Screen a fixed water-year window

Use `--from-water-year` and `--through-water-year` to compare bridge reference gauges over a shared, inclusive window. The bounds apply before qualifier screening, and `--include-source-lines` preserves line numbers from the original snapshot in both files.

```sh
snapshot=examples/synthetic-usgs-signoff-export.csv
out=.work/bridge-review
mkdir -p "$out"

python3 examples/screen-usgs-peaks.py "$snapshot" --from-water-year 1996 --through-water-year 2025 \
  --exclude-qualifier HISTORIC --exclude-qualifier MAXDAILYMEAN --include-source-lines \
  --analysis-csv "$out/bridge-peaks.csv" --exclusions-csv "$out/bridge-exclusions.csv"

record-leverage "$out/bridge-peaks.csv" --exclusions-csv "$out/bridge-exclusions.csv" \
  --source 'Synthetic bridge reference gauges, water years 1996-2025' \
  --snapshot "$snapshot" --model gumbel --period 100 --min-change-pct 10 \
  --review-list "$out/bridge-review.md"
```

```text
Kept 172 peaks and excluded 6.
Wrote analysis to .work/bridge-review/bridge-peaks.csv and exclusions to .work/bridge-review/bridge-exclusions.csv.
4 of 6 screened stations meet the 10% review threshold (Gumbel, 100 years). Largest change is +29.6813% at USGS-SIGNOFF-003.
Wrote 4 review rows to .work/bridge-review/bridge-review.md.
```
