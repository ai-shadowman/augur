"""Context scans keep workspace scoping when combined with the newer run interface."""

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest


ROOT = Path(__file__).resolve().parents[1]
REPOS = [
    {"git_repo": "https://github.com/org/focal", "git_branch": "main"},
    {"git_repo": "https://github.com/org/sibling", "git_branch": "main"},
]


class TestContextSubmission(unittest.TestCase):
    def submit(self, args, **overrides):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            capture = directory / "submission.json"
            python = directory / "python3"
            python.write_text(
                f"#!{sys.executable}\n"
                "import json, os\n"
                "with open(os.environ['CAPTURE'], 'w') as f:\n"
                "    json.dump({'pipeline': os.environ['KFP_TRIGGER_PIPELINE'], "
                "'params': json.loads(os.environ['KFP_TRIGGER_PARAMS']), "
                "'repos': json.loads(os.environ.get('KFP_TRIGGER_REPOS_JSON') or '[]'), "
                "'caching': os.environ['KFP_TRIGGER_ENABLE_CACHING']}, f)\n"
            )
            python.chmod(0o755)
            env = dict(
                os.environ, PATH=f"{directory}:{os.environ.get('PATH', '')}",
                CAPTURE=str(capture), KFP_NAMESPACE="test-ns", KFP_HOST="https://kfp.invalid",
                GIT_REPO=REPOS[0]["git_repo"], GIT_BRANCH="main",
                GIT_REPO_LIST_CONTENTS=json.dumps(REPOS), PIPELINE_RUN_ID="prior-run",
                PROJECT_WORKSPACE="", PROJECT_SLUG="",
            )
            env.update(overrides)
            result = subprocess.run(
                ["/bin/bash", str(ROOT / "scripts/run_pipelines.sh"), *args],
                env=env, capture_output=True, text=True, timeout=15,
            )
            return result, json.loads(capture.read_text()) if capture.exists() else None

    def test_context_submission_preserves_workspace_project_and_repo_list(self):
        result, request = self.submit([
            "--single-repo-with-context", "--project-workspace", "team-a",
            "--project-slug", "portfolio",
        ])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(request["pipeline"], "single_repo_with_context")
        self.assertEqual(request["params"]["project_workspace"], "team-a")
        self.assertEqual(request["params"]["project_slug"], "portfolio")
        self.assertEqual(request["repos"], REPOS)
        self.assertEqual(request["caching"], "false")

    def test_existing_analysis_only_modes_keep_run_id_and_caching(self):
        for flag, pipeline in (("--single-repo", "single_repo"), ("--multi-repo", "multi_repo")):
            with self.subTest(flag=flag):
                result, request = self.submit([flag, "--analysis-only", "--project-workspace", "team-a"])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(request["pipeline"], pipeline)
                self.assertEqual(request["params"]["pipeline_run_id"], "prior-run")
                self.assertEqual(request["params"]["project_workspace"], "team-a")
                self.assertEqual(request["caching"], "true")

    def test_context_analysis_only_is_rejected_before_submission(self):
        result, request = self.submit(["--single-repo-with-context", "--analysis-only"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("not supported", result.stderr)
        self.assertIsNone(request)

    def test_context_requires_focal_repository_before_submission(self):
        result, request = self.submit(["--single-repo-with-context"], GIT_REPO="")
        self.assertEqual(result.returncode, 1)
        self.assertIn("GIT_REPO", result.stderr)
        self.assertIsNone(request)


class TestContextPipelineWorkspace(unittest.TestCase):
    def test_every_kubeflow_stage_receives_workspace(self):
        # Exercise the real orchestration body with external KFP task creation replaced.
        source = ROOT / "pipelines/orchestrator.py"
        tree = ast.parse(source.read_text())
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                        and n.name == "single_repo_with_context_pipeline")
        function.decorator_list = []
        calls = {}

        class Task:
            output = "artifact"
            outputs = {"graphrag_dir": "graph", "codebase_dir": "code"}

            def after(self, previous):
                return self

        def record(name):
            def create(**kwargs):
                calls[name] = kwargs
                return Task()
            return create

        namespace = {
            "os": os, "uses_kfp": lambda: True, "SCAN_MODE": "single-repo-with-context",
            "validate_focal_repo_op": record("validate"),
            "annotate_focal_repo_op": record("annotate"),
            "DataGenerationPipeline": types.SimpleNamespace(run_multi_repo=record("generate")),
            "IndexingPipeline": types.SimpleNamespace(run_multi_repo=record("overview-index"), run=record("focal-index")),
            "AnalysisPipeline": types.SimpleNamespace(run_multi_repo=record("overview-report"), run=record("focal-report")),
        }
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), namespace)
        namespace["single_repo_with_context_pipeline"](
            git_repo=REPOS[0]["git_repo"], git_branch="main",
            project_workspace="team-a", project_slug="portfolio",
        )
        for stage in ("validate", "generate", "overview-index", "overview-report", "annotate", "focal-index", "focal-report"):
            self.assertEqual(calls[stage]["project_workspace"], "team-a", stage)
        for stage in ("overview-index", "overview-report"):
            self.assertEqual(calls[stage]["project_slug"], "portfolio")
        for stage in ("focal-index", "focal-report"):
            self.assertEqual(calls[stage]["scan_mode"], "single-repo-with-context")
