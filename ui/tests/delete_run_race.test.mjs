import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const APP_JS_PATH = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "static", "app.js");
const APP_JS_SOURCE = fs.readFileSync(APP_JS_PATH, "utf8");

const deferred = () => {
  let resolve, reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
};
const flush = () => new Promise((r) => setImmediate(r));

function makeEl(id = "", hidden = false) {
  const classes = new Set(hidden ? ["hidden"] : []);
  const listeners = new Map();
  let html = "";
  let runCbs = [];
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
    focus() {}, blur() {}, setAttribute() {}, removeAttribute() {}, appendChild() {}, remove() {},
    addEventListener(t, fn) { (listeners.get(t) || listeners.set(t, []).get(t)).push(fn); },
    dispatchEvent(e) { (listeners.get(e.type) || []).forEach((fn) => fn(e)); },
    click() { el.onclick?.({ target: el }); el.dispatchEvent({ type: "click", target: el, preventDefault() {}, stopPropagation() {} }); },
    querySelector: (sel) => el.querySelectorAll(sel)[0] || null,
    querySelectorAll: (sel) => (sel === ".cu-run-select" ? runCbs : []),
    get innerHTML() { return html; },
    set innerHTML(v) {
      html = String(v ?? "");
      if (id === "run-list") {
        runCbs = [...html.matchAll(/data-run-id="([^"]*)"[^>]*data-succeeded="([^"]*)"/g)].map((m) => {
          const cb = makeEl();
          cb.dataset = { runId: m[1], runName: m[1], title: m[1], gitRepo: "", gitBranch: "", multiRepo: "false", projectSlug: "", succeeded: m[2] };
          return cb;
        });
      }
    },
    get textContent() { return html.replace(/<[^>]+>/g, ""); },
    set textContent(v) { html = String(v ?? ""); },
  };
  return el;
}

const HIDDEN_IDS = new Set([
  "thinking-bar", "delete-run-modal", "delete-repo-modal", "analyze-modal",
  "add-repo-modal", "rerun-modal", "chat-slider-overlay", "ns-row",
  "tab-runs", "tab-analysis", "project-slug-group",
]);

async function createApp(overrides = {}) {
  const els = new Map();
  const $ = (id) => els.get(id) || els.set(id, makeEl(id, HIDDEN_IDS.has(id))).get(id);
  const shell = makeEl("cu-shell");
  const intervals = new Map();
  let nextId = 1;

  const handlers = {
    runs: () => [],
    repos: () => [],
    queryable: () => [],
    ...overrides,
  };

  const fetch = async (url, opts = {}) => {
    let res = handlers.custom && (await handlers.custom(url, opts));
    if (!res) {
      if (url === "api/status") res = { body: { ok: true, namespace: "demo" } };
      else if (url === "api/namespaces") res = { body: { namespaces: ["demo"], current: "demo" } };
      else if (url === "api/indexes") res = { body: { repos: handlers.repos(), indexes: [], queryable: handlers.queryable() } };
      else if (url === "api/v2/pipelines/runs") res = { body: { runs: handlers.runs() } };
      else throw new Error(`Unexpected fetch: ${opts.method || "GET"} ${url}`);
    }
    const ok = res.ok ?? ((res.status ?? 200) < 300);
    const text = res.text ?? JSON.stringify(res.body ?? {});
    return { ok, status: res.status ?? (ok ? 200 : 500), statusText: ok ? "OK" : "Error", text: async () => text };
  };

  const document = {
    cookie: "", hidden: false, title: "", body: makeEl("body"),
    getElementById: $, createElement: (t) => makeEl(t), addEventListener() {},
    querySelector: (s) => (s === ".cu-shell" ? shell : null),
    querySelectorAll: (s) => (s === ".cu-run-select" ? $("run-list").querySelectorAll(s) : []),
  };

  const sandbox = {
    console, Date, Math, JSON, Map, Set, Array, Object, String, Number, Boolean, RegExp, Error, Promise,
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
  sandbox.window.location = { protocol: "http:", href: "http://localhost:8080/", origin: "http://localhost:8080", replace() {} };
  sandbox.window.parent = sandbox;

  const ctx = vm.createContext(sandbox);
  vm.runInContext(APP_JS_SOURCE, ctx, { filename: APP_JS_PATH });
  await flush(); await flush();

  const api = vm.runInContext(
    "({ state, setThinking, deleteRun, deleteRepo, openDeleteRunModal, pollQuery, pollV2, refreshActiveRuns, load, sendQuestion, renderRunPage, repoKey, gitSlug })",
    ctx,
  );
  return {
    ...api, $,
    runIds: () => Array.from(api.state.allRuns, (r) => r.run_id),
    repoUrls: () => Array.from(api.state.repos, (r) => r.git_repo),
    async tickIntervals() {
      for (const [id, fn] of [...intervals.entries()]) if (intervals.has(id)) await fn();
      await flush();
    },
  };
}

const mkRun = (id, status = "Succeeded") => ({
  run_id: id, name: `name-${id}`, status, git_repo: "https://github.com/org/repo-a", git_branch: "main",
});
const delTarget = (r) => ({
  runId: r.run_id, runName: r.name, gitRepo: r.git_repo, gitBranch: r.git_branch, projectSlug: "", multiRepo: "false",
});

test("delayed refresh indexes cannot restore deleted run query options", async () => {
  const activeRun = mkRun("active-run", "Running"), oldRun = mkRun("old-run");
  let runs = [activeRun, oldRun];
  const oldOption = { key: "deleted-option", label: "deleted", git_repo: oldRun.git_repo, git_branch: "main" };
  let queryable = [oldOption];
  let holdIndexes = false;
  const staleIndexes = deferred();
  const app = await createApp({
    runs: () => runs,
    queryable: () => queryable,
    async custom(url, opts) {
      if (url === "api/indexes" && holdIndexes) {
        holdIndexes = false;
        await staleIndexes.promise;
        return { body: { repos: [], indexes: [{ git_slug: "deleted-index", indexed: true }], queryable: [oldOption] } };
      }
      if (url.startsWith("api/v2/pipelines/runs/old-run") && opts.method === "DELETE") {
        runs = [mkRun("active-run", "Succeeded")];
        queryable = [];
        return { body: { deleted: true } };
      }
    },
  });
  runs = [mkRun("active-run", "Succeeded"), oldRun];
  holdIndexes = true;
  const refresh = app.refreshActiveRuns();
  await flush(); await flush();
  await app.deleteRun(delTarget(oldRun));
  assert.equal(app.state.queryable.length, 0);
  staleIndexes.resolve();
  await refresh;
  assert.equal(app.state.queryable.length, 0, "stale refresh restored a deleted run's query target");
});

test("pollQuery completing during deleteRun preserves delete guard and unlocks controls after DELETE", async () => {
  const oldRun = mkRun("old-run"), keepRun = mkRun("keep-run");
  let runs = [oldRun, keepRun];
  const delGate = deferred();
  const app = await createApp({
    runs: () => runs,
    repos: () => [{ git_repo: "https://github.com/org/repo-a", git_branch: "main" }],
    queryable: () => [{ key: "repo-a|main", label: "repo-a", git_repo: "https://github.com/org/repo-a", git_branch: "main" }],
    async custom(url, opts) {
      if (url.startsWith("api/v2/pipelines/runs/old-run") && opts.method === "DELETE") {
        await delGate.promise; runs = [keepRun]; return { body: { deleted: true } };
      }
      if (url === "api/v2/queries/q-1") return { body: { status: "succeeded", result: "Answer" } };
      if (url === "api/v2/queries" && opts.method === "POST") return { body: { status: "succeeded", answer: "Follow-up" } };
    },
  });

  app.setThinking({ kind: "query", label: "Thinking", status: "Analyzing…" });
  app.pollQuery("q-1");
  app.state.selected.add(app.repoKey(app.state.repos[0]));

  const pending = app.deleteRun(delTarget(oldRun));
  await flush();
  assert.deepEqual(app.runIds(), ["keep-run"]);
  assert.equal(app.$("thinking-label").textContent, "Deleting run");

  // Query completes mid-DELETE: guard and delete bar stay active.
  await app.tickIntervals();
  assert.equal(app.state.chat.at(-1)?.content, "Answer");
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), false);
  assert.equal(app.$("thinking-label").textContent, "Deleting run");
  app.openDeleteRunModal({ runId: "keep-run", runName: keepRun.name });
  assert.equal(app.$("delete-run-modal").classList.contains("hidden"), true);

  // DELETE resolves: stale query NOT restored; Analyze and Chat work again.
  delGate.resolve();
  await pending;
  assert.equal(app.state.thinking, null);
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), true);
  assert.equal(app.$("slider-send").disabled, false);
  assert.equal(app.$("start-analysis").disabled, false);
  app.$("open-analyze").click();
  assert.equal(app.$("analyze-modal").classList.contains("hidden"), false);
  app.$("slider-chat-repo").value = "repo-a|main";
  await app.sendQuestion("Follow-up?");
  assert.equal(app.state.chat.at(-1)?.content, "Follow-up");
});

test("deleteRun restores legitimate active thinking when query/pipeline is still running", async () => {
  const activeRun = mkRun("active-run", "Pending"), oldRun = mkRun("old-run");
  let runs = [activeRun, oldRun];
  let snap = { status: "pending", current_stage: "Data Generation" };
  const delGate = deferred();
  const app = await createApp({
    runs: () => runs,
    async custom(url, opts) {
      if (url === "api/v2/pipelines/runs/active-run") return { body: snap };
      if (url.startsWith("api/v2/pipelines/runs/old-run") && opts.method === "DELETE") {
        await delGate.promise; runs = [activeRun]; return { body: { deleted: true } };
      }
    },
  });

  app.setThinking({ kind: "pipeline", label: "Running pipeline", status: "Started" });
  app.pollV2("active-run");
  await flush(); await flush();

  const pending = app.deleteRun(delTarget(oldRun));
  await flush();
  snap = { status: "pending", current_stage: "GraphRAG Indexing" };
  await app.tickIntervals();
  await flush();

  assert.deepEqual(app.runIds(), ["active-run"]);
  assert.equal(app.$("thinking-label").textContent, "Deleting run");

  delGate.resolve();
  await pending;
  assert.equal(app.state.thinking?.kind, "pipeline");
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), false);
  assert.match(app.$("thinking-status").textContent, /GraphRAG Indexing/);
  assert.equal(app.$("slider-send").disabled, true);
});

test("pollV2 completing during deleteRun does not resurrect deleted row or restore finished pipeline", async () => {
  const activeRun = mkRun("active-run", "Pending"), oldRun = mkRun("old-run");
  let runs = [activeRun, oldRun];
  let snap = { status: "pending", current_stage: "Data Generation" };
  const delGate = deferred();
  const app = await createApp({
    runs: () => runs,
    async custom(url, opts) {
      if (url === "api/v2/pipelines/runs/active-run") return { body: snap };
      if (url.startsWith("api/v2/pipelines/runs/old-run") && opts.method === "DELETE") {
        await delGate.promise; runs = [mkRun("active-run", "Succeeded")]; return { body: { deleted: true } };
      }
    },
  });

  app.setThinking({ kind: "pipeline", label: "Running pipeline", status: "Started" });
  app.pollV2("active-run");
  await flush(); await flush();

  const pending = app.deleteRun(delTarget(oldRun));
  await flush();
  snap = { status: "succeeded", current_stage: "Analysis" };
  await app.tickIntervals();
  await flush();

  assert.deepEqual(app.runIds(), ["active-run"]);
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), false);
  assert.equal(app.$("thinking-label").textContent, "Deleting run");

  delGate.resolve();
  await pending;
  assert.equal(app.state.thinking, null);
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), true);
  assert.equal(app.$("slider-send").disabled, false);
  assert.equal(app.$("start-analysis").disabled, false);
  assert.match(app.$("banner").textContent, /Pipeline completed successfully\./);
});

test("refreshActiveRuns started before or called during deleteRun does not resurrect row", async () => {
  const activeRun = mkRun("active-run", "Running"), oldRun = mkRun("old-run");
  let runs = [activeRun, oldRun], holdRefresh = true;
  const refreshGate = deferred(), delGate = deferred();
  const app = await createApp({
    runs: () => runs,
    async custom(url, opts) {
      if (url === "api/v2/pipelines/runs" && holdRefresh) {
        holdRefresh = false; await refreshGate.promise; return { body: { runs } };
      }
      if (url.startsWith("api/v2/pipelines/runs/old-run") && opts.method === "DELETE") {
        await delGate.promise; runs = [activeRun]; return { body: { deleted: true } };
      }
      if (url === "api/v2/queries/q-2") return { body: { status: "succeeded", result: "Done" } };
    },
  });

  const inflight = app.refreshActiveRuns();
  await flush();
  app.setThinking({ kind: "query", label: "Thinking", status: "Working…" });
  app.pollQuery("q-2");

  const pending = app.deleteRun(delTarget(oldRun));
  await flush();
  await app.tickIntervals(); // query completes mid-DELETE
  refreshGate.resolve();
  await inflight;
  await app.refreshActiveRuns();
  assert.deepEqual(app.runIds(), ["active-run"]);

  delGate.resolve();
  await pending;
  assert.deepEqual(app.runIds(), ["active-run"]);
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), true);
});

test("failed deleteRun restores row, selection, error banner, and unlocks controls", async () => {
  const activeRun = mkRun("active-run", "Pending"), oldRun = mkRun("old-run");
  const delGate = deferred();
  const app = await createApp({
    runs: () => [activeRun, oldRun],
    async custom(url, opts) {
      if (url.startsWith("api/v2/pipelines/runs/old-run") && opts.method === "DELETE") {
        await delGate.promise; return { ok: false, status: 500, text: "MLflow delete failed" };
      }
    },
  });

  app.state.selectedRunId = "old-run";
  app.renderRunPage(0);
  const pending = app.deleteRun(delTarget(oldRun));
  await flush();

  // Concurrent load() during DELETE must not resurrect old-run.
  await app.load();
  assert.deepEqual(app.runIds(), ["active-run"]);

  delGate.resolve();
  await pending;
  assert.deepEqual(app.runIds(), ["active-run", "old-run"]);
  assert.equal(app.state.selectedRunId, "old-run");
  assert.equal(app.$("run-delete").disabled, false);
  assert.match(app.$("banner").textContent, /MLflow delete failed/);
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), true);
  assert.equal(app.$("slider-send").disabled, false);
  assert.equal(app.$("start-analysis").disabled, false);
});

test("deleteRepo handles concurrent pollQuery completion and failure rollback cleanly", async () => {
  const repoA = { git_repo: "https://github.com/org/repo-a", git_branch: "main" };
  const repoB = { git_repo: "https://github.com/org/repo-b", git_branch: "main" };
  let repos = [repoA, repoB], failDelete = false;
  const delGate = deferred();
  const app = await createApp({
    repos: () => repos,
    async custom(url, opts) {
      if (url.startsWith("api/v2/repositories?") && opts.method === "DELETE") {
        await delGate.promise;
        if (failDelete) return { ok: false, status: 500, text: "Repo delete failed" };
        repos = [repoB]; return { body: { deleted: true } };
      }
      if (url === "api/v2/queries/q-r") return { body: { status: "succeeded", result: "Done" } };
    },
  });

  app.setThinking({ kind: "query", label: "Thinking", status: "Working…" });
  app.pollQuery("q-r");
  const pending = app.deleteRepo(repoA);
  await flush();
  await app.tickIntervals();
  assert.equal(app.$("thinking-label").textContent, "Deleting repository");

  delGate.resolve();
  await pending;
  assert.equal(app.state.thinking, null);
  assert.equal(app.$("thinking-bar").classList.contains("hidden"), true);
  assert.deepEqual(app.repoUrls(), [repoB.git_repo]);

  // Verify rollback on failure for remaining repoB.
  failDelete = true;
  app.state.selected.add(app.repoKey(repoB));
  await app.deleteRepo(repoB);
  assert.deepEqual(app.repoUrls(), [repoB.git_repo]);
  assert.equal(app.state.selected.has(app.repoKey(repoB)), true);
  assert.match(app.$("banner").textContent, /Repo delete failed/);
});

test("gitSlug matches backend branch slugging and marks slash/torture branches as indexed", async () => {
  const monorepoUrl = "https://github.com/kfrankli/northpolesouthern-monorepo";
  const tortureBranch = "a.-/-.-/b.lock.not/-.--./z-";
  const expectedTortureSlug = "kfrankli-northpolesouthern-monorepo-a.---.--b.lock.not--.--.-z--fe639635";
  const gitlabUrl = "https://gitlab-workbench.example/xxxxxx/fdp";
  const slashBranch = "rj/bl15.1/redhat";
  const expectedSlashSlug = "xxxxxx-fdp-rj-bl15.1-redhat-16b49c10";

  const app = await createApp({
    custom(url) {
      if (url === "api/indexes") {
        return {
          body: {
            repos: [
              { git_repo: monorepoUrl, git_branch: tortureBranch },
              { git_repo: gitlabUrl, git_branch: slashBranch },
            ],
            indexes: [
              { git_slug: expectedTortureSlug, indexed: true, multi_repo: false },
              { git_slug: expectedSlashSlug, indexed: true, multi_repo: false },
            ],
            queryable: [],
          },
        };
      }
    },
  });

  assert.equal(app.gitSlug("https://github.com/celery/celery.git", "main"), "celery-celery-main");
  assert.equal(app.gitSlug("https://github.com/celery/celery.git", " main "), "celery-celery-main");
  assert.equal(app.gitSlug("https://github.com/celery/celery.git", ""), "celery-celery-master");
  assert.equal(app.gitSlug("git@github.com:celery/celery.git", "main"), "git@github.com:celery-celery-main");
  assert.equal(app.gitSlug(gitlabUrl, slashBranch), expectedSlashSlug);
  assert.equal(app.gitSlug(gitlabUrl, `  ${slashBranch}  `), expectedSlashSlug);
  assert.equal(app.gitSlug("https://git.company.com/FDP.git", slashBranch), "FDP-rj-bl15.1-redhat-16b49c10");
  assert.equal(app.gitSlug(monorepoUrl, tortureBranch), expectedTortureSlug);
  assert.equal(app.gitSlug(`${monorepoUrl}.git/`, tortureBranch), expectedTortureSlug);
  assert.equal(app.gitSlug(monorepoUrl, "feature/ümlaut"), "kfrankli-northpolesouthern-monorepo-feature--mlaut-d6f456f2");

  const variants = [
    "a.-/-.-/b.lock.not/-.--./z-",
    "a.-/-.-/b.lock.not/-.--./z",
    "a.--/-./b.lock.not/-.--./z-",
    "a.---.--b.lock.not--.--.-z-",
  ].map((b) => app.gitSlug(monorepoUrl, b));
  assert.equal(new Set(variants).size, 4);

  const rendered = app.$("repo-list").innerHTML;
  const indexedChipCount = (rendered.match(/cu-chip indexed/g) || []).length;
  assert.equal(indexedChipCount, 2, "both torture-branch and slash-branch repos should render as indexed");
});
