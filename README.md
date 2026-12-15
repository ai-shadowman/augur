# WIP: AUGUR: Agentic Understanding for Guided Upgrade Recommendations

![AUGUR](media/AUGUR.png)

## Overview

**AUGUR (Agentic Understanding for Guided Upgrade Recommendations)** is an AI-driven codebase understanding and architectural modernization platform designed to run natively in **Red Hat OpenShift AI Pipelines** (Kubeflow Pipelines / Tekton / Argo) and local environments.

AUGUR automates the analysis of legacy repositories to produce actionable modernization and migration roadmaps. It ingests one or more Git repositories, extracts language-specific AST and documentation metadata, builds a comprehensive **GraphRAG (Graph-based Retrieval-Augmented Generation)** knowledge graph with vector embeddings, identifies architectural layers and dependencies, and produces a complete **Migration Report** (`migration_report.md`) with a machine-readable JSON migration plan.

### Core Pipelines
1. **Data Generation**: Clones repositories, detects programming languages, calculates repository size & lines of code (SLOC), and extracts structured code/config metadata using LLMs.
2. **Indexing**: Ingests generated code metadata into an in-process GraphRAG engine, building entity-relationship graphs, hierarchical Leiden communities, and vector embeddings.
3. **Analysis**: Queries the GraphRAG index to map dependency layers, generate interactive visualizations (PyVis/NetworkX), and synthesize migration recommendations and modernization roadmaps.

### Comprehensive Observability & Telemetry
AUGUR features end-to-end telemetry embedded directly into its execution reports and MLflow runs:
- **Codebase Scope & Size Metrics**: Files, SLOC, comments, blanks, and config metrics tracked via `CodeMetricsTracker` (`workflows/examples/code_understanding/utils/code_metrics_tracker.py`). See 👉 **[README_CODE_METRICS.md](README_CODE_METRICS.md)**.
- **LLM Token Usage & Cost Governance**: Real-time prompt/completion token tracking and dollar cost estimation via `TokenCostTracker` (`workflows/examples/code_understanding/utils/token_tracker.py`). See 👉 **[README_METRICS.md](README_METRICS.md)**.
- **Pipeline Step Latency Profiling**: High-precision wall-clock latency profiling via `DurationTracker` (`workflows/examples/code_understanding/utils/duration_tracker.py`). See 👉 **[README_METRICS.md](README_METRICS.md)**.
- **GuideLLM Concurrency Benchmarking & Auto-Tuning**: Dynamic benchmarking of vLLM / OpenAI-compatible inference endpoints (`make benchmark-llm` standalone OpenShift job and pre-pipeline `benchmark_llm_op`) to automatically tune `SDG_LLM_MAX_CONCURRENCY` and `GRAPHRAG_CONCURRENT_REQUESTS`. See 👉 **[GUILDLLM_README.MD](GUILDLLM_README.MD)**.
- **Distributed Tracing**: OpenTelemetry SDK and MLflow dual-export integration (`make deploy-otel`) exporting traces with Kubeflow Pipeline Run IDs (`kfp.run_id`) and token usage to Red Hat OpenShift distributed tracing (**Observe → Traces** / Tempo) and MLflow (**Observability → Traces**). See 👉 **[README_TRACING.md](README_TRACING.md)**.

## Required Software / Tested with

- Red Hat OpenShift 4.18+
- Red Hat OpenShift AI 2.22+
- 1X NVIDIA H200 GPU, 1X NVIDIA H100 GPU, 1X NVIDIA L40S GPU
- 8+ vCPUs / 24+ GiB RAM
- MLflow (assumes Openshift AI 3.4+) [Installation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.4/html/working_with_mlflow/installing-mlflow_mlflow)
- Openshift AI Model Registry [Installation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/2.25/html-single/enabling_the_model_registry_component/index)
- Openshift AI Model Catalog [Installation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.4/html-single/working_with_the_model_catalog/index)
- Openshift AI Pipelines [Installation](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.5/html/openshift_ai_tutorial_-_fraud_detection_example/setting-up-a-project-and-storage#enabling-ai-pipelines)
- OpenShift CLI (`oc`)
- Helm CLI (`helm`)
- Make (`make`)
- Python 3 (`python3`) — required on the host when Make validates repository-list JSON files

## Disconnected / Air-Gapped Environment Considerations

In air-gapped or disconnected OpenShift clusters without public internet access, external runtime dependency downloads will fail. 

### Tiktoken Tokenizer Cache
OpenAI's `tiktoken` library (used by GraphRAG for chunking, token counting, and prompt context budgeting) dynamically downloads its BPE vocabulary file from `https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken` on first use. In a disconnected environment, this causes container pods to hang or crash with `urllib.error.URLError`.

To prevent external network access at runtime, the `cl100k_base.tiktoken` file is pre-downloaded and baked into each pipeline container image under `/opt/app-root/src/tiktoken_cache/9b5ad71b2ce5302211f9c61530b329a4922fc6a4` alongside the `TIKTOKEN_CACHE_DIR` environment variable.

For complete build instructions and hashing details, see:
👉 **[resources/images/README.md](resources/images/README.md#offline--disconnected-support-tiktoken-cache)**

### Offline Model Token Pricing Catalog & Live Overrides
To avoid external pricing lookups at runtime while providing accurate per-model cost estimates across commercial, open-weight/vLLM, and embedding models, AUGUR bakes a curated pricing catalog directly into [`workflows/examples/code_understanding/assets/pricing/model_pricing.json`](workflows/examples/code_understanding/assets/pricing/model_pricing.json) (resolved by [`utils/model_pricing.py`](workflows/examples/code_understanding/utils/model_pricing.py)). Operators can add custom air-gapped models or override rates offline via the **Model Pricing** tab in the Console UI (`/api/v2/model-pricing`, persisted to MLflow global enrichments or local disk), `MODEL_PRICING_FILE`, or `MODEL_PRICING_OVERRIDES`.

## Quickstart & Usage

### Running Locally
To run AUGUR standalone on a target repository without Kubeflow:
```bash
export GIT_REPO="https://github.com/my-org/my-service"
export GIT_BRANCH="main"
export GRAPHRAG_LLM_API_BASE="http://vllm-endpoint:8000/v1"
export GRAPHRAG_LLM_MODEL="openai/gpt-oss-120b"
export EMBED_LLM_API_BASE="http://vllm-endpoint:8000/v1"
export EMBED_LLM_MODEL="e5-mistral-7b-instruct"

# Run all 3 stages locally (Data Generation -> Indexing -> Analysis)
python workflows/examples/code_understanding/pipelines/orchestrator.py
```

> Note: Direct local Python execution does not automatically read `GIT_REPO_LIST` file paths or `.augurconfig/repo_list.json`. Multi-repo and context-mode local runs read `GIT_REPO_LIST_CONTENTS` (JSON string, e.g., `export GIT_REPO_LIST_CONTENTS="$(cat .augurconfig/repo_list.json)"`) or fall back to the configured asset loader.

### Running in OpenShift AI Pipelines (Kubeflow)
Copy the host environment template and repository list example before deploying:
```bash
cp .env.template .env
cp .augurconfig/repo_list.example.json .augurconfig/repo_list.json
```
Edit `.env` and `.augurconfig/repo_list.json` (both are gitignored and stay outside container images; see 👉 **[.augurconfig/README.md](.augurconfig/README.md)**). Deploy Helm templates, sync the `code-understanding-env` Secret, and upload pipelines:
```bash
make install
```
Update host configuration later without rebuilding container images, then trigger a pipeline run (`make run-pipelines` defaults to `--single-repo`):
```bash
make update-secrets
make run-pipelines ARGS="--multi-repo"
make run-pipelines ARGS="--single-repo-with-context"
```
Benchmark your LLM endpoint concurrency in OpenShift before or independently of a pipeline run:
```bash
make benchmark-llm
```
Or compile pipelines standalone:
```bash
PIPELINE_COMPILE_ONLY=1 \
KFP_PIPELINE_OUTPUT_DIR=compiled_pipelines \
PYTHONPATH=workflows/examples/code_understanding \
python workflows/examples/code_understanding/pipelines/orchestrator.py
```

### Running Test Suites
AUGUR includes an automated unit testing suite across all telemetry and pipeline components:
```bash
python -m unittest discover -s workflows/examples/code_understanding/tests
```

### Code Understanding Console UI
AUGUR includes a FastAPI web console and OpenShift Dynamic Console Plugin for managing repositories, triggering single- and multi-repo pipelines, tracking live pipeline stages, viewing migration/evaluation reports, and chatting with GraphRAG indexes:
```bash
make oc-deploy-console-plugin
```
For full architecture, build, and deployment options, see 👉 **[README_CONSOLE.md](README_CONSOLE.md)**.

## Documentation & Guides
- 👉 **[.augurconfig/README.md](.augurconfig/README.md)**: Host-managed `.augurconfig/` setup, `repo_list.json` format, path overrides (`GIT_REPO_LIST` / `PIPELINE_GIT_REPO_LIST`), and Secret delivery (`GIT_REPO_LIST_CONTENTS`).
- 👉 **[README_CONSOLE.md](README_CONSOLE.md)**: Code Understanding Console UI & OpenShift Console Plugin overview, build targets, and deployment guide.
- 👉 **[README_TRACING.md](README_TRACING.md)**: Distributed tracing setup (required OpenShift operators, `make deploy-otel`, and querying traces by `kfp.run_id` in OpenShift **Observe → Traces** and **MLflow**).
- 👉 **[GUILDLLM_README.MD](GUILDLLM_README.MD)**: GuideLLM dynamic concurrency benchmarking (`make benchmark-llm` standalone OpenShift job and `benchmark_llm_op` pre-pipeline auto-tuning) and Stage 1/2 LLM tuning settings (`SDG_LLM_*`, `GRAPHRAG_CONCURRENT_REQUESTS`).
- 👉 **[README_CODE_METRICS.md](README_CODE_METRICS.md)**: Detailed guide for `CodeMetricsTracker` (files, lines of code, comments, blanks).
- 👉 **[README_METRICS.md](README_METRICS.md)**: Telemetry architecture for LLM token usage, duration latency tracking, and metric extensibility.
- 👉 **[resources/images/README.md](resources/images/README.md)**: Container image build process and disconnected/air-gapped registry mirroring.
- 👉 **[resources/openshift/README.md](resources/openshift/README.md)**: OpenShift image build process
- 👉 **[workflows/examples/code_understanding/README.md](workflows/examples/code_understanding/README.md)**: Code understanding package overview.
