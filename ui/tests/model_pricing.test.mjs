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

const flush = () => new Promise((resolve) => setImmediate(resolve));

function createMockElement(id = "", hidden = false) {
  const classes = new Set(hidden ? ["hidden"] : []);
  const listeners = new Map();
  let htmlContent = "";
  const element = {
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
      add: (...classNames) => classNames.forEach((className) => classes.add(className)),
      remove: (...classNames) => classNames.forEach((className) => classes.delete(className)),
      contains: (className) => classes.has(className),
      toggle: (className, force) =>
        force === undefined
          ? classes.has(className)
            ? (classes.delete(className), false)
            : (classes.add(className), true)
          : (force ? classes.add(className) : classes.delete(className), Boolean(force)),
    },
    focus() {},
    blur() {},
    setAttribute() {},
    removeAttribute() {},
    appendChild() {},
    remove() {},
    addEventListener(eventType, listener) {
      (listeners.get(eventType) || listeners.set(eventType, []).get(eventType)).push(listener);
    },
    dispatchEvent(event) {
      (listeners.get(event.type) || []).forEach((listener) => listener(event));
    },
    click() {
      element.onclick?.({ target: element });
      element.dispatchEvent({ type: "click", target: element, preventDefault() {}, stopPropagation() {} });
    },
    querySelector: () => null,
    querySelectorAll: () => [],
    get innerHTML() {
      return htmlContent;
    },
    set innerHTML(newValue) {
      htmlContent = String(newValue ?? "");
    },
    get textContent() {
      return htmlContent.replace(/<[^>]+>/g, "");
    },
    set textContent(newValue) {
      htmlContent = String(newValue ?? "");
    },
  };
  return element;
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
  const elementsById = new Map();
  const $ = (id) => elementsById.get(id) || elementsById.set(id, createMockElement(id, HIDDEN_IDS.has(id))).get(id);
  $("pricing-category").value = "all";
  $("pricing-type").value = "chat";
  const shell = createMockElement("cu-shell");
  let models = [...initialModels];
  const calls = [];

  const fetch = async (url, options = {}) => {
    const method = options.method || "GET";
    calls.push({ method, url, body: options.body ? JSON.parse(options.body) : null });
    if (url === "api/status") return buildMockResponse({ ok: true, namespace: "demo" });
    if (url === "api/namespaces") return buildMockResponse({ namespaces: ["demo"], current: "demo" });
    if (url === "api/indexes") return buildMockResponse({ repos: [], indexes: [], queryable: [] });
    if (url === "api/v2/pipelines/runs") return buildMockResponse({ runs: [] });
    if (url === "api/v2/model-pricing" && method === "GET") {
      return buildMockResponse({
        defaults: { chat: { input_per_1m: 2.0, output_per_1m: 8.0 }, embedding: { input_per_1m: 0.2, output_per_1m: 0.0 } },
        models,
      });
    }
    if (url === "api/v2/model-pricing" && method === "POST") {
      const payload = JSON.parse(options.body);
      const existingIndex = models.findIndex((modelEntry) => modelEntry.model.toLowerCase() === payload.model.toLowerCase());
      if (existingIndex >= 0) {
        const previousEntry = models[existingIndex];
        models[existingIndex] = {
          ...previousEntry,
          ...payload,
          source: previousEntry.has_builtin ? "override" : "custom",
          builtin_input_per_1m: previousEntry.has_builtin ? (previousEntry.builtin_input_per_1m ?? previousEntry.input_per_1m) : undefined,
          builtin_output_per_1m: previousEntry.has_builtin ? (previousEntry.builtin_output_per_1m ?? previousEntry.output_per_1m) : undefined,
        };
      } else {
        models.unshift({
          ...payload,
          source: "custom",
          has_builtin: false,
        });
      }
      return buildMockResponse({
        defaults: { chat: { input_per_1m: 2.0, output_per_1m: 8.0 }, embedding: { input_per_1m: 0.2, output_per_1m: 0.0 } },
        models,
      });
    }
    if (url.startsWith("api/v2/model-pricing?") && method === "DELETE") {
      const targetModel = new URL(`http://localhost/${url}`).searchParams.get("model");
      const existingIndex = models.findIndex((modelEntry) => modelEntry.model === targetModel);
      if (existingIndex >= 0) {
        if (models[existingIndex].has_builtin) {
          models[existingIndex] = {
            ...models[existingIndex],
            input_per_1m: models[existingIndex].builtin_input_per_1m ?? 2.5,
            output_per_1m: models[existingIndex].builtin_output_per_1m ?? 10.0,
            source: "builtin",
          };
        } else {
          models.splice(existingIndex, 1);
        }
      }
      return buildMockResponse({
        defaults: { chat: { input_per_1m: 2.0, output_per_1m: 8.0 }, embedding: { input_per_1m: 0.2, output_per_1m: 0.0 } },
        models,
      });
    }
    throw new Error(`Unexpected fetch: ${method} ${url}`);
  };

  function buildMockResponse(body, status = 200) {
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
    body: createMockElement("body"),
    getElementById: $,
    createElement: (tagName) => createMockElement(tagName),
    addEventListener() {},
    querySelector: (selector) => (selector === ".cu-shell" ? shell : null),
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

  const vmContext = vm.createContext(sandbox);
  vm.runInContext(APP_JS_SOURCE, vmContext, { filename: APP_JS_PATH });
  await flush();
  await flush();

  const exported = vm.runInContext(
    "({ state, showTab, loadModelPricing, renderModelPricing, openPricingModal, saveModelPricing, removeOrResetModelPricing })",
    vmContext,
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
    {
      model: "env/locked-model",
      provider: "Env",
      category: "chat",
      input_per_1m: 0.125,
      output_per_1m: 0.0025,
      aliases: [],
      source: "env",
      has_builtin: false,
    },
  ];

  const app = await createPricingApp(seedModels);

  // Opening pricing tab lazily fetches /api/v2/model-pricing and renders models with 2-to-4 decimal formatting
  app.showTab("pricing");
  await flush();
  await flush();
  assert.equal(app.$("tab-pricing").classList.contains("hidden"), false);
  assert.match(app.$("pricing-list").innerHTML, /openai\/gpt-oss-120b/);
  assert.match(app.$("pricing-list").innerHTML, /\$0\.60</);
  assert.match(app.$("pricing-list").innerHTML, /\$0\.10</);
  assert.match(app.$("pricing-list").innerHTML, /\$0\.125</);
  assert.match(app.$("pricing-list").innerHTML, /\$0\.0025</);
  assert.match(app.$("pricing-defaults-note").textContent, /\$0\.20 input per 1M/);
  assert.match(
    app.$("pricing-list").innerHTML,
    /<button[^>]*class="cu-pricing-edit"[^>]*data-model="env\/locked-model"[^>]*disabled/,
  );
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
  app.openPricingModal(app.state.modelPricing.find((modelEntry) => modelEntry.model === "openai/gpt-oss-120b"));
  assert.equal(app.$("pricing-model-id").disabled, true);
  app.$("pricing-input").value = "0.25";
  app.$("pricing-output").value = "0.95";
  await app.saveModelPricing();
  assert.match(app.$("pricing-list").innerHTML, /Overridden/);

  // Reset overridden built-in model back to factory default
  await app.removeOrResetModelPricing("openai/gpt-oss-120b");
  const modelAfterReset = app.state.modelPricing.find((modelEntry) => modelEntry.model === "openai/gpt-oss-120b");
  assert.equal(modelAfterReset.source, "builtin");
  assert.equal(modelAfterReset.input_per_1m, 0.15);

  // Delete custom model
  await app.removeOrResetModelPricing("RedHatAI/granite-custom-8b");
  assert.equal(
    app.state.modelPricing.some((modelEntry) => modelEntry.model === "RedHatAI/granite-custom-8b"),
    false,
  );
});
