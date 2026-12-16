# Host Configuration (`.augurconfig/`)

`.augurconfig/` holds host-managed runtime configuration for Augur. Files here stay on the host outside container images and Kubeflow pipeline definitions, so changing configuration does not require rebuilding container images.

Currently this directory manages the multi-repository list (`repo_list.json`).

## Setup

Copy the tracked example to create your active repository list (never created or overwritten automatically):

```bash
cp .augurconfig/repo_list.example.json .augurconfig/repo_list.json
```

`.augurconfig/repo_list.json` is gitignored and excluded from container build contexts (`.dockerignore`). `.augurconfig/repo_list.example.json` is tracked as a reference template.

## `repo_list.json` Format

`repo_list.json` must be a JSON array of repository objects (`[]` is valid; an empty file is invalid):

```json
[
  {
    "git_repo": "https://github.com/kfrankli/northpolesouthern-timetable",
    "git_branch": "main"
  },
  {
    "git_repo": "https://github.com/kfrankli/northpolesouthern-train",
    "git_branch": "main"
  }
]
```

Fields per entry:
- `git_repo` *(required)*: Non-empty string repository URL.
- `git_branch` *(optional)*: Non-empty string branch name (defaults to `main` at runtime when omitted).
- `git_username`, `git_token` *(optional)*: Per-repository credentials for private repositories. Keep credentials only in gitignored local files—never commit tokens to tracked files.

## Delivery to OpenShift Pods (No Image Rebuild)

Host Make targets `make apply-secrets` (also invoked by `make update-secrets` and during `make install` after namespace and Helm setup) and `make run-pipelines` require `python3` on the host to validate the selected JSON file before mutating the `code-understanding-env` Secret or submitting a pipeline run, then store its contents in `code-understanding-env` under key `GIT_REPO_LIST_CONTENTS`.

Cluster jobs and Kubeflow Pipeline pods read `GIT_REPO_LIST_CONTENTS` from that Secret at runtime. After editing `.augurconfig/repo_list.json`, apply changes without rebuilding images:

```bash
make update-secrets
```

`make run-pipelines` also validates and re-syncs `GIT_REPO_LIST_CONTENTS` before launching a run.

> Note: Kubeflow pipeline compilation (`make upload-pipelines`) binds the keys present in `code-understanding-env` at upload time. If `make install` ran without `GIT_REPO_LIST_CONTENTS` present in the Secret, run `make update-secrets` followed by `make upload-pipelines` once so KFP component pods receive the key.

## Path Precedence & Overrides

Host Make targets resolve the repository list path in this order (explicit Make CLI assignments override `.env`):

1. `PIPELINE_GIT_REPO_LIST` — per-run override.
2. `GIT_REPO_LIST` — configured in `.env` (`.env.template` defaults to `.augurconfig/repo_list.json`; external or legacy paths remain supported).
3. `.augurconfig/repo_list.json` — used automatically when neither variable is set and the file exists.

If an explicitly configured path is missing or invalid JSON, `make apply-secrets` and `make run-pipelines` abort before mutating the `code-understanding-env` Secret or submitting a pipeline run and do not fall back to another file. When neither variable is set and `.augurconfig/repo_list.json` does not exist, no-list single-repo and externally managed Secret workflows continue working without silently reading `repo_list.example.json`.

## Focal Repository & Pipeline Examples

`GIT_REPO` and `GIT_BRANCH` in `.env` (or `PIPELINE_GIT_REPO` / `PIPELINE_GIT_BRANCH` on the Make command line) select the focal repository. In `--single-repo-with-context` mode, `(GIT_REPO, GIT_BRANCH)` must match an entry in the active repository list.

`make run-pipelines` defaults to `ARGS="--single-repo"`:

```bash
# Multi-repo run using GIT_REPO_LIST (.augurconfig/repo_list.json)
make run-pipelines ARGS="--multi-repo"

# Single-repo-with-context run (focal GIT_REPO + GIT_BRANCH must match a list entry)
make run-pipelines ARGS="--single-repo-with-context"

# One-off path override without editing .env
make run-pipelines ARGS="--multi-repo" PIPELINE_GIT_REPO_LIST=/path/to/custom_repos.json
```

These overrides leave the host `.env` unchanged, but `make run-pipelines` writes
the selected repository-list contents and any focal repository/branch overrides
into the in-cluster `code-understanding-env` Secret. Those values persist until
replaced, for example by `make update-secrets` or a later run with new values.

## Direct Local Execution Note

`GIT_REPO_LIST`, `PIPELINE_GIT_REPO_LIST`, and `.augurconfig/repo_list.json` are consumed by host Make targets, not automatically by direct script or local Python invocations:

- Direct `workflows/examples/code_understanding/scripts/run_pipelines.sh --single-repo-with-context` invocations require `GIT_REPO_LIST_CONTENTS`.
- KFP and local context pipeline functions accept explicit `runnable_repos` JSON, then use `GIT_REPO_LIST_CONTENTS` when it is empty. Local multi-repo orchestration uses the same order. These paths do **not** fall back to bundled assets or a historical repository list.
- MLflow analysis-only runs recover the repository arguments saved for the explicitly selected prior run; this is separate from loading a host configuration file. Context mode does not support `--analysis-only`.
- The local analysis notebook passes `GIT_REPO_LIST_CONTENTS` explicitly for multi-repository reports, including with MLflow when no KFP run ID is available.

```bash
export GIT_REPO_LIST_CONTENTS="$(cat .augurconfig/repo_list.json)"
```

Ansible playbooks under `playbooks/` are unchanged by this Make-based configuration flow.
