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
    querySelector: (sel) => (sel === "button" ? makeEl("button") : null),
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
    "({ state, openChatSlider, closeChatSlider, sendQuestion, formatApiError, renderStageStepper, openDialog, closeDialog, runListCard, openReport, renderAnalyzeModalState, renderBenchmarkBox, readBenchmarkPayload, repoKey })",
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

test("single-repo-with-context: Analyze modal submits focal_repo + scan_mode and runListCard renders context badge", async () => {
  let postedBody = null;
  const app = await createApp({
    async custom(url, opts) {
      if (url === "api/v2/pipelines" && opts.method === "POST") {
        postedBody = JSON.parse(opts.body);
        return { body: { job_id: "job-ctx-1", status: "SUBMITTED" } };
      }
      if (url.startsWith("api/v2/pipelines/runs/job-ctx-1")) {
        return { body: { job_id: "job-ctx-1", status: "running", scan_mode: "single-repo-with-context" } };
      }
      return null;
    },
  });

  app.state.repos = [
    { git_repo: "https://github.com/org/billing-api", git_branch: "main" },
    { git_repo: "https://github.com/org/shared-auth", git_branch: "main" },
  ];
  app.state.selected.add(app.repoKey(app.state.repos[0]));
  app.state.selected.add(app.repoKey(app.state.repos[1]));

  app.$("open-analyze").onclick();
  assert.equal(app.state.analyzeMode, "single-repo-with-context");
  assert.equal(app.$("start-analysis").textContent, "Start Context Analysis");
  assert.match(app.$("analyze-overwrite-note").textContent, /billing-api @ main/);

  app.$("project-slug-input").value = "billing-mod";
  await app.$("start-analysis").onclick();

  assert.equal(postedBody.scan_mode, "single-repo-with-context");
  assert.deepEqual(postedBody.focal_repo, { git_repo: "https://github.com/org/billing-api", git_branch: "main" });
  assert.equal(postedBody.repos.length, 2);
  assert.equal(postedBody.project_slug, "billing-mod");

  const cardHtml = app.runListCard({
    run_id: "job-ctx-1",
    name: "single_repo_with_context_billing-mod_20261216",
    status: "Succeeded",
    scan_mode: "single-repo-with-context",
    git_repo: "https://github.com/org/billing-api",
    git_branch: "main",
    project_slug: "billing-mod",
    repos: app.state.repos,
  });
  assert.match(cardHtml, /\+1 context/);
  assert.match(cardHtml, /<strong>Focal:<\/strong> billing-api @ main/);
  assert.match(cardHtml, /<strong>Context:<\/strong> shared-auth/);
  assert.match(cardHtml, /data-scan-mode="single-repo-with-context"/);
});

test("single-repo-with-context: openReport enables Ecosystem Overview tab and marks Evaluation skipped", async () => {
  const app = await createApp({
    async custom(url) {
      if (url.startsWith("api/v2/pipelines/runs/ctx-run-1")) {
        assert.match(url, /scan_mode=single-repo-with-context/);
        return {
          body: {
            job_id: "ctx-run-1",
            status: "succeeded",
            scan_mode: "single-repo-with-context",
            analysis_report: "# Focal Report\nDetails for billing-api",
            overview_report: "# Ecosystem Overview\nDetails for all repos",
            evaluation_report: null,
          },
        };
      }
      return null;
    },
  });

  await app.openReport(
    "ctx-run-1",
    "single_repo_with_context_billing_20261216",
    "https://github.com/org/billing-api",
    "main",
    "billing-mod",
    "single-repo-with-context",
  );

  assert.equal(app.$("report-tab-analysis").textContent, "Focal Migration Report");
  assert.equal(app.$("report-tab-overview").classList.contains("hidden"), false);
  assert.equal(app.$("report-tab-evaluation").disabled, true);
  assert.equal(app.$("report-tab-evaluation").textContent, "Evaluation (Skipped)");
  assert.match(app.$("report-viewer-content").innerHTML, /Focal Report/);
});

test("llm_benchmark: readBenchmarkPayload omits unchanged defaults and sends overrides when modified or bypassed", async () => {
  const app = await createApp();
  app.$("analyze-bench-enabled").checked = true;
  app.$("analyze-bench-levels").value = "1,2,4,8,16,20,25,32,40,50";
  app.$("analyze-bench-seconds").value = "20";
  app.$("analyze-bench-requests").value = "16";
  app.$("analyze-bench-prompt").value = "512";
  app.$("analyze-bench-output").value = "256";
  assert.equal(app.readBenchmarkPayload("analyze"), null);

  app.$("analyze-bench-levels").value = "1,2,4,8";
  app.$("analyze-bench-seconds").value = "25";
  app.$("analyze-bench-requests").value = "12";

  assert.deepEqual(JSON.parse(JSON.stringify(app.readBenchmarkPayload("analyze"))), {
    run_llm_benchmark: true,
    concurrency_levels: "1,2,4,8",
    max_seconds: 25,
    max_requests: 12,
    prompt_tokens: 512,
    output_tokens: 256,
  });

  app.$("analyze-bench-enabled").checked = false;
  app.$("analyze-bench-sdg").value = "18";
  app.$("analyze-bench-graphrag").value = "22";

  assert.deepEqual(JSON.parse(JSON.stringify(app.readBenchmarkPayload("analyze"))), {
    run_llm_benchmark: false,
    sdg_llm_max_concurrency: 18,
    graphrag_concurrent_requests: 22,
  });
});

test("re-run modal preserves context-mode repos/focal and omits benchmark on report-only re-run", async () => {
  const posted = [];
  const app = await createApp({
    async custom(url, opts) {
      if (url === "api/v2/pipelines" && opts.method === "POST") {
        posted.push(JSON.parse(opts.body));
        return { body: { job_id: `rerun-${posted.length}`, status: "SUBMITTED" } };
      }
      if (url.startsWith("api/v2/pipelines/runs/rerun-")) {
        return { body: { job_id: "rerun-1", status: "running" } };
      }
      return null;
    },
  });

  const ctxRepos = [
    { git_repo: "https://github.com/org/billing-api", git_branch: "main" },
    { git_repo: "https://github.com/org/shared-auth", git_branch: "main" },
  ];
  app.state.allRuns = [{
    run_id: "ctx-run-9",
    name: "single_repo_with_context_billing_20261216",
    status: "Succeeded",
    scan_mode: "single-repo-with-context",
    git_repo: ctxRepos[0].git_repo,
    git_branch: "main",
    project_slug: "billing",
    repos: ctxRepos,
  }];

  const rerunBtn = app.$("run-rerun");
  rerunBtn.dataset = {
    runId: "ctx-run-9",
    gitRepo: ctxRepos[0].git_repo,
    gitBranch: "main",
    projectSlug: "billing",
    scanMode: "single-repo-with-context",
  };
  rerunBtn.onclick();
  assert.equal(app.$("rerun-context-note").classList.contains("hidden"), false);

  app.$("rerun-bench-enabled").checked = false;
  app.$("rerun-bench-sdg").value = "10";
  await app.$("rerun-confirm").onclick();

  assert.equal(posted.length, 1);
  assert.equal(posted[0].scan_mode, "single-repo-with-context");
  assert.deepEqual(posted[0].focal_repo, ctxRepos[0]);
  assert.deepEqual(posted[0].repos, ctxRepos);
  assert.equal(posted[0].pipeline_run_id, undefined);
  assert.deepEqual(posted[0].llm_benchmark, { run_llm_benchmark: false, sdg_llm_max_concurrency: 10 });
});
