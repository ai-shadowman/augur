"""Delete a single KFP pipeline run and purge its associated MLflow records."""

from __future__ import annotations

import time
from typing import Any

from loaders.default_asset_loader import DefaultAssetLoader
from services.get_run_status import (
    _normalize_state,
    _safe_str,
    _unwrap_run,
    extract_run_target,
    matches_run_workspace,
)
from services.update_repos import _is_kfp_configured
from utils.pipeline_utils import sanitize_slug
from utils.service_utils import create_client, get_kfp_experiment_name

_TERMINAL_RUN_STATES = frozenset({"SUCCEEDED", "FAILED", "CANCELED", "CANCELLED", "SKIPPED", "ERROR"})


def _run_state(run: Any) -> str:
    return _normalize_state(getattr(run, "state", None) or getattr(run, "runtime_state", None))


def _terminate_and_wait(kfp_client: Any, run_id: str, state: str) -> None:
    if state in _TERMINAL_RUN_STATES:
        return
    if state not in {"CANCELING", "CANCELLING"}:
        kfp_client.terminate_run(run_id)

    # The SDK completion waiter omits canceled states.
    deadline = time.monotonic() + 30
    while True:
        run = _unwrap_run(kfp_client.get_run(run_id=run_id))
        if _run_state(run) in _TERMINAL_RUN_STATES:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"KFP run '{run_id}' did not terminate within 30 seconds; retry deletion.")
        time.sleep(min(1, remaining))


def delete_kfp_run(
    job_id: str,
    git_repo: str = "",
    git_branch: str = "main",
    multi_repo: bool = False,
    project_slug: str = "",
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Terminate (if active) and delete a KFP run along with its MLflow runs and traces."""
    run_id = (job_id or "").strip()
    if not run_id:
        raise ValueError("job_id is required.")

    workspace = sanitize_slug(workspace) or "default"
    if not _is_kfp_configured() and not namespace:
        raise RuntimeError("KFP is not configured; cannot verify run ownership.")

    kfp_client = create_client(namespace=namespace)
    try:
        run_detail = kfp_client.get_run(run_id=run_id)
    except Exception as exc:
        if getattr(exc, "status", None) in (404, "404"):
            raise LookupError(f"KFP run '{run_id}' not found: {exc}") from exc
        raise

    run_obj = _unwrap_run(run_detail)
    info = extract_run_target(run_obj, fallback_id=run_id, include_env_repo=False)
    try:
        experiment = kfp_client.get_experiment(experiment_name=get_kfp_experiment_name(workspace=workspace))
    except Exception as exc:
        raise RuntimeError(f"Could not verify workspace ownership for KFP run '{run_id}': {exc}") from exc
    experiment_id = _safe_str(experiment, "experiment_id")
    if (
        not experiment_id
        or _safe_str(run_obj, "experiment_id") != experiment_id
        or not matches_run_workspace(info["project_workspace"], workspace)
    ):
        raise LookupError(f"KFP run '{run_id}' not found in workspace '{workspace}'.")

    _terminate_and_wait(kfp_client, run_id, _run_state(run_obj))

    loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
    deleted_mlflow_runs = loader.purge_run_records(run_id)

    if hasattr(kfp_client, "delete_run"):
        kfp_client.delete_run(run_id)
    else:
        kfp_client._run_api.delete_run(run_id)

    return {
        "deleted": True,
        "job_id": run_id,
        "run_id": run_id,
        "deleted_mlflow_runs": deleted_mlflow_runs,
    }
