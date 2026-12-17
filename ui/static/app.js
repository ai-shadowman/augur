if (typeof mermaid !== "undefined") {
  try {
    mermaid.initialize({ startOnLoad: false, theme: "neutral", suppressErrorRendering: true });
  } catch (e) {
    console.error("Failed to initialize mermaid:", e);
  }
}

let _mermaidCounter = 0;

function renderMermaidError(node, err, src) {
  const msg = (err && (err.str || err.message)) ? (err.str || err.message) : String(err || "Unknown Mermaid error");
  const box = document.createElement("div");
  box.className = "cu-diagram-err-box";
  box.innerHTML =
    `<div class="cu-diagram-err-header">\u26a0 Diagram could not be rendered</div>` +
    `<div class="cu-diagram-err-msg">${esc(msg)}</div>` +
    (src ? `<pre class="cu-diagram-err-src"><code>${esc(src)}</code></pre>` : "");
  node.replaceWith(box);
}

async function runMermaid(container) {
  if (!container) return;
  const nodes = Array.from(container.querySelectorAll("pre.mermaid")).filter(n => !n.dataset.processed);
  if (!nodes.length) return;
  if (typeof mermaid === "undefined") {
    for (const node of nodes) {
      node.dataset.processed = "true";
      renderMermaidError(node, new Error("mermaid.js is not loaded"), node.textContent || "");
    }
    return;
  }
  // Render one diagram per event-loop tick so a slow/broken diagram cannot
  // freeze the UI or block other diagrams from rendering.
  for (const node of nodes) {
    if (node.dataset.processed) continue;
    node.dataset.processed = "true";
    const originalSrc = (node.dataset.mermaidSrc || node.textContent || "").trim();
    node.dataset.mermaidSrc = originalSrc;
    if (!originalSrc) {
      renderMermaidError(node, new Error("Empty Mermaid diagram"), "");
      continue;
    }
    await new Promise(resolve => setTimeout(resolve, 16));
    const renderId = `cu-mermaid-${++_mermaidCounter}-${Date.now()}`;
    try {
      const timeout = new Promise((_, reject) =>
        setTimeout(() => reject(new Error("Mermaid rendering timed out after 5s")), 5000)
      );
      const rendered = await Promise.race([
        mermaid.render(renderId, originalSrc),
        timeout,
      ]);
      if (rendered && rendered.svg) {
        const div = document.createElement("div");
        div.className = "cu-mermaid-diagram";
        div.innerHTML = rendered.svg;
        if (typeof rendered.bindFunctions === "function") {
          rendered.bindFunctions(div);
        }
        node.replaceWith(div);
      } else {
        renderMermaidError(node, new Error("Mermaid returned empty diagram output"), originalSrc);
      }
    } catch (e) {
      document.getElementById(`d${renderId}`)?.remove();
      document.getElementById(`i${renderId}`)?.remove();
      document.getElementById(renderId)?.remove();
      console.error("Mermaid render error:", e);
      renderMermaidError(node, e, originalSrc);
    }
  }
}

const state = {
  repos: [], selected: new Set(), indexes: [], queryable: [],
  defaultKey: null, poll: null, pollRunId: null,
  queryPoll: null, queryPollToken: 0,
  chatByKey: {}, activeChatKey: "default", chat: [],
  thinking: null,
  deleting: null,
  animateLatest: false, allRuns: [], runPage: 0, selectedRunId: null,
  runsRefreshTimer: null,
  activeTab: "repos", activeReport: null,
  analyzeMode: "single-repo-with-context", focalRepoKey: "",
  benchmarkDefaults: {
    run_llm_benchmark: true,
    concurrency_levels: "1,2,4,8,16,20,25,32,40,50",
    max_seconds: 20,
    max_requests: 16,
    prompt_tokens: 512,
    output_tokens: 256,
    sdg_llm_max_concurrency: null,
    graphrag_concurrent_requests: null,
  },
  modelPricing: [], modelPricingDefaults: null, modelPricingLoaded: false, editingPricingModel: null,
  namespace: (() => { try { return sessionStorage.getItem("cu-namespace") || ""; } catch { return ""; } })(),
};
state.chatByKey.default = state.chat;

const $ = (id) => document.getElementById(id);

const _dialogReturnFocus = new WeakMap();
const _FOCUSABLE_SEL = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

function _getOpenDialogs() {
  const ids = [
    "analyze-modal", "add-repo-modal", "rerun-modal",
    "delete-repo-modal", "delete-run-modal", "delete-pricing-modal", "pricing-modal",
  ];
  const open = ids.map((id) => $(id)).filter((el) => el && !el.classList.contains("hidden"));
  const slider = $("chat-slider");
  if (slider && slider.classList.contains("open")) open.push(slider);
  return open;
}

function _syncShellInert() {
  const shell = document.querySelector(".cu-shell");
  if (shell) shell.inert = _getOpenDialogs().length > 0;
}

function openDialog(el, focusEl, triggerEl) {
  if (!el) return;
  const opener = triggerEl || document.activeElement;
  if (opener && typeof opener.focus === "function") {
    _dialogReturnFocus.set(el, opener);
  }
  if (el.id === "chat-slider") {
    el.inert = false;
    el.removeAttribute?.("inert");
    $("chat-slider-overlay")?.classList.remove("hidden");
    el.classList.add("open");
  } else {
    el.classList.remove("hidden");
  }
  _syncShellInert();
  const target = focusEl || el.querySelector?.(_FOCUSABLE_SEL);
  target?.focus?.();
}

function closeDialog(el, restoreFocus = true) {
  if (!el) return;
  if (el.id === "chat-slider") {
    el.classList.remove("open");
    el.inert = true;
    el.setAttribute?.("inert", "");
    $("chat-slider-overlay")?.classList.add("hidden");
  } else {
    el.classList.add("hidden");
  }
  _syncShellInert();
  if (restoreFocus) {
    const prev = _dialogReturnFocus.get(el);
    _dialogReturnFocus.delete(el);
    if (prev && !prev.disabled) prev.focus?.();
  } else {
    _dialogReturnFocus.delete(el);
  }
}

document.addEventListener("keydown", (e) => {
  if (e.key !== "Tab") return;
  const open = _getOpenDialogs();
  if (!open.length) return;
  const top = open[open.length - 1];
  const focusables = Array.from(top.querySelectorAll?.(_FOCUSABLE_SEL) || [])
    .filter((node) => !node.classList?.contains("hidden") && node.offsetParent !== null);
  if (!focusables.length) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (e.shiftKey && document.activeElement === first) {
    e.preventDefault();
    last.focus?.();
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault();
    first.focus?.();
  }
});

async function refreshCurrentTab(btn) {
  const icon = btn?.querySelector?.("svg");
  if (btn) btn.disabled = true;
  if (icon) icon.style.animation = "cu-spin 0.8s linear infinite";
  try {
    await load();
    if (state.activeTab === "pricing") {
      await loadModelPricing();
    } else if (state.activeTab === "analysis" && state.activeReport) {
      const r = state.activeReport;
      await openReport(r.runId, r.runName, r.gitRepo, r.gitBranch, r.projectSlug, r.scanMode || "");
    }
  } finally {
    if (btn) btn.disabled = false;
    if (icon) icon.style.animation = "";
  }
}
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[ch]));

function inlineMd(raw) {
  const codes = [];
  let text = String(raw ?? "").replace(/`([^`]+)`/g, (_, code) => {
    codes.push(`<code>${esc(code)}</code>`);
    return `%%C${codes.length - 1}%%`;
  });
  text = esc(text);
  text = text.replace(
    /\[([^\]]+)\]\((https?:[^)\s]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
  );
  text = text.replace(
    /(^|[^"'>=])(https?:\/\/[^\s<]+)/g,
    '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>'
  );
  text = text.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/(^|[^*])\*(?!\s)([^*]+?)\*(?!\*)/g, "$1<em>$2</em>");
  return text.replace(/%%C(\d+)%%/g, (_, i) => codes[Number(i)]);
}

function parseTableRow(line) {
  const inner = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return inner.split("|").map(c => c.trim());
}

function sanitizeMermaid(content) {
  return content
    .split("\n").map(l => {
      if (/^\s*%(?!%)/.test(l)) return l.replace(/^(\s*)%/, "$1%%"); // lone % → %%
      return l.replace(/\s*%%.*$/, "");  // strip ALL %% comments (standalone and inline)
    }).join("\n")
    .replace(/\[([^\[\]"\n]+)\]/g, (m, label) => /[()/:@]/.test(label) ? `["${label}"]` : m);
}

function renderMarkdown(src) {
  const fences = [];
  let text = String(src ?? "").replace(/\r\n/g, "\n");
  text = text.replace(/```([\w+-]*)[ \t]*\n?([\s\S]*?)```/g, (_, lang, code) => {
    const content = code.replace(/\n$/, "");
    const isMermaid = lang.toLowerCase() === "mermaid" ||
      (!lang && /^\s*(?:graph|flowchart)\s+(?:TD|TB|BT|RL|LR)\b/m.test(content));
    if (isMermaid) {
      fences.push(`<pre class="mermaid">${esc(sanitizeMermaid(content))}</pre>`);
    } else {
      fences.push(`<pre><code>${esc(content)}</code></pre>`);
    }
    return `\n\n%%FENCE${fences.length - 1}%%\n\n`;
  });
  const lines = text.split("\n");
  const html = [];
  let i = 0;
  const isFence = (line) => line.trim().match(/^%%FENCE(\d+)%%$/);
  const isMermaidStart = (line) => /^\s*(?:graph|flowchart)\s+(?:TD|TB|BT|RL|LR)\b/.test(line);
  const isList = (line) => /^\s*[-*] /.test(line);
  const isOl = (line) => /^\s*\d+\. /.test(line);
  const isHeading = (line) => /^#{1,6}\s+/.test(line);
  const isStep = (line) => /^\*\*\d+\.\s+.+\*\*$/.test(line.trim());
  const isTableRow = (line) => /\|/.test(line.trim()) && line.trim().length > 1;
  const isTableSep = (line) => {
    const trimmed = line.trim();
    if (!trimmed.includes("-") || !trimmed.includes("|")) return false;
    const cells = trimmed.replace(/^\|/, "").replace(/\|$/, "").split("|");
    return cells.length > 0 && cells.every(c => /^\s*:?-+[:]?\s*$/.test(c));
  };
  const isTableStart = (idx) =>
    idx < lines.length &&
    isTableRow(lines[idx]) &&
    idx + 1 < lines.length &&
    isTableSep(lines[idx + 1]);
  while (i < lines.length) {
    const prevI = i;
    const line = lines[i];
    const fence = isFence(line);
    if (fence) { html.push(fences[Number(fence[1])]); i += 1; continue; }
    if (!line.trim()) { i += 1; continue; }
    if (isMermaidStart(line)) {
      const mLines = [line];
      i += 1;
      while (
        i < lines.length &&
        !isHeading(lines[i]) &&
        !isFence(lines[i]) &&
        !/^---+$/.test(lines[i].trim())
      ) {
        if (!lines[i].trim()) {
          if (
            i + 1 < lines.length &&
            /^\s+(?:\w+|subgraph\b|end\b|style\b|classDef\b|class\b|linkStyle\b|direction\b)/.test(lines[i + 1])
          ) {
            i += 1;
            continue;
          }
          break;
        }
        mLines.push(lines[i]);
        i += 1;
      }
      html.push(`<pre class="mermaid">${esc(sanitizeMermaid(mLines.join("\n")))}</pre>`);
      continue;
    }
    if (/^---+$/.test(line.trim())) { html.push("<hr/>"); i += 1; continue; }
    if (isHeading(line)) {
      const level = Math.min(6, line.match(/^#+/)[0].length);
      html.push(`<h${level}>${inlineMd(line.replace(/^#+\s+/, ""))}</h${level}>`);
      i += 1; continue;
    }
    if (isStep(line)) {
      html.push(`<h3>${inlineMd(line.trim())}</h3>`);
      i += 1; continue;
    }
    if (isList(line)) {
      html.push("<ul>");
      while (i < lines.length && isList(lines[i])) {
        html.push(`<li>${inlineMd(lines[i].replace(/^\s*[-*] /, ""))}</li>`);
        i += 1;
      }
      html.push("</ul>");
      continue;
    }
    if (isOl(line)) {
      html.push("<ol>");
      while (i < lines.length && isOl(lines[i])) {
        html.push(`<li>${inlineMd(lines[i].replace(/^\s*\d+\. /, ""))}</li>`);
        i += 1;
      }
      html.push("</ol>");
      continue;
    }
    if (isTableStart(i)) {
      const headers = parseTableRow(line);
      i += 2;
      let tbl = `<table class="cu-md-table"><thead><tr>`;
      headers.forEach(h => { tbl += `<th>${inlineMd(h)}</th>`; });
      tbl += `</tr></thead><tbody>`;
      while (i < lines.length && isTableRow(lines[i]) && !isFence(lines[i])) {
        const cells = parseTableRow(lines[i]);
        tbl += `<tr>`;
        cells.forEach(c => { tbl += `<td>${inlineMd(c)}</td>`; });
        tbl += `</tr>`;
        i += 1;
      }
      tbl += `</tbody></table>`;
      html.push(tbl);
      continue;
    }
    const para = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !isHeading(lines[i]) &&
      !isList(lines[i]) &&
      !isOl(lines[i]) &&
      !isFence(lines[i]) &&
      !isMermaidStart(lines[i]) &&
      !isStep(lines[i]) &&
      !isTableStart(i) &&
      !/^---+$/.test(lines[i].trim())
    ) {
      para.push(lines[i]);
      i += 1;
    }
    if (i === prevI) {
      para.push(lines[i]);
      i += 1;
    }
    html.push(`<p>${inlineMd(para.join(" "))}</p>`);
  }
  return `<div class="cu-md">${html.join("")}</div>`;
}

function parseCsv(text) {
  const rows = [];
  let row = [], field = "", inQuotes = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (ch === '"') { inQuotes = false; }
      else { field += ch; }
    } else {
      if (ch === '"') {
        inQuotes = true;
      } else if (ch === ',') {
        row.push(field.trim()); field = "";
      } else if (ch === '\r' && text[i + 1] === '\n') {
        row.push(field.trim()); field = "";
        if (row.some(f => f !== "")) rows.push(row);
        row = []; i++;
      } else if (ch === '\n') {
        row.push(field.trim()); field = "";
        if (row.some(f => f !== "")) rows.push(row);
        row = [];
      } else {
        field += ch;
      }
    }
  }
  row.push(field.trim());
  if (row.some(f => f !== "")) rows.push(row);
  return rows;
}

let _typewriterTimer = null;

function typewriter(el, fullText, onDone) {
  if (_typewriterTimer) { clearInterval(_typewriterTimer); _typewriterTimer = null; }
  const tokens = fullText.split(/(\s+)/);
  const chunkSize = Math.max(1, Math.ceil(tokens.length / 80));
  let idx = 0;
  _typewriterTimer = setInterval(() => {
    idx = Math.min(idx + chunkSize, tokens.length);
    el.innerHTML = renderMarkdown(tokens.slice(0, idx).join(""));
    $("slider-chat-log").scrollTop = $("slider-chat-log").scrollHeight;
    if (idx >= tokens.length) {
      clearInterval(_typewriterTimer);
      _typewriterTimer = null;
      runMermaid(el);
      if (onDone) onDone();
    }
  }, 30);
}

const banner = (msg, danger) => {
  const target = $("banner");
  target.setAttribute("role", danger ? "alert" : "status");
  target.setAttribute("aria-live", danger ? "assertive" : "polite");
  target.innerHTML = msg
    ? `<div class="cu-note${danger ? "" : " cu-note-info"}">${esc(msg)}</div>`
    : "";
};

function isBusy() {
  return Boolean(state.deleting || state.thinking);
}

function renderThinkingBar() {
  const active = state.deleting || state.thinking;
  const bar = $("thinking-bar");
  if (!active) {
    bar.classList.add("hidden");
    $("slider-send").disabled = false;
    $("start-analysis").disabled = false;
    return;
  }
  bar.classList.remove("hidden");
  $("thinking-label").textContent = active.label || "Thinking";
  $("thinking-status").textContent = active.status || "Working on your request…";
  $("slider-send").disabled = true;
  $("start-analysis").disabled = true;
}

function setThinking(info) {
  state.thinking = info;
  renderThinkingBar();
}

function setDeleting(info) {
  state.deleting = info;
  renderThinkingBar();
}

function getCookie(name) {
  const matchIn = (raw) => (raw || "").match(new RegExp("(?:^|;\\s*)" + name + "=([^;]*)"));
  let m = matchIn(document.cookie);
  if (!m && window.parent && window.parent !== window) {
    try { m = matchIn(window.parent.document.cookie); } catch {}
  }
  return m ? decodeURIComponent(m[1]) : "";
}
function formatApiError(res, text) {
  let detail = "";
  if (text) {
    try {
      const parsed = JSON.parse(text);
      if (typeof parsed?.detail === "string") {
        detail = parsed.detail;
      } else if (Array.isArray(parsed?.detail)) {
        detail = parsed.detail.map((d) => d?.msg || String(d)).filter(Boolean).join("; ");
      } else if (typeof parsed?.message === "string") {
        detail = parsed.message;
      }
    } catch {
      detail = text.trim();
    }
  }
  if (!detail) detail = res.statusText || `Request failed (HTTP ${res.status})`;
  if (res.status === 401 || res.status === 403) {
    return `${detail} — Your OpenShift session may have expired. Refresh or sign in again.`;
  }
  if (res.status === 502 || res.status === 503 || res.status === 504) {
    return `${detail} — The cluster backend is temporarily unreachable. Check pod status or retry in a moment.`;
  }
  return detail;
}

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  const csrf = getCookie("csrf-token");
  if (csrf) headers["X-CSRFToken"] = csrf;
  if (state.namespace) headers["X-CU-Namespace"] = state.namespace;
  const relPath = String(path || "").replace(/^\/+/, "");
  const res = await fetch(relPath, { credentials: "same-origin", ...opts, headers });
  const text = await res.text();
  if (!res.ok) throw new Error(formatApiError(res, text));
  return text ? JSON.parse(text) : {};
}
function shortName(url) { return url.replace(/\/$/, "").split("/").pop(); }
function repoKey(r) { return `${r.git_repo}|${r.git_branch}`; }
function selectedRepos() { return state.repos.filter((r) => state.selected.has(repoKey(r))); }
const MAX_GIT_SLUG_LEN = 200;
const MAX_REPO_PREFIX_LEN = 150;

function fnv1a32Hex(str) {
  // Matches utils/pipeline_utils.py _fnv1a_32_hex so UI index matching aligns with MLflow git_slug tags.
  let encoded;
  try {
    encoded = encodeURIComponent(str);
  } catch {
    encoded = encodeURIComponent(String(str).replace(/[\uD800-\uDFFF]/g, "\uFFFD"));
  }
  let hashVal = 0x811c9dc5;
  for (let i = 0; i < encoded.length; i += 1) {
    let byte;
    if (encoded.charCodeAt(i) === 37) {
      byte = parseInt(encoded.slice(i + 1, i + 3), 16);
      i += 2;
    } else {
      byte = encoded.charCodeAt(i);
    }
    hashVal = Math.imul(hashVal ^ byte, 0x01000193) >>> 0;
  }
  return hashVal.toString(16).padStart(8, "0");
}

function isCleanBranchSegment(branch, maxLen) {
  return (
    branch.length > 0
    && branch.length <= maxLen
    && /^[A-Za-z0-9._-]+$/.test(branch)
    && !branch.includes("..")
    && !branch.startsWith(".")
    && !branch.endsWith(".")
  );
}

function formatBranchSlug(branch, maxLen = MAX_GIT_SLUG_LEN, defaultBranch = "master") {
  const raw = (branch == null ? "" : String(branch)).trim() || defaultBranch;
  if (isCleanBranchSegment(raw, maxLen)) return raw;

  const digest = fnv1a32Hex(raw);
  if (maxLen <= digest.length) return digest.slice(0, Math.max(1, maxLen));

  const stemBudget = Math.max(0, maxLen - digest.length - 1);
  const safeChars = raw.replace(/[^A-Za-z0-9._-]/g, "-");
  const collapsedDots = safeChars.replace(/\.{2,}/g, ".").replace(/^\.+|\.+$/g, "");
  const stem = collapsedDots.slice(0, stemBudget).replace(/\.+$/g, "");
  return stem ? `${stem}-${digest}` : digest;
}

function formatRepoPrefix(rawPrefix) {
  if (rawPrefix.length <= MAX_REPO_PREFIX_LEN) return rawPrefix;
  const trimmed = rawPrefix.slice(0, 140).replace(/\.+$/g, "");
  return `${trimmed}-${fnv1a32Hex(rawPrefix)}-`;
}

function gitSlug(url, branch = "master") {
  const trimmed = String(url || "").trim();
  if (!trimmed) return "";

  let rawPath = trimmed;
  try {
    rawPath = new URL(trimmed).pathname;
  } catch {
    rawPath = trimmed;
  }

  const cleanPath = rawPath.replace(/^\/+|\/+$/g, "").replace(/\.git$/, "");
  const parts = cleanPath.split("/");
  if (parts.length >= 2) {
    const owner = parts[parts.length - 2];
    const repoName = parts[parts.length - 1];
    const prefix = formatRepoPrefix(`${owner}-${repoName}-`);
    return `${prefix}${formatBranchSlug(branch, MAX_GIT_SLUG_LEN - prefix.length, "master")}`;
  }

  const singleName = parts[0] || "";
  if (!singleName) return "";
  const prefix = formatRepoPrefix(`${singleName}-`);
  return `${prefix}${formatBranchSlug(branch, MAX_GIT_SLUG_LEN - prefix.length, "main")}`;
}
function prettyRelativeDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 10);
  const now = new Date();
  const isToday = d.getFullYear() === now.getFullYear()
    && d.getMonth() === now.getMonth()
    && d.getDate() === now.getDate();
  if (isToday) {
    const diffMs = now - d;
    const hours = Math.floor(diffMs / 3600000);
    const mins = Math.floor(diffMs / 60000);
    if (hours >= 1) return `${hours} hour${hours === 1 ? "" : "s"} ago`;
    if (mins >= 1) return `${mins} min${mins === 1 ? "" : "s"} ago`;
    return "just now";
  }
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
function prettyDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 10);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
function showTab(name) {
  state.activeTab = name;
  const highlightTab = name === "analysis" ? "runs" : name;
  document.querySelectorAll(".cu-nav-item").forEach((navButton) => {
    const isActive = navButton.dataset.tab === highlightTab;
    navButton.classList.toggle("active", isActive);
    if (isActive) navButton.setAttribute("aria-current", "page");
    else navButton.removeAttribute("aria-current");
  });
  ["repos", "runs", "analysis", "pricing"].forEach((tabName) => {
    const tabElement = $("tab-" + tabName);
    if (tabElement) tabElement.classList.toggle("hidden", tabName !== name);
  });
  if (name === "analysis") {
    const analysisTab = $("tab-analysis");
    analysisTab.classList.remove("cu-animate-in");
    void analysisTab.offsetWidth;
    analysisTab.classList.add("cu-animate-in");
  }
  if (name === "pricing" && !state.modelPricingLoaded) {
    loadModelPricing();
  }
}

function formatUsdPer1M(amount) {
  const numericAmount = Number(amount ?? 0);
  if (!isFinite(numericAmount)) return "$0.00";
  return "$" + numericAmount.toFixed(4).replace(/(\.\d{2})0+$/, "$1").replace(/(\.\d{2}\d*?[1-9])0+$/, "$1");
}

function pricingSourceChip(entry) {
  if (entry.source === "custom") return '<span class="cu-chip indexed">Custom</span>';
  if (entry.source === "override") return '<span class="cu-chip uploaded">Overridden</span>';
  if (entry.source === "env") return '<span class="cu-chip default">Env Override</span>';
  return '<span class="cu-chip">Built-in</span>';
}

function renderModelPricing() {
  const pricingTableBody = $("pricing-list");
  if (!pricingTableBody) return;
  const searchQuery = ($("pricing-search")?.value || "").trim().toLowerCase();
  const categoryFilter = ($("pricing-category")?.value || "all").trim().toLowerCase();

  if (state.modelPricingDefaults && $("pricing-defaults-note")) {
    const chatDefaults = state.modelPricingDefaults.chat || { input_per_1m: 2.0, output_per_1m: 8.0 };
    const embeddingDefaults = state.modelPricingDefaults.embedding || { input_per_1m: 0.2, output_per_1m: 0.0 };
    $("pricing-defaults-note").textContent =
      `Unmatched model fallback — Chat: ${formatUsdPer1M(chatDefaults.input_per_1m)} input / ${formatUsdPer1M(chatDefaults.output_per_1m)} output per 1M · ` +
      `Embedding: ${formatUsdPer1M(embeddingDefaults.input_per_1m)} input per 1M (${state.modelPricing.length} models in catalog)`;
  }

  const filteredModels = (state.modelPricing || []).filter((item) => {
    if (categoryFilter !== "all" && item.category !== categoryFilter) return false;
    if (!searchQuery) return true;
    const aliasesText = (item.aliases || []).join(" ").toLowerCase();
    return (
      String(item.model || "").toLowerCase().includes(searchQuery)
      || String(item.provider || "").toLowerCase().includes(searchQuery)
      || aliasesText.includes(searchQuery)
    );
  });

  if (!filteredModels.length) {
    pricingTableBody.innerHTML = `<tr><td colspan="6" class="cu-muted" style="padding:0.75rem 0.9rem">No matching models found.</td></tr>`;
    return;
  }

  pricingTableBody.innerHTML = filteredModels.map((item) => {
    const aliasSummary = item.aliases && item.aliases.length
      ? ` · aliases: ${item.aliases.slice(0, 3).join(", ")}${item.aliases.length > 3 ? ` (+${item.aliases.length - 3})` : ""}`
      : "";
    const editButtonAttributes = item.source === "env"
      ? ' disabled title="Managed by MODEL_PRICING_OVERRIDES or MODEL_PRICING_FILE"'
      : "";
    const actionButtonHtml = item.source === "override"
      ? `<button type="button" class="cu-pricing-reset" data-model="${esc(item.model)}" title="Reset to built-in default (${formatUsdPer1M(item.builtin_input_per_1m)} / ${formatUsdPer1M(item.builtin_output_per_1m)})">Reset</button>`
      : item.source === "custom"
        ? `<button type="button" class="cu-pricing-delete" data-model="${esc(item.model)}" title="Delete custom model">Delete</button>`
        : "";
    return `<tr>
      <td>
        <span class="cu-index-title">${esc(item.model)}</span>
        <div class="cu-index-owner">${esc(item.provider || "Custom")}${esc(aliasSummary)}</div>
      </td>
      <td><span class="cu-chip">${esc(item.category === "embedding" ? "Embedding" : "Chat")}</span></td>
      <td><strong>${esc(formatUsdPer1M(item.input_per_1m))}</strong></td>
      <td>${item.category === "embedding" && Number(item.output_per_1m) === 0 ? '<span class="cu-muted">—</span>' : `<strong>${esc(formatUsdPer1M(item.output_per_1m))}</strong>`}</td>
      <td>${pricingSourceChip(item)}</td>
      <td>
        <div class="cu-run-list-actions">
          <button type="button" class="cu-pricing-edit" data-model="${esc(item.model)}"${editButtonAttributes}>Edit</button>
          ${actionButtonHtml}
        </div>
      </td>
    </tr>`;
  }).join("");
}

async function loadModelPricing() {
  try {
    const catalogResponse = await api("/api/v2/model-pricing");
    state.modelPricing = Array.isArray(catalogResponse.models) ? catalogResponse.models : [];
    state.modelPricingDefaults = catalogResponse.defaults || null;
    state.modelPricingLoaded = true;
    renderModelPricing();
  } catch (error) {
    banner(String(error.message || error), true);
  }
}

function openPricingModal(existingEntry = null) {
  state.editingPricingModel = existingEntry ? existingEntry.model : null;
  $("pricing-error").classList.add("hidden");
  $("pricing-error").textContent = "";
  if (existingEntry) {
    $("pricing-modal-title").textContent = "Edit Model Pricing";
    $("pricing-model-id").value = existingEntry.model || "";
    $("pricing-model-id").disabled = true;
    $("pricing-provider").value = existingEntry.provider || "";
    $("pricing-type").value = existingEntry.category === "embedding" ? "embedding" : "chat";
    $("pricing-input").value = String(existingEntry.input_per_1m ?? 0);
    $("pricing-output").value = String(existingEntry.output_per_1m ?? 0);
    $("pricing-aliases").value = (existingEntry.aliases || []).join(", ");
  } else {
    $("pricing-modal-title").textContent = "Add / Override Model Pricing";
    $("pricing-model-id").value = "";
    $("pricing-model-id").disabled = false;
    $("pricing-provider").value = "";
    $("pricing-type").value = "chat";
    $("pricing-input").value = "";
    $("pricing-output").value = "";
    $("pricing-aliases").value = "";
  }
  openDialog($("pricing-modal"), $("pricing-model-id").disabled ? $("pricing-input") : $("pricing-model-id"));
}

function closePricingModal() {
  closeDialog($("pricing-modal"));
  $("pricing-model-id").disabled = false;
  $("pricing-error").classList.add("hidden");
  $("pricing-error").textContent = "";
  state.editingPricingModel = null;
}

async function saveModelPricing() {
  const saveButton = $("pricing-save");
  if (saveButton.disabled) return;
  const model = (state.editingPricingModel || $("pricing-model-id").value || "").trim();
  const provider = ($("pricing-provider").value || "").trim() || "Custom";
  const category = ($("pricing-type").value || "chat").trim().toLowerCase();
  const rawInput = ($("pricing-input").value || "").trim();
  const rawOutput = ($("pricing-output").value || "").trim();
  const aliases = ($("pricing-aliases").value || "")
    .split(",")
    .map((alias) => alias.trim())
    .filter(Boolean);

  if (!model) {
    $("pricing-error").textContent = "Model ID is required.";
    $("pricing-error").classList.remove("hidden");
    return;
  }
  const inputPer1M = rawInput === "" ? NaN : Number(rawInput);
  if (!isFinite(inputPer1M) || inputPer1M < 0) {
    $("pricing-error").textContent = "Input cost per 1M tokens must be a number >= 0.";
    $("pricing-error").classList.remove("hidden");
    return;
  }
  const outputPer1M = rawOutput === "" && category === "embedding" ? 0 : (rawOutput === "" ? NaN : Number(rawOutput));
  if (!isFinite(outputPer1M) || outputPer1M < 0) {
    $("pricing-error").textContent = "Output cost per 1M tokens must be a number >= 0.";
    $("pricing-error").classList.remove("hidden");
    return;
  }

  $("pricing-error").classList.add("hidden");
  saveButton.disabled = true;
  try {
    const updatedCatalog = await api("/api/v2/model-pricing", {
      method: "POST",
      body: JSON.stringify({
        model,
        provider,
        category,
        input_per_1m: inputPer1M,
        output_per_1m: outputPer1M,
        aliases,
      }),
    });
    state.modelPricing = Array.isArray(updatedCatalog.models) ? updatedCatalog.models : [];
    state.modelPricingDefaults = updatedCatalog.defaults || state.modelPricingDefaults;
    state.modelPricingLoaded = true;
    closePricingModal();
    renderModelPricing();
  } catch (error) {
    $("pricing-error").textContent = String(error.message || error);
    $("pricing-error").classList.remove("hidden");
  } finally {
    saveButton.disabled = false;
  }
}

let pendingDeletePricing = null;

function openDeletePricingModal(modelId, isReset) {
  pendingDeletePricing = { modelId, isReset };
  $("delete-pricing-title").textContent = isReset ? "Reset Model Pricing" : "Delete Custom Model";
  $("delete-pricing-target").innerHTML = `<strong>${esc(modelId)}</strong>`;
  $("delete-pricing-desc").textContent = isReset
    ? "This removes your custom rate override and restores the built-in catalog default."
    : "This permanently removes this custom model from the offline pricing catalog.";
  $("delete-pricing-confirm").textContent = isReset ? "Reset" : "Delete";
  openDialog($("delete-pricing-modal"), $("delete-pricing-cancel"));
}

function closeDeletePricingModal(restoreFocus = true) {
  closeDialog($("delete-pricing-modal"), restoreFocus);
  pendingDeletePricing = null;
}

async function removeOrResetModelPricing(modelId, isReset = false) {
  if (!modelId) return;
  try {
    const queryParams = new URLSearchParams({ model: modelId });
    const updatedCatalog = await api(`/api/v2/model-pricing?${queryParams.toString()}`, { method: "DELETE" });
    state.modelPricing = Array.isArray(updatedCatalog.models) ? updatedCatalog.models : [];
    state.modelPricingDefaults = updatedCatalog.defaults || state.modelPricingDefaults;
    renderModelPricing();
    banner(isReset ? `Reset pricing for ${modelId} to built-in defaults.` : `Deleted custom model ${modelId}.`);
  } catch (error) {
    banner(String(error.message || error), true);
  }
}

function buildRunDetailUrl(runId, gitRepo, gitBranch, projectSlug, multiRepo = false, scanMode = "") {
  const qs = new URLSearchParams();
  if (scanMode === "single-repo-with-context") {
    qs.set("scan_mode", "single-repo-with-context");
    if (gitRepo) {
      qs.set("git_repo", gitRepo);
      if (gitBranch) qs.set("git_branch", gitBranch);
    }
    if (projectSlug) qs.set("project_slug", projectSlug);
  } else if (gitRepo) {
    qs.set("git_repo", gitRepo);
    if (gitBranch) qs.set("git_branch", gitBranch);
  } else if (projectSlug || multiRepo) {
    qs.set("multi_repo", "true");
    if (projectSlug) qs.set("project_slug", projectSlug);
  }
  const query = qs.toString();
  return `/api/v2/pipelines/runs/${encodeURIComponent(runId)}${query ? `?${query}` : ""}`;
}

function formatReportHeading(gitRepo, gitBranch, projectSlug) {
  return gitRepo
    ? `${shortName(gitRepo).replace(/\.git$/, "")} @ ${gitBranch || "main"}`
    : projectSlug
      ? `Combined repos (${projectSlug})`
      : "Combined repos";
}

function downloadBlob(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

async function downloadReportAsPdf(markdown, baseFilename, title = "", subtitle = "") {
  const staging = document.createElement("div");
  staging.className = "cu-md";
  staging.style.cssText = "position:fixed;left:-10000px;top:0;width:760px;opacity:0;pointer-events:none";
  document.body.appendChild(staging);
  let renderedHtml = "";
  try {
    try {
      staging.innerHTML = renderMarkdown(markdown);
      await runMermaid(staging);
    } catch (err) {
      staging.innerHTML = `<pre><code>${esc(markdown)}</code></pre>`;
    }
    renderedHtml = staging.innerHTML;
  } finally {
    staging.remove();
  }

  document.getElementById("cu-pdf-print-frame")?.remove();
  const frame = document.createElement("iframe");
  frame.id = "cu-pdf-print-frame";
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;opacity:0;pointer-events:none;border:0";
  document.body.appendChild(frame);

  const safeTitle = String(baseFilename || "analysis_report").replace(/\.pdf$/i, "");
  const headerHtml = (title || subtitle)
    ? `<header class="pdf-meta">` +
        (title ? `<div class="pdf-meta-title">${esc(title)}</div>` : "") +
        (subtitle ? `<div class="pdf-meta-sub">${esc(subtitle)}</div>` : "") +
      `</header>`
    : "";

  const doc = frame.contentDocument || frame.contentWindow.document;
  doc.open();
  doc.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(safeTitle)}</title><style>
    @page { size: auto; margin: 14mm 14mm 16mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    html, body { margin: 0; padding: 0; background: #fff; color: #151515; font: 10.5pt/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    .pdf-meta { border-bottom: 2px solid #ee0000; padding-bottom: 6pt; margin-bottom: 14pt; }
    .pdf-meta-title { font-size: 14pt; font-weight: 700; color: #151515; }
    .pdf-meta-sub { font-size: 9.5pt; color: #6a6e73; margin-top: 2pt; }
    .cu-md { line-height: 1.55; overflow-wrap: anywhere; }
    .cu-md > *:first-child { margin-top: 0; }
    h1, h2, h3, h4, h5, h6 { color: #151515; font-weight: 600; line-height: 1.3; margin: 14pt 0 5pt; break-after: avoid; page-break-after: avoid; }
    h1 { font-size: 15.5pt; }
    h2 { font-size: 13pt; border-bottom: 1px solid #d2d2d2; padding-bottom: 3pt; }
    h3 { font-size: 11.5pt; }
    h4, h5, h6 { font-size: 10.5pt; }
    p { margin: 5pt 0; }
    ul, ol { margin: 4pt 0 8pt; padding-left: 18pt; }
    li { margin: 2.5pt 0; }
    a { color: #0066cc; text-decoration: underline; }
    hr { border: 0; border-top: 1px solid #d2d2d2; margin: 12pt 0; }
    code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 8.8pt; background: #f0f0f0; padding: 1pt 3pt; border-radius: 3px; }
    pre { background: #f6f8fa; color: #151515; border: 1px solid #d2d2d2; border-radius: 4px; padding: 8pt 10pt; font-size: 8.5pt; line-height: 1.4; white-space: pre-wrap; word-break: break-word; margin: 8pt 0; }
    pre code { background: none; padding: 0; font-size: inherit; }
    .cu-md-table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 8.8pt; word-break: break-word; }
    .cu-md-table thead { display: table-header-group; }
    .cu-md-table tr { break-inside: avoid; page-break-inside: avoid; }
    .cu-md-table th, .cu-md-table td { border: 1px solid #d2d2d2; padding: 4pt 6pt; text-align: left; vertical-align: top; }
    .cu-md-table th { background: #f0f4f8; font-weight: 600; }
    .cu-md-table tr:nth-child(even) td { background: #f9fbfd; }
    .cu-mermaid-diagram { margin: 10pt 0; text-align: center; break-inside: avoid; page-break-inside: avoid; }
    .cu-mermaid-diagram svg { max-width: 100% !important; height: auto !important; }
    .cu-diagram-err-box { margin: 8pt 0; border: 1px solid #f0ab00; border-left: 4px solid #f0ab00; background: #fffbe6; padding: 8pt 10pt; break-inside: avoid; page-break-inside: avoid; }
    .cu-diagram-err-header { color: #8a5d00; font-weight: 700; font-size: 9.5pt; margin-bottom: 3pt; }
    .cu-diagram-err-msg { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 8.5pt; white-space: pre-wrap; }
  </style></head><body>${headerHtml}<article class="cu-md">${renderedHtml}</article></body></html>`);
  doc.close();

  await new Promise((resolve) => setTimeout(resolve, 60));
  const prevTitle = document.title;
  document.title = safeTitle;
  let prevTopTitle = null;
  try {
    if (window.top && window.top !== window && window.top.document) {
      prevTopTitle = window.top.document.title;
      window.top.document.title = safeTitle;
    }
  } catch {}
  const restoreTitles = () => {
    if (document.title === safeTitle) document.title = prevTitle;
    if (prevTopTitle !== null) {
      try {
        if (window.top.document.title === safeTitle) window.top.document.title = prevTopTitle;
      } catch {}
    }
  };
  const win = frame.contentWindow;
  let cleaned = false;
  const cleanup = () => {
    if (cleaned) return;
    cleaned = true;
    restoreTitles();
    setTimeout(() => frame.remove(), 500);
  };
  win.addEventListener("afterprint", cleanup, { once: true });
  win.focus();
  win.print();
  setTimeout(restoreTitles, 2000);
}

async function openReport(runId, runName, gitRepo, gitBranch, projectSlug, scanMode = "") {
  const snap = await api(buildRunDetailUrl(runId, gitRepo, gitBranch, projectSlug, false, scanMode));
  const resolvedScanMode = scanMode || snap.scan_mode || "";
  const isContext = resolvedScanMode === "single-repo-with-context";
  const isMulti = !isContext && !gitRepo && Boolean(projectSlug || (runName || "").startsWith("multi_repo"));
  state.activeReport = { runId, runName, gitRepo, gitBranch, projectSlug, isMulti, scanMode: resolvedScanMode };
  const reportHeading = formatReportHeading(gitRepo, gitBranch, projectSlug);
  $("report-viewer-title").textContent = reportHeading;
  $("report-viewer-subtitle").textContent = isContext && projectSlug
    ? `${runName} · Shared index: ${projectSlug}`
    : runName;

  const matchedRun = state.allRuns.find((r) => r.run_id === runId);
  const ctxCount = isContext && matchedRun?.repos?.length > 1 ? matchedRun.repos.length - 1 : 0;
  const ctxBadge = $("report-context-badge");
  if (ctxBadge) {
    if (isContext) {
      ctxBadge.textContent = ctxCount > 0 ? `+${ctxCount} context` : "With Context";
      ctxBadge.classList.remove("hidden");
    } else {
      ctxBadge.textContent = "";
      ctxBadge.classList.add("hidden");
    }
  }

  const analysisTabBtn = $("report-tab-analysis");
  const overviewTabBtn = $("report-tab-overview");
  const evalTabBtn = $("report-tab-evaluation");
  if (analysisTabBtn) analysisTabBtn.textContent = isContext ? "Focal Migration Report" : "Analysis";
  if (overviewTabBtn) overviewTabBtn.classList.toggle("hidden", !isContext);
  if (evalTabBtn) {
    const skipEval = isContext && !snap.evaluation_report;
    evalTabBtn.disabled = skipEval;
    evalTabBtn.textContent = skipEval ? "Evaluation (Skipped)" : "Analysis Evaluation";
    evalTabBtn.title = skipEval ? "GraphRAG evaluation is skipped for multi-repo context indexes." : "";
  }

  const reports = {
    analysis: snap.analysis_report,
    overview: snap.overview_report,
    evaluation: snap.evaluation_report,
  };
  const queryBtn = $("report-query-code");
  const pdfBtn = $("report-export-pdf");
  const mdBtn = $("report-export-md");
  const tocWrap = $("report-toc");
  const tocList = $("report-toc-list");

  if (queryBtn) {
    queryBtn.onclick = () => openChatSlider(gitRepo || "", gitBranch || "", isMulti, reportHeading, runName || "", projectSlug || "");
  }

  function updateReportHeaderActions(type) {
    const content = reports[type];
    const hasContent = Boolean(content);
    const isEval = type === "evaluation";
    const isOverview = type === "overview";
    const fileSuffix = isOverview ? "ecosystem_overview" : "analysis_report";
    const headingForExport = isOverview && projectSlug ? `${projectSlug} (Ecosystem Overview)` : reportHeading;
    if (pdfBtn) {
      pdfBtn.classList.toggle("hidden", isEval);
      pdfBtn.disabled = !hasContent;
      pdfBtn.onclick = async () => {
        if (!content) return;
        pdfBtn.disabled = true;
        try {
          await downloadReportAsPdf(content, `${runName || runId}_${fileSuffix}.pdf`, headingForExport, runName);
        } catch (e) {
          banner(String(e.message || e), true);
        } finally {
          pdfBtn.disabled = false;
        }
      };
    }
    if (mdBtn) {
      mdBtn.disabled = !hasContent;
      mdBtn.innerHTML = `<svg aria-hidden="true" class="cu-icon" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3"/></svg>${isEval ? "Download CSV" : "Download Markdown"}`;
      mdBtn.onclick = () => {
        if (!content) return;
        downloadBlob(
          content,
          isEval ? `${runName || runId}_evaluation.csv` : `${runName || runId}_${fileSuffix}.md`,
          isEval ? "text/csv" : "text/markdown",
        );
      };
    }
  }

  function buildReportToc() {
    if (!tocWrap || !tocList) return;
    const headings = Array.from($("report-viewer-content").querySelectorAll?.("h1, h2, h3") || []);
    if (headings.length < 3) {
      tocWrap.classList.add("hidden");
      tocList.innerHTML = "";
      return;
    }
    tocList.innerHTML = "";
    headings.forEach((h, i) => {
      const id = `cu-report-sec-${i}`;
      h.id = id;
      const a = document.createElement("a");
      a.href = `#${id}`;
      a.className = `toc-${h.tagName.toLowerCase()}`;
      a.textContent = h.textContent || "";
      a.onclick = (e) => {
        e.preventDefault();
        h.scrollIntoView?.({ behavior: "smooth", block: "start" });
      };
      tocList.appendChild(a);
    });
    tocWrap.classList.remove("hidden");
  }

  function appendReportDl(rawContent, filename) {
    const isPdf = filename.endsWith(".pdf");
    const footer = document.createElement("div");
    footer.className = "cu-bubble-footer";
    const label = isPdf ? "Download report as PDF" : "Download report";
    footer.innerHTML = `<button class="cu-bubble-dl-btn" title="${label}" aria-label="${label}">${iconDownload}</button>`;
    const dlBtn = footer.querySelector("button");
    dlBtn.onclick = async () => {
      if (isPdf) {
        dlBtn.disabled = true;
        try {
          await downloadReportAsPdf(rawContent, filename, reportHeading, runName);
        } catch (e) {
          banner(String(e.message || e), true);
        } finally {
          dlBtn.disabled = false;
        }
        return;
      }
      downloadBlob(rawContent, filename, "text/csv");
    };
    $("report-viewer-content").appendChild(footer);
  }

  function showReportTab(type) {
    $("tab-analysis").querySelectorAll(".cu-report-tab").forEach((t) => {
      const active = t.dataset.report === type;
      t.classList.toggle("active", active);
      t.setAttribute("aria-selected", String(active));
    });
    updateReportHeaderActions(type);
    const content = reports[type];
    if (type === "evaluation") {
      if (tocWrap) tocWrap.classList.add("hidden");
      $("report-viewer-content").innerHTML = "";
      if (!content) {
        $("report-viewer-content").innerHTML = `<p class="cu-muted">No evaluation report available.</p>`;
      } else {
        const csvRows = parseCsv(content);
        if (csvRows.length < 2) {
          $("report-viewer-content").innerHTML = `<p class="cu-muted">No evaluation data.</p>`;
        } else {
          const ANALYSIS_EVALUATION_THRESHOLD = 3;
          const headers = csvRows[0];
          const scoreColIndices = headers.reduce((acc, h, i) => {
            if (h.includes("/v1/score")) acc.push(i);
            return acc;
          }, []);
          const failColIndices = headers.reduce((acc, h, i) => {
            if (h.includes("/v1/score") && !h.includes("answer_similarity")) acc.push(i);
            return acc;
          }, []);
          /* ── Aggregate score summary (server-provided) ── */
          const scores = snap.evaluation_scores;
          if (scores && scores.metrics && scores.metrics.length > 0) {
            const heading = document.createElement("h3");
            heading.style.cssText = "margin:0 0 0.75rem";
            heading.textContent = "Summary";
            $("report-viewer-content").appendChild(heading);
            const summary = document.createElement("div");
            summary.className = "cu-eval-summary";
            summary.innerHTML =
              `<div class="cu-eval-summary-section">` +
                `<h4>Per-Metric Averages (1-5)</h4>` +
                `<div class="cu-eval-chips">` +
                  scores.metrics.map(m =>
                    `<span class="cu-eval-chip"><strong>${esc(m.name)}</strong> ${m.average.toFixed(2)}</span>`
                  ).join("") +
                `</div>` +
              `</div>` +
              `<div class="cu-eval-summary-section">` +
                `<h4>Pass Rate (≥ 3)</h4>` +
                `<div class="cu-eval-chips">` +
                  scores.metrics.filter(m => m.pass_rate_3 != null).map(m =>
                    `<span class="cu-eval-chip"><strong>${esc(m.name)}</strong> ${m.pass_rate_3.toFixed(1)}%</span>`
                  ).join("") +
                  `<span class="cu-eval-chip cu-eval-chip--overall"><strong>Mean</strong> ${scores.average_pass_rate_3.toFixed(1)}%</span>` +
                `</div>` +
              `</div>` +
              `<div class="cu-eval-summary-section">` +
                `<h4>Pass Rate (≥ 4)</h4>` +
                `<div class="cu-eval-chips">` +
                  scores.metrics.filter(m => m.pass_rate_4 != null).map(m =>
                    `<span class="cu-eval-chip"><strong>${esc(m.name)}</strong> ${m.pass_rate_4.toFixed(1)}%</span>`
                  ).join("") +
                  `<span class="cu-eval-chip cu-eval-chip--overall"><strong>Mean</strong> ${scores.average_pass_rate_4.toFixed(1)}%</span>` +
                `</div>` +
              `</div>`;
            $("report-viewer-content").appendChild(summary);
          }

          const gridContainer = document.createElement("div");
          $("report-viewer-content").appendChild(gridContainer);
          new gridjs.Grid({
            columns: headers.map((h, colIdx) => {
              const maxLen = csvRows.reduce((max, row) => Math.max(max, (row[colIdx] || "").length), 0);
              return {
                name: h,
                resizable: true,
                width: `${Math.max(80, Math.min(800, maxLen * 8))}px`,
                formatter: (cell) => {
                  const str = cell == null ? "" : String(cell);
                  if (str.length <= 1200) return str;
                  return gridjs.html(
                    `<span>` +
                    `${esc(str.slice(0, 1200))}` +
                    `<span class="cu-cell-rest" style="display:none">${esc(str.slice(1200))}</span>` +
                    `<a href="#" class="cu-cell-toggle">More</a>` +
                    `</span>`
                  );
                },
              };
            }),
            data: csvRows.slice(1).map(row => {
              const r = row.slice(0, headers.length);
              while (r.length < headers.length) r.push("");
              return r;
            }),
            sort: true,
            search: false,
            pagination: { limit: 20 },
            style: { table: { fontSize: "0.875rem" } },
          }).render(gridContainer);
          gridContainer.addEventListener("click", (e) => {
            const toggle = e.target.closest(".cu-cell-toggle");
            if (!toggle) return;
            e.preventDefault();
            const rest = toggle.previousElementSibling;
            if (!rest) return;
            const hidden = rest.style.display === "none";
            rest.style.display = hidden ? "inline" : "none";
            toggle.textContent = hidden ? "Less" : "More";
          });

          /* ── Highlight rows where any score (except answer_similarity) < threshold ── */
          function highlightFailRows() {
            gridContainer.querySelectorAll("tbody tr").forEach(tr => {
              const tds = tr.querySelectorAll("td");
              const fail = failColIndices.some(i => {
                const td = tds[i];
                if (!td) return false;
                return parseFloat(td.textContent) < ANALYSIS_EVALUATION_THRESHOLD;
              });
              tr.classList.toggle("cu-row-fail", fail);
            });
          }
          const obs = new MutationObserver(highlightFailRows);
          obs.observe(gridContainer, { childList: true, subtree: true });
          setTimeout(highlightFailRows, 200);
          appendReportDl(content, `${runName || "report"}_evaluation_report.csv`);
        }
      }
    } else {
      if (!content) {
        const emptyLabel = type === "overview"
          ? "No ecosystem overview report available."
          : "No analysis report available.";
        $("report-viewer-content").innerHTML = `<p class="cu-muted">${emptyLabel}</p>`;
        if (tocWrap) tocWrap.classList.add("hidden");
      } else {
        try {
          $("report-viewer-content").innerHTML = renderMarkdown(content);
          buildReportToc();
          runMermaid($("report-viewer-content"));
        } catch (err) {
          console.error("Failed to render analysis report:", err);
          const errMsg = (err && err.message) ? err.message : String(err);
          $("report-viewer-content").innerHTML =
            `<div class="cu-diagram-err-box">` +
            `<div class="cu-diagram-err-header">\u26a0 Report rendering error</div>` +
            `<div class="cu-diagram-err-msg">${esc(errMsg)}</div>` +
            `</div>` +
            `<pre><code>${esc(content)}</code></pre>`;
        }
        const pdfSuffix = type === "overview" ? "ecosystem_overview.pdf" : "analysis_report.pdf";
        appendReportDl(content, `${runName || "report"}_${pdfSuffix}`);
      }
    }
  }

  $("tab-analysis").querySelectorAll(".cu-report-tab").forEach((tab) => {
    tab.onclick = () => showReportTab(tab.dataset.report);
  });

  showTab("analysis");
  showReportTab("analysis");
}


const iconExpand = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><line x1="11" y1="9" x2="8" y2="9"/></svg>`;
const iconDownload = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`;

const PIPELINE_STAGES = [
  { key: "datagen", label: "Data Gen", match: /data\s*gen|clon|benchmark/i },
  { key: "indexing", label: "Indexing", match: /index|graphrag/i },
  { key: "analysis", label: "Analysis", match: /analy|report/i },
  { key: "eval", label: "Evaluation", match: /eval|judge/i },
];

function formatElapsed(startIso) {
  if (!startIso) return "";
  const ms = Date.now() - new Date(startIso).getTime();
  if (!isFinite(ms) || ms < 0) return "";
  const mins = Math.floor(ms / 60000);
  if (mins < 1) return "<1m";
  const hrs = Math.floor(mins / 60);
  return hrs > 0 ? `${hrs}h ${mins % 60}m` : `${mins}m`;
}

function renderStageStepper(stageLabel, startIso) {
  let activeIdx = PIPELINE_STAGES.findIndex((s) => s.match.test(stageLabel || ""));
  if (activeIdx < 0) activeIdx = 0;
  const elapsed = formatElapsed(startIso);
  const stepsHtml = PIPELINE_STAGES.map((s, idx) => {
    const cls = idx < activeIdx ? "done" : idx === activeIdx ? "active" : "";
    const prefix = idx < activeIdx ? "✓ " : "";
    return `<span class="cu-stage-step ${cls}">${prefix}${s.label}</span>`;
  }).join("");
  const elapsedHtml = elapsed ? `<span class="cu-stage-elapsed">${esc(elapsed)} elapsed</span>` : "";
  return `<div class="cu-run-stage">Stage: <span class="cu-run-stage-name">${esc(stageLabel)}</span></div><div class="cu-stage-stepper" aria-label="Pipeline progress">${stepsHtml}${elapsedHtml}</div>`;
}

function runListCard(run) {
  const succeeded = run.status === "Succeeded" || run.status === "Skipped";
  const isContext = (
    run.scan_mode === "single-repo-with-context"
    || (run.name || "").startsWith("single_repo_with_context")
    || (run.name || "").startsWith("single-repo-with-context")
  );
  const scanMode = isContext ? "single-repo-with-context" : "";
  const isMulti = !isContext && (Boolean(run.multi_repo) || (run.name || "").startsWith("multi_repo"));
  const projectSlug = run.project_slug || "";
  const title = isMulti
    ? (projectSlug ? `Combined repos (${projectSlug})` : "Combined repos")
    : run.git_repo ? shortName(run.git_repo).replace(/\.git$/, "") : (run.git_slug || run.name);
  const started = run.start_time ? esc(prettyRelativeDate(run.start_time)) : "—";
  const storedRepos = run.repos || null;
  const repoList = storedRepos && storedRepos.length
    ? storedRepos.map((r) => esc(r.git_repo))
    : isMulti
      ? []
      : run.git_repo
        ? [esc(run.git_repo)]
        : [];
  const contextSiblings = isContext && storedRepos && storedRepos.length
    ? storedRepos.filter((r) => !(r.git_repo === run.git_repo && (r.git_branch || "main") === (run.git_branch || "main")))
    : [];
  const contextCount = isContext ? Math.max(contextSiblings.length, Math.max(0, repoList.length - 1)) : 0;
  const contextChip = isContext
    ? ` <span class="cu-chip context">${contextCount > 0 ? `+${contextCount} context` : "context"}</span>`
    : "";
  let repoCell = "";
  if (isContext) {
    const focalText = run.git_repo ? `<strong>Focal:</strong> ${esc(shortName(run.git_repo).replace(/\.git$/, ""))} @ ${esc(run.git_branch || "main")}` : "";
    const ctxNames = contextSiblings.map((r) => esc(shortName(r.git_repo).replace(/\.git$/, ""))).join(", ");
    const ctxText = ctxNames ? `<br/><strong>Context:</strong> ${ctxNames}` : "";
    repoCell = `${focalText}${ctxText}`;
  } else {
    const visibleCount = isMulti ? 1 : 2;
    const visibleRepos = repoList.slice(0, visibleCount).join("<br/>");
    const hiddenRepos = repoList.length > visibleCount
      ? `<span class="cu-repo-overflow" style="display:none">${repoList.slice(visibleCount).map((r) => "<br/>" + r).join("")}</span>`
        + `<br/><a href="#" class="cu-repo-toggle" data-total="${repoList.length}" style="font-size:0.8rem">${isMulti ? `Show all (${repoList.length})` : `More (${repoList.length - visibleCount})`}</a>`
      : "";
    repoCell = repoList.length
      ? visibleRepos + hiddenRepos
      : isMulti ? "<i>Combined repos</i>" : "";
  }
  const inProgress = run.status === "Running" || run.status === "Pending";
  const stageLabel = inProgress
    ? (run.current_stage || (run.status === "Pending" ? "Queued" : "Starting…"))
    : "";
  const stageHtml = stageLabel ? renderStageStepper(stageLabel, run.start_time) : "";
  const titleHtml = succeeded
    ? `<button type="button" class="cu-run-title-btn" data-run-id="${esc(run.run_id)}" data-run-name="${esc(run.name)}" data-git-repo="${esc(run.git_repo || "")}" data-git-branch="${esc(run.git_branch || "")}" data-project-slug="${esc(projectSlug)}" data-scan-mode="${esc(scanMode)}">${esc(title)}</button>${contextChip}`
    : `<span class="cu-index-title">${esc(title)}</span>${contextChip}`;
  return `<tr class="cu-run-row">
    <td>
      <div style="display:flex;align-items:center;gap:0.75rem">
        <input type="radio" name="selected-run" class="cu-radio cu-run-select" aria-label="Select run ${esc(title)}" data-run-id="${esc(run.run_id)}" data-run-name="${esc(run.name)}" data-title="${esc(title)}" data-git-repo="${esc(run.git_repo || "")}" data-git-branch="${esc(run.git_branch || "")}" data-multi-repo="${isMulti}" data-project-slug="${esc(projectSlug)}" data-scan-mode="${esc(scanMode)}" data-succeeded="${succeeded}"/>
        <div>
          ${titleHtml}
          <div class="cu-index-owner" style="font-size:0.8rem">${esc(run.name || "")}</div>
        </div>
      </div>
    </td>
    <td><div class="cu-run-repo-cell${stageHtml ? " has-stage" : ""}"><span class="cu-job-dot ${esc(run.status)}" aria-hidden="true"></span><div class="cu-run-repo-info"><span class="cu-muted" style="font-size:0.85rem">${repoCell}</span>${stageHtml}</div></div></td>
    <td><span class="cu-chip ${succeeded ? "indexed" : (run.status === "Failed" || run.status === "Cancelled") ? "failed" : ""}">${esc(run.status)}</span></td>
    <td><span class="cu-muted" style="font-size:0.8rem">${started}</span></td>
    <td style="text-align:center">${succeeded ? `<button type="button" class="cu-btn-icon cu-run-chat" aria-label="Explore code for ${esc(title)}" data-git-repo="${esc(run.git_repo || '')}" data-git-branch="${esc(run.git_branch || '')}" data-multi-repo="${isMulti}" data-project-slug="${esc(projectSlug)}" data-scan-mode="${esc(scanMode)}" data-run-title="${esc(title)}" data-run-name="${esc(run.name || '')}" data-tooltip="Explore code"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg></button>` : ""}</td>
  </tr>`;
}

function updateRunSelectionNote(cb) {
  const note = $("run-selection-note");
  if (cb) {
    const owner = cb.dataset.runName || "";
    const title = cb.dataset.title || "";
    const label = owner ? `${esc(owner)} @ ${esc(title)}` : esc(title);
    note.innerHTML = `<span class="cu-note-detail">${label}</span>`;
    note.classList.remove("hidden");
  } else {
    note.innerHTML = `<span class="cu-note-detail"><i>None selected</i></span>`;
  }
  note.classList.remove("cu-note-expanded");
  note.classList.toggle("cu-note-overflowing", note.scrollWidth > note.clientWidth);
}

function closeExportMenu() {
  const menu = $("run-export-menu");
  const toggle = $("run-export-toggle");
  if (menu) menu.classList.add("hidden");
  if (toggle) toggle.setAttribute("aria-expanded", "false");
}

function applySelectedRunControls(cb) {
  const selected = Boolean(cb && cb.checked);
  const succeeded = selected && cb.dataset.succeeded === "true";
  state.selectedRunId = selected ? (cb.dataset.runId || null) : null;
  const exportToggle = $("run-export-toggle");
  if (exportToggle) exportToggle.disabled = !(selected && succeeded);
  if (!(selected && succeeded)) closeExportMenu();
  for (const id of ["run-view-report", "run-download-report", "run-download-md-report", "run-rerun", "run-delete"]) {
    const btn = $(id);
    if (!btn) continue;
    btn.disabled = id === "run-delete" ? !selected : !(selected && succeeded);
    btn.dataset.runId = selected ? cb.dataset.runId : "";
    btn.dataset.runName = selected ? cb.dataset.runName : "";
    btn.dataset.title = selected ? (cb.dataset.title || "") : "";
    btn.dataset.gitRepo = selected ? cb.dataset.gitRepo : "";
    btn.dataset.gitBranch = selected ? cb.dataset.gitBranch : "";
    btn.dataset.multiRepo = selected ? (cb.dataset.multiRepo || "false") : "false";
    btn.dataset.projectSlug = selected ? (cb.dataset.projectSlug || "") : "";
    btn.dataset.scanMode = selected ? (cb.dataset.scanMode || "") : "";
  }
  updateRunSelectionNote(selected ? cb : null);
}

function bindRunCards(container) {
  const root = container || document;
  root.querySelectorAll(".cu-run-select").forEach((cb) => {
    cb.addEventListener("change", () => {
      document.querySelectorAll(".cu-run-select").forEach((other) => {
        if (other !== cb) other.checked = false;
      });
      applySelectedRunControls(cb.checked ? cb : null);
    });
  });
  root.querySelectorAll(".cu-run-row").forEach((row) => {
    row.addEventListener("click", (e) => {
      if (e.target?.closest?.("input, a, button, label")) return;
      const radio = row.querySelector?.(".cu-run-select");
      if (radio && !radio.checked) {
        radio.checked = true;
        radio.dispatchEvent(new Event("change"));
      }
    });
  });
  root.querySelectorAll(".cu-run-title-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      try {
        await openReport(btn.dataset.runId, btn.dataset.runName, btn.dataset.gitRepo, btn.dataset.gitBranch, btn.dataset.projectSlug || "", btn.dataset.scanMode || "");
      } catch (e) {
        banner(String(e.message || e), true);
      } finally {
        btn.disabled = false;
      }
    });
  });
  root.querySelectorAll(".cu-repo-toggle").forEach((link) => {
    const totalCount = parseInt(link.dataset.total || "0", 10);
    const collapsedLabel = link.textContent;
    link.addEventListener("click", (e) => {
      e.preventDefault();
      const overflow = link.parentElement.querySelector(".cu-repo-overflow");
      const visible = overflow.style.display !== "none";
      overflow.style.display = visible ? "none" : "inline";
      link.textContent = visible ? collapsedLabel : "Show less";
    });
  });
  root.querySelectorAll(".cu-run-expand").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const origContent = btn.innerHTML;
      btn.disabled = true;
      btn.setAttribute("aria-busy", "true");
      btn.innerHTML = `<svg style="animation:cu-spin 1s linear infinite" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>`;
      try {
        await openReport(btn.dataset.runId, btn.dataset.runName, btn.dataset.gitRepo, btn.dataset.gitBranch, btn.dataset.projectSlug || "");
      } catch (e) {
        banner(String(e.message || e), true);
      } finally {
        btn.disabled = false;
        btn.removeAttribute("aria-busy");
        btn.innerHTML = origContent;
      }
    });
  });
  root.querySelectorAll(".cu-run-download").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const snap = await api(
          buildRunDetailUrl(
            btn.dataset.runId,
            btn.dataset.gitRepo || "",
            btn.dataset.gitBranch || "",
            btn.dataset.projectSlug || "",
          )
        );
        const report = snap.analysis_report;
        if (!report) { banner("No analysis report available.", true); return; }
        const heading = formatReportHeading(
          btn.dataset.gitRepo || "",
          btn.dataset.gitBranch || "",
          btn.dataset.projectSlug || "",
        );
        await downloadReportAsPdf(
          report,
          `${btn.dataset.runName || btn.dataset.runId}_analysis_report.pdf`,
          heading,
          btn.dataset.runName || btn.dataset.runId,
        );
      } catch (e) {
        banner(String(e.message || e), true);
      }
    });
  });
  root.querySelectorAll(".cu-run-chat").forEach((btn) => {
    btn.addEventListener("click", () => {
      openChatSlider(
        btn.dataset.gitRepo || "",
        btn.dataset.gitBranch || "",
        btn.dataset.multiRepo === "true",
        btn.dataset.runTitle || "",
        btn.dataset.runName || "",
        btn.dataset.projectSlug || ""
      );
    });
  });
}

function jobCard(job) {
  const kind = (job.name || "").startsWith("cu-query-") ? "Query" : "Pipeline";
  return `<article class="cu-job-card">
    <span class="cu-job-dot ${esc(job.status)}"></span>
    <div>
      <div class="cu-job-kind">${esc(kind)}</div>
      <div class="cu-job-name">${esc(job.name)}</div>
    </div>
    <span class="cu-chip ${job.status === "Succeeded" || job.status === "Skipped" ? "indexed" : ""}">${esc(job.status)}</span>
  </article>`;
}

let pendingDeleteRepo = null;
let pendingDeleteRun = null;

function openDeleteRunModal(runTarget) {
  if (state.deleting) return;
  pendingDeleteRun = runTarget;
  const heading = runTarget.title || runTarget.runName || runTarget.runId;
  const sub = runTarget.runName && runTarget.runName !== heading ? runTarget.runName : runTarget.runId;
  $("delete-run-target").innerHTML =
    `<strong>${esc(heading)}</strong>` +
    `<div class="cu-muted" style="font-size:0.82rem;margin-top:0.2rem;word-break:break-all">${esc(sub)}</div>`;
  openDialog($("delete-run-modal"), $("delete-run-cancel"), $("run-delete"));
}

function closeDeleteRunModal(restoreFocus = true) {
  closeDialog($("delete-run-modal"), restoreFocus);
  pendingDeleteRun = null;
}

async function deleteRun(runTarget) {
  const runId = runTarget.runId;
  if (!runId || state.deleting) return;
  const idx = state.allRuns.findIndex((r) => r.run_id === runId);
  const removed = idx >= 0 ? state.allRuns[idx] : null;
  const wasSelected = state.selectedRunId === runId;
  if (state.pollRunId === runId) {
    if (state.poll) clearInterval(state.poll);
    state.poll = null;
    state.pollRunId = null;
    if (state.thinking && state.thinking.kind === "pipeline") setThinking(null);
  }
  if ($("report-viewer-subtitle").textContent === (runTarget.runName || runId)) {
    $("report-viewer-title").textContent = "";
    $("report-viewer-subtitle").textContent = "";
    $("report-viewer-content").innerHTML = "";
  }
  _runsMutationSeq += 1;
  if (idx >= 0) state.allRuns.splice(idx, 1);
  if (wasSelected) state.selectedRunId = null;
  renderRunPage(state.runPage);
  syncRunsAutoRefresh();
  banner("");
  setDeleting({
    label: "Deleting run",
    status: "Removing pipeline run and MLflow records…",
    runId,
  });
  try {
    await api(
      buildRunDetailUrl(
        runId,
        runTarget.gitRepo || "",
        runTarget.gitBranch || "",
        runTarget.projectSlug || "",
        runTarget.multiRepo === "true",
      ),
      { method: "DELETE" },
    );
    await load();
    if (!$("banner").textContent) banner("Run deleted.");
  } catch (e) {
    if (removed && !state.allRuns.some((r) => r.run_id === runId)) {
      state.allRuns.splice(Math.min(idx, state.allRuns.length), 0, removed);
    }
    if (wasSelected && !state.selectedRunId) state.selectedRunId = runId;
    renderRunPage(state.runPage);
    syncRunsAutoRefresh();
    banner(String(e.message || e), true);
  } finally {
    setDeleting(null);
  }
}

function openDeleteRepoModal(repo) {
  if (state.deleting) return;
  pendingDeleteRepo = repo;
  const branch = repo.git_branch || "main";
  $("delete-repo-target").innerHTML =
    `<strong>${esc(shortName(repo.git_repo) || repo.git_repo)} @ ${esc(branch)}</strong>` +
    `<div class="cu-muted" style="font-size:0.82rem;margin-top:0.2rem;word-break:break-all">${esc(repo.git_repo)}</div>`;
  openDialog($("delete-repo-modal"), $("delete-repo-cancel"));
}

function closeDeleteRepoModal(restoreFocus = true) {
  closeDialog($("delete-repo-modal"), restoreFocus);
  pendingDeleteRepo = null;
}

async function deleteRepo(repo) {
  const key = repoKey(repo);
  if (state.deleting) return;
  const idx = state.repos.findIndex((r) => repoKey(r) === key);
  if (idx < 0) return;
  const removed = state.repos[idx];
  const wasSelected = state.selected.has(key);
  _runsMutationSeq += 1;
  state.repos.splice(idx, 1);
  state.selected.delete(key);
  renderRepos();
  banner("");
  setDeleting({
    label: "Deleting repository",
    status: "Removing repository, pipeline runs, and MLflow records…",
    repoKey: key,
  });
  try {
    const qs = new URLSearchParams({
      git_repo: removed.git_repo,
      git_branch: removed.git_branch || "main",
    });
    await api(`/api/v2/repositories?${qs.toString()}`, { method: "DELETE" });
    await load();
    if (!$("banner").textContent) banner("Repository deleted.");
    if (state.pollRunId && !state.allRuns.some((r) => r.run_id === state.pollRunId)) {
      if (state.poll) clearInterval(state.poll);
      state.poll = null;
      state.pollRunId = null;
      if (state.thinking && state.thinking.kind === "pipeline") setThinking(null);
    }
  } catch (e) {
    if (!state.repos.some((r) => repoKey(r) === key)) {
      state.repos.splice(Math.min(idx, state.repos.length), 0, removed);
    }
    if (wasSelected) state.selected.add(key);
    renderRepos();
    banner(String(e.message || e), true);
  } finally {
    setDeleting(null);
  }
}

function renderRepos() {
  if (!state.repos.length) {
    $("repo-list").innerHTML = `<div class="cu-muted" style="padding:0.75rem 0.9rem">No repositories configured.</div>`;
    renderSelection();
    return;
  }
  $("repo-list").innerHTML = state.repos.map((r, idx) => {
    const key = repoKey(r);
    const checkId = `repo-check-${idx}`;
    const slug = (shortName(r.git_repo) || "").replace(/\.git$/, "");
    const fullSlug = gitSlug(r.git_repo, r.git_branch || "main");
    const indexed = state.indexes.some((i) => !i.multi_repo && i.indexed && i.git_slug === fullSlug);
    const chips = [
      `<span class="cu-chip">${esc(r.git_branch)}</span>`,
      indexed ? '<span class="cu-chip indexed">indexed</span>' : "",
      `<button type="button" class="cu-repo-delete" data-key="${esc(key)}" title="Delete" aria-label="Delete ${esc(slug || r.git_repo)}"><svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg></button>`,
    ].join("");
    return `<div class="cu-repo">
      <input class="cu-check" id="${checkId}" type="checkbox" data-key="${esc(key)}" ${state.selected.has(key) ? "checked" : ""}/>
      <label class="cu-repo-body" for="${checkId}">
        <span class="cu-repo-title">${esc(slug || r.git_repo)}</span>
        <span class="cu-repo-url-row">
          <span class="cu-repo-url">${esc(r.git_repo)}</span>
          <a class="cu-repo-link" href="${esc(r.git_repo)}" target="_blank" rel="noopener noreferrer" title="Open repository" aria-label="Open repository ${esc(slug || r.git_repo)} in new tab"><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg></a>
        </span>
      </label>
      <span class="cu-chips">${chips}</span>
    </div>`;
  }).join("");
  $("repo-list").querySelectorAll("input.cu-check").forEach((el) => {
    el.addEventListener("change", () => {
      if (el.checked) state.selected.add(el.dataset.key); else state.selected.delete(el.dataset.key);
      renderSelection();
    });
  });
  $("repo-list").querySelectorAll(".cu-repo").forEach((row) => {
    row.addEventListener("click", (e) => {
      if (e.target.closest("input, a, button, label")) return;
      const cb = row.querySelector("input.cu-check");
      if (cb) {
        cb.checked = !cb.checked;
        cb.dispatchEvent(new Event("change"));
      }
    });
  });
  $("repo-list").querySelectorAll(".cu-repo-link").forEach((link) => {
    link.addEventListener("click", (e) => e.stopPropagation());
  });
  $("repo-list").querySelectorAll(".cu-repo-delete").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const target = state.repos.find((r) => repoKey(r) === btn.dataset.key);
      if (target) openDeleteRepoModal(target);
    });
  });
  renderSelection();
}
function renderSelection() {
  const n = selectedRepos().length;
  const mode = n > 1 ? "multi-repo" : "single-repo";
  if (n > 0 && $("banner").dataset.reason === "no-selection") {
    banner("");
    delete $("banner").dataset.reason;
  }
  const repoSummary = n
    ? `<span class="cu-note-detail">${selectedRepos().map((r) => `${esc(shortName(r.git_repo))} @ ${esc(r.git_branch)}`).join(", ")}</span>`
    : "<span class=\"cu-note-detail\"><i>None selected</i></span>";
  const note = $("selection-note");
  note.classList.remove("cu-note-expanded");
  note.innerHTML = repoSummary;
  note.classList.toggle("cu-note-overflowing", note.scrollWidth > note.clientWidth);
  $("open-analyze").disabled = n === 0;
}
function renderChatSelect() {
  $("slider-chat-repo").innerHTML = state.queryable.map((o) =>
    `<option value="${esc(o.key)}">${esc(o.label)}</option>`
  ).join("");
}
function renderChat() {
  if (!state.chat.length && !state.thinking) {
    $("slider-chat-log").innerHTML = `<p class="cu-muted" style="margin-bottom:0.25rem">What would you like to know?</p>
      <p class="cu-muted" style="margin-bottom:0;margin-top:0">Sample queries:</p>
      <div class="cu-actions" style="margin-top:0.25rem">
        <button type="button" class="cu-btn cu-btn-secondary" data-q="What migration order would be recommended when refactoring to reduce breaking changes?">What migration order would be recommended when refactoring to reduce breaking changes?</button>
        <button type="button" class="cu-btn cu-btn-secondary" data-q="Which modules or components would be riskiest to refactor first?">Which modules or components would be riskiest to refactor first?</button>
        <button type="button" class="cu-btn cu-btn-secondary" data-q="What are the data stores in this codebase?">What are the data stores in this codebase?</button>
      </div>`;
    $("slider-chat-log").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => sendQuestion(b.dataset.q)));
    return;
  }
  const animate = state.animateLatest;
  state.animateLatest = false;
  let lastAssistantIdx = -1;
  if (animate) {
    for (let i = state.chat.length - 1; i >= 0; i--) {
      if (state.chat[i].role === "assistant") { lastAssistantIdx = i; break; }
    }
  }
  const dlFooter = (idx) =>
    `<div class="cu-bubble-footer"><button class="cu-bubble-dl-btn" data-chat-dl="${idx}" title="Download response" aria-label="Download response">${iconDownload}</button></div>`;
  const messages = state.chat.map((m, idx) => {
    if (idx === lastAssistantIdx) {
      return `<div class="cu-bubble assistant" id="cu-animating-bubble"></div>`;
    }
    return m.role === "assistant"
      ? `<div class="cu-bubble assistant">${renderMarkdown(m.content)}${dlFooter(idx)}</div>`
      : `<div class="cu-bubble user">${esc(m.content)}</div>`;
  });
  if (state.thinking && state.thinking.kind === "query") {
    messages.push(`<div class="cu-bubble assistant thinking-msg">
      <span class="cu-spinner" aria-hidden="true"></span>
      Running query${state.thinking.status ? " · " + esc(state.thinking.status) : ""}
    </div>`);
  }
  $("slider-chat-log").innerHTML = messages.join("");
  runMermaid($("slider-chat-log"));
  $("slider-chat-log").scrollTop = $("slider-chat-log").scrollHeight;
  if (lastAssistantIdx >= 0) {
    const el = document.getElementById("cu-animating-bubble");
    if (el) typewriter(el, state.chat[lastAssistantIdx].content, () => {
      el.removeAttribute("id");
      const footer = document.createElement("div");
      footer.className = "cu-bubble-footer";
      footer.innerHTML = `<button class="cu-bubble-dl-btn" data-chat-dl="${lastAssistantIdx}" title="Download response" aria-label="Download response">${iconDownload}</button>`;
      el.appendChild(footer);
    });
  }
}

const RUN_PAGE_SIZE = 5;
let _runsRefreshInFlight = false;
let _runsMutationSeq = 0;
let _loadSeq = 0;

function hasInProgressRuns(runs) {
  return (runs || []).some((r) => r.status === "Running" || r.status === "Pending");
}

function renderRunPage(page) {
  const totalPages = Math.max(1, Math.ceil(state.allRuns.length / RUN_PAGE_SIZE));
  const clampedPage = Math.max(0, Math.min(page, totalPages - 1));
  state.runPage = clampedPage;
  const pageRuns = state.allRuns.slice(clampedPage * RUN_PAGE_SIZE, (clampedPage + 1) * RUN_PAGE_SIZE);
  $("run-list").innerHTML = pageRuns.length
    ? pageRuns.map(runListCard).join("")
    : `<tr><td colspan="5" class="cu-muted" style="padding:0.75rem 0.9rem">No runs yet.</td></tr>`;
  const paginator = $("run-paginator");
  if (totalPages <= 1) {
    paginator.innerHTML = "";
  } else {
    paginator.innerHTML =
      `<button type="button" class="cu-btn cu-btn-secondary" id="run-prev"${clampedPage === 0 ? " disabled" : ""}>&#x2039; Prev</button>` +
      `<span class="cu-muted" style="font-size:0.85rem">Page ${clampedPage + 1} of ${totalPages}</span>` +
      `<button type="button" class="cu-btn cu-btn-secondary" id="run-next"${clampedPage >= totalPages - 1 ? " disabled" : ""}>Next &#x203a;</button>`;
    if (clampedPage > 0) $("run-prev").onclick = () => renderRunPage(clampedPage - 1);
    if (clampedPage < totalPages - 1) $("run-next").onclick = () => renderRunPage(clampedPage + 1);
  }
  bindRunCards($("run-list"));
  let restoredCb = null;
  if (state.selectedRunId) {
    $("run-list").querySelectorAll(".cu-run-select").forEach((cb) => {
      if (cb.dataset.runId === state.selectedRunId) {
        cb.checked = true;
        restoredCb = cb;
      }
    });
  }
  if (restoredCb) {
    applySelectedRunControls(restoredCb);
  } else if (!state.allRuns.some((r) => r.run_id === state.selectedRunId)) {
    applySelectedRunControls(null);
  }
}

async function refreshActiveRuns() {
  if (_runsRefreshInFlight || document.hidden || state.deleting) return;
  _runsRefreshInFlight = true;
  const seq = _runsMutationSeq;
  try {
    const prevActiveIds = new Set(
      state.allRuns
        .filter((r) => r.status === "Running" || r.status === "Pending")
        .map((r) => r.run_id)
    );
    const v2runs = await api("/api/v2/pipelines/runs");
    if (state.deleting || seq !== _runsMutationSeq) return;
    state.allRuns = [...(v2runs.runs || [])];
    renderRunPage(state.runPage);
    const newlyFinishedRuns = state.allRuns.filter(
      (r) => prevActiveIds.has(r.run_id) && r.status !== "Running" && r.status !== "Pending"
    );
    if (newlyFinishedRuns.length) {
      const latest = newlyFinishedRuns[0];
      const succeeded = latest.status === "Succeeded" || latest.status === "Skipped";
      const runLabel = latest.project_slug || (latest.git_repo ? shortName(latest.git_repo).replace(/\.git$/, "") : latest.name || latest.run_id);
      banner(
        succeeded ? `Pipeline completed: ${runLabel}` : `Pipeline ${String(latest.status || "failed").toLowerCase()}: ${runLabel}`,
        !succeeded,
      );
      const indexes = await api("/api/indexes").catch(() => null);
      if (state.deleting || seq !== _runsMutationSeq) return;
      if (indexes) {
        state.indexes = indexes.indexes || [];
        state.queryable = indexes.queryable || [];
        renderRepos();
        renderChatSelect();
      }
    }
    syncRunsAutoRefresh();
  } catch {
    // Retry quietly on next tick
  } finally {
    _runsRefreshInFlight = false;
  }
}

function syncRunsAutoRefresh(forceActive = false) {
  const active = forceActive || hasInProgressRuns(state.allRuns);
  if (active && !state.runsRefreshTimer) {
    state.runsRefreshTimer = setInterval(refreshActiveRuns, 8000);
  } else if (!active && state.runsRefreshTimer) {
    clearInterval(state.runsRefreshTimer);
    state.runsRefreshTimer = null;
  }
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden && hasInProgressRuns(state.allRuns)) {
    refreshActiveRuns();
  }
});

async function load() {
  const loadSeq = ++_loadSeq;
  try {
    const [status, indexes, v2runs, nsData] = await Promise.all([
      api("/api/status"),
      api("/api/indexes"),
      api("/api/v2/pipelines/runs").catch(() => null),
      api("/api/namespaces").catch(() => ({ namespaces: [], current: "" })),
    ]);
    if (loadSeq !== _loadSeq) return;
    const nsList = nsData.namespaces || [];
    const nsCurrent = nsData.current || status.namespace || "";
    if (status.llm_benchmark_defaults && typeof status.llm_benchmark_defaults === "object") {
      state.benchmarkDefaults = { ...state.benchmarkDefaults, ...status.llm_benchmark_defaults };
    }
    $("status").className = "cu-status" + (status.ok ? "" : " warn");
    $("status").innerHTML = status.ok
      ? `<div>Connected${nsCurrent ? ` · ${esc(nsCurrent)}` : ""}</div>`
      : `<div>Not connected</div><div>${esc(status.message || "")}</div>`;
    if (nsList.length > 0) {
      const select = $("ns-select");
      select.innerHTML = nsList.map((ns) => `<option value="${esc(ns)}">${esc(ns)}</option>`).join("");
      select.value = nsCurrent;
      $("ns-row").classList.remove("hidden");
    } else {
      $("ns-row").classList.add("hidden");
    }

    state.repos = (indexes.repos || []).filter((r) => repoKey(r) !== state.deleting?.repoKey);
    state.defaultKey = indexes.default_key;
    state.indexes = indexes.indexes || [];
    state.queryable = indexes.queryable || [];
    if (v2runs) {
      state.allRuns = (v2runs.runs || []).filter((r) => r.run_id !== state.deleting?.runId);
    }
    renderRunPage(state.runPage);
    syncRunsAutoRefresh();
    $("run-view-report").onclick = async function() {
      const btn = this;
      if (!btn.dataset.runId) return;
      const origContent = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = `<svg style="animation:cu-spin 1s linear infinite" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg> View Report`;
      try {
        await openReport(btn.dataset.runId, btn.dataset.runName, btn.dataset.gitRepo, btn.dataset.gitBranch, btn.dataset.projectSlug || "", btn.dataset.scanMode || "");
      } catch (e) {
        banner(String(e.message || e), true);
      } finally {
        btn.disabled = false;
        btn.innerHTML = origContent;
      }
    };
    $("run-download-report").onclick = async function() {
      closeExportMenu();
      const btn = this;
      if (!btn.dataset.runId) return;
      const origContent = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = `<svg style="animation:cu-spin 1s linear infinite" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg> Download PDF Report`;
      try {
        const snap = await api(
          buildRunDetailUrl(
            btn.dataset.runId,
            btn.dataset.gitRepo || "",
            btn.dataset.gitBranch || "",
            btn.dataset.projectSlug || "",
            btn.dataset.multiRepo === "true",
            btn.dataset.scanMode || "",
          )
        );
        const report = snap.analysis_report;
        if (!report) { banner("No analysis report available.", true); return; }
        const heading = formatReportHeading(
          btn.dataset.gitRepo || "",
          btn.dataset.gitBranch || "",
          btn.dataset.projectSlug || "",
        );
        await downloadReportAsPdf(
          report,
          `${btn.dataset.runName || btn.dataset.runId}_analysis_report.pdf`,
          heading,
          btn.dataset.runName || btn.dataset.runId,
        );
      } catch (e) {
        banner(String(e.message || e), true);
      } finally {
        btn.disabled = !btn.dataset.runId;
        btn.innerHTML = origContent;
      }
    };
    $("run-download-md-report").onclick = async function() {
      closeExportMenu();
      const btn = this;
      if (!btn.dataset.runId) return;
      const origContent = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = `<svg style="animation:cu-spin 1s linear infinite" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg> Download Markdown Report`;
      try {
        const snap = await api(
          buildRunDetailUrl(
            btn.dataset.runId,
            btn.dataset.gitRepo || "",
            btn.dataset.gitBranch || "",
            btn.dataset.projectSlug || "",
            btn.dataset.multiRepo === "true",
            btn.dataset.scanMode || "",
          )
        );
        const report = snap.analysis_report;
        if (!report) { banner("No analysis report available.", true); return; }
        downloadBlob(
          report,
          `${btn.dataset.runName || btn.dataset.runId}_analysis_report.md`,
          "text/markdown",
        );
      } catch (e) {
        banner(String(e.message || e), true);
      } finally {
        btn.disabled = !btn.dataset.runId;
        btn.innerHTML = origContent;
      }
    };
    $("selection-note").classList.remove("hidden");
    $("selection-note").onclick = () => $("selection-note").classList.toggle("cu-note-expanded");
    $("run-selection-note").classList.remove("hidden");
    $("run-selection-note").onclick = () => $("run-selection-note").classList.toggle("cu-note-expanded");

    renderRepos();
    renderChatSelect();
    renderChat();
    if (!isBusy()) banner("");
  } catch (e) {
    banner(String(e.message || e), true);
  }
}

function cancelActiveQueryPoll() {
  if (state.queryPoll) {
    clearInterval(state.queryPoll);
    state.queryPoll = null;
  }
  state.queryPollToken += 1;
}

function switchChatBucket(key) {
  const bucketKey = key || "default";
  state.activeChatKey = bucketKey;
  if (!state.chatByKey[bucketKey]) state.chatByKey[bucketKey] = [];
  state.chat = state.chatByKey[bucketKey];
}

function pollQuery(queryId) {
  const POLL_INTERVAL_MS = 3000;
  const MAX_POLLS = 200; // 10 minutes
  cancelActiveQueryPoll();
  const token = state.queryPollToken;
  const chatKey = state.activeChatKey;
  let polls = 0;
  const interval = setInterval(async () => {
    if (token !== state.queryPollToken) {
      clearInterval(interval);
      return;
    }
    polls += 1;
    if (polls > MAX_POLLS) {
      clearInterval(interval);
      if (state.queryPoll === interval) state.queryPoll = null;
      if (state.thinking && state.thinking.kind === "query") setThinking(null);
      renderChat();
      banner("Query timed out. The analysis is taking longer than expected.", true);
      return;
    }
    try {
      const snap = await api(`/api/v2/queries/${queryId}`);
      if (token !== state.queryPollToken) return;
      if (snap.status === "succeeded") {
        clearInterval(interval);
        if (state.queryPoll === interval) state.queryPoll = null;
        const bucket = state.chatByKey[chatKey] || (state.chatByKey[chatKey] = []);
        bucket.push({ role: "assistant", content: snap.result || "" });
        if (state.activeChatKey === chatKey) state.chat = bucket;
        if (state.thinking && state.thinking.kind === "query") setThinking(null);
        state.animateLatest = true;
        renderChat();
      } else if (snap.status === "failed") {
        clearInterval(interval);
        if (state.queryPoll === interval) state.queryPoll = null;
        if (state.thinking && state.thinking.kind === "query") setThinking(null);
        renderChat();
        banner(snap.error || "Query failed.", true);
      }
    } catch (e) {
      if (token !== state.queryPollToken) return;
      clearInterval(interval);
      if (state.queryPoll === interval) state.queryPoll = null;
      if (state.thinking && state.thinking.kind === "query") setThinking(null);
      renderChat();
      banner(String(e.message || e), true);
    }
  }, POLL_INTERVAL_MS);
  state.queryPoll = interval;
}

async function pollV2(runId) {
  if (state.poll) clearInterval(state.poll);
  state.pollRunId = runId;
  let tickInFlight = false;
  const tick = async () => {
    if (tickInFlight || state.pollRunId !== runId) return;
    tickInFlight = true;
    try {
      const snap = await api(`/api/v2/pipelines/runs/${runId}`);
      if (state.pollRunId !== runId) return;
      if (state.thinking && state.thinking.kind === "pipeline") {
        const stagePart = snap.current_stage ? ` · ${snap.current_stage}` : "";
        setThinking({
          ...state.thinking,
          status: `${snap.status}${stagePart} · ${runId}`,
        });
      }
      await load();
      if (state.pollRunId !== runId) return;
      if (snap.status === "running" || snap.status === "pending") {
        const matched = state.allRuns.find((r) => r.run_id === runId);
        if (matched && snap.current_stage && matched.current_stage !== snap.current_stage) {
          matched.current_stage = snap.current_stage;
          renderRunPage(state.runPage);
        }
        syncRunsAutoRefresh(true);
      }
      if (["succeeded", "skipped", "failed", "cancelled", "running"].includes(snap.status)) {
        clearInterval(state.poll);
        state.poll = null;
        state.pollRunId = null;
        if (state.thinking && state.thinking.kind === "pipeline") setThinking(null);
        if (snap.status === "succeeded" || snap.status === "skipped") {
          banner("Pipeline completed successfully.");
        } else if (snap.status === "running") {
          banner(`Pipeline running.`);
          setTimeout(() => { if ($("banner").textContent === "Pipeline running.") banner(""); }, 3000);
        } else {
          banner(`Pipeline ${snap.status}`, true);
        }
      }
    } catch (e) {
      if (state.pollRunId !== runId) return;
      clearInterval(state.poll);
      state.poll = null;
      state.pollRunId = null;
      if (state.thinking && state.thinking.kind === "pipeline") setThinking(null);
      banner(String(e.message || e), true);
    } finally {
      tickInFlight = false;
    }
  };
  tick();
  state.poll = setInterval(tick, 4000);
}

function openChatSlider(gitRepo, gitBranch, isMulti, runTitle, runName, projectSlug) {
  renderChatSelect();
  const sel = $("slider-chat-repo");
  const emptyNote = $("slider-chat-empty-note");
  let matched = null;
  if (gitRepo || isMulti) {
    matched = state.queryable.find((o) => {
      if (isMulti) {
        if (!o.multi_repo) return false;
        if (projectSlug) return (o.project_slug || "") === projectSlug;
        return true;
      }
      return o.git_repo === gitRepo && (!gitBranch || o.git_branch === gitBranch);
    });
    if (matched) {
      sel.value = matched.key;
    } else {
      sel.value = "";
    }
    const chatKey = matched?.key || (isMulti ? `multi:${projectSlug || runName || "combined"}` : `${gitRepo}|${gitBranch || "main"}`);
    switchChatBucket(chatKey);
  }
  const hasIndex = Boolean(sel.value);
  if (emptyNote) {
    if (!hasIndex) {
      emptyNote.textContent = "This run has no GraphRAG index available yet. Re-run from scratch to enable interactive code querying.";
      emptyNote.classList.remove("hidden");
    } else {
      emptyNote.textContent = "";
      emptyNote.classList.add("hidden");
    }
  }
  if ($("slider-send")) $("slider-send").disabled = !hasIndex || isBusy();
  if (runTitle) {
    const label = runName ? `${runTitle}@${runName}` : runTitle;
    $("slider-chat-repo-name").textContent = label;
    $("slider-chat-repo-label").classList.remove("hidden");
  }
  openDialog($("chat-slider"), $("slider-question"));
  renderChat();
}
function closeChatSlider() {
  cancelActiveQueryPoll();
  if (state.thinking && state.thinking.kind === "query") {
    setThinking(null);
  }
  closeDialog($("chat-slider"));
  renderChat();
}
$("chat-slider-close").onclick = closeChatSlider;
$("chat-slider-overlay").onclick = closeChatSlider;
if ($("slider-clear-chat")) {
  $("slider-clear-chat").onclick = () => {
    state.chatByKey[state.activeChatKey] = [];
    state.chat = state.chatByKey[state.activeChatKey];
    renderChat();
  };
}

async function sendQuestion(text) {
  const question = (text || "").trim();
  if (!question || isBusy()) return;
  if (!$("slider-chat-repo").value) {
    banner("This run has no GraphRAG index available yet. Re-run from scratch to enable querying.", true);
    $("banner").dataset.reason = "no-chat-repo";
    return;
  }
  banner("");
  const option = state.queryable.find((o) => o.key === $("slider-chat-repo").value) || {};
  state.chat.push({ role: "user", content: question });
  $("slider-question").value = "";
  if (!$("chat-slider").classList.contains("open")) openChatSlider();
  setThinking({ kind: "query", label: "Thinking", status: "Analyzing knowledge graph…" });
  renderChat();
  try {
    const result = await api("/api/v2/queries", {
      method: "POST",
      body: JSON.stringify({
        question,
        git_repo: option.git_repo || "",
        git_branch: option.git_branch || "main",
        use_global: option.use_global || false,
        multi_repo: option.multi_repo || false,
        project_slug: option.project_slug || "",
      }),
    });
    if (result.status === "succeeded") {
      setThinking(null);
      state.chat.push({ role: "assistant", content: result.answer || result.result || "(empty response)" });
      renderChat();
    } else {
      pollQuery(result.query_id);
    }
  } catch (e) {
    setThinking(null);
    renderChat();
    banner(String(e.message || e), true);
  }
}

document.querySelectorAll(".cu-nav-item").forEach((btn) => {
  btn.addEventListener("click", () => showTab(btn.dataset.tab));
});
document.querySelectorAll(".cu-breadcrumb a[data-tab]").forEach((a) => {
  a.addEventListener("click", (e) => { e.preventDefault(); showTab(a.dataset.tab); });
});
document.querySelectorAll(".cu-refresh-btn").forEach((btn) => {
  btn.addEventListener("click", () => refreshCurrentTab(btn));
});
if ($("run-export-toggle")) {
  $("run-export-toggle").addEventListener("click", (e) => {
    e.stopPropagation();
    const menu = $("run-export-menu");
    if (!menu) return;
    const isHidden = menu.classList.toggle("hidden");
    $("run-export-toggle").setAttribute("aria-expanded", String(!isHidden));
  });
}
document.addEventListener("click", (e) => {
  if (!e.target?.closest?.("#run-export-dropdown")) closeExportMenu();
});
$("back-to-runs").onclick = () => showTab("runs");
function renderBenchmarkBox(prefix) {
  const box = $(`${prefix}-benchmark-box`);
  if (!box) return;
  const d = state.benchmarkDefaults || {};
  const enabled = d.run_llm_benchmark !== false;
  box.innerHTML = `
    <label class="cu-bench-toggle-row" for="${prefix}-bench-enabled">
      <input type="checkbox" class="cu-check" id="${prefix}-bench-enabled" ${enabled ? "checked" : ""} />
      <div class="cu-bench-toggle-body">
        <div class="cu-bench-toggle-head">
          <span>Run LLM Benchmark</span>
          <span id="${prefix}-bench-chip" class="cu-chip ${enabled ? "indexed" : "uploaded"}">${enabled ? "Auto-tune ON" : "Bypassed"}</span>
        </div>
        <p id="${prefix}-bench-helper" class="cu-bench-helper">${
          enabled
            ? "Runs GuideLLM pre-pipeline concurrency benchmarking to auto-tune SDG and GraphRAG concurrency."
            : "Skips pre-pipeline GuideLLM benchmarking. Optionally set manual concurrency overrides below."
        }</p>
      </div>
    </label>
    <details id="${prefix}-bench-adv" class="cu-bench-adv${enabled ? "" : " hidden"}">
      <summary>Advanced GuideLLM Settings (using .env defaults)</summary>
      <div class="cu-bench-fields">
        <div>
          <label class="cu-bench-label" for="${prefix}-bench-levels">Concurrency Levels <code>(GUIDELLM_CONCURRENCY_LEVELS)</code></label>
          <input class="cu-field" id="${prefix}-bench-levels" type="text" value="${esc(d.concurrency_levels || "1,2,4,8,16,20,25,32,40,50")}" />
        </div>
        <div class="cu-bench-grid">
          <div>
            <label class="cu-bench-label" for="${prefix}-bench-seconds">Max Seconds <code>(per profile)</code></label>
            <input class="cu-field" id="${prefix}-bench-seconds" type="number" min="1" value="${esc(d.max_seconds ?? 20)}" />
          </div>
          <div>
            <label class="cu-bench-label" for="${prefix}-bench-requests">Max Requests <code>(per profile)</code></label>
            <input class="cu-field" id="${prefix}-bench-requests" type="number" min="1" value="${esc(d.max_requests ?? 16)}" />
          </div>
          <div>
            <label class="cu-bench-label" for="${prefix}-bench-prompt">Prompt Tokens <code>(synthetic)</code></label>
            <input class="cu-field" id="${prefix}-bench-prompt" type="number" min="1" value="${esc(d.prompt_tokens ?? 512)}" />
          </div>
          <div>
            <label class="cu-bench-label" for="${prefix}-bench-output">Output Tokens <code>(synthetic)</code></label>
            <input class="cu-field" id="${prefix}-bench-output" type="number" min="1" value="${esc(d.output_tokens ?? 256)}" />
          </div>
        </div>
        <div class="cu-bench-reset-row">
          <button type="button" class="cu-btn cu-btn-link" id="${prefix}-bench-reset" style="min-height:1.5rem;font-size:0.78rem;padding:0">Reset to .env defaults</button>
        </div>
      </div>
    </details>
    <div id="${prefix}-bench-manual" class="cu-bench-manual${enabled ? " hidden" : ""}">
      <div style="font-size:0.78rem;font-weight:600">Manual Concurrency Overrides <span class="cu-muted" style="font-weight:400">(optional — blank uses cluster defaults)</span></div>
      <div class="cu-bench-grid">
        <div>
          <label class="cu-bench-label" for="${prefix}-bench-sdg">Data Gen Concurrency<br/><code>SDG_LLM_MAX_CONCURRENCY</code></label>
          <input class="cu-field" id="${prefix}-bench-sdg" type="number" min="1" placeholder="20" value="${d.sdg_llm_max_concurrency != null ? esc(d.sdg_llm_max_concurrency) : ""}" />
        </div>
        <div>
          <label class="cu-bench-label" for="${prefix}-bench-graphrag">GraphRAG Concurrency<br/><code>GRAPHRAG_CONCURRENT_REQUESTS</code></label>
          <input class="cu-field" id="${prefix}-bench-graphrag" type="number" min="1" placeholder="20" value="${d.graphrag_concurrent_requests != null ? esc(d.graphrag_concurrent_requests) : ""}" />
        </div>
      </div>
    </div>`;

  const syncToggle = () => {
    const on = Boolean($(`${prefix}-bench-enabled`)?.checked);
    const chip = $(`${prefix}-bench-chip`);
    const helper = $(`${prefix}-bench-helper`);
    const adv = $(`${prefix}-bench-adv`);
    const manual = $(`${prefix}-bench-manual`);
    if (chip) {
      chip.textContent = on ? "Auto-tune ON" : "Bypassed";
      chip.className = `cu-chip ${on ? "indexed" : "uploaded"}`;
    }
    if (helper) {
      helper.textContent = on
        ? "Runs GuideLLM pre-pipeline concurrency benchmarking to auto-tune SDG and GraphRAG concurrency."
        : "Skips pre-pipeline GuideLLM benchmarking. Optionally set manual concurrency overrides below.";
    }
    if (adv) adv.classList.toggle("hidden", !on);
    if (manual) manual.classList.toggle("hidden", on);
  };

  $(`${prefix}-bench-enabled`)?.addEventListener("change", syncToggle);
  const resetBtn = $(`${prefix}-bench-reset`);
  if (resetBtn) {
    resetBtn.onclick = () => {
      const def = state.benchmarkDefaults || {};
      if ($(`${prefix}-bench-levels`)) $(`${prefix}-bench-levels`).value = def.concurrency_levels || "1,2,4,8,16,20,25,32,40,50";
      if ($(`${prefix}-bench-seconds`)) $(`${prefix}-bench-seconds`).value = String(def.max_seconds ?? 20);
      if ($(`${prefix}-bench-requests`)) $(`${prefix}-bench-requests`).value = String(def.max_requests ?? 16);
      if ($(`${prefix}-bench-prompt`)) $(`${prefix}-bench-prompt`).value = String(def.prompt_tokens ?? 512);
      if ($(`${prefix}-bench-output`)) $(`${prefix}-bench-output`).value = String(def.output_tokens ?? 256);
    };
  }
}

function readBenchmarkPayload(prefix) {
  const cb = $(`${prefix}-bench-enabled`);
  if (!cb) return null;
  const d = state.benchmarkDefaults || {};
  const defaultEnabled = d.run_llm_benchmark !== false;
  const enabled = Boolean(cb.checked);
  const posInt = (id) => {
    const raw = ($(id)?.value || "").trim();
    if (!raw) return null;
    const n = parseInt(raw, 10);
    return Number.isFinite(n) && n > 0 ? n : null;
  };
  if (enabled) {
    const levels = ($(`${prefix}-bench-levels`)?.value || "").trim();
    const sec = posInt(`${prefix}-bench-seconds`);
    const req = posInt(`${prefix}-bench-requests`);
    const pt = posInt(`${prefix}-bench-prompt`);
    const ot = posInt(`${prefix}-bench-output`);
    const defaultLevels = String(d.concurrency_levels || "1,2,4,8,16,20,25,32,40,50").trim();
    const unchanged = (
      defaultEnabled === true
      && (!levels || levels === defaultLevels)
      && (sec === null || sec === Number(d.max_seconds ?? 20))
      && (req === null || req === Number(d.max_requests ?? 16))
      && (pt === null || pt === Number(d.prompt_tokens ?? 512))
      && (ot === null || ot === Number(d.output_tokens ?? 256))
    );
    if (unchanged) return null;
    const cfg = { run_llm_benchmark: true };
    if (levels) cfg.concurrency_levels = levels;
    if (sec) cfg.max_seconds = sec;
    if (req) cfg.max_requests = req;
    if (pt) cfg.prompt_tokens = pt;
    if (ot) cfg.output_tokens = ot;
    return cfg;
  }
  const sdg = posInt(`${prefix}-bench-sdg`);
  const gr = posInt(`${prefix}-bench-graphrag`);
  const unchanged = (
    defaultEnabled === false
    && sdg === (d.sdg_llm_max_concurrency ?? null)
    && gr === (d.graphrag_concurrent_requests ?? null)
  );
  if (unchanged) return null;
  const cfg = { run_llm_benchmark: false };
  if (sdg) cfg.sdg_llm_max_concurrency = sdg;
  if (gr) cfg.graphrag_concurrent_requests = gr;
  return cfg;
}

$("run-rerun").onclick = () => {
  if (isBusy()) return;
  const btn = $("run-rerun");
  if (!btn.dataset.runId) return;
  const isContext = btn.dataset.scanMode === "single-repo-with-context";
  const scratchRadio = document.querySelector('input[name="rerun-mode"][value="scratch"]');
  const reportRadio = document.querySelector('input[name="rerun-mode"][value="report"]');
  if (scratchRadio) { scratchRadio.checked = true; scratchRadio.dispatchEvent(new Event("change")); }
  if (reportRadio) reportRadio.disabled = isContext;
  if ($("rerun-context-note")) $("rerun-context-note").classList.toggle("hidden", !isContext);
  renderBenchmarkBox("rerun");
  if ($("rerun-benchmark-box")) $("rerun-benchmark-box").classList.remove("hidden");
  openDialog($("rerun-modal"), $("rerun-cancel"), btn);
};
// Radio change handler
document.querySelectorAll('input[name="rerun-mode"]').forEach((radio) => {
  radio.addEventListener("change", () => {
    const mode = document.querySelector('input[name="rerun-mode"]:checked').value;
    $("rerun-description").textContent = mode === "scratch"
      ? "Regenerates the knowledge graph from scratch."
      : "Regenerates the analysis report only.";
    if ($("rerun-benchmark-box")) {
      $("rerun-benchmark-box").classList.toggle("hidden", mode !== "scratch");
    }
  });
});
// Rerun modal close
function closeRerunModal(restoreFocus = true) { closeDialog($("rerun-modal"), restoreFocus); }
$("rerun-close").onclick = () => closeRerunModal();
$("rerun-cancel").onclick = () => closeRerunModal();
$("rerun-modal").addEventListener("click", (e) => { if (e.target === $("rerun-modal")) closeRerunModal(); });
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeExportMenu();
    if (!$("rerun-modal").classList.contains("hidden")) closeRerunModal();
  }
});
// Rerun confirm handler
$("rerun-confirm").onclick = async () => {
  const btn = $("run-rerun");
  const isContext = btn.dataset.scanMode === "single-repo-with-context";
  const mode = isContext ? "scratch" : document.querySelector('input[name="rerun-mode"]:checked').value;
  closeRerunModal(false);
  const runId = btn.dataset.runId;
  const gitRepo = btn.dataset.gitRepo;
  const gitBranch = btn.dataset.gitBranch;
  const projectSlug = btn.dataset.projectSlug || "";
  if (!runId) return;
  const origContent = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<svg aria-hidden="true" style="animation:cu-spin 1s linear infinite" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg> Re-run`;
  const label = isContext
    ? "Re-running context scan"
    : mode === "scratch" ? "Re-running from scratch" : "Re-running analysis";
  const statusMsg = isContext
    ? "Submitting full context scan…"
    : mode === "scratch" ? "Submitting full re-run job…" : "Submitting analysis-only job…";
  setThinking({ kind: "pipeline", label, status: statusMsg });
  try {
    const matchedRun = state.allRuns.find((r) => r.run_id === runId);
    const benchmarkCfg = mode === "scratch" ? readBenchmarkPayload("rerun") : null;
    let body;
    if (isContext) {
      const runRepos = (matchedRun?.repos && matchedRun.repos.length >= 2)
        ? matchedRun.repos
        : (gitRepo ? [{ git_repo: gitRepo, git_branch: gitBranch || "main" }] : []);
      body = {
        scan_mode: "single-repo-with-context",
        focal_repo: { git_repo: gitRepo, git_branch: gitBranch || "main" },
        repos: runRepos,
      };
      if (projectSlug) body.project_slug = projectSlug;
    } else {
      body = { repos: gitRepo ? [{ git_repo: gitRepo, git_branch: gitBranch }] : [] };
      if (projectSlug) body.project_slug = projectSlug;
      if (mode === "report") body.pipeline_run_id = runId;
    }
    if (benchmarkCfg) body.llm_benchmark = benchmarkCfg;
    const result = await api("/api/v2/pipelines", { method: "POST", body: JSON.stringify(body) });
    state.runPage = 0;
    setThinking({ kind: "pipeline", label, status: `Pipeline started (${result.job_id})` });
    pollV2(result.job_id);
  } catch (e) {
    setThinking(null);
    banner(String(e.message || e), true);
  } finally {
    btn.disabled = false;
    btn.innerHTML = origContent;
  }
};
$("select-all").onclick = () => { state.repos.forEach((r) => state.selected.add(repoKey(r))); renderRepos(); };
$("clear").onclick = () => { state.selected.clear(); renderRepos(); };
function closeAddRepo(restoreFocus = true) {
  closeDialog($("add-repo-modal"), restoreFocus);
  $("custom-url").value = "";
  $("custom-branch").value = "main";
  $("custom-private").checked = false;
  $("private-repo-fields").classList.add("hidden");
  $("custom-username").value = "";
  $("custom-token").value = "";
  $("add-repo-error").classList.add("hidden");
  $("add-repo-error").textContent = "";
}
$("custom-private").addEventListener("change", () => {
  const isPrivate = $("custom-private").checked;
  $("private-repo-fields").classList.toggle("hidden", !isPrivate);
  if (!isPrivate) {
    $("custom-username").value = "";
    $("custom-token").value = "";
  }
});
$("open-add-repo").onclick = () => {
  openDialog($("add-repo-modal"), $("custom-url"), $("open-add-repo"));
};
$("add-repo-close").onclick = () => closeAddRepo();
$("add-repo-cancel").onclick = () => closeAddRepo();
$("add-repo-modal").addEventListener("click", (e) => { if (e.target === $("add-repo-modal")) closeAddRepo(); });
$("delete-repo-close").addEventListener("click", () => closeDeleteRepoModal());
$("delete-repo-cancel").addEventListener("click", () => closeDeleteRepoModal());
$("delete-repo-modal").addEventListener("click", (e) => { if (e.target === $("delete-repo-modal")) closeDeleteRepoModal(); });
$("delete-repo-confirm").addEventListener("click", async () => {
  const target = pendingDeleteRepo;
  closeDeleteRepoModal(false);
  if (target) await deleteRepo(target);
});
$("run-delete").addEventListener("click", () => {
  const btn = $("run-delete");
  if (!btn.dataset.runId) return;
  openDeleteRunModal({ ...btn.dataset });
});
$("delete-run-close").addEventListener("click", () => closeDeleteRunModal());
$("delete-run-cancel").addEventListener("click", () => closeDeleteRunModal());
$("delete-run-modal").addEventListener("click", (e) => { if (e.target === $("delete-run-modal")) closeDeleteRunModal(); });
$("delete-run-confirm").addEventListener("click", async () => {
  const target = pendingDeleteRun;
  closeDeleteRunModal(false);
  if (!target) return;
  const pending = deleteRun(target);
  ($("run-list").querySelector(".cu-run-select") || $("runs-heading"))?.focus();
  await pending;
});
if ($("delete-pricing-close")) $("delete-pricing-close").addEventListener("click", () => closeDeletePricingModal());
if ($("delete-pricing-cancel")) $("delete-pricing-cancel").addEventListener("click", () => closeDeletePricingModal());
if ($("delete-pricing-modal")) {
  $("delete-pricing-modal").addEventListener("click", (e) => {
    if (e.target === $("delete-pricing-modal")) closeDeletePricingModal();
  });
}
if ($("delete-pricing-confirm")) {
  $("delete-pricing-confirm").addEventListener("click", async () => {
    const target = pendingDeletePricing;
    closeDeletePricingModal(false);
    if (target) await removeOrResetModelPricing(target.modelId, target.isReset);
  });
}
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  if (!$("add-repo-modal").classList.contains("hidden")) closeAddRepo();
  if (!$("delete-repo-modal").classList.contains("hidden")) closeDeleteRepoModal();
  if (!$("delete-run-modal").classList.contains("hidden")) closeDeleteRunModal();
  if ($("delete-pricing-modal") && !$("delete-pricing-modal").classList.contains("hidden")) closeDeletePricingModal();
  if (!$("pricing-modal").classList.contains("hidden")) closePricingModal();
});
$("open-add-pricing").onclick = () => openPricingModal(null);
$("pricing-close").onclick = closePricingModal;
$("pricing-cancel").onclick = closePricingModal;
$("pricing-save").onclick = saveModelPricing;
$("pricing-modal").addEventListener("click", (event) => { if (event.target === $("pricing-modal")) closePricingModal(); });
$("pricing-search").addEventListener("input", renderModelPricing);
$("pricing-category").addEventListener("change", renderModelPricing);
$("pricing-type").addEventListener("change", () => {
  if ($("pricing-type").value === "embedding" && !$("pricing-output").value) {
    $("pricing-output").value = "0";
  }
});
$("pricing-list").addEventListener("click", (event) => {
  const actionButton = event.target?.closest?.("button[data-model]");
  if (!actionButton || actionButton.disabled) return;
  const modelId = actionButton.dataset.model;
  if (actionButton.classList.contains("cu-pricing-edit")) {
    const entry = state.modelPricing.find((modelEntry) => modelEntry.model === modelId);
    if (entry) openPricingModal(entry);
  } else if (actionButton.classList.contains("cu-pricing-reset") || actionButton.classList.contains("cu-pricing-delete")) {
    openDeletePricingModal(modelId, actionButton.classList.contains("cu-pricing-reset"));
  }
});
$("add-custom").onclick = async () => {
  const btn = $("add-custom");
  if (btn.disabled) return;
  const git_repo = $("custom-url").value.trim();
  const git_branch = $("custom-branch").value.trim() || "main";
  const isPrivate = $("custom-private").checked;
  const git_username = $("custom-username").value.trim();
  const git_token = $("custom-token").value.trim();
  if (!git_repo) {
    $("add-repo-error").textContent = "Repository URL is required.";
    $("add-repo-error").classList.remove("hidden");
    return;
  }
  if (!/^https?:\/\//i.test(git_repo)) {
    $("add-repo-error").textContent = "Repository URL must start with http:// or https://";
    $("add-repo-error").classList.remove("hidden");
    return;
  }
  if (isPrivate && !git_token) {
    $("add-repo-error").textContent = "Git Token is required for a private repository.";
    $("add-repo-error").classList.remove("hidden");
    return;
  }
  $("add-repo-error").classList.add("hidden");
  const entry = isPrivate
    ? { git_repo, git_branch, git_username, git_token }
    : { git_repo, git_branch };
  const norm = (u, b) => `${String(u || "").trim().replace(/\/+$/, "").replace(/\.git$/, "")}|${String(b || "main").trim() || "main"}`;
  btn.disabled = true;
  try {
    const updated = await api("/api/v2/repositories", {
      method: "POST",
      body: JSON.stringify({ repos: [entry] }),
    });
    if (Array.isArray(updated)) {
      const prevKeys = new Map(state.repos.map((r) => [norm(r.git_repo, r.git_branch), repoKey(r)]));
      state.repos = updated.map((r) => ({ git_repo: r.git_repo, git_branch: r.git_branch || "main" }));
      const targetNorm = norm(git_repo, git_branch);
      for (const r of state.repos) {
        const n = norm(r.git_repo, r.git_branch);
        const oldKey = prevKeys.get(n);
        if (oldKey && oldKey !== repoKey(r) && state.selected.delete(oldKey)) {
          state.selected.add(repoKey(r));
        }
        if (n === targetNorm) state.selected.add(repoKey(r));
      }
    }
    closeAddRepo();
    renderRepos();
  } catch (e) {
    $("add-repo-error").textContent = String(e.message || e);
    $("add-repo-error").classList.remove("hidden");
  } finally {
    btn.disabled = false;
  }
};
function closeAnalyzeModal(restoreFocus = true) {
  closeDialog($("analyze-modal"), restoreFocus);
}

function renderAnalyzeModalState(selected) {
  const multi = selected.length > 1;
  const isContext = multi && state.analyzeMode === "single-repo-with-context";
  const modeGroup = $("analyze-mode-group");
  const focalGroup = $("focal-repo-group");
  const focalList = $("focal-repo-list");
  const overwriteNote = $("analyze-overwrite-note");

  if (modeGroup) modeGroup.classList.toggle("hidden", !multi);
  if (focalGroup) focalGroup.classList.toggle("hidden", !isContext);

  if (multi && !selected.some((r) => repoKey(r) === state.focalRepoKey)) {
    state.focalRepoKey = repoKey(selected[0]);
  }

  if (isContext && focalList) {
    focalList.innerHTML = selected.map((r) => {
      const key = repoKey(r);
      const checked = key === state.focalRepoKey;
      const name = shortName(r.git_repo).replace(/\.git$/, "");
      const chip = checked
        ? '<span class="cu-chip default">Focal</span>'
        : '<span class="cu-chip">Context</span>';
      return `<label class="cu-focal-row">
        <span class="cu-focal-row-left">
          <input type="radio" class="cu-radio" name="analyze-focal" value="${esc(key)}" ${checked ? "checked" : ""} />
          <span class="cu-focal-row-name">${esc(name)} <span class="cu-muted" style="font-size:0.78rem">@ ${esc(r.git_branch)}</span></span>
        </span>
        ${chip}
      </label>`;
    }).join("");
    focalList.querySelectorAll('input[name="analyze-focal"]').forEach((inp) => {
      inp.addEventListener("change", () => {
        state.focalRepoKey = inp.value;
        renderAnalyzeModalState(selectedRepos());
      });
    });
  }

  if (overwriteNote) {
    if (isContext) {
      const focal = selected.find((r) => repoKey(r) === state.focalRepoKey) || selected[0];
      const focalName = `${shortName(focal.git_repo).replace(/\.git$/, "")} @ ${focal.git_branch}`;
      overwriteNote.textContent =
        `Generates 2 reports (Focal Migration Report + Ecosystem Overview) from 1 shared index and replaces any prior plain single-repo report for ${focalName}.`;
      overwriteNote.classList.remove("hidden");
    } else {
      overwriteNote.textContent = "";
      overwriteNote.classList.add("hidden");
    }
  }

  $("start-analysis").textContent = !multi
    ? "Start Analysis"
    : isContext
      ? "Start Context Analysis"
      : "Start Multi-Repo Comparison";
}

document.querySelectorAll('input[name="analyze-mode"]').forEach((radio) => {
  radio.addEventListener("change", () => {
    state.analyzeMode = radio.value;
    renderAnalyzeModalState(selectedRepos());
  });
});

$("open-analyze").onclick = () => {
  if (isBusy()) return;
  const selected = selectedRepos();
  if (!selected.length) {
    banner("Select at least one repository before running.", true);
    $("banner").dataset.reason = "no-selection";
    return;
  }
  $("analyze-selection").innerHTML = `<strong>Selected:</strong> ${selected.map((r) => `${esc(shortName(r.git_repo))} @ ${esc(r.git_branch)}`).join(", ")}`;
  if (selected.length > 1) {
    state.analyzeMode = "single-repo-with-context";
    state.focalRepoKey = repoKey(selected[0]);
    const ctxRadio = document.querySelector('input[name="analyze-mode"][value="single-repo-with-context"]');
    if (ctxRadio) ctxRadio.checked = true;
    $("project-slug-group").classList.remove("hidden");
    const defaultSlug = selected
      .slice(0, 3)
      .map((r) => shortName(r.git_repo).replace(/\.git$/, "").toLowerCase().replace(/[^a-z0-9_-]/g, "-"))
      .join("-");
    $("project-slug-input").value = defaultSlug;
  } else {
    $("project-slug-group").classList.add("hidden");
    $("project-slug-input").value = "";
  }
  renderAnalyzeModalState(selected);
  renderBenchmarkBox("analyze");
  openDialog($("analyze-modal"), selected.length > 1 ? $("project-slug-input") : $("start-analysis"), $("open-analyze"));
};
$("analyze-modal-close").onclick = () => closeAnalyzeModal();
$("analyze-modal-cancel").onclick = () => closeAnalyzeModal();
$("analyze-modal").addEventListener("click", (e) => { if (e.target === $("analyze-modal")) closeAnalyzeModal(); });
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("analyze-modal").classList.contains("hidden")) closeAnalyzeModal();
  if (e.key === "Escape" && $("chat-slider").classList.contains("open")) closeChatSlider();
});
$("start-analysis").onclick = async () => {
  const projectSlug = $("project-slug-input").value.trim();
  const submittedRepos = selectedRepos();
  const isContext = submittedRepos.length > 1 && state.analyzeMode === "single-repo-with-context";
  const focal = isContext
    ? (submittedRepos.find((r) => repoKey(r) === state.focalRepoKey) || submittedRepos[0])
    : null;
  const benchmarkCfg = readBenchmarkPayload("analyze");
  closeAnalyzeModal(false);
  $("report-viewer-title").textContent = "";
  $("report-viewer-subtitle").textContent = "";
  $("report-viewer-content").innerHTML = "";
  setThinking({ kind: "pipeline", label: "Running pipeline", status: "Submitting indexing job…" });
  try {
    const payload = { repos: submittedRepos };
    if (submittedRepos.length > 1 && projectSlug) payload.project_slug = projectSlug;
    if (isContext && focal) {
      payload.scan_mode = "single-repo-with-context";
      payload.focal_repo = { git_repo: focal.git_repo, git_branch: focal.git_branch || "main" };
    }
    if (benchmarkCfg) payload.llm_benchmark = benchmarkCfg;
    const result = await api("/api/v2/pipelines", { method: "POST", body: JSON.stringify(payload) });
    state.runPage = 0;
    setThinking({ kind: "pipeline", label: "Running pipeline", status: `Pipeline started (${result.job_id})` });
    pollV2(result.job_id);
    showTab("runs");
  } catch (e) {
    setThinking(null);
    banner(String(e.message || e), true);
  }
};
$("slider-chat-repo").addEventListener("change", () => {
  if ($("banner").dataset.reason === "no-chat-repo") {
    banner("");
    delete $("banner").dataset.reason;
  }
});
async function commitNamespace() {
  const select = $("ns-select");
  const ns = select.value.trim();
  if (!ns) return;
  select.disabled = true;
  try {
    await api("/api/namespace", { method: "POST", body: JSON.stringify({ namespace: ns }) });
    state.namespace = ns;
    try { sessionStorage.setItem("cu-namespace", ns); } catch {}
    state.runPage = 0;
    state.selectedRunId = null;
    state.modelPricingLoaded = false;
    await load();
    if (!$("tab-pricing").classList.contains("hidden")) {
      await loadModelPricing();
    }
    banner(`Switched to namespace ${ns}.`);
  } catch (e) {
    await load(); // revert displayed value to server state before showing error
    banner(String(e.message || e), true);
  } finally {
    select.disabled = false;
  }
}
$("ns-select").addEventListener("change", commitNamespace);
$("slider-chat-log").addEventListener("click", (e) => {
  const btn = e.target.closest(".cu-bubble-dl-btn");
  if (!btn || btn.dataset.chatDl === undefined) return;
  const msg = state.chat[Number(btn.dataset.chatDl)];
  if (!msg) return;
  downloadBlob(msg.content, `chat_response_${Number(btn.dataset.chatDl) + 1}.md`, "text/markdown");
});
$("slider-send").onclick = () => sendQuestion($("slider-question").value);
$("slider-question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
    event.preventDefault();
    sendQuestion($("slider-question").value);
  }
});
// Help popovers: show on hover or click, close on mouse-leave or outside click
document.querySelectorAll(".cu-help").forEach((wrap) => {
  let leaveTimer;
  wrap.addEventListener("mouseenter", () => {
    clearTimeout(leaveTimer);
    wrap.classList.add("open");
  });
  wrap.addEventListener("mouseleave", () => {
    leaveTimer = setTimeout(() => wrap.classList.remove("open"), 120);
  });
  wrap.querySelector(".cu-help-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    const isOpen = wrap.classList.contains("open");
    document.querySelectorAll(".cu-help.open").forEach((el) => el.classList.remove("open"));
    if (!isOpen) wrap.classList.add("open");
  });
});
document.addEventListener("click", () => {
  document.querySelectorAll(".cu-help.open").forEach((el) => el.classList.remove("open"));
});

// Embedded OpenShift Console detection & host theme sync
function applyTheme(mode, persist = false) {
  const isDark = mode === "dark";
  document.body.classList.toggle("dark", isDark);
  const targetRadio = document.querySelector(`input[name="theme-mode"][value="${isDark ? "dark" : "light"}"]`);
  if (targetRadio) targetRadio.checked = true;
  if (persist) {
    try { localStorage.setItem("cu-theme", isDark ? "dark" : "light"); } catch {}
  }
}

(function initEmbeddedAndTheme() {
  let embedded = false;
  try {
    embedded = Boolean(window.self && window.top && window.self !== window.top);
  } catch {
    embedded = true;
  }
  if (embedded) document.body.classList.add("embedded");

  const hostTheme = document.documentElement?.dataset?.hostTheme || document.body.dataset?.hostTheme || "";
  let saved = null;
  try { saved = localStorage.getItem("cu-theme") || localStorage.getItem("theme"); } catch {}
  if (hostTheme === "dark" || hostTheme === "light") {
    applyTheme(hostTheme, false);
  } else if (saved === "dark") {
    applyTheme("dark", false);
  }

  window.addEventListener?.("message", (event) => {
    if (event.origin && window.location?.origin && event.origin !== window.location.origin) return;
    if (event.data?.type === "cu-theme" && (event.data.theme === "dark" || event.data.theme === "light")) {
      applyTheme(event.data.theme, false);
    }
  });
})();
document.querySelectorAll('input[name="theme-mode"]').forEach((radio) => {
  radio.addEventListener("change", () => {
    const mode = document.querySelector('input[name="theme-mode"]:checked').value;
    applyTheme(mode, true);
  });
});

load();
