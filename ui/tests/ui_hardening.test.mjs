import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const APP_JS_PATH = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "static", "app.js");
const APP_JS_SOURCE = fs.readFileSync(APP_JS_PATH, "utf8");
const flush = () => new Promise((r) => setImmediate(r));

function makeEl(id = "", hidden = false) {
  const classes = new Set(hidden ? ["hidden"] : []);
  const attrs = new Map();
  const listeners = new Map();
  let html = "";
  const el = {
    id, value: "", checked: false, disabled: false, inert: false,
    scrollWidth: 0, clientWidth: 0, scrollTop: 0, scrollHeight: 0, offsetWidth: 0,
    dataset: {}, style: {}, className: "", onclick: null,
    classList: {
      add: (...c) => c.forEach((x) => classes.add(x)),
      remove: (...c) => c.forEach((x) => classes.delete(x)),
      contains: (c) => classes.has(c),
      toggle: (c, f) => (f === undefined ? (classes.has(c) ? (classes.delete(c), false) : (classes.add(c), true)) : (f ? classes.add(c) : classes.delete(c), Boolean(f))),
    },
    focus() {}, blur() {},
    setAttribute(k, v) { attrs.set(k, String(v)); },
    getAttribute(k) { return attrs.get(k); },
    removeAttribute(k) { attrs.delete(k); },
    appendChild() {}, remove() {},
    addEventListener(t, fn) { (listeners.get(t) || listeners.set(t, []).get(t)).push(fn); },
    dispatchEvent(e) { (listeners.get(e.type) || []).forEach((fn) => fn(e)); },
    querySelector: () => null,
    querySelectorAll: () => [],
    get innerHTML() { return html; },
    set innerHTML(v) { html = String(v ?? ""); },
    get textContent() { return html.replace(/<[^>]+>/g, ""); },
    set textContent(v) { html = String(v ?? ""); },
  };
  return el;
}

const HIDDEN_IDS = new Set([
  "thinking-bar", "delete-run-modal", "delete-repo-modal", "delete-pricing-modal",
  "analyze-modal", "add-repo-modal", "rerun-modal", "pricing-modal",
  "chat-slider-overlay", "ns-row", "tab-runs", "tab-analysis", "tab-pricing",
  "project-slug-group", "run-export-menu", "report-toc", "slider-chat-empty-note",
]);

async function createApp(overrides = {}) {
  const els = new Map();
  const $ = (id) => els.get(id) || els.set(id, makeEl(id, HIDDEN_IDS.has(id))).get(id);
  const shell = makeEl("cu-shell");
  const intervals = new Map();
  let nextId = 1;

  const queryable = overrides.queryable || [
    { key: "repo-a", label: "repo-a", git_repo: "https://github.com/org/repo-a", git_branch: "main" },
    { key: "repo-b", label: "repo-b", git_repo: "https://github.com/org/repo-b", git_branch: "main" },
  ];

  const fetch = async (url, opts = {}) => {
    if (overrides.custom) {
      const custom = await overrides.custom(url, opts);
      if (custom) {
        const ok = custom.ok ?? ((custom.status ?? 200) < 300);
        const text = custom.text ?? JSON.stringify(custom.body ?? {});
        return { ok, status: custom.status ?? (ok ? 200 : 500), statusText: ok ? "OK" : "Error", text: async () => text };
      }
    }
    let body = {};
    if (url === "api/status") body = { ok: true, namespace: "demo" };
    else if (url === "api/namespaces") body = { namespaces: ["demo"], current: "demo" };
    else if (url === "api/indexes") body = { repos: [], indexes: [], queryable };
    else if (url === "api/v2/pipelines/runs") body = { runs: [] };
    return { ok: true, status: 200, statusText: "OK", text: async () => JSON.stringify(body) };
  };

  const document = {
    cookie: "", hidden: false, title: "", body: makeEl("body"), documentElement: makeEl("html"),
    getElementById: $, createElement: (t) => makeEl(t), addEventListener() {},
    querySelector: (s) => (s === ".cu-shell" ? shell : null),
    querySelectorAll: () => [],
  };

  const sandbox = {
    console, Date, Math, JSON, Map, Set, WeakMap, Array, Object, String, Number, Boolean, RegExp, Error, Promise,
    URL, URLSearchParams, encodeURIComponent, decodeURIComponent, parseInt, parseFloat,
    Event: class Event { constructor(type) { this.type = type; } },
    document, fetch,
    setInterval: (fn) => { const id = nextId++; intervals.set(id, fn); return id; },
    clearInterval: (id) => intervals.delete(id),
    setTimeout: () => nextId++,
    clearTimeout() {},
    sessionStorage: { getItem: () => null, setItem() {} },
    localStorage: { getItem: () => null, setItem() {} },
  };
  sandbox.window = sandbox;
  sandbox.window.self = sandbox;
  sandbox.window.top = overrides.embedded ? {} : sandbox;
  sandbox.window.parent = sandbox.window.top;
  sandbox.window.location = { protocol: "http:", href: "http://localhost:8080/", origin: "http://localhost:8080", replace() {} };

  const ctx = vm.createContext(sandbox);
  vm.runInContext(APP_JS_SOURCE, ctx, { filename: APP_JS_PATH });
  await flush(); await flush();

  const api = vm.runInContext(
    "({ state, openChatSlider, closeChatSlider, sendQuestion, formatApiError, renderStageStepper, openDialog, closeDialog })",
    ctx,
  );
  return { ...api, $, shell, document, intervals };
}

test("closing chat slider mid-query aborts polling, clears thinking, and unlocks controls", async () => {
  const app = await createApp({
    async custom(url, opts) {
      if (url === "api/v2/queries" && opts.method === "POST") {
        return { body: { query_id: "q-123", status: "running" } };
      }
      if (url === "api/v2/queries/q-123") {
        return { body: { status: "running" } };
      }
      return null;
    },
  });

  app.openChatSlider("https://github.com/org/repo-a", "main", false, "repo-a", "run-1", "");
  assert.equal(app.shell.inert, true);
  assert.equal(app.$("chat-slider").inert, false);

  await app.sendQuestion("What are the data stores?");
  assert.equal(app.state.thinking?.kind, "query");
  assert.equal(app.$("start-analysis").disabled, true);
  assert.equal(app.intervals.size, 1);

  app.closeChatSlider();
  assert.equal(app.state.thinking, null);
  assert.equal(app.intervals.size, 0);
  assert.equal(app.$("start-analysis").disabled, false);
  assert.equal(app.$("slider-send").disabled, false);
  assert.equal(app.shell.inert, false);
  assert.equal(app.$("chat-slider").inert, true);
});

test("chat history is isolated per repository", async () => {
  const app = await createApp({
    async custom(url, opts) {
      if (url === "api/v2/queries" && opts.method === "POST") {
        return { body: { status: "succeeded", answer: "Answer for A" } };
      }
      return null;
    },
  });

  app.openChatSlider("https://github.com/org/repo-a", "main", false, "repo-a", "run-a", "");
  await app.sendQuestion("Question for A");
  assert.equal(app.state.chat.length, 2);

  app.openChatSlider("https://github.com/org/repo-b", "main", false, "repo-b", "run-b", "");
  assert.equal(app.state.chat.length, 0);

  app.openChatSlider("https://github.com/org/repo-a", "main", false, "repo-a", "run-a", "");
  assert.equal(app.state.chat.length, 2);
});

test("formatApiError extracts FastAPI detail and appends actionable hints", async () => {
  const app = await createApp();
  assert.equal(
    app.formatApiError({ status: 400, statusText: "Bad Request" }, JSON.stringify({ detail: "Invalid repo URL" })),
    "Invalid repo URL",
  );
  assert.match(
    app.formatApiError({ status: 401, statusText: "Unauthorized" }, JSON.stringify({ detail: "Token expired" })),
    /Token expired.*OpenShift session/,
  );
  assert.match(
    app.formatApiError({ status: 503, statusText: "Service Unavailable" }, ""),
    /cluster backend is temporarily unreachable/,
  );
});

test("renderStageStepper marks completed and active stages and detects embedded mode", async () => {
  const app = await createApp({ embedded: true });
  assert.equal(app.document.body.classList.contains("embedded"), true);
  const html = app.renderStageStepper("GraphRAG Indexing", new Date(Date.now() - 120000).toISOString());
  assert.match(html, /cu-stage-step done">✓ Data Gen/);
  assert.match(html, /cu-stage-step active">Indexing/);
  assert.match(html, /2m elapsed/);
});
