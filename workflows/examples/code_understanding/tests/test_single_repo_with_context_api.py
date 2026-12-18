"""Unit tests for single-repo-with-context FastAPI, pipeline_service, and KFP run extraction."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

_PROJECT_ROOT = Path(__file__).resolve().parents[4]
_CODE_UNDERSTANDING_DIR = Path(__file__).resolve().parents[1]
for _p in (str(_PROJECT_ROOT), str(_CODE_UNDERSTANDING_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from api.pipeline_service import fetch_reports_from_mlflow, submit_pipeline_run  # noqa: E402
from services.get_run_status import extract_run_target  # noqa: E402


class TestSingleRepoWithContextApi(unittest.TestCase):
    def test_submit_pipeline_run_context_mode_passes_focal_and_runnable_repos(self):
        repos = [
            {"git_repo": "https://github.com/org/billing-api", "git_branch": "main"},
            {"git_repo": "https://github.com/org/shared-auth", "git_branch": "main"},
        ]
        captured = {}

        def fake_trigger(pipeline_name, run_name, params, **kwargs):
            captured["pipeline_name"] = pipeline_name
            captured["run_name"] = run_name
            captured["params"] = params
            return SimpleNamespace(run_id="kfp-ctx-1")

        with patch("services.trigger_run.trigger_run", side_effect=fake_trigger), \
             patch("services.update_repos.log_repos"):
            res = submit_pipeline_run(
                repos=repos,
                project_slug="billing-mod",
                scan_mode="single-repo-with-context",
                focal_repo=repos[0],
            )

        self.assertEqual(res["job_id"], "kfp-ctx-1")
        self.assertEqual(res["pipeline_name"], "single_repo_with_context")
        self.assertEqual(res["scan_mode"], "single-repo-with-context")
        self.assertEqual(captured["pipeline_name"], "single_repo_with_context")
        self.assertTrue(captured["run_name"].startswith("single_repo_with_context_billing-mod_"))
        self.assertEqual(captured["params"]["git_repo"], repos[0]["git_repo"])
        self.assertEqual(captured["params"]["git_branch"], "main")
        self.assertEqual(json.loads(captured["params"]["runnable_repos"]), repos)
        self.assertEqual(captured["params"]["project_slug"], "billing-mod")

    def test_submit_pipeline_run_context_mode_rejects_analysis_only_and_missing_focal(self):
        repos = [
            {"git_repo": "https://github.com/org/billing-api", "git_branch": "main"},
            {"git_repo": "https://github.com/org/shared-auth", "git_branch": "main"},
        ]
        with self.assertRaisesRegex(ValueError, "analysis-only"):
            submit_pipeline_run(
                repos=repos,
                pipeline_run_id="prior-run-1",
                scan_mode="single-repo-with-context",
                focal_repo=repos[0],
            )

        with self.assertRaises(ValueError):
            submit_pipeline_run(
                repos=repos,
                scan_mode="single-repo-with-context",
                focal_repo={"git_repo": "https://github.com/org/not-in-list", "git_branch": "main"},
            )

    def test_extract_run_target_identifies_context_run_and_all_repos(self):
        repos = [
            {"git_repo": "https://github.com/org/billing-api", "git_branch": "main"},
            {"git_repo": "https://github.com/org/shared-auth", "git_branch": "dev"},
        ]
        fake_run = SimpleNamespace(
            display_name="single_repo_with_context_billing-mod_20261216_120000",
            runtime_config=SimpleNamespace(
                parameters={
                    "git_repo": repos[0]["git_repo"],
                    "git_branch": "main",
                    "runnable_repos": json.dumps(repos),
                    "project_slug": "billing-mod",
                }
            ),
        )
        target = extract_run_target(fake_run, fallback_id="r1", include_env_repo=False)
        self.assertEqual(target["scan_mode"], "single-repo-with-context")
        self.assertEqual(target["multi_repo"], False)
        self.assertEqual(target["git_repo"], repos[0]["git_repo"])
        self.assertEqual(target["project_slug"], "billing-mod")
        self.assertEqual(target["repos"], repos)

    def test_fetch_reports_from_mlflow_returns_focal_and_overview_reports_for_context_mode(self):
        calls = []

        def fake_fetch_reports(**kwargs):
            calls.append(kwargs)
            if kwargs["multi_repo"]:
                return ("# Overview MD", None, "billing-mod")
            return ("# Focal MD", None, "billing-api-main")

        fake_fetch_mod = SimpleNamespace(fetch_reports=fake_fetch_reports)
        with patch.dict(sys.modules, {"services.fetch_reports": fake_fetch_mod}):
            res = fetch_reports_from_mlflow(
                git_repo="https://github.com/org/billing-api",
                git_branch="main",
                project_slug="billing-mod",
                pipeline_run_id="kfp-ctx-1",
                scan_mode="single-repo-with-context",
            )

        self.assertEqual(len(calls), 2)
        self.assertEqual(res["analysis_report"], "# Focal MD")
        self.assertEqual(res["overview_report"], "# Overview MD")
        self.assertEqual(res["scan_mode"], "single-repo-with-context")

    def test_submit_pipeline_run_forwards_llm_benchmark_enabled_and_bypassed_params(self):
        repo = [{"git_repo": "https://github.com/org/billing-api", "git_branch": "main"}]
        captured = {}

        def fake_trigger(pipeline_name, run_name, params, **kwargs):
            captured["params"] = params
            return SimpleNamespace(run_id="kfp-bench-1")

        with patch("services.trigger_run.trigger_run", side_effect=fake_trigger), \
             patch("services.update_repos.log_repos"):
            submit_pipeline_run(
                repos=repo,
                llm_benchmark={
                    "run_llm_benchmark": True,
                    "concurrency_levels": "1,4,8,16",
                    "max_seconds": 30,
                    "max_requests": 24,
                    "prompt_tokens": 1024,
                    "output_tokens": 512,
                },
            )

        self.assertEqual(captured["params"]["run_llm_benchmark"], "true")
        self.assertEqual(captured["params"]["guidellm_concurrency_levels"], "1,4,8,16")
        self.assertEqual(captured["params"]["guidellm_max_seconds"], 30)
        self.assertEqual(captured["params"]["guidellm_max_requests"], 24)
        self.assertEqual(captured["params"]["guidellm_prompt_tokens"], 1024)
        self.assertEqual(captured["params"]["guidellm_output_tokens"], 512)
        self.assertNotIn("sdg_llm_max_concurrency", captured["params"])

        with patch("services.trigger_run.trigger_run", side_effect=fake_trigger), \
             patch("services.update_repos.log_repos"):
            submit_pipeline_run(
                repos=repo,
                llm_benchmark={
                    "run_llm_benchmark": False,
                    "sdg_llm_max_concurrency": 12,
                    "graphrag_concurrent_requests": 16,
                },
            )

        self.assertEqual(captured["params"]["run_llm_benchmark"], "false")
        self.assertEqual(captured["params"]["sdg_llm_max_concurrency"], 12)
        self.assertEqual(captured["params"]["graphrag_concurrent_requests"], 16)
        self.assertNotIn("guidellm_concurrency_levels", captured["params"])

    def test_llm_benchmark_config_validates_concurrency_levels(self):
        from api.pipeline_service import _build_benchmark_kfp_params

        params = _build_benchmark_kfp_params({"run_llm_benchmark": True, "concurrency_levels": " 1, 2, 4 , 8 "})
        self.assertEqual(params["guidellm_concurrency_levels"], "1,2,4,8")
        self.assertNotIn("guidellm_concurrency_levels", _build_benchmark_kfp_params({"run_llm_benchmark": True, "concurrency_levels": ""}))

        for bad in ("abc", "1, 2, -5", "0,4", "1,,4"):
            with self.assertRaises(ValueError):
                _build_benchmark_kfp_params({"run_llm_benchmark": True, "concurrency_levels": bad})


if __name__ == "__main__":
    unittest.main()
