import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, readFile, rm } from "node:fs/promises";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const pageUrl = new URL("../docs/index.html", import.meta.url).href;
const results = JSON.parse(await readFile(join(root, "validation", "case.json"), "utf8"));
const fields = ["before", "after", "delta"];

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
const work = join(root, ".work");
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

async function waitFor(check, message) {
  for (let i = 0; i < 100; i += 1) {
    if (spawnError) throw spawnError;
    if (chrome.exitCode !== null) throw Error(`Chrome exited with code ${chrome.exitCode}.`);
    const result = await check();
    if (result) return result;
    await delay(50);
  }
  throw Error(message);
}

try {
  const port = await waitFor(async () => {
    const path = join(profile, "DevToolsActivePort");
    if (!existsSync(path)) return null;
    return Number((await readFile(path, "utf8")).split("\n")[0]);
  }, "Timed out starting Chrome.");
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((response) => response.json());
  socket = new WebSocket(targets.find((target) => target.type === "page").webSocketDebuggerUrl);
  const pending = new Map();
  let id = 0;
  const pageErrors = [];
  socket.addEventListener("message", (event) => {
    const packet = JSON.parse(event.data);
    if (packet.method === "Runtime.exceptionThrown") {
      const { exception, text } = packet.params.exceptionDetails;
      pageErrors.push(exception?.description ?? text);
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
    const payload = await command("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    assert.equal(payload.exceptionDetails, undefined, payload.exceptionDetails?.exception?.description);
    return payload.result.value;
  }

  await command("Page.enable");
  await command("Runtime.enable");
  await command("Page.navigate", { url: pageUrl });
  await waitFor(() => evaluate((url) => location.href === url && document.readyState === "complete", pageUrl),
                "Timed out loading the case page.");
  assert(await evaluate(() => {
    const icon = document.querySelector('link[rel~="icon"][href]');
    if (!icon) return false;
    const image = new Image();
    image.src = icon.href;
    return image.decode().then(() => true, () => false);
  }), "The case page must link to a loadable favicon.");
  assert.equal(await evaluate(() => document.querySelector("#return-period").value), "50");
  const archive = await evaluate(() => {
    const command = document.querySelector("#archive-cli");
    return { command: command.textContent, guide: command.closest("pre").nextElementSibling.textContent };
  });
  assert.match(archive.command, /\s--json(?:\s|$)/, "The archived scan command must return JSON.");
  assert.match(archive.guide, /\bgev_bonferroni_p\b/, "The archived scan must identify the adjusted p-value field.");

  for (const width of [1200, 390]) {
    await command("Emulation.setDeviceMetricsOverride", {
      width, height: 900, deviceScaleFactor: 1, mobile: false,
    });

    for (const entry of results.periods) {
      await evaluate((period) => {
        const control = document.querySelector("#return-period");
        control.value = String(period);
        control.dispatchEvent(new Event("change", { bubbles: true }));
      }, entry.period);
      const figure = `record-leverage-${entry.period}${width === 390 ? "-narrow" : ""}.png`;
      await waitFor(() => evaluate((filename) => {
        const image = document.querySelector("#return-figure");
        return image.currentSrc.endsWith(`/${filename}`) && image.complete &&
          image.naturalWidth > 0 && image.getClientRects().length > 0;
      }, figure), `Could not load ${figure} at ${width}px.`);

      const state = await evaluate((names) => {
        const warning = document.querySelector("#fit-warning");
        return {
          chartLabel: document.querySelector("#return-figure").alt,
          tableCaption: document.querySelector("#model-caption").textContent,
          warning: warning.getClientRects().length > 0 && warning.innerText.trim(),
          shapeNotes: document.querySelector("#shape-notes").textContent,
          maxP: document.querySelector("#max-p").textContent,
          rows: Object.fromEntries([...document.querySelectorAll("#return-rows tr")].map((row) => [
            row.dataset.model,
            names.map((field) => parseFloat(row.querySelector(`[data-field="${field}"]`).textContent.replace("−", "-"))),
          ])),
        };
      }, fields);
      assert(state.chartLabel.includes(`${entry.period}-year`), "The chart label did not follow the selected period.");
      assert(state.tableCaption.includes(`${entry.period}-year`), "The table caption did not follow the selected period.");
      for (const model of entry.models) {
        assert.deepEqual(state.rows[model.id], fields.map((field) => Number(model[field].toFixed(3))),
                         `Unexpected ${entry.period}-year values for ${model.label}.`);
      }
      assert(Math.abs(parseFloat(state.maxP) / 100 - entry.calibration.gev_grid_max_p) <= 0.000050001,
             "The displayed grid maximum did not follow the selected period.");
      const gev = entry.models.find((model) => model.id === "gev-lmom");
      if (!gev.support_ok || !gev.withheld_support_ok) {
        assert(state.shapeNotes.includes("shift and ranks as descriptive"));
      }
      if (!gev.support_ok) {
        assert(state.warning, "The case figure must show a support warning.");
        assert(state.warning.includes(`${gev.endpoint_before.toFixed(2)} °C at every return period`));
        assert(state.warning.includes(`${results.record.value.toFixed(1)} °C record`));
        assert.doesNotMatch(state.warning, /\d+-year/);
      }
    }
  }

  const narrow = await evaluate(() => {
    const table = document.querySelector("#return-rows").closest(".table-scroll");
    table.scrollLeft = table.scrollWidth;
    document.querySelectorAll("main details").forEach((item) => { item.open = true; });
    return { pageWidth: document.documentElement.scrollWidth, tableScroll: table.scrollLeft };
  });
  assert(narrow.pageWidth <= 390, "The case page overflows horizontally at 390px.");
  assert(narrow.tableScroll > 0, "The return-level table must scroll within the narrow page.");
  assert.deepEqual(pageErrors, []);
  console.log("Browser checks passed for all periods at 1200 and 390 px, including values, warnings, and narrow table scrolling.");
} finally {
  socket?.close();
  chrome.kill();
  await exited;
  await rm(profile, { recursive: true, force: true });
}
