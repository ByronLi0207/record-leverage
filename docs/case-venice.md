# How much does the 1966 Venice flood change a fitted sea level?

A coastal engineer planning flood defences for Venice may want to know how much
one extreme tide moves a fitted return level. In November 1966 the sea in Venice
reached 194 cm, far above any other year from 1931 to 1981.

The data are the `venice` dataset in the R package [evd](https://cran.r-project.org/package=evd)
(version 2.3-7.1, GPL-3, downloaded from CRAN on 2026-12-11). Its help page cites
a 1986 article in the Journal of Hydrology (volume 86, pages 27-43). Each row holds the ten largest sea
levels of one year in centimetres. This case keeps the largest one for each of
the 51 years. The package is GPL-3, so the prepared CSV is not bundled.

## Prepare the yearly maxima

In an empty directory, install evd into a local folder and write one row per year.

```sh
mkdir rlib
Rscript -e 'install.packages("evd", lib = "rlib", repos = "https://cloud.r-project.org")'
Rscript -e 'library(evd, lib.loc = "rlib"); data(venice)' \
  -e 'out <- data.frame(year = as.integer(rownames(venice)), sea_level_cm = venice[, 1])' \
  -e 'write.csv(out, "venice-maxima.csv", row.names = FALSE, quote = FALSE)'
```

## Run the comparison

With the [installation environment](../README.md#install) active, run:

```sh
record-leverage venice-maxima.csv --column sea_level_cm --year-column year --period 50 --seed 17
```

```text
venice-maxima.csv, 50-year return levels with and without the record
  Gumbel · L-moments: 172.05 and 165.28, change +6.78
  GEV · L-moments: 167.94 and 156.04, change +11.90
  Reference ranks: Gumbel 0.1790, largest GEV rank 0.9268 (tested shapes -0.45 to 0.45).
Record 194 at venice-maxima.csv:37, block 1966 (51 block maxima).
```

## How to read it

Including 1966 raises the Gumbel 50-year level by 6.78 cm, about 4%, and the
GEV level by 11.90 cm, about 8%. Both fitted 50-year levels stay below 194 cm,
so the fits treat 1966 as rarer than a 50-year event. The Gumbel rank of
`0.1790` means about 18% of simulated Gumbel series moved as much after scaling,
so this shift is not unusual. Unlike the Houston and Potomac cases, the record
does not stand out under either reference. [How to read the ranks](results.md#return-level-diagnostic)

## Independent check

The Gumbel L-moment formulas were coded by hand in R 4.5.2 on the same CSV. The
50-year levels were 172.054 cm with the record and 165.279 cm without it. Both
round to the tool's 172.05 and 165.28.

## What this cannot answer

The yearly maxima rise by about 0.57 cm a year in a straight-line fit (p = 0.002),
so the stationary model is doubtful here. The data stop in 1981. Flood defence
design needs present-day levels and a trend model, not this comparison.
