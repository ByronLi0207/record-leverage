# Coastal and inland station sensitivity

The sites, 1961–2023 window, complete-summer rule, and simulation settings were recorded locally before examining either temperature series. Vancouver Sea Island CCG is the CanHomT adjust-to member that joins the Vancouver International Airport predecessor record. Prince George Airport Auto is the adjust-to member that joins the Prince George Airport predecessor. The actual adjust-to identifiers were resolved from station metadata and archive source identifiers before computing temperature summaries. [Prespecified plan](EXTERNAL_PLAN.md)

The two daily maximum-temperature members are bundled as gzip snapshots. The runner checks each uncompressed source member's byte count and SHA-256 against the manifest. The data are from Environment and Climate Change Canada under the Open Government Licence – Canada. [Source manifest](../data/external_provenance.json) · [Official dataset entry](https://open.canada.ca/data/en/dataset/fa10c7d6-2308-4d13-9db6-60686c86646a) · [Official licence](https://open.canada.ca/en/open-government-licence-canada)

## Observed 50-year deletion diagnostics

| Adjust-to station | Complete summers | Record | Gumbel shift | GEV L-moment shift | GEV L-moment upper endpoint | Default grid p-value |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| Vancouver Sea Island CCG (1108380) | 61 | 34.4°C, 2009 | +0.395°C | +0.639°C | 39.23°C | 99.10% |
| Prince George Airport Auto (1096453) | 59 | 38.4°C, 2021 | +0.523°C | +0.821°C | 37.36°C, below the record | 99.44% |

Each row uses its own historical series and a recorded reference seed. Each p-value concerns the single prespecified period. Prince George's GEV L-moment rank describes the numerical shift, and its full fit places the record outside support. The historical series can share regional weather, so the observed diagnostics are interpreted separately and without assuming independent historical alerts. The model-conditional simulations below supply the labeled trials for estimating false alerts and detection. [Historical fits and calibration](external_check.json)

## Simulation conditional on each fitted shape

Stationary maximum-likelihood fits gave generating shapes −0.1613 for Vancouver and −0.2294 for Prince George. Each simulation uses the station's complete-summer sample size, unit scale, and independent reference and evaluation streams. The known-shape reference conditions on the fitted shape. At either site the default grid compares the same observed score to every shape in the fixed grid. The following percentages are based on 6,000 evaluations per scenario and 8,191 reference draws per shape. [Simulation settings and results](external_check.json)

| Generating site | Evaluation scenario | Known-shape shift alerts | Default-grid shift alerts | Trials crossing the generating endpoint |
| --- | --- | ---: | ---: | ---: |
| Vancouver | Unperturbed series | 324/6,000 (5.40%) | 0/6,000 | 0/6,000 |
| Vancouver | Add four scale units | 2,879/6,000 (47.98%) | 0/6,000 | 363/6,000 |
| Vancouver | Close three quarters of the endpoint gap | 4,349/6,000 (72.48%) | 0/6,000 | 0/6,000 |
| Prince George | Unperturbed series | 271/6,000 (4.52%) | 0/6,000 | 0/6,000 |
| Prince George | Add four scale units | 4,282/6,000 (71.37%) | 0/6,000 | 2,920/6,000 |
| Prince George | Close three quarters of the endpoint gap | 1,292/6,000 (21.53%) | 0/6,000 | 0/6,000 |

The nonzero alert percentages have evaluation standard errors of 0.27–0.64 percentage points conditional on the drawn reference bank. For an individual zero count, the 95% Wilson upper bound is 0.064%. The endpoint-preserving perturbations yield different known-shape alert rates for the two fitted generators. The default grid gives zero alerts for these named scenarios. The simulation holds the fitted shapes fixed and does not propagate their estimation uncertainty. The evidence is limited to the two named series, fixed window, and specified perturbations. [Per-scenario counts, standard errors, and Wilson bounds](external_check.json)

## Reproduce

From the repository root, use `uv run --locked python -m validation.external_check`. The runner reads the frozen members without network access. [Runner](external_check.py)
