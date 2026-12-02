import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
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

async function checkFigureFile(figure) {
  const bytes = await readFile(join(root, "docs", figure.src));
  assert.equal(bytes.subarray(0, 8).toString("hex"), "89504e470d0a1a0a", `Invalid PNG: ${figure.src}`);
  assert.equal(createHash("sha256").update(bytes).digest("hex"), figure.sha256,
               `PNG does not match the plotted-value manifest: ${figure.src}`);
}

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
  async function selectPeriod(period, source) {
    await evaluate((selected) => {
      const control = document.querySelector("#return-period");
      control.value = String(selected);
      control.dispatchEvent(new Event("change", { bubbles: true }));
    }, period);
    await waitFor(() => evaluate((file) => {
      const image = document.querySelector("#return-figure");
      return image.currentSrc.endsWith(`/${file}`) && image.complete && image.naturalWidth > 0;
    }, source));
  }

  await command("Page.enable");
  await command("Runtime.enable");
  await metrics(1440, 1080);
  await command("Page.navigate", { url: pageUrl });
  await waitFor(() => evaluate((url) => location.href === url && document.readyState === "complete", pageUrl));
  assert.deepEqual(await evaluate(() => ({
    white: getComputedStyle(document.body).backgroundColor,
    nativeControl: document.querySelector("#return-period")?.tagName ?? null,
    chart: document.querySelector("#return-figure")?.tagName ?? null,
  })), { white: "rgb(255, 255, 255)", nativeControl: "SELECT", chart: "IMG" },
  "The article must use its white template, a native period control, and a generated plot");
  const paragraphWidth = await evaluate(() => document.querySelector("#case-intro").getBoundingClientRect().width);
  assert(paragraphWidth >= 560 && paragraphWidth <= 800, "Prose column is outside the article width");
  assert(await evaluate(() => {
    const prose = document.querySelector("#case-intro").getBoundingClientRect();
    const chart = document.querySelector("#comparison").getBoundingClientRect();
    return Math.abs(prose.left - chart.left) < 1 && Math.abs(prose.right - chart.right) < 1;
  }), "The chart and article must share the same column");
  assert.deepEqual(await evaluate(() => [...document.querySelectorAll("main h2")].map((item) => item.id)),
                   ["method", "validation", "limitations", "reproduce", "references"]);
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

  const figures = JSON.parse(await readFile(join(root, "docs", "figure-points.json"), "utf8"));
  assert.equal(figures.readme.src, "record-leverage.png");
  assert.equal(figures.readme.reference_year, results.reference_year);
  assert.deepEqual(figures.readme.rows, figures["50"].rows);
  await checkFigureFile(figures.readme);
  assert.equal(figures.cover.src, "cover.png");
  assert.equal(figures.cover.matched, study.gumbel_50.matched.rate);
  assert.equal(figures.cover.arbitrary, study.gumbel_50.arbitrary_year_reference.rate);
  await checkFigureFile(figures.cover);

  const defaultPeriod = await evaluate(() => Number(document.querySelector("#return-period").value));
  assert.equal(defaultPeriod, 50);
  assert.equal(await evaluate(() => document.querySelector("#max-p").textContent),
               `${(100 * results.periods.find(({ period }) => period === 50).calibration.gev_grid_max_p).toFixed(2)}%`,
               "The displayed case rank must match README precision");
  assert(await evaluate(() => document.querySelector("#status-text").compareDocumentPosition(document.querySelector("#comparison")) === Node.DOCUMENT_POSITION_FOLLOWING),
         "The selected case result belongs before the figure");
  const rankNotes = await evaluate(() => document.querySelector("#shape-notes").textContent);
  assert(rankNotes.includes("+0.45") && rankNotes.includes("excludes the record"),
         "The grid maximum needs its controlling shape and the independent support warning");
  assert.equal(await evaluate(() => document.querySelector("#simulation-intro")), null,
               "The simulation results belong with the simulation evidence");
  assert(await evaluate(() => document.querySelector("#wide-grid-study")?.textContent.includes("0 / 6,000")),
         "The comparison must show default-grid misses beside the known-shape result");
  assert.deepEqual(await evaluate(() => [...document.querySelectorAll("#wide-grid-study [data-shock]")]
    .map((row) => [Number(row.dataset.shock), Number(row.lastElementChild.dataset.gridAlerts), Number(row.lastElementChild.dataset.gridTrials)])),
  study.power_gev_50.map(({ shock, grid_D50 }) => [shock, grid_D50.rejects, grid_D50.attempted]));
  const fourScale = study.power_gev_50.find(({ shock }) => shock === 4);
  assert.deepEqual(await evaluate(() => {
    const note = document.querySelector("#power-support");
    return [Number(note.dataset.value), note.textContent.includes("5,263"), note.textContent.includes("29.9%")];
  }), [fourScale.D50_support_conflicts, true, true]);
  assert.equal(await evaluate(() => Number(document.querySelector("#plot-year").textContent)), results.reference_year);
  const replay = await evaluate(() => document.querySelector("#archive-cli")?.textContent ?? "");
  for (const { period } of results.periods) assert(replay.includes(`--period ${period}`));
  assert(replay.includes(`--seed ${results.reference_seed}`));
  assert(await evaluate(() => document.querySelector("#return-caption").textContent.includes("nominal")),
         "The figure caption must identify nominal interval coverage");
  const controlGap = await evaluate(() => {
    const top = document.querySelector("#return-figure").getBoundingClientRect().top;
    return top - document.querySelector(".case-figure .controls").getBoundingClientRect().bottom;
  });
  assert(controlGap >= 0 && controlGap <= 10, "The native period control must sit directly above the chart");
  assert.deepEqual(await evaluate(() => [...document.querySelector("#return-period").options].map((option) => Number(option.value))),
                   results.periods.map((entry) => entry.period));
  assert((await evaluate(() => document.querySelector("#case-intro").textContent)).includes(`${results.record.value.toFixed(1)} °C`));
  const warning = await evaluate(() => {
    const element = document.querySelector("#fit-warning");
    return element && !element.hidden && element.textContent;
  });
  assert(warning, "The support conflict must be readable as text alongside the chart");
  assert.equal(await evaluate(() => document.querySelectorAll("#period-value").length), 0,
    "The period selector already displays the selected period");
  const comparisons = [];
  for (const entry of results.periods) {
    const plotted = figures[String(entry.period)];
    const narrow = figures[`${entry.period}-narrow`];
    await checkFigureFile(plotted);
    await checkFigureFile(narrow);
    assert.deepEqual(narrow.rows, plotted.rows);
    assert.deepEqual(plotted.rows, entry.models.map(({ id, before, after, delta, interval, endpoint_before, support_ok }) => ({
      id, before, after, delta, interval, endpoint_before, support_ok,
    })), `Plotted marker positions and intervals differ from the package for period ${entry.period}`);
    await selectPeriod(entry.period, plotted.src);
    const state = await evaluate((fieldNames) => {
      const image = document.querySelector("#return-figure");
      const box = image.getBoundingClientRect();
      const rowState = (row) => Object.fromEntries(fieldNames.map((field) => {
        const label = row.querySelector(`[data-field="${field}"]`);
        return [field, label ? { raw: Number(label.dataset.value), text: label.textContent.trim() } : null];
      }));
      return {
        active: Number(document.querySelector("#return-period").value),
        displayedPeriod: document.querySelector("#return-period").selectedOptions[0].textContent,
        readout: document.querySelector("#status-text").textContent,
        warning: document.querySelector("#fit-warning").textContent,
        stationSensitivity: document.querySelector("#source-step").textContent,
        image: image.getAttribute("src"),
        rows: [...document.querySelectorAll("#return-rows [data-model]")].map((row) => ({
          id: row.dataset.model,
          support: row.dataset.support,
          track: rowState(row),
          interval: row.querySelector("[data-interval]")?.dataset.interval ?? null,
          intervalText: row.querySelector("[data-interval]")?.textContent ?? null,
          paired: row.querySelector("[data-paired]")?.dataset.paired ?? null,
          pairedText: row.querySelector("[data-paired]")?.textContent ?? null,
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
    assert.equal(state.displayedPeriod, `${entry.period} years`);
    assert(state.readout.includes(`${entry.period}-year`), "The text readout did not follow the selected period");
    const unsupported = entry.models.find((model) => model.id === "gev-lmom" && !model.support_ok);
    if (unsupported) {
      assert(state.readout.includes(`${unsupported.endpoint_before.toFixed(2)} °C`));
      assert(state.readout.includes(`${results.record.value.toFixed(1)} °C`));
      assert(state.warning.includes("outside its support"));
    }
    const sensitivity = results.source_step_sensitivity;
    const withStep = sensitivity.periods.find(({ period }) => period === entry.period);
    assert(state.stationSensitivity.includes(String(sensitivity.step_year)));
    assert(state.stationSensitivity.includes(`${withStep.shift.toFixed(3)} °C`));
    assert.equal(state.image, plotted.src);
    assert(state.width > 0, "Main chart has no rendered width");
    assert.equal(state.rows.length, entry.models.length);
    for (const model of entry.models) {
      const row = state.rows.find((candidate) => candidate.id === model.id);
      assert(row, `Missing model row ${model.id}`);
      assert.equal(row.support, String(model.support_ok));
      for (const field of ["before", "after", "delta"]) {
        assert.equal(row.track[field].raw, model[field], `${model.id}: ${field} does not match package output`);
        const parsed = Number.parseFloat(row.track[field].text.replace("−", "-"));
        assert(Math.abs(parsed - model[field]) <= 0.000500001, `Bad displayed precision for ${model.id} ${field}`);
      }
      if (!model.support_ok && Number.isFinite(model.endpoint_before)) {
        assert.equal(row.track.endpoint.raw, model.endpoint_before);
      }
      assert.deepEqual(row.interval && row.interval.split(",").map(Number), model.interval);
      assert.equal(row.intervalText, model.interval && `[${model.interval.map((x) => x.toFixed(1)).join(", ")}]`);
      assert.deepEqual(row.paired && row.paired.split(",").map(Number), model.paired_shift_interval);
      assert.equal(row.pairedText, model.paired_shift_interval && `[${model.paired_shift_interval.map((x) => x.toFixed(1)).join(", ")}]`);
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

  await evaluate(() => document.querySelector("#return-period").focus());
  assert.equal(await evaluate(() => document.activeElement.id), "return-period");
  const targetPeriod = results.periods[0].period;
  const digit = String(targetPeriod)[0];
  const periodKey = { key: digit, code: `Digit${digit}`, windowsVirtualKeyCode: digit.charCodeAt(0) };
  await command("Input.dispatchKeyEvent", { ...periodKey, type: "keyDown", text: digit, unmodifiedText: digit });
  await command("Input.dispatchKeyEvent", { ...periodKey, type: "keyUp" });
  await waitFor(() => evaluate((period) => document.querySelector("#status-text").textContent.includes(`${period}-year`), targetPeriod));

  const widths = [1440, 768, 390, 320];
  for (const width of widths) {
    await metrics(width, 1080);
    const scrollWidth = await evaluate(() => document.documentElement.scrollWidth);
    assert(scrollWidth <= width, `Page overflow at viewport width ${width} (document width ${scrollWidth})`);
    const warningSize = await evaluate(() => parseFloat(getComputedStyle(document.querySelector("#fit-warning")).fontSize));
    assert(warningSize >= 14, `The support warning is too small at ${width}px`);
    const captionFits = await evaluate(() => {
      const caption = document.querySelector("#model-caption").getBoundingClientRect();
      const prose = document.querySelector("#case-intro").getBoundingClientRect();
      return caption.width <= prose.width;
    });
    assert(captionFits, `The interval table caption must stay readable without scrolling at ${width}px`);
    if (width === 390) {
      const replayFits = await evaluate(() => {
        const block = document.querySelector("#archive-cli").parentElement;
        return block.scrollWidth <= block.clientWidth;
      });
      assert(replayFits, "The full archive command should be visible at 390px");
    }
    const expandedWidth = await evaluate(() => {
      const disclosures = [...document.querySelectorAll("main details")];
      disclosures.forEach((item) => { item.open = true; });
      const width = document.documentElement.scrollWidth;
      disclosures.forEach((item) => { item.open = false; });
      return width;
    });
    assert(expandedWidth <= width,
           `Expanded validation overflows at viewport width ${width} (document width ${expandedWidth})`);
  }
  await metrics(390, 1080);
  for (const entry of results.periods) {
    await selectPeriod(entry.period, figures[`${entry.period}-narrow`].src);
    assert.equal(await evaluate(() => document.querySelector("#return-figure").naturalWidth), 700);
  }
  assert.deepEqual(pageErrors, []);

  const emitted = join(root, "validation", "browser-check.json");
  await writeFile(emitted, `${JSON.stringify({
    browser: "Headless Chromium",
    input: "validation/case.json and validation/study_summary.json",
    checks: [
      "Local data equal independently loaded package outputs",
      "Model values, support warnings, paired shift ranges, rounded intervals, and plotted marker positions",
      "Station-source sensitivity at each selected period",
      "Shape-grid ranks and controlling shape, default-grid shock counts and fitted support conflicts",
      "Archive replay flags match the period scan and fixed seed, and caption identifies nominal coverage",
      "Lead result precedes the figure, with chart and prose aligned",
      "Study headline rates",
      "README chart data and local page anchors",
      "Adjacent period selector, keyboard activation and separate narrow plots",
      "Interval table caption fits the prose column at all viewports",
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
