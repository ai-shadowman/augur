import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const APP_JS_PATH = path.resolve(__dirname, "..", "static", "app.js");
const INDEX_HTML_PATH = path.resolve(__dirname, "..", "static", "index.html");
const APP_JS_SOURCE = fs.readFileSync(APP_JS_PATH, "utf8");

const flush = () => new Promise((r) => setImmediate(r));

function makeEl(id = "", hidden = false) {
  const classes = new Set(hidden ? ["hidden"] : []);
  const listeners = new Map();
  let html = "";
  const el = {
    id,
    value: "",
    checked: false,
    disabled: false,
    inert: false,
    scrollWidth: 0,
    clientWidth: 0,
    scrollTop: 0,
    scrollHeight: 0,
    offsetWidth: 0,
    dataset: {},
    style: {},
    className: "",
    onclick: null,
    classList: {
      add: (...c) => c.forEach((x) => classes.add(x)),
      remove: (...c) => c.forEach((x) => classes.delete(x)),
      contains: (c) => classes.has(c),
      toggle: (c, f) =>
        f === undefined
          ? classes.has(c)
            ? (classes.delete(c), false)
            : (classes.add(c), true)
          : (f ? classes.add(c) : classes.delete(c), Boolean(f)),
    },
    focus() {},
    blur() {},
    setAttribute() {},
    removeAttribute() {},
    appendChild() {},
    remove() {},
    addEventListener(t, fn) {
      (listeners.get(t) || listeners.set(t, []).get(t)).push(fn);
    },
    dispatchEvent(e) {
      (listeners.get(e.type) || []).forEach((fn) => fn(e));
    },
    click() {
      el.onclick?.({ target: el });
      el.dispatchEvent({ type: "click", target: el, preventDefault() {}, stopPropagation() {} });
    },
    querySelector: () => null,
    querySelectorAll: () => [],
    get innerHTML() {
      return html;
    },
    set innerHTML(v) {
      html = String(v ?? "");
    },
    get textContent() {
      return html.replace(/<[^>]+>/g, "");
    },
    set textContent(v) {
      html = String(v ?? "");
    },
  };
  return el;
}

const HIDDEN_IDS = new Set([
  "thinking-bar",
  "delete-run-modal",
  "delete-repo-modal",
  "analyze-modal",
  "add-repo-modal",
  "rerun-modal",
  "pricing-modal",
  "pricing-error",
  "chat-slider-overlay",
  "ns-row",
  "tab-runs",
  "tab-analysis",
  "tab-pricing",
  "project-slug-group",
]);

async function createPricingApp(initialModels) {
  const els = new Map();
  const $ = (id) => els.get(id) || els.set(id, makeEl(id, HIDDEN_IDS.has(id))).get(id);
  $("pricing-category").value = "all";
  $("pricing-type").value = "chat";
  const shell = makeEl("cu-shell");
  let models = [...initialModels];
  const calls = [];

  const fetch = async (url, opts = {}) => {
    const method = opts.method || "GET";
    calls.push({ method, url, body: opts.body ? JSON.parse(opts.body) : null });
    if (url === "api/status") return mkResp({ ok: true, namespace: "demo" });
    if (url === "api/namespaces") return mkResp({ namespaces: ["demo"], current: "demo" });
    if (url === "api/indexes") return mkResp({ repos: [], indexes: [], queryable: [] });
    if (url === "api/v2/pipelines/runs") return mkResp({ runs: [] });
    if (url === "api/v2/model-pricing" && method === "GET") {
      return mkResp({
        defaults: { chat: { input_per_1m: 2.0, output_per_1m: 8.0 }, embedding: { input_per_1m: 0.2, output_per_1m: 0.0 } },
        models,
      });
    }
    if (url === "api/v2/model-pricing" && method === "POST") {
      const payload = JSON.parse(opts.body);
      const idx = models.findIndex((m) => m.model.toLowerCase() === payload.model.toLowerCase());
      if (idx >= 0) {
        const prev = models[idx];
        models[idx] = {
          ...prev,
          ...payload,
          source: prev.has_builtin ? "override" : "custom",
          builtin_input_per_1m: prev.has_builtin ? (prev.builtin_input_per_1m ?? prev.input_per_1m) : undefined,
          builtin_output_per_1m: prev.has_builtin ? (prev.builtin_output_per_1m ?? prev.output_per_1m) : undefined,
        };
      } else {
        models.unshift({
          ...payload,
          source: "custom",
          has_builtin: false,
        });
      }
      return mkResp({
        defaults: { chat: { input_per_1m: 2.0, output_per_1m: 8.0 }, embedding: { input_per_1m: 0.2, output_per_1m: 0.0 } },
        models,
      });
    }
    if (url.startsWith("api/v2/model-pricing?") && method === "DELETE") {
      const target = new URL(`http://localhost/${url}`).searchParams.get("model");
      const idx = models.findIndex((m) => m.model === target);
      if (idx >= 0) {
        if (models[idx].has_builtin) {
          models[idx] = {
            ...models[idx],
            input_per_1m: models[idx].builtin_input_per_1m ?? 2.5,
            output_per_1m: models[idx].builtin_output_per_1m ?? 10.0,
            source: "builtin",
          };
        } else {
          models.splice(idx, 1);
        }
      }
      return mkResp({
        defaults: { chat: { input_per_1m: 2.0, output_per_1m: 8.0 }, embedding: { input_per_1m: 0.2, output_per_1m: 0.0 } },
        models,
      });
    }
    throw new Error(`Unexpected fetch: ${method} ${url}`);
  };

  function mkResp(body, status = 200) {
    return {
      ok: status < 300,
      status,
      statusText: status < 300 ? "OK" : "Error",
      text: async () => JSON.stringify(body),
    };
  }

  const document = {
    cookie: "",
    hidden: false,
    title: "",
    body: makeEl("body"),
    getElementById: $,
    createElement: (t) => makeEl(t),
    addEventListener() {},
    querySelector: (s) => (s === ".cu-shell" ? shell : null),
    querySelectorAll: () => [],
  };

  const sandbox = {
    console, Date, Math, JSON, Map, Set, Array, Object, String, Number, Boolean, RegExp, Error, Promise,
    URL, URLSearchParams, encodeURIComponent, decodeURIComponent, parseInt, parseFloat, isNaN, isFinite,
    Event: class Event { constructor(type) { this.type = type; } },
    document, fetch,
    setInterval: () => 1,
    clearInterval() {},
    setTimeout: () => 1,
    clearTimeout() {},
    sessionStorage: { getItem: () => null, setItem() {} },
    localStorage: { getItem: () => null, setItem() {} },
  };
  sandbox.window = sandbox;
  sandbox.window.location = { protocol: "http:", href: "http://localhost:8080/", origin: "http://localhost:8080", replace() {} };
  sandbox.window.parent = sandbox;

  const ctx = vm.createContext(sandbox);
  vm.runInContext(APP_JS_SOURCE, ctx, { filename: APP_JS_PATH });
  await flush();
  await flush();

  const exported = vm.runInContext(
    "({ state, showTab, loadModelPricing, renderModelPricing, openPricingModal, saveModelPricing, removeOrResetModelPricing })",
    ctx,
  );
  return { ...exported, $, calls };
}

test("index.html includes Model Pricing nav tab, table, filters, and modal controls", () => {
  const html = fs.readFileSync(INDEX_HTML_PATH, "utf8");
  for (const requiredId of [
    'data-tab="pricing"',
    'id="tab-pricing"',
    'id="pricing-search"',
    'id="pricing-category"',
    'id="open-add-pricing"',
    'id="pricing-list"',
    'id="pricing-modal"',
    'id="pricing-model-id"',
    'id="pricing-provider"',
    'id="pricing-type"',
    'id="pricing-input"',
    'id="pricing-output"',
    'id="pricing-aliases"',
    'id="pricing-save"',
  ]) {
    assert.match(html, new RegExp(requiredId.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }
});

test("Model Pricing tab loads catalog, filters rows, adds custom models, overrides built-ins, and resets/deletes", async () => {
  const seedModels = [
    {
      model: "openai/gpt-oss-120b",
      provider: "OpenAI",
      category: "chat",
      input_per_1m: 0.15,
      output_per_1m: 0.6,
      aliases: ["gpt-oss-120b"],
      source: "builtin",
      has_builtin: true,
    },
    {
      model: "intfloat/e5-mistral-7b-instruct",
      provider: "Open-Weight Embedding",
      category: "embedding",
      input_per_1m: 0.1,
      output_per_1m: 0.0,
      aliases: ["e5-mistral-7b-instruct"],
      source: "builtin",
      has_builtin: true,
    },
  ];

  const app = await createPricingApp(seedModels);

  // Opening pricing tab lazily fetches /api/v2/model-pricing and renders both models
  app.showTab("pricing");
  await flush();
  await flush();
  assert.equal(app.$("tab-pricing").classList.contains("hidden"), false);
  assert.match(app.$("pricing-list").innerHTML, /openai\/gpt-oss-120b/);
  assert.match(app.$("pricing-list").innerHTML, /e5-mistral-7b-instruct/);

  // Filter by category = embedding
  app.$("pricing-category").value = "embedding";
  app.renderModelPricing();
  assert.doesNotMatch(app.$("pricing-list").innerHTML, /openai\/gpt-oss-120b/);
  assert.match(app.$("pricing-list").innerHTML, /e5-mistral-7b-instruct/);

  // Reset category filter and filter by search query
  app.$("pricing-category").value = "all";
  app.$("pricing-search").value = "gpt-oss";
  app.renderModelPricing();
  assert.match(app.$("pricing-list").innerHTML, /openai\/gpt-oss-120b/);
  assert.doesNotMatch(app.$("pricing-list").innerHTML, /e5-mistral-7b-instruct/);
  app.$("pricing-search").value = "";

  // Add a custom model via modal save
  app.openPricingModal();
  assert.equal(app.$("pricing-modal").classList.contains("hidden"), false);
  app.$("pricing-model-id").value = "RedHatAI/granite-custom-8b";
  app.$("pricing-provider").value = "IBM Granite";
  app.$("pricing-type").value = "chat";
  app.$("pricing-input").value = "0.08";
  app.$("pricing-output").value = "0.24";
  app.$("pricing-aliases").value = "granite-custom-8b, rhai-granite";
  await app.saveModelPricing();

  assert.equal(app.$("pricing-modal").classList.contains("hidden"), true);
  assert.match(app.$("pricing-list").innerHTML, /RedHatAI\/granite-custom-8b/);
  assert.match(app.$("pricing-list").innerHTML, /Custom/);

  // Override built-in openai/gpt-oss-120b
  app.openPricingModal(app.state.modelPricing.find((m) => m.model === "openai/gpt-oss-120b"));
  assert.equal(app.$("pricing-model-id").disabled, true);
  app.$("pricing-input").value = "0.25";
  app.$("pricing-output").value = "0.95";
  await app.saveModelPricing();
  assert.match(app.$("pricing-list").innerHTML, /Overridden/);

  // Reset overridden built-in model back to factory default
  await app.removeOrResetModelPricing("openai/gpt-oss-120b");
  const ossAfterReset = app.state.modelPricing.find((m) => m.model === "openai/gpt-oss-120b");
  assert.equal(ossAfterReset.source, "builtin");
  assert.equal(ossAfterReset.input_per_1m, 0.15);

  // Delete custom model
  await app.removeOrResetModelPricing("RedHatAI/granite-custom-8b");
  assert.equal(
    app.state.modelPricing.some((m) => m.model === "RedHatAI/granite-custom-8b"),
    false,
  );
});
