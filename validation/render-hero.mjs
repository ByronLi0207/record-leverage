import { readFile, writeFile } from "node:fs/promises";

const input = new URL("./case.json", import.meta.url);
const output = new URL("../docs/record-leverage.svg", import.meta.url);
const data = JSON.parse(await readFile(input, "utf8"));
const chosen = data.periods.find((item) => item.period === 50);
const study = JSON.parse(await readFile(new URL("./study_summary.json", import.meta.url), "utf8"));
const escape = (value) => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;");

const colors = {
  paper: "#f2eee4", card: "#fffdf7", ink: "#272a1e", muted: "#5b594d",
  rule: "#d7d3c3", grid: "#e9e6da", green: "#1c4b39", pale: "#b7c6af", rust: "#9a3023",
};

const bounds = chosen.models.flatMap((item) => [item.after, item.before, ...(item.interval ?? [])]);
bounds.push(data.record.value);
const minimum = Math.min(...bounds);
const maximum = Math.max(...bounds);
const rawStep = Math.max(1, (maximum - minimum) / 5);
const magnitude = 10 ** Math.floor(Math.log10(rawStep));
const step = [1, 2, 2.5, 5, 10].map((unit) => unit * magnitude).find((item) => item >= rawStep);
const domain = [Math.floor((minimum - .25) / step) * step, Math.ceil((maximum + .25) / step) * step];
const plot = { left: 317, width: 615, top: 248, rowHeight: 50 };
const bottom = plot.top + chosen.models.length * plot.rowHeight;
const footerY = bottom + 75;
const height = footerY + 32;
const x = (value) => (plot.left + plot.width * (value - domain[0]) / (domain[1] - domain[0])).toFixed(3);
const n = (value) => value.toFixed(3).replace("-", "−");
const signed = (value) => (value < 0 ? "−" : "+") + n(Math.abs(value));
const percent = (value) => (100 * value).toFixed(1) + "%";
const ticks = Array.from({ length: 1 + Math.round((domain[1] - domain[0]) / step) },
  (_, index) => Math.round((domain[0] + index * step) * 1e6) / 1e6);
const gumbel = chosen.models.find((model) => model.id === "gumbel-lmom");
const gev = chosen.models.find((model) => model.id === "gev-lmom");
const record = escape(`${data.record.year} record · ${data.record.value.toFixed(1)}°C`);
const matched = percent(study.gumbel_50.matched.rate);
const arbitrary = percent(study.gumbel_50.arbitrary_year_reference.rate);
const rows = chosen.models.map((model, index) => {
  const y = plot.top + (index + .5) * plot.rowHeight;
  const lineColor = model.support_ok ? colors.green : colors.rust;
  const name = escape(model.label);
  const endpoint = Number.isFinite(model.endpoint_before)
    ? ` · endpoint ${model.endpoint_before.toFixed(2)}°C` : "";
  const warning = model.support_ok ? "" : `<text x="64" y="${y + 16}" class="small" fill="${colors.rust}">Record outside support${endpoint}</text>`;
  const interval = model.interval
    ? `<line data-interval="${model.interval.join(",")}" x1="${x(model.interval[0])}" x2="${x(model.interval[1])}" y1="${y}" y2="${y}" stroke="${colors.pale}" stroke-width="12" stroke-linecap="round"/>` : "";
  return `<g data-model="${escape(model.id)}" data-support="${model.support_ok}">
    <line x1="64" x2="1136" y1="${y + 25}" y2="${y + 25}" stroke="${colors.grid}"/>
    <text x="64" y="${y + (warning ? -4 : 6)}" class="row-name">${name}</text>
    ${warning}
    ${interval}
    <line x1="${x(model.after)}" x2="${x(model.before)}" y1="${y}" y2="${y}" stroke="${lineColor}" stroke-width="3" stroke-linecap="round"/>
    <circle data-field="after" data-value="${model.after}" cx="${x(model.after)}" cy="${y}" r="6" fill="${colors.card}" stroke="${lineColor}" stroke-width="2.5"/>
    <circle data-field="before" data-value="${model.before}" cx="${x(model.before)}" cy="${y}" r="6" fill="${lineColor}" stroke="${lineColor}" stroke-width="2.5"/>
    <text data-field="delta" data-value="${model.delta}" x="1136" y="${y + 6}" class="row-value" text-anchor="end" fill="${lineColor}">${signed(model.delta)}°C</text>
    <text x="1032" y="${y + 5}" class="levels" text-anchor="end">${n(model.before)} / ${n(model.after)}</text>
  </g>`;
}).join("\n");

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="${height}" viewBox="0 0 1200 ${height}" role="img" aria-labelledby="title description">
  <title id="title">Record Leverage — a heat-record deletion replay</title>
  <desc id="description">The ${chosen.period}-year levels with and without the ${data.record.year} record. The Gumbel and GEV L-moment shifts are ${signed(gumbel.delta)} and ${signed(gev.delta)} degrees Celsius. The GEV L-moment fit excludes the measured record from its support.</desc>
  <style>
    text { font-family: system-ui, -apple-system, sans-serif; }
    .serif { font-family: Georgia, "Times New Roman", serif; font-weight: normal; }
    .row-name, .row-value { font-size: 18px; font-weight: 680; }
    .levels, .small { font-size: 13px; font-variant-numeric: tabular-nums; }
    .header { font-size: 14px; font-weight: 680; }
    .levels, .header, .axis { fill: ${colors.muted}; }
    .axis { font-size: 13px; }
  </style>
  <rect width="1200" height="${height}" rx="19" fill="${colors.paper}"/>
  <text x="37" y="41" font-size="16" font-weight="700" fill="${colors.green}">${escape(data.station)}, British Columbia · ${data.complete_summers} complete summers</text>
  <text x="37" y="106" class="serif" font-size="59" letter-spacing="-2.6" fill="${colors.ink}">How much does one</text>
  <text x="37" y="161" class="serif" font-size="59" letter-spacing="-2.6" fill="${colors.ink}"><tspan font-style="italic" fill="${colors.green}">heat record</tspan> move the tail?</text>
  <rect x="814" y="35" width="349" height="126" rx="13" fill="#e5eade" stroke="#ccd5c6"/>
  <text x="834" y="61" font-size="14" font-weight="700" fill="${colors.green}">SIMULATED FALSE ALERTS</text>
  <text x="834" y="100" class="serif" font-size="36" fill="${colors.green}" data-study-field="matched" data-value="${study.gumbel_50.matched.rate}">${matched}</text>
  <text x="980" y="100" class="serif" font-size="36" fill="${colors.rust}" data-study-field="arbitrary" data-value="${study.gumbel_50.arbitrary_year_reference.rate}">${arbitrary}</text>
  <text x="834" y="126" class="small" fill="${colors.muted}">Reselect hottest</text>
  <text x="980" y="126" class="small" fill="${colors.muted}">Arbitrary summer</text>
  <text x="834" y="147" class="small" fill="${colors.muted}">Stationary Gumbel · same nominal level</text>
  <rect x="37" y="188" width="1126" height="${bottom - 127}" rx="13" fill="${colors.card}" stroke="${colors.rule}"/>
  <text x="64" y="222" font-size="22" class="serif" fill="${colors.ink}">${chosen.period}-year summer heat level</text>
  <text x="362" y="222" class="small" fill="${colors.muted}">Common reference: ${data.reference_year}</text>
  <circle cx="597" cy="218" r="5" fill="${colors.green}"/>
  <text x="608" y="222" class="small" fill="${colors.muted}">All summers</text>
  <circle cx="699" cy="218" r="5" fill="${colors.card}" stroke="${colors.green}" stroke-width="2"/>
  <text x="710" y="222" class="small" fill="${colors.muted}">Withheld</text>
  <line x1="790" x2="790" y1="212" y2="224" stroke="${colors.rust}" stroke-width="2" stroke-dasharray="3 2"/>
  <text x="799" y="222" class="small" fill="${colors.rust}" data-value="${data.record.value}">${record}</text>
  <text x="1032" y="240" class="header" text-anchor="end">All / withheld · °C</text>
  <text x="1136" y="240" class="header" text-anchor="end">Shift</text>
  ${ticks.map((value) => `<line x1="${x(value)}" x2="${x(value)}" y1="${plot.top}" y2="${bottom}" stroke="${colors.grid}"/>`).join("")}
  <line x1="${x(data.record.value)}" x2="${x(data.record.value)}" y1="${plot.top}" y2="${bottom}" stroke="${colors.rust}" stroke-width="2" stroke-dasharray="5 5"/>
  ${rows}
  ${ticks.map((value) => `<text x="${x(value)}" y="${bottom + 22}" text-anchor="middle" class="axis">${value}°C</text>`).join("")}
  <line x1="63" x2="78" y1="${bottom + 44}" y2="${bottom + 44}" stroke="${colors.pale}" stroke-width="8" stroke-linecap="round"/>
  <text x="89" y="${bottom + 49}" class="small" fill="${colors.muted}">Full-fit bootstrap intervals where shown. Shifts are computed before rounding.</text>
  <text x="37" y="${footerY}" class="small" fill="${colors.muted}">Source: Environment and Climate Change Canada · CanHomT V3.1</text>
</svg>
`;

await writeFile(output, svg.replace(/[ \t]+$/gm, ""));
console.log("Generated docs/record-leverage.svg from the validated case and study outputs.");
