# AUGUR: Code Understanding Workflow

This directory contains the core pipelines and components for AUGUR's Code Understanding workflow:
- **`pipelines/base/`**: Base Python implementations of the three pipeline stages:
  1. `data_generation.py` (Source ingestion, language detection, LLM code & config metadata extraction)
  2. `indexing.py` (GraphRAG knowledge graph extraction and vector embedding generation)
  3. `analysis.py` (Dependency extraction, architectural analysis, and migration report generation)
- **`pipelines/kubeflow/`**: Kubeflow Pipelines (KFP) wrappers for containerized, distributed execution across Kubernetes pods.
- **`pipelines/graphrag.py`**: In-process GraphRAG execution runner replacing legacy shell scripts.
- **`utils/`**: Core utilities including:
  - `llm_benchmark.py`: GuideLLM concurrency benchmarking and auto-tuning engine (`SDG_LLM_MAX_CONCURRENCY` and `GRAPHRAG_CONCURRENT_REQUESTS`).
  - `code_metrics_tracker.py`: Repository scope, file count, and lines of code (SLOC) measurement singleton.
  - `token_tracker.py`: Real-time token usage and cost estimation singleton.
  - `duration_tracker.py`: Per-step pipeline duration measurement and latency profiling.
  - `graphrag_utils.py`: GraphRAG querying, dependency analysis, and markdown report synthesis.
- **`telemetry/`**: Pluggable telemetry abstraction layer (`CustomTelemetry`, `MlFlowCustomTelemetry`, `BasicCustomTelemetry`).
- **`loaders/`**: Pluggable asset loaders for local filesystem and MLflow artifact registries.
- **`eval/`**: Benchmark evaluation and LLM-as-judge scoring.
- **`tests/`**: Comprehensive unit tests for telemetry, token cost tracking, durations, code metrics, and pipeline execution.

---

## Telemetry & Metrics Maintenance Guides

For architectural details and implementation guides across the telemetry subsystems:

- 👉 **[GUILDLLM_README.MD](../../../GUILDLLM_README.MD)**: GuideLLM dynamic concurrency benchmarking and pipeline auto-tuning guide.
- 👉 **[README_CODE_METRICS.md](../../../README_CODE_METRICS.md)**: Repository scope, file count & lines-of-code tracking guide.
- 👉 **[README_METRICS.md](../../../README_METRICS.md)**: LLM token usage, duration tracking, cross-pod artifact propagation, and metrics extensibility guide.
## Maintainer Guides

## Application migration analysis

The prompts under `assets/prompts/analysis` assess application migration and
recommend modernization from each application's detected libraries, frameworks,
runtimes, build tooling, and integrations. They prescribe no fixed destination
stack. Recommendations can retain, upgrade, replace, or remove dependencies;
each action must explain its application benefit, compatibility prerequisites,
affected components, and validation requirements.

The report first establishes a dependency inventory and then generates security
and support findings, modernization recommendations, a component migration plan,
integration findings, and regression risks. The enhanced prompts receive all of
those findings because they run without querying the index. The end-to-end plan
also receives the characterization test plan and the enhanced component plan.
Source/version gaps remain explicit, and generated findings do not become
independent proof of compatibility or security claims.

Both single-repository and multi-repository reports include all twelve report
sections. Multiple repositories retain separate dependency versions and
recommendations; coordinated migration requires evidence of a dependency or
integration. Enabling the previously skipped sections increases the number of
LLM queries for multi-repository reports from three to twelve and supplies more
context to later queries.

### Single repository with context

The single repository with context mode (`scripts/run_pipelines.sh --single-repo-with-context`,
or `make run-pipelines ARGS="--single-repo-with-context"`) generates metadata for
all listed repositories and builds **one shared GraphRAG index**. Both the
multi-repository overview report and the focal migration report query this
index. `GIT_REPO` and `GIT_BRANCH` select the focal repository and must match an
entry in the configured repository list. All supporting repositories' generated
source and metadata are indexed alongside the focal repository's data.

When run through host Make targets (`make install`,
`make apply-secrets`/`make update-secrets`, `make run-pipelines`), the list is
read from `.augurconfig/repo_list.json` (or an explicit `GIT_REPO_LIST` /
`PIPELINE_GIT_REPO_LIST` path) and synced into the `code-understanding-env`
Secret as `GIT_REPO_LIST_CONTENTS` without rebuilding container images (see
[.augurconfig/README.md](../../../.augurconfig/README.md)). Direct scripts and
local Python runs do not read `GIT_REPO_LIST` file paths automatically. The
submission script requires `GIT_REPO_LIST_CONTENTS`; the KFP and local context
pipeline functions accept explicit `runnable_repos` JSON, falling back to
`GIT_REPO_LIST_CONTENTS` when it is empty. There is no bundled-list fallback.

Before indexing, a catalog is built from generated metadata and provenance,
without additional model calls. A separate copy retains all listed repositories;
only the focal repository's imports receive sibling URL, slug, purpose, and
runtime annotations. Exact or separator-bounded package matches are resolved,
preferring the longest prefix and focal ownership on ties. This resolver does
not match declared build dependencies such as `pom.xml` entries, although their
generated evidence remains available in the shared index. Context extraction
rules represent resolved imports as sibling-qualified modules linked through
`CROSS_REPO_IMPORTS`, and provenance grounds repository ownership separately.

The focal report uses the usual single-repository artifact path and can replace
the report from a plain single-repository run of the same repository. The shared
index and overview use multi-repository project paths. The same index is also
published under the focal repository's dataset path for subsequent focal queries.
`repo_catalog.json` is
logged with the multi-repository metadata and excluded from GraphRAG input.
Context mode requires a full scan; `--analysis-only` is rejected.

Because this is a multi-repository index, the current indexing pipeline skips
GraphRAG evaluation. The focal query path receives the already-built combined
index, so ad-hoc focal queries use the same sibling context as the focal report.
For local notebook multi-repository reports, set `GIT_REPO_LIST_CONTENTS`; the
analysis notebook passes this list explicitly, including with MLflow without a
KFP run ID.

Report prompts distinguish repository ownership from scan coverage. External context
repositories are scanned and indexed; a focal report considers their effects on
the focal repository, including messaging, API contracts, shared dependencies,
databases, runtime, build, and deployment settings, even without a direct import.
When the indexed evidence shows no effect, the report is instructed to state that.
Findings and migration
actions retain the owning repository URL/slug. Exclusion claims require explicit scan
metadata at the repository or path scope; missing retrieved evidence is a coverage gap.

### Evidence and output compatibility

Exact target versions, CVEs, supported upgrade paths, and support-status claims
require supplied reference evidence. Without it, the prompts recommend a
direction, mark verification tasks, and use `null` for unknown JSON scalar
values. Imported package names do not establish versions, declared constraints
are distinguished from resolved versions, and conflicting versions retain their
repository/module scope. This workflow does not automatically fetch vendor
documentation or perform a live vulnerability scan.

### Output and asset changes

Consumers of the earlier RHEL-oriented report must migrate these JSON fields:

| Previous field | Application migration field |
| --- | --- |
| `rhel_enhanced_code_migration_plan` | `modernization_enhanced_code_migration_plan` |
| `rhel10_compatibility_issues` | `application_compatibility_issues` (array of strings) |
| `rhel10_compatibility_issues_reference_sources` | `application_compatibility_issues_reference_sources` |

The `code_migration_plan` and `end_to_end_migration_plan` top-level keys and
existing general plan fields remain. Component plans add modernization actions,
prerequisites, and validation steps. Enhanced component plans include structured
`modernization_recommendations` with current/target versions, action, rationale,
evidence status, sources, and verification tasks. The end-to-end plan adds
affected repositories/components, completion criteria, and rollback
considerations. `runtime_upgrade_required` now describes an application-driven
change or is `null` when no change is established. Unknown versions remain
`null`; absent lists are `[]`.

The static assets `analysis/system-prompt/rhel-admin` and
`analysis/additional-context/rhel8-to-10` are replaced by
`analysis/system-prompt/application-migration` and
`analysis/additional-context/application-modernization`. Deployments using
`ASSET_LOADER=mlflow` must register the updated assets together with the analyzer
update using their existing asset publication process. No assets are published
automatically by this change.

Authoritative repository arguments constrain prompts in all three scan modes.
For `ASSET_LOADER=mlflow`, use `make upload-mlflow-assets` to publish this
branch's updated GraphRAG, metadata-generation, and analysis prompts together.

## Repository exclusions with `.augurignore`

To exclude repository content from Augur analysis, commit an optional
`.augurignore` file at the root of the repository before running Augur. Augur
reads only `<repository-root>/.augurignore` from the selected remote branch;
nested files and runtime patterns are unsupported.

The file uses Git-compatible ignore rules through `pathspec`, including ordered
rules, wildcards, directory rules, and negation. Its exclusions are additive to
Augur's built-in exclusions: a negated rule cannot re-include a file or
directory that Augur already excludes. If the file is absent, empty, or
comment-only, existing behavior is unchanged.

Augur must clone the repository before it can discover this file, so its rules
do not reduce clone or download contents. Once loaded, ignored paths are
skipped during language detection, metadata loading, and dataset generation.
A present file that cannot be read as UTF-8 or compiled fails that repository
before analysis rather than proceeding without the requested exclusions.

Normal logs report whether the root file was found, its active-pattern count,
the active patterns in file order, and aggregate excluded file and directory
counts. Individual excluded paths are logged only at debug level.

Migration reports include an **Ignored / unexplored locations** section beside
the codebase scope summary. It lists paths skipped because of symlinks or
`.augurignore` rules, grouped by repository, with a reason for each path.
An ignored directory is listed once; its contents are not searched or listed.
Safe internal file symlinks remain eligible for analysis. The list travels in
`project_metrics.json` and informs the summary and migration-risk prompts about
coverage gaps and build validation needs. Older artifacts without this list are
reported as “not recorded.”

```gitignore
# Generated fixtures
tests/fixtures/generated/

# Large captured payloads
**/*.har

# Ignore reports except the maintained example
reports/*
!reports/example.md
```

## Telemetry & Metrics Maintenance Guide

- 👉 **[GUILDLLM_README.MD](../../../GUILDLLM_README.MD)**: GuideLLM dynamic concurrency benchmarking (`make benchmark-llm` and `benchmark_llm_op`).
- 👉 **[README_LOGGING.md](../../../README_LOGGING.md)**: Unified console logging, `LOGLEVEL` environment configuration, and container stdout architecture.
- 👉 **[README_METRICS.md](../../../README_METRICS.md)**: Telemetry architecture, LLM token metrics, pipeline duration tracking, and metric expansion guide.
