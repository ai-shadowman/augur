# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary:** Enterprise and Solutions Architects scoping legacy application modernization and migration roadmaps.
- **Situation & Job:** Evaluating one or more unfamiliar or legacy Git repositories to understand architectural layers, cross-repository dependencies, and modernization risks, then producing executive-ready migration reports (`migration_report_*.md` / PDF) and querying the codebase interactively without sending proprietary source code outside their cluster.

## Product Purpose

**AUGUR (Agentic Understanding for Guided Upgrade Recommendations)** automates legacy codebase analysis and architectural modernization planning on **Red Hat OpenShift AI Pipelines** (Kubeflow Pipelines / Tekton / Argo) and MLflow.

The web console (surfaced as **Code Understanding** in the OpenShift Web Console) enables architects to:
- Manage a catalog of public and private Git repositories and branches, and inspect GraphRAG index status.
- Launch single-repository (`single_repo_pipeline`) and cross-repository comparative (`multi_repo_pipeline`) analyses, and monitor long-running (30+ minute) pipeline stages in real time.
- Inspect rendered Markdown migration reports with embedded Mermaid architecture/dependency diagrams, download PDF and Markdown artifacts, and review LLM-judge evaluation scores and failing rows.
- Re-run analyses from scratch or report-only against an existing GraphRAG index.
- Query indexed codebases conversationally through a slide-out GraphRAG chat panel.
- Manage offline per-1M token model pricing catalogs and overrides for cost governance across pipeline stages.

Success means an architect can move from raw legacy Git repositories to a verified, defensible modernization roadmap and interactive architectural Q&A entirely within their OpenShift AI environment.

## Positioning

Air-gapped, sovereign OpenShift AI execution with self-hosted LLMs (no external cloud or internet dependency), combining whole-repository and cross-repository GraphRAG architectural synthesis, native OpenShift Web Console / KFP / MLflow integration, and built-in evaluation, token/cost governance, and OpenTelemetry tracing.

## Operating Context

- **Infrastructure:** Red Hat OpenShift 4.18+, Red Hat OpenShift AI 2.22+ / 3.4+, Kubeflow Pipelines (`ds-pipeline-dspa`), MLflow, vLLM / OpenAI-compatible inference endpoints, and OpenShift distributed tracing (OpenTelemetry / Tempo).
- **Delivery Modes:**
  1. Embedded inside the **Red Hat OpenShift Web Console** via the `code-understanding-console` dynamic plugin (`console-plugin/`, React/PatternFly wrapper loading the FastAPI UI into an `iframe srcDoc` with CSP nonce injection).
  2. Standalone web application served by FastAPI (`ui/` + `api/`) via an OpenShift Route, port-forward, or local development (`make run-console-app` at `http://127.0.0.1:8080`).
- **Artifacts & Rituals:** Git repository lists (`.augurconfig/repo_list.json`), Kubeflow Pipeline runs across selectable OpenShift namespaces (`KFP_NAMESPACE`), Markdown/PDF migration reports, CSV evaluation tables, and offline model pricing catalogs (`model_pricing.json`).

## Capabilities and Constraints

- **Dual-Mode Compatibility:** Every UI surface must work cleanly both standalone and embedded inside the OpenShift Web Console (`iframe srcDoc`, proxy base path `/api/proxy/plugin/code-understanding-console/backend/`, CSP nonce compliance, and OpenShift token proxying).
- **Air-Gapped / Disconnected Readiness:** Container images bake offline runtime assets (`cl100k_base.tiktoken`, vendored `mermaid.min.js` and `gridjs`, offline `model_pricing.json`, `UV_OFFLINE=1`, `PIP_NO_INDEX=1`). Do not introduce external CDN dependencies or runtime internet requirements.
- **Long-Running Workflows:** Pipeline analyses routinely take 30+ minutes; the UI relies on live stage polling, namespace switching, light/dark mode support, and destructive-action confirmations (repository and run deletion).
- **Terminology:** Product name is **AUGUR** (*Agentic Understanding for Guided Upgrade Recommendations*); navigation and plugin surface name in OpenShift is **Code Understanding**; core workflow sections are **Repositories**, **Runs**, **Analysis** / **Analysis Evaluation**, and **Model Pricing**.
- **Undecided:** Formal accessibility compliance target (e.g., WCAG 2.1 AA) has not yet been confirmed.

## Brand Commitments

- **Identity:** Preserve Red Hat / OpenShift Console identity alongside the **AUGUR** name and dual standalone + embedded plugin compatibility.
- **Existing Assets:**
  - `ui/static/augur-logo.png` (console rail logo)
  - `ui/static/favicon.png` (favicon)
  - `media/AUGUR.png` (project banner)
  - `media/Agent Mesh.jpg` (architecture/concept visual)

## Evidence on Hand

- Working FastAPI console (`ui/main.py`, `ui/static/index.html`, `ui/static/app.js`, `api/*.py`) and OpenShift Dynamic Console Plugin (`console-plugin/`).
- Complete operational documentation (`README.md`, `README_CONSOLE.md`, `README_METRICS.md`, `README_CODE_METRICS.md`, `README_TRACING.md`, `GUILDLLM_README.MD`).
- Curated offline model pricing catalog (`workflows/examples/code_understanding/assets/pricing/model_pricing.json`) and sample telemetry/indexing files (`durations.json`, `tokens.json`, `indexing_result_test-repo-main.json`).
- **Absences (do not fabricate):** No customer testimonials, case studies, external pricing tiers, or published benchmark claims are on hand.

## Product Principles

1. **Sovereign and Air-Gap Safe by Default:** Never rely on external CDNs, cloud APIs, or live internet fetches at runtime.
2. **Native to OpenShift, Viable Standalone:** Feel at home inside the Red Hat OpenShift Web Console while remaining fully functional as a standalone FastAPI app.
3. **Clarity Across Long-Running Analysis:** Make 30+ minute pipeline stages, evaluation quality, and token/cost telemetry immediately legible without hunting through cluster logs.
4. **Evidence-Backed Modernization:** Keep every architectural recommendation traceable to rendered reports, Mermaid dependency graphs, LLM-judge evaluations, and interactive GraphRAG queries.
