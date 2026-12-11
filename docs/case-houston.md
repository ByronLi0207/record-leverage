# How much does Hurricane Harvey change a fitted rainfall level?

A drainage engineer in Houston may want to know how much one storm moves a fitted daily rainfall level.
This case uses daily precipitation at Houston Intercontinental Airport, Texas (GHCN-Daily station USW00012960). On 2017-08-27, during Hurricane Harvey, the gauge recorded 408.2 mm in one day.

The data come from the NOAA NCEI Global Historical Climatology Network-Daily (GHCN-Daily). Values are daily totals in tenths of a millimetre. The [format notes](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt) ask users to cite the dataset, [GHCN-Daily Version 3](https://doi.org/10.7289/V5D21VHZ), with the access date.

Downloaded 2026-12-11 (1,387,751 bytes). The file grows every day, so this case keeps calendar years 1970 to 2025. The prepared CSV is about 300 KB and is not bundled.

## Prepare the daily readings

Work in an empty directory. The station file has no header. Its columns are station, date, element, value, and three flags. Keep the `PRCP` rows with a blank quality flag, convert the date, and divide by 10 to get millimetres.

```sh
curl -fL -o USW00012960.csv.gz https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/USW00012960.csv.gz
echo "date,prcp_mm" > iah-prcp.csv
gzip -dc USW00012960.csv.gz | awk -F, '$3=="PRCP" && $2>=19700101 && $2<=20251231 && $6=="" {printf "%s-%s-%s,%.1f\n", substr($2,1,4), substr($2,5,2), substr($2,7,2), $4/10}' >> iah-prcp.csv
```

The result has 20,454 daily rows, one for every day from 1970 to 2025. No reading carried a quality flag.

## Run the comparison

With the [installation environment](../README.md#install) active, let the tool take the highest day in each calendar year.

```sh
record-leverage iah-prcp.csv --daily --column prcp_mm --period 50 --seed 17
```

```text
50-year return levels with and without the record
  Gumbel · L-moments: 286.03 and 261.38, change +24.65
  GEV · L-moments: 329.54 and 285.82, change +43.72
  Reference ranks: Gumbel 0.0499, largest GEV rank 0.7356 (tested shapes -0.45 to 0.45).
Record 408.2 at iah-prcp.csv:17407, 2017-08-27, block 2017 (56 block maxima).
Daily coverage: 56 of 56 blocks retained (months 1-12, minimum 1).
Ranks count changes at least as large after dividing each series' signed change (with minus without) by its full-fit scale.
The reference assumes independent blocks, a stationary model and a GEV shape on the prespecified grid.
See docs/results.md for how to read the ranks.
```

## How to read it

Every year from 1970 to 2025 is complete, so all 56 years are used. The Harvey day is far above the next largest annual maxima, 262.6 mm in 1989 and 252.0 mm in 2016.

Including Harvey raises the Gumbel 50-year daily total by 24.65 mm, about 9%. It raises the GEV level by 43.72 mm, about 15%. The Gumbel rank of `0.0499` means about 5% of simulated Gumbel series moved as much after scaling. The largest GEV rank is `0.7356`, so a shift this size is common under at least one tested tail shape. Read it as: one storm moves the Gumbel fit a lot, but a heavier-tailed GEV absorbs it. [How to read the ranks](results.md#return-level-diagnostic)

## Independent check

The Gumbel L-moment formulas were coded by hand in R 4.5.2 on the same CSV. Annual maxima came from `tapply(..., max)`. The 50-year levels were 286.0308 mm with the record and 261.3772 mm without it. Both round to the tool's 286.03 and 261.38.

## What this cannot answer

The gauge reports calendar-day totals, not the wettest 24 hours, and Harvey's rain spread over several days. One airport gauge does not describe rainfall across the city. The fit assumes the climate did not change over 56 years. Design rainfall for Texas comes from NOAA Atlas 14 or local rules, not from this comparison.
