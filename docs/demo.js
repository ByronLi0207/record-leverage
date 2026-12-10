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
  const shift = (value) => (value < 0 ? "−" : "+") + level(Math.abs(value)) + " °C";
  const pct = (value, digits = 1) => (100 * value).toFixed(digits) + "%";
  const tailPct = (value) => pct(value, value > 0 && value < 0.001 ? 3 : 2);
  const displayShape = (value) => value.toFixed(2).replace("-", "−");
  const signedShape = (value) => (value > 0 ? "+" : "") + displayShape(value);
  const escape = (value) => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  const setNumber = (element, value, text) => {
    element.dataset.value = String(value);
    element.textContent = text;
  };

  const nominalBootstrap = pct(results.bootstrap.nominal_level, 0);
  const matched = study.gumbel_50.matched;
  const naive = study.gumbel_50.arbitrary_year_reference;
  const nominalAlert = pct(study.settings.alpha, 0);

  function intervalCell(interval, kind) {
    if (!interval) return "<td>—</td>";
    return `<td data-${kind}="${interval.join(",")}">[${interval.map((value) => value.toFixed(1)).join(", ")}]</td>`;
  }

  function modelRow(model) {
    let warning = "";
    if (!model.support_ok) {
      const finiteEndpoint = Number.isFinite(model.endpoint_before);
      const conflict = finiteEndpoint && model.endpoint_before <= results.record.value
        ? "Record outside support" : "Support conflict";
      const endpoint = finiteEndpoint
        ? ` · upper endpoint <span data-field="endpoint" data-value="${model.endpoint_before}">${model.endpoint_before.toFixed(2)} °C</span>`
        : "";
      warning = `<span class="model-status">${conflict}${endpoint}</span>`;
    }
    return `<tr data-model="${escape(model.id)}" data-support="${model.support_ok}">
      <th scope="row">${escape(model.label)}${warning}</th>
      <td data-field="before" data-value="${model.before}">${level(model.before)}</td>
      <td data-field="after" data-value="${model.after}">${level(model.after)}</td>
      <td data-field="delta" data-value="${model.delta}">${shift(model.delta)}</td>
      ${intervalCell(model.interval, "interval")}
      ${intervalCell(model.paired_shift_interval, "paired")}</tr>`;
  }

  function renderCalibration(entry) {
    const calibration = entry.calibration;
    setNumber(byId("max-p"), calibration.gev_grid_max_p, tailPct(calibration.gev_grid_max_p));
    setNumber(byId("adjusted-p"), calibration.gev_bonferroni_p, tailPct(calibration.gev_bonferroni_p));
    byId("shape-scope").textContent = `Right-tail ranks for the ${entry.period}-year GEV L-moment shift under each specified shape (ξ).`;
    const points = calibration.grid_shapes.map((shape, index) => {
      const p = calibration.gev_grid_p[index];
      return `<tr data-shape="${shape}" data-p="${p}"><th scope="row">${displayShape(shape)}</th><td>${tailPct(p)}</td></tr>`;
    });
    byId("shape-table").innerHTML = `<table>
      <caption>Table 2. Case calibration by generating shape.</caption>
      <thead><tr><th scope="col">Shape ξ</th><th scope="col">Right-tail p-value</th></tr></thead>
      <tbody>${points.join("")}</tbody></table>`;
    const model = entry.models.find((model) => model.id === "gev-lmom");
    let conclusion;
    if (!model.support_ok || !model.withheld_support_ok) {
      conclusion = "A fitted limit excludes observations. Treat the GEV shift and ranks as descriptive.";
    } else if (calibration.gev_grid_max_p <= study.settings.alpha) {
      conclusion = `The maximum grid rank flags this shift at the ${nominalAlert} level.`;
    } else {
      conclusion = `The maximum grid rank is above the ${nominalAlert} threshold.`;
    }
    const controlling = calibration.grid_shapes.filter((_, i) => calibration.gev_grid_p[i] === calibration.gev_grid_max_p);
    byId("shape-notes").textContent = `The maximum occurs at ξ = ${controlling.map(signedShape).join(", ")}. ${conclusion} Each shape uses ${number(calibration.reference_draws)} simulations.`;
  }

  function render(period) {
    const entry = results.periods.find((candidate) => candidate.period === period);
    if (!entry) return;
    const gev = entry.models.find((candidate) => candidate.id === "gev-lmom");
    const image = byId("return-figure");
    image.alt = `Estimated ${period}-year summer heat levels for four Kamloops model fits with the record included and withheld.`;
    byId("return-narrow").srcset = `record-leverage-${period}-narrow.png`;
    image.src = `record-leverage-${period}.png`;
    const insight = gev.support_ok ? "all four fits contain the recorded maximum in their support."
      : `the GEV L-moment fit ends at ${gev.endpoint_before.toFixed(2)} °C, below the ${results.record.value.toFixed(1)} °C record.`;
    byId("status-text").textContent = `In the ${period}-year comparison, ${insight}`;
    const warning = byId("fit-warning");
    warning.hidden = gev.support_ok;
    warning.textContent = gev.support_ok ? ""
      : "* Intervals are withheld for the GEV L-moment fit because the record is outside its support.";
    byId("model-caption").textContent = `Table 1. Estimated ${period}-year levels in °C at the ${results.reference_year} reference year. The level intervals and shift ranges are nominally ${nominalBootstrap}.`;
    byId("return-rows").innerHTML = entry.models.map(modelRow).join("");
    const sourceStep = results.source_step_sensitivity;
    const comparison = sourceStep?.periods.find((candidate) => candidate.period === period);
    const trend = entry.models.find((candidate) => candidate.id === "gev-trend");
    if (comparison) {
      const step = byId("source-step");
      step.hidden = false;
      step.textContent = `Allowing a location step at the ${sourceStep.step_year} source change moves the ${period}-year trend-fit shift from ${shift(trend.delta)} to ${shift(comparison.shift)}. This checks sensitivity to the station history.`;
    }
    renderCalibration(entry);
  }

  function renderStudy() {
    byId("simulation-narrative").textContent = `At a nominal ${nominalAlert} level, ${number(matched.attempted)} independent stationary Gumbel evaluations all withheld the hottest summer and measured the 50-year shift. The fixed reference banks had ${number(study.settings.reference_runs)} draws per rule. The arbitrary-summer reference deliberately mismatches the observed selection.`;
    byId("false-alert-table").innerHTML = `<table>
      <caption>Table 3. Simulated false-alert rates.</caption>
      <thead><tr><th scope="col">Reference</th><th scope="col">False alerts / evaluations</th><th scope="col">Rate</th><th scope="col">MC SE (pp)</th></tr></thead>
      <tbody>
        <tr><th scope="row">Reselect the hottest summer</th><td>${number(matched.rejects)} / ${number(matched.attempted)}</td><td id="matched-rate"></td><td>${(100 * matched.mcse).toFixed(2)}</td></tr>
        <tr><th scope="row">Withhold an arbitrary summer (mismatched)</th><td>${number(naive.rejects)} / ${number(naive.attempted)}</td><td id="naive-rate"></td><td>${(100 * naive.mcse).toFixed(2)}</td></tr>
      </tbody>
    </table>`;
    setNumber(byId("matched-rate"), matched.rate, pct(matched.rate, 2));
    setNumber(byId("naive-rate"), naive.rate, pct(naive.rate, 2));
    if (!study.power_gev_50?.length) return;

    byId("power-details").hidden = false;
    byId("power-explanation").textContent = `The first three rates use the known generating shape ξ = ${displayShape(study.settings.stress_shape)}. The last column uses the default shape grid for the 50-year deletion shift. The nominal level is ${nominalAlert}.`;
    const metrics = study.power_gev_50.map((entry) => `<tr data-shock="${entry.shock}">
      <th scope="row">${entry.shock.toFixed(1)} × scale</th>
      <td data-field="shift" data-value="${entry.D50}">${pct(entry.D50)}</td>
      <td data-field="maximum" data-value="${entry.max}">${pct(entry.max)}</td>
      <td data-field="gap" data-value="${entry.gap}">${pct(entry.gap)}</td>
      <td data-grid-alerts="${entry.grid_D50.rejects}" data-grid-trials="${entry.grid_D50.attempted}">${number(entry.grid_D50.rejects)} / ${number(entry.grid_D50.attempted)}</td>
    </tr>`).join("");
    byId("power-table").innerHTML = `<table id="wide-grid-study">
      <caption>Detection rates by shock size.</caption>
      <thead><tr><th scope="col">Shock size</th><th scope="col">Shift</th><th scope="col">Maximum</th><th scope="col">Gap</th><th scope="col">Shift, default grid</th></tr></thead>
      <tbody>${metrics}</tbody></table>`;
    const fourScale = study.power_gev_50.find((entry) => entry.shock === 4);
    if (fourScale?.D50_alerts) {
      const conflicts = fourScale.D50_support_conflicts;
      setNumber(byId("power-support"), conflicts, `At +4 scale units, ${number(conflicts)} of ${number(fourScale.D50_alerts)} known-shape shift alerts had a fitted support conflict (${pct(conflicts / fourScale.D50_alerts)}).`);
    }
    if (study.matched_examples?.length === 2) {
      const [one, two] = study.matched_examples;
      byId("similar-records").textContent = `Two simulated series had nearly the same standardized maximum (${one.standardized_maximum.toFixed(3)} and ${two.standardized_maximum.toFixed(3)}) and top-two gap (${one.standardized_top_two_gap.toFixed(3)} and ${two.standardized_top_two_gap.toFixed(3)}). The shift ranks gave p = ${tailPct(one.D50_known_shape_p)} and ${tailPct(two.D50_known_shape_p)}.`;
    }
  }

  function renderProfile() {
    const profile = results.stationary_shape_profile;
    if (!profile?.grid_shapes?.length || !profile.relative_log_likelihood) return;
    byId("profile-details").hidden = false;
    byId("profile-explanation").textContent = `Location and scale are fitted at each listed shape. Log likelihoods are relative to the stationary fit with freely fitted shape ξ = ${profile.MLE_shape.toFixed(3).replace("-", "−")}.`;
    const points = profile.grid_shapes.map((shape, index) => {
      const value = profile.relative_log_likelihood[index];
      const shown = Number.isFinite(value) ? value.toFixed(2).replace("-", "−") : "Unavailable";
      return `<tr data-shape="${shape}" data-log-likelihood="${value}"><th scope="row">${displayShape(shape)}</th><td>${shown}</td></tr>`;
    });
    byId("profile-table").innerHTML = `<table>
      <caption>Relative log likelihood by GEV shape.</caption>
      <thead><tr><th scope="col">Shape ξ</th><th scope="col">Relative log likelihood</th></tr></thead>
      <tbody>${points.join("")}</tbody></table>`;
  }

  byId("case-intro").textContent = `Kamloops recorded ${results.record.value.toFixed(1)} °C in ${results.record.year}, the hottest of ${results.complete_summers} complete summers from ${results.years.join(" to ")}.`;
  byId("plot-year").textContent = results.reference_year;
  byId("plot-coverage").textContent = nominalBootstrap;
  const archivedPeriods = results.periods.map(({ period }) => period);
  byId("scan-periods").textContent = new Intl.ListFormat("en-US").format(archivedPeriods.map(String));
  const flags = archivedPeriods.map((period) => `--period ${period}`).join(" ");
  byId("archive-cli").textContent = [
    "uv sync --locked",
    "uv run --locked record-leverage \\",
    "  validation/kamloops-summer-maxima.csv \\",
    "  " + flags + " \\",
    `  --seed ${results.reference_seed} --json`,
  ].join("\n");
  byId("data-notes").textContent = `CanHomT station ${results.climate_id}, ${results.station}. Each value is the largest homogenized daily maximum from a complete June–August block. Incomplete blocks were excluded for ${results.excluded_years.join(", ")}. For tied maxima, the earliest eligible date or year is used.`;
  renderStudy();
  renderProfile();

  const control = byId("return-period");
  control.replaceChildren(...results.periods.map((entry) =>
    new Option(`${entry.period} years`, String(entry.period), entry.period === 50, entry.period === 50)));
  control.addEventListener("change", () => render(Number(control.value)));
  render(Number(control.value));
})();
