# Station data and licensing

Data source: Environment and Climate Change Canada, Canadian Homogenized Surface Air Temperatures Version 3.1 (CanHomT V3.1), adjusted-to climate identifier `1163781`. Contains information licensed under the Open Government Licence – Canada. The data retain that license and attribution. The repository’s MIT license applies to the project software and original documentation. Accessed December 1, 2026. [Government dataset record](https://open.canada.ca/data/en/dataset/fa10c7d6-2308-4d13-9db6-60686c86646a?wbdisable=true) · [Machine-readable record](https://open.canada.ca/data/api/action/package_show?id=fa10c7d6-2308-4d13-9db6-60686c86646a) · [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada)

The Kamloops gzip contains one unchanged daily maximum-temperature station member. [Provenance](provenance.json) records the upstream archive path, member name, byte count and SHA-256 of the uncompressed member. The optional refresh fetches the ZIP directory and the pinned station by byte range. The national archive stays upstream. A refresh that fails the frozen hash leaves the prior snapshot intact.

```sh
python3 data/fetch_station.py
```

The case starts at the beginning of the airport’s daily maximum temperature thread and stops at the prespecified end of this analysis window. The homogenized series has its own contributing station sequence. Use the source identifier in [the station audit](../validation/kamloops-summer-maxima.csv) when tracing an individual peak. [Official airport station metadata](https://api.weather.gc.ca/collections/climate-stations/items?CLIMATE_IDENTIFIER=1163780&f=json)

The annual audit requires a nonmissing homogenized maximum on every day from June through August. Source-flagged estimates count as present and the annual audit includes their count. A tied daily peak uses the earliest date. A tied record across complete summers uses the earliest year. For a user-supplied CSV, file order breaks ties. These are index conventions. Equal maximum temperatures produce the same stationary deletion fit.

The Vancouver and Prince George external snapshots are unchanged members from the same archive and use the same data licence. Their manifest records the resolved identifiers, upstream member names, and hashes checked by the offline runner. [External provenance](external_provenance.json) · [External analysis](../validation/EXTERNAL_CHECK.md)
