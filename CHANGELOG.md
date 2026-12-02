# Changelog

## 0.1.0

- Implement L-moment return-level deletion, selection-matched simulation and finite-grid calibration.
- Add a reproducible Kamloops case with support checks and likelihood-based comparison fits.
- Provide independent fitting checks, a seeded benchmark study and an offline interactive preview.
- Draw independent reference banks by default and report replay seeds. Preserve available models when another fit fails.
- Reject malformed completeness flags and degenerate trend likelihoods. Compute small level shifts before restoring a large common origin.
- Add station-source and bootstrap sensitivity checks, compare calibration under rounding and support gates, and surface the fit warning beside the chart.
