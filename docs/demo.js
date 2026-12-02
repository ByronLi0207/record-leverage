"use strict";

(() => {
  const results = window.recordLeverage;
  const study = window.recordLeverageStudy;
  const byId = (id) => document.getElementById(id);
  if (!results || !study) {
    byId("load-error").hidden = false;
    return;
  }

  const number = (value) => value.toLocaleString("en-US");
  const level = (value) => value.toFixed(3).replace("-", "−");
  const delta = (value) => (value < 0 ? "−" : "+") + level(Math.abs(value)) + "°C";
  const pct = (value, digits = 1) => (100 * value).toFixed(digits) + "%";
  const tailPct = (value) => pct(value, value > 0 && value < 0.001 ? 3 : 1);
  const displayShape = (value) => value.toFixed(2).replace("-", "−");
  const escape = (value) => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  const setNumber = (element, value, text) => {
    element.dataset.value = String(value);
    element.textContent = text;
  };

  const range = results.periods.flatMap((entry) =>
    entry.models.flatMap((model) => [model.before, model.after, ...(model.interval ?? [])]));
  range.push(results.record.value);
  const minimum = Math.min(...range);
  const maximum = Math.max(...range);
  const paddedSpan = Math.max(1, (maximum - minimum) * 1.13);
  const rawTick = paddedSpan / 6;
  const magnitude = 10 ** Math.floor(Math.log10(rawTick));
  const step = [1, 2, 2.5, 5, 10].map((unit) => magnitude * unit).find((tick) => tick >= rawTick);
  const lower = Math.floor((minimum - .05 * paddedSpan) / step) * step;
  const upper = Math.ceil((maximum + .05 * paddedSpan) / step) * step;
  const position = (value) => 100 * (value - lower) / (upper - lower);
  const ticks = Array.from({ length: 1 + Math.round((upper - lower) / step) },
    (_, index) => Math.round((lower + index * step) * 1e6) / 1e6);
  const gridLines = ticks.map((value) => `<i class="grid-line" style="--pos:${position(value)}%"></i>`).join("");
  const recordLine = `<i class="record-line" style="--pos:${position(results.record.value)}%"></i>`;

  const rows = byId("return-rows");
  rows.dataset.lower = String(lower);
  rows.dataset.upper = String(upper);

  function band(kind, pair, data = "") {
    const [start, end] = [...pair].sort((a, b) => a - b);
    return `<i class="${kind}" style="--pos:${position(start)}%;--distance:${position(end) - position(start)}%" ${data}></i>`;
  }

  function marker(field, value) {
    const style = `--pos:${position(value)}%`;
    return `<i class="marker${field === "before" ? " filled" : ""}" style="${style}" data-marker="${field}"></i>`;
  }

  function plotRow(model) {
    const label = escape(model.label);
    let status = "";
    if (!model.support_ok) {
      const finite = Number.isFinite(model.endpoint_before);
      const recordOutside = finite && model.endpoint_before <= results.record.value;
      const endpoint = finite ? ` · upper endpoint <span data-field="endpoint" data-value="${model.endpoint_before}">${model.endpoint_before.toFixed(2)}°C</span>` : "";
      status = `<span class="model-status"><strong>${recordOutside ? "Record outside support" : "Support conflict"}</strong>${endpoint}</span>`;
    }
    const intervalBand = model.interval ? band("interval", model.interval, `data-interval="${model.interval.join(",")}"`) : "";
    const intervalReadout = model.interval
      ? `<span class="level-interval" aria-label="Full-fit interval ${model.interval[0].toFixed(2)} to ${model.interval[1].toFixed(2)} degrees Celsius">[${model.interval.map((value) => value.toFixed(2)).join(", ")}]</span>` : "";
    const track = gridLines + recordLine + intervalBand + band("connector", [model.before, model.after]) +
      marker("after", model.after) + marker("before", model.before);
    return `<div class="return-row" data-model="${escape(model.id)}" data-support="${model.support_ok}">
      <div class="model-label"><span class="model-name">${label}</span>${status}</div>
      <div class="track" aria-hidden="true">${track}</div>
      <div class="levels"><span class="mobile-label">All / withheld · </span><span class="level-before" data-field="before" data-value="${model.before}">${level(model.before)}</span> / <span class="level-after" data-field="after" data-value="${model.after}">${level(model.after)}</span>${intervalReadout}</div>
      <div class="change" data-field="delta" data-value="${model.delta}">${delta(model.delta)}</div>
    </div>`;
  }

  function renderPlot(entry) {
    const axis = ticks.map((value) => `<span class="tick" style="--pos:${position(value)}%">${value}°C</span>`).join("");
    rows.innerHTML = `<div class="return-heading" aria-hidden="true"><span>Model</span><span></span><span>All / withheld · °C</span><span>Shift</span></div>
      ${entry.models.map(plotRow).join("")}
      <div class="return-axis" aria-hidden="true"><span></span><div class="axis-track">${gridLines}${axis}</div><span></span><span></span></div>`;
  }

  function renderCalibration(entry) {
    const highlighted = entry.calibration;
    setNumber(byId("max-p"), highlighted.gev_grid_max_p, tailPct(highlighted.gev_grid_max_p));
    setNumber(byId("adjusted-p"), highlighted.gev_bonferroni_p, tailPct(highlighted.gev_bonferroni_p));
    byId("shape-scope").textContent = `Right-tail ranks for the ${entry.period}-year GEV L-moment shift under each specified shape (ξ).`;
    const points = highlighted.grid_shapes.map((shape, index) => {
      const p = highlighted.gev_grid_p[index];
      const maxClass = p === highlighted.gev_grid_max_p ? " is-max" : "";
      return `<div class="shape-point${maxClass}" data-shape="${shape}" data-p="${p}"><small>ξ = ${displayShape(shape)}</small><strong>${tailPct(p)}</strong></div>`;
    });
    byId("shape-table").innerHTML = `<div class="shape-grid" aria-label="Right-tail p-values by GEV shape">${points.join("")}</div>`;
    const minP = tailPct(highlighted.resolution);
    const gridVerdict = highlighted.gev_grid_max_p <= study.settings.alpha ? "flags" : "does not flag";
    byId("shape-notes").textContent = `The displayed grid ${gridVerdict} this shift at the ${pct(study.settings.alpha, 0)} level. Each shape uses ${number(highlighted.reference_draws)} runs (rank resolution ${minP}). The across-period value uses Bonferroni adjustment.`;
  }

  function render(period) {
    const entry = results.periods.find((candidate) => candidate.period === period);
    const gumbel = entry.models.find((candidate) => candidate.id === "gumbel-lmom");
    const gev = entry.models.find((candidate) => candidate.id === "gev-lmom");
    byId("plot-title").textContent = `Estimated ${period}-year summer heat level`;
    byId("finding").textContent = `Including ${results.record.year} shifts the ${period}-year level by ${delta(gumbel.delta)} under Gumbel and ${delta(gev.delta)} under GEV L-moment fits.`;
    byId("status-text").textContent = `${period}-year return period selected`;
    renderPlot(entry);
    renderCalibration(entry);
    for (const button of byId("controls").querySelectorAll("button")) {
      button.setAttribute("aria-pressed", String(Number(button.dataset.period) === period));
    }
  }

  function renderStudy() {
    const matched = study.gumbel_50.matched;
    const naive = study.gumbel_50.arbitrary_year_reference;
    setNumber(byId("matched-rate"), matched.rate, pct(matched.rate));
    setNumber(byId("naive-rate"), naive.rate, pct(naive.rate));
    byId("simulation-narrative").textContent = `False-alert rates in ${number(matched.attempted)} independent stationary Gumbel evaluations at a ${pct(study.settings.alpha, 0)} nominal level. In both evaluations the hottest summer was withheld. Monte Carlo standard errors were ${(100 * matched.mcse).toFixed(2)} and ${(100 * naive.mcse).toFixed(2)} percentage points.`;
    if (!study.power_gev_50?.length) return;
    byId("power-details").hidden = false;
    byId("power-explanation").textContent = `Alert rates under an injected heat shock, calibrated at the generating shape (ξ = ${displayShape(study.settings.stress_shape)}). The same ${pct(study.settings.alpha, 0)} nominal level applies to the shift, standardized maximum, and top-two gap.`;
    const metrics = study.power_gev_50.map((entry) => `<tr>
      <th scope="row">${entry.shock.toFixed(1)} × scale</th>
      <td>${pct(entry.D50)}</td><td>${pct(entry.max)}</td><td>${pct(entry.gap)}</td>
    </tr>`).join("");
    byId("power-table").innerHTML = `<table class="power-table">
      <thead><tr><th scope="col">Shock</th><th scope="col">Shift</th><th scope="col">Max</th><th scope="col">Gap</th></tr></thead>
      <tbody>${metrics}</tbody></table>`;
    if (study.matched_examples?.length === 2) {
      const [one, two] = study.matched_examples;
      byId("similar-records").textContent = `Two simulated series had nearly the same standardized maximum (${one.standardized_maximum.toFixed(3)} and ${two.standardized_maximum.toFixed(3)}) and top-two gap (${one.standardized_top_two_gap.toFixed(3)} and ${two.standardized_top_two_gap.toFixed(3)}). The shift ranks gave p = ${tailPct(one.D50_known_shape_p)} and ${tailPct(two.D50_known_shape_p)}. This pair illustrates how the fitted tail can respond differently to similarly sized records.`;
    }
  }

  function renderProfile() {
    const profile = results.stationary_shape_profile;
    if (!profile?.grid_shapes?.length || !profile.relative_log_likelihood) return;
    byId("profile-details").hidden = false;
    byId("profile-explanation").textContent = `Location and scale are fitted at each listed shape. Log likelihoods are relative to the stationary fit with freely fitted shape ξ = ${profile.MLE_shape.toFixed(3).replace("-", "−")}. This profile is descriptive and leaves every listed shape in the calibration grid.`;
    const points = profile.grid_shapes.map((shape, index) => {
      const value = profile.relative_log_likelihood[index];
      const logLikelihood = Number.isFinite(value) ? value.toFixed(2).replace("-", "−") : "Unavailable";
      return `<div class="shape-point" data-shape="${shape}" data-log-likelihood="${value}"><small>ξ = ${displayShape(shape)}</small><strong>${logLikelihood}</strong></div>`;
    });
    byId("profile-table").innerHTML = `<div class="shape-grid" aria-label="Relative log likelihood by GEV shape">${points.join("")}</div>`;
  }

  byId("station-line").textContent = `${results.station}, British Columbia · Summer maxima`;
  byId("chart-subtitle").textContent = `${results.complete_summers} complete summers, ${results.years.join("–")} · Common reference: ${results.reference_year}`;
  setNumber(byId("record-label"), results.record.value, `${results.record.year} record · ${results.record.value.toFixed(1)}°C`);
  if (results.bootstrap?.nominal_level != null) {
    byId("interval-legend").textContent = `${pct(results.bootstrap.nominal_level, 0)} full-fit bootstrap interval`;
  }
  const excluded = results.excluded_years.join(", ");
  byId("data-notes").textContent = `CanHomT station ${results.climate_id}, ${results.station}. Each value is the largest homogenized daily maximum from a complete June–August block. Incomplete blocks: ${excluded}. For tied maxima, the earliest eligible date or year is used.`;
  renderStudy();
  renderProfile();

  for (const entry of results.periods) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.period = String(entry.period);
    button.textContent = `${entry.period} years`;
    button.addEventListener("click", () => render(entry.period));
    byId("controls").append(button);
  }
  render(50);
})();
