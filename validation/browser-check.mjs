import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { setTimeout as delay } from "node:timers/promises";
import { isDeepStrictEqual } from "node:util";

const root = fileURLToPath(new URL("../", import.meta.url));
const work = join(root, ".work");
const caseFile = join(root, "validation", "case.json");
const studyFile = join(root, "validation", "study_summary.json");
const results = JSON.parse(await readFile(caseFile, "utf8"));
const study = JSON.parse(await readFile(studyFile, "utf8"));
const fields = ["before", "after", "delta", "endpoint"];
const pageUrl = pathToFileURL(join(root, "docs", "index.html")).href;
const hero = await readFile(join(root, "docs", "record-leverage.svg"), "utf8");

function findChrome() {
  if (process.env.CHROME_BIN) return process.env.CHROME_BIN;
  const macPath = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  if (existsSync(macPath)) return macPath;
  for (const name of ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]) {
    const found = spawnSync("which", [name], { encoding: "utf8" });
    if (found.status === 0) return found.stdout.trim();
  }
  throw Error("Set CHROME_BIN to a Chrome or Chromium executable.");
}

const executable = findChrome();
await mkdir(work, { recursive: true });
const profile = await mkdtemp(join(work, "browser-"));
const chrome = spawn(executable, [
  "--headless=new", "--no-first-run", "--disable-background-networking",
  "--disable-component-update", "--disable-sync", "--remote-debugging-port=0",
  `--user-data-dir=${profile}`, "about:blank",
], { stdio: "ignore" });
let spawnError;
chrome.on("error", (error) => { spawnError = error; });
const exited = new Promise((resolve) => chrome.once("close", resolve));
let socket;

async function waitFor(callback) {
  for (let i = 0; i < 100; i += 1) {
    if (spawnError) throw spawnError;
    try {
      const result = await callback();
      if (result) return result;
    } catch {
      // The debugging endpoint is briefly unavailable during startup.
    }
    await delay(50);
  }
  throw Error("Timed out starting Chrome or loading the static page.");
}

try {
  const port = await waitFor(async () =>
    Number((await readFile(join(profile, "DevToolsActivePort"), "utf8")).split("\n")[0]));
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((response) => response.json());
  socket = new WebSocket(targets.find((target) => target.type === "page").webSocketDebuggerUrl);
  const pending = new Map();
  let id = 0;
  const pageErrors = [];
  socket.addEventListener("message", (event) => {
    const packet = JSON.parse(event.data);
    if (packet.method === "Runtime.exceptionThrown") {
      pageErrors.push(packet.params.exceptionDetails.exception?.description ??
                      packet.params.exceptionDetails.text);
    }
    const reply = pending.get(packet.id);
    if (reply) {
      pending.delete(packet.id);
      if (packet.error) reply.reject(Error(packet.error.message));
      else reply.resolve(packet.result);
    }
  });
  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
  });
  function command(method, params = {}) {
    return new Promise((resolve, reject) => {
      const next = ++id;
      pending.set(next, { resolve, reject });
      socket.send(JSON.stringify({ id: next, method, params }));
    });
  }
  async function evaluate(fn, ...args) {
    const expression = `(${fn})(...${JSON.stringify(args)})`;
    const payload = await command("Runtime.evaluate", { expression, returnByValue: true });
    assert.equal(payload.exceptionDetails, undefined, payload.exceptionDetails?.exception?.description);
    return payload.result.value;
  }
  async function metrics(width, height) {
    await command("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
  }

  await command("Page.enable");
  await command("Runtime.enable");
  await metrics(1440, 1080);
  await command("Page.navigate", { url: pageUrl });
  await waitFor(() => evaluate((url) => location.href === url && document.readyState === "complete", pageUrl));
  assert.equal(await evaluate(() => document.querySelector("#load-error").hidden), true, "Static data did not load");
  assert(isDeepStrictEqual(await evaluate(() => window.recordLeverage), results),
         "Generated case data do not match validation/case.json");
  assert(isDeepStrictEqual(await evaluate(() => window.recordLeverageStudy), study),
         "Generated study data do not match validation/study_summary.json");
  const brokenAnchors = await evaluate(() => [...document.querySelectorAll("a[href^='#']")]
    .map((link) => link.getAttribute("href").slice(1)).filter((anchor) => !document.getElementById(anchor)));
  assert.deepEqual(brokenAnchors, [], "Broken local anchor");
  if (results.stationary_shape_profile) {
    const points = await evaluate(() => [...document.querySelectorAll("#profile-table [data-shape]")]
      .map((point) => [Number(point.dataset.shape), JSON.parse(point.dataset.logLikelihood)]));
    const profile = results.stationary_shape_profile;
    assert.deepEqual(points, profile.grid_shapes.map((shape, index) =>
      [shape, profile.relative_log_likelihood[index]]));
  }

  const heroState = await evaluate((markup) => {
    const doc = new DOMParser().parseFromString(markup, "image/svg+xml");
    if (doc.querySelector("parsererror")) throw Error("README chart is invalid SVG");
    return {
      rows: [...doc.querySelectorAll("[data-model]")].map((row) => ({
        id: row.dataset.model,
        support: row.dataset.support === "true",
        ...Object.fromEntries([...row.querySelectorAll("[data-field]")]
          .map((field) => [field.dataset.field, Number(field.dataset.value)])),
      })),
      matched: Number(doc.querySelector("[data-study-field='matched']").dataset.value),
      arbitrary: Number(doc.querySelector("[data-study-field='arbitrary']").dataset.value),
    };
  }, hero);
  assert.deepEqual(heroState.rows, results.periods.find((entry) => entry.period === 50).models.map((model) => ({
    id: model.id, support: model.support_ok, before: model.before, after: model.after, delta: model.delta,
  })));
  assert.equal(heroState.matched, study.gumbel_50.matched.rate);
  assert.equal(heroState.arbitrary, study.gumbel_50.arbitrary_year_reference.rate);

  const defaultPeriod = await evaluate(() => Number(document.querySelector("#controls [aria-pressed='true']").dataset.period));
  assert.equal(defaultPeriod, 50);
  const comparisons = [];
  for (const entry of results.periods) {
    await evaluate((period) => {
      document.querySelector(`#controls [data-period="${period}"]`).click();
    }, entry.period);
    const state = await evaluate((fieldNames) => {
      const plot = document.querySelector("#return-rows");
      const box = plot.getBoundingClientRect();
      const rowState = (row) => Object.fromEntries(fieldNames.map((field) => {
        const label = row.querySelector(`[data-field="${field}"]`);
        return [field, label ? { raw: Number(label.dataset.value), text: label.textContent.trim() } : null];
      }));
      return {
        active: Number(document.querySelector("#controls [aria-pressed='true']").dataset.period),
        record: Number(document.querySelector("#record-label").dataset.value),
        min: Number(plot.dataset.lower),
        max: Number(plot.dataset.upper),
        rows: [...plot.querySelectorAll("[data-model]")].map((row) => ({
          id: row.dataset.model,
          support: row.dataset.support,
          track: rowState(row),
          markers: [...row.querySelectorAll("[data-marker]")].map((marker) => ({
            field: marker.dataset.marker,
            position: Number.parseFloat(marker.style.getPropertyValue("--pos")),
          })),
          interval: row.querySelector("[data-interval]")?.dataset.interval ?? null,
        })),
        points: [...document.querySelectorAll("#shape-table [data-shape]")].map((point) => ({
          shape: Number(point.dataset.shape),
          p: Number(point.dataset.p),
        })),
        maxP: Number(document.querySelector("#max-p").dataset.value),
        adjustedP: Number(document.querySelector("#adjusted-p").dataset.value),
        matched: Number(document.querySelector("#matched-rate").dataset.value),
        naive: Number(document.querySelector("#naive-rate").dataset.value),
        width: box.width,
      };
    }, fields);
    assert.equal(state.active, entry.period);
    assert.equal(state.record, results.record.value);
    assert(state.width > 0, "Main chart has no rendered width");
    assert.equal(state.rows.length, entry.models.length);
    for (const model of entry.models) {
      const row = state.rows.find((candidate) => candidate.id === model.id);
      assert(row, `Missing model row ${model.id}`);
      assert.equal(row.support, String(model.support_ok));
      assert.equal(row.markers.length, 2);
      for (const field of ["before", "after", "delta"]) {
        assert.equal(row.track[field].raw, model[field], `${model.id}: ${field} does not match package output`);
        const parsed = Number.parseFloat(row.track[field].text.replace("−", "-"));
        assert(Math.abs(parsed - model[field]) <= 0.000500001, `Bad displayed precision for ${model.id} ${field}`);
      }
      if (!model.support_ok && Number.isFinite(model.endpoint_before)) {
        assert.equal(row.track.endpoint.raw, model.endpoint_before);
      }
      assert.deepEqual(row.interval && row.interval.split(",").map(Number), model.interval);
      for (const marker of row.markers) {
        const theoreticalPosition = 100 * (model[marker.field] - state.min) / (state.max - state.min);
        assert(Math.abs(marker.position - theoreticalPosition) < 1e-8,
               `Wrong rendered marker position for ${model.id} ${marker.field}`);
      }
    }
    assert.deepEqual(state.points, entry.calibration.grid_shapes.map((shape, j) => ({
      shape,
      p: entry.calibration.gev_grid_p[j],
    })));
    assert.equal(state.maxP, entry.calibration.gev_grid_max_p);
    assert.equal(state.adjustedP, entry.calibration.gev_bonferroni_p);
    assert.equal(state.matched, study.gumbel_50.matched.rate);
    assert.equal(state.naive, study.gumbel_50.arbitrary_year_reference.rate);
    comparisons.push({ period: entry.period, model_rows: state.rows.length, shape_points: state.points.length });
  }

  const targetPeriod = results.periods[0].period;
  await evaluate((period) => document.querySelector(`#controls [data-period="${period}"]`).focus(), targetPeriod);
  assert.equal(await evaluate(() => Number(document.activeElement.dataset.period)), targetPeriod);
  const enterKey = { key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 };
  await command("Input.dispatchKeyEvent", { ...enterKey, type: "keyDown", text: "\r" });
  await command("Input.dispatchKeyEvent", { ...enterKey, type: "keyUp" });
  await waitFor(() => evaluate((period) => Number(document.querySelector("#controls [aria-pressed='true']").dataset.period) === period, targetPeriod));

  const widths = [1440, 768, 390, 320];
  for (const width of widths) {
    await metrics(width, 1080);
    const scrollWidth = await evaluate(() => document.documentElement.scrollWidth);
    assert(scrollWidth <= width, `Page overflow at viewport width ${width} (document width ${scrollWidth})`);
  }
  assert.deepEqual(pageErrors, []);

  const emitted = join(root, "validation", "browser-check.json");
  await writeFile(emitted, `${JSON.stringify({
    browser: "Headless Chromium",
    input: "validation/case.json and validation/study_summary.json",
    checks: [
      "Local data equal independently loaded package outputs",
      "Model values, support warnings, intervals, and plotted marker positions",
      "Shape-grid and adjusted p-values",
      "Study headline rates",
      "README chart data and local page anchors",
      "Keyboard activation and responsive width",
      "No page runtime errors",
    ],
    comparisons,
    viewport_widths: widths,
  }, null, 2)}\n`);
  console.log(`Browser comparison passed for ${comparisons.length} periods, ${comparisons.reduce((n, entry) => n + entry.model_rows, 0)} model rows and ${comparisons.reduce((n, entry) => n + entry.shape_points, 0)} shape points.`);
  console.log(`Keyboard activation and responsive widths: ${widths.join(", ")} px.`);
} finally {
  socket?.close();
  chrome.kill();
  await exited;
  await rm(profile, { recursive: true, force: true });
}
