"""Thin bridge between the FastAPI layer and the KFP / MLflow services."""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_CODE_UNDERSTANDING_DIR = str(
    Path(__file__).resolve().parent.parent / "workflows" / "examples" / "code_understanding"
)
if _CODE_UNDERSTANDING_DIR not in sys.path:
    sys.path.insert(0, _CODE_UNDERSTANDING_DIR)

logger = logging.getLogger(__name__)


CONTEXT_SCAN_MODE = "single-repo-with-context"


def _normalize_scan_mode(raw: str | None) -> str:
    cleaned = (raw or "").strip().lower().replace("_", "-")
    if cleaned in ("single-repo-with-context", "context"):
        return CONTEXT_SCAN_MODE
    return ""


def _build_benchmark_kfp_params(llm_benchmark: dict[str, Any] | None) -> dict[str, Any]:
    """Translate optional UI/API ``llm_benchmark`` config into KFP pipeline parameters."""
    if not isinstance(llm_benchmark, dict):
        return {}
    out: dict[str, Any] = {}
    enabled = bool(llm_benchmark.get("run_llm_benchmark", True))
    out["run_llm_benchmark"] = "true" if enabled else "false"
    if enabled:
        levels = str(llm_benchmark.get("concurrency_levels") or "").strip()
        if levels:
            parts = [p.strip() for p in levels.split(",")]
            if any(not p or not p.isdigit() or int(p) <= 0 for p in parts):
                raise ValueError(
                    "concurrency_levels must be a comma-separated list of positive integers (e.g. '1,2,4,8')."
                )
            out["guidellm_concurrency_levels"] = ",".join(parts)
        for src_key, dst_key in (
            ("max_seconds", "guidellm_max_seconds"),
            ("max_requests", "guidellm_max_requests"),
            ("prompt_tokens", "guidellm_prompt_tokens"),
            ("output_tokens", "guidellm_output_tokens"),
        ):
            val = llm_benchmark.get(src_key)
            if val is not None and int(val) > 0:
                out[dst_key] = int(val)
    else:
        for key in ("sdg_llm_max_concurrency", "graphrag_concurrent_requests"):
            val = llm_benchmark.get(key)
            if val is not None and int(val) > 0:
                out[key] = int(val)
    return out


def submit_pipeline_run(
    repos: list[dict[str, str]],
    git_branch: str = "main",
    namespace: str | None = None,
    workspace: str | None = None,
    pipeline_run_id: str = "",
    project_slug: str = "",
    scan_mode: str = "",
    focal_repo: dict[str, str] | None = None,
    llm_benchmark: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Submit a KFP pipeline run via ``services.trigger_run``."""
    from services.trigger_run import trigger_run
    from services.update_repos import log_repos
    from utils.pipeline_utils import generate_multi_repo_slug, sanitize_slug

    source_path = os.environ.get("PARENT_SOURCE_PATH", "source")
    target_path = os.environ.get("PARENT_TARGET_PATH", "target")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    clean_ws = sanitize_slug(workspace or "")
    ws_param = clean_ws if (clean_ws and clean_ws.lower() != "default") else ""
    norm_scan_mode = _normalize_scan_mode(scan_mode)

    has_credentials = any(bool((r.get("git_token") or "").strip()) for r in repos)
    catalog_entries: list[dict[str, str]] = []
    public_repos: list[dict[str, str]] = []
    for r in repos:
        branch = (r.get("git_branch") or git_branch or "main").strip() or "main"
        pub = {"git_repo": r["git_repo"].strip(), "git_branch": branch}
        public_repos.append(pub)
        tok = (r.get("git_token") or "").strip()
        catalog_entries.append(
            {**pub, "git_username": (r.get("git_username") or "").strip(), "git_token": tok}
            if tok
            else dict(pub)
        )

    if norm_scan_mode == CONTEXT_SCAN_MODE:
        if pipeline_run_id:
            raise ValueError(
                "Single-repo-with-context requires a full scan; analysis-only re-runs are not supported."
            )
        if len(public_repos) < 2:
            raise ValueError(
                "Single-repo-with-context requires at least 2 repositories (1 focal + 1 or more context repositories)."
            )
        if not focal_repo or not (focal_repo.get("git_repo") or "").strip():
            raise ValueError("focal_repo is required when scan_mode is 'single-repo-with-context'.")
        focal_url = focal_repo["git_repo"].strip()
        focal_branch = (focal_repo.get("git_branch") or "main").strip() or "main"
        from utils.repo_catalog import require_focal_in_list

        require_focal_in_list(focal_url, focal_branch, public_repos)

        pipeline_name = "single_repo_with_context"
        resolved_slug = generate_multi_repo_slug(public_repos, project_slug=project_slug)
        run_name = (
            f"single_repo_with_context_{resolved_slug}_{timestamp}"
            if resolved_slug and resolved_slug != "multi-repo"
            else f"single_repo_with_context_{timestamp}"
        )
        if catalog_entries:
            try:
                log_repos(catalog_entries, namespace=namespace, workspace=workspace)
            except Exception:
                if has_credentials:
                    raise
                logger.warning(
                    "log_repos failed for single-repo-with-context; continuing with pipeline submission.",
                    exc_info=True,
                )
        params = {
            "git_repo": focal_url,
            "git_branch": focal_branch,
            "parent_source_path": source_path,
            "parent_target_path": target_path,
            "runnable_repos": json.dumps(public_repos),
            "project_slug": resolved_slug,
            "project_workspace": ws_param,
        }
    elif len(repos) == 1:
        entry = catalog_entries[0]
        repo_url = entry["git_repo"]
        branch = entry["git_branch"]
        pipeline_name = "single_repo"
        run_name = f"single_repo_{timestamp}"
        resolved_slug = ""
        params: dict[str, Any] = {
            "git_repo": repo_url,
            "git_branch": branch,
            "parent_source_path": source_path,
            "parent_target_path": target_path,
            "pipeline_run_id": pipeline_run_id,
            "project_workspace": ws_param,
        }
        try:
            log_repos(
                [entry],
                namespace=namespace,
                workspace=workspace,
            )
        except Exception:
            if has_credentials:
                raise
            logger.warning(
                "log_repos failed for single-repo; continuing with pipeline submission.",
                exc_info=True,
            )
    else:
        pipeline_name = "multi_repo"
        resolved_slug = generate_multi_repo_slug(public_repos, project_slug=project_slug)
        run_name = (
            f"multi_repo_{resolved_slug}_{timestamp}"
            if resolved_slug and resolved_slug != "multi-repo"
            else f"multi_repo_{timestamp}"
        )
        if catalog_entries:
            try:
                log_repos(catalog_entries, namespace=namespace, workspace=workspace)
            except Exception:
                if has_credentials:
                    raise
                logger.warning(
                    "log_repos failed; continuing with pipeline submission.",
                    exc_info=True,
                )
        params = {
            "parent_source_path": source_path,
            "parent_target_path": target_path,
            "pipeline_run_id": pipeline_run_id,
            "runnable_repos": json.dumps(public_repos),
            "project_slug": resolved_slug,
            "project_workspace": ws_param,
        }

    if not pipeline_run_id and llm_benchmark is not None:
        params.update(_build_benchmark_kfp_params(llm_benchmark))

    enable_caching = bool(pipeline_run_id)
    run = trigger_run(
        pipeline_name,
        run_name,
        params,
        enable_caching=enable_caching,
        namespace=namespace,
        workspace=workspace,
    )
    return {
        "job_id": run.run_id,
        "run_name": run_name,
        "pipeline_name": pipeline_name,
        "scan_mode": norm_scan_mode,
        "project_slug": resolved_slug,
        "project_workspace": ws_param or "default",
    }


def list_runs(
    limit: int = 20,
    namespace: str | None = None,
    workspace: str | None = None,
) -> list[dict[str, Any]]:
    """Return recent KFP runs via ``services.list_runs``."""
    from services.list_runs import list_kfp_runs

    return list_kfp_runs(limit=limit, namespace=namespace, workspace=workspace)


def get_run_status(job_id: str, namespace: str | None = None) -> str:
    """Return the normalised KFP state via ``services.get_run_status``."""
    from services.get_run_status import get_kfp_run_state

    return get_kfp_run_state(job_id, namespace=namespace)


def get_run_info(job_id: str, namespace: str | None = None) -> dict[str, Any]:
    """Return the normalised KFP state and runtime parameters via ``services.get_run_status``."""
    from services.get_run_status import get_kfp_run_info

    return get_kfp_run_info(job_id, namespace=namespace)


def delete_pipeline_run(
    job_id: str,
    git_repo: str = "",
    git_branch: str = "main",
    multi_repo: bool = False,
    project_slug: str = "",
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Delete a KFP run and purge its MLflow records via ``services.delete_run``."""
    from services.delete_run import delete_kfp_run

    return delete_kfp_run(
        job_id=job_id,
        git_repo=git_repo,
        git_branch=git_branch,
        multi_repo=multi_repo,
        project_slug=project_slug,
        namespace=namespace,
        workspace=workspace,
    )


def fetch_reports_from_mlflow(
    git_repo: str = "",
    git_branch: str = "main",
    multi_repo: bool = False,
    namespace: str | None = None,
    workspace: str | None = None,
    project_slug: str = "",
    pipeline_run_id: str = "",
    scan_mode: str = "",
) -> dict[str, Any]:
    """Fetch migration + evaluation reports (plus ecosystem overview for context runs) via ``services.fetch_reports``."""
    from services.fetch_reports import fetch_reports
    from utils.eval_utils import aggregate_evaluation_scores

    norm_scan_mode = _normalize_scan_mode(scan_mode)
    is_context = norm_scan_mode == CONTEXT_SCAN_MODE

    migration_report, evaluation_report, git_slug = fetch_reports(
        git_repo=git_repo,
        git_branch=git_branch,
        multi_repo=False if is_context else multi_repo,
        namespace=namespace,
        workspace=workspace,
        project_slug="" if is_context else project_slug,
        pipeline_run_id=pipeline_run_id,
    )
    overview_report: str | None = None
    if is_context:
        try:
            overview_report, _, _ = fetch_reports(
                git_repo="",
                git_branch=git_branch,
                multi_repo=True,
                namespace=namespace,
                workspace=workspace,
                project_slug=project_slug,
                pipeline_run_id=pipeline_run_id,
            )
        except Exception:
            logger.warning(
                "Could not fetch ecosystem overview report for context run %s (slug=%r)",
                pipeline_run_id,
                project_slug,
                exc_info=True,
            )
    evaluation_scores = aggregate_evaluation_scores(evaluation_report)
    return {
        "migration_report": migration_report,
        "analysis_report": migration_report,
        "overview_report": overview_report,
        "evaluation_report": evaluation_report,
        "evaluation_scores": evaluation_scores,
        "git_slug": git_slug,
        "scan_mode": norm_scan_mode,
    }
