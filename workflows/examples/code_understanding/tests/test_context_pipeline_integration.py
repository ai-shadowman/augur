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

    def test_context_requires_repo_list_before_submission(self):
        result, request = self.submit(["--single-repo-with-context"], GIT_REPO_LIST_CONTENTS="")
        self.assertEqual(result.returncode, 1)
        self.assertIn("GIT_REPO_LIST_CONTENTS", result.stderr)
        self.assertIsNone(request)

    def run_real_python_submission(self, args, **overrides):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            capture = directory / "real_submission.json"
            stubs = directory / "stubs"
            (stubs / "services").mkdir(parents=True)
            (stubs / "services" / "__init__.py").write_text("", encoding="utf-8")
            (stubs / "services" / "update_repos.py").write_text(
                "def log_repos(repos, namespace=None, workspace=None):\n    return None\n",
                encoding="utf-8",
            )
            (stubs / "services" / "trigger_run.py").write_text(
                "import json, os, types\n"
                "def trigger_run(pipeline_name, run_name, params, enable_caching=False, namespace=None, workspace=None):\n"
                "    with open(os.environ['CAPTURE'], 'w', encoding='utf-8') as f:\n"
                "        json.dump({'pipeline': pipeline_name, 'run_name': run_name, 'params': params, "
                "'caching': enable_caching, 'workspace': workspace}, f)\n"
                "    return types.SimpleNamespace(run_id='run-123')\n",
                encoding="utf-8",
            )
            # Avoid importing pygments from utils.code_utils when offline env lacks optional deps
            (stubs / "pygments").mkdir(parents=True)
            (stubs / "pygments" / "__init__.py").write_text("", encoding="utf-8")
            (stubs / "pygments" / "lexers.py").write_text(
                "def guess_lexer_for_filename(*a, **kw):\n    raise RuntimeError()\n",
                encoding="utf-8",
            )
            (stubs / "pygments" / "util.py").write_text(
                "class ClassNotFound(Exception):\n    pass\n",
                encoding="utf-8",
            )
            (stubs / "sitecustomize.py").write_text(
                f"import sys\nsys.path.insert(0, {str(stubs)!r})\n",
                encoding="utf-8",
            )
            python_dir = directory / "bin"
            python_dir.mkdir()
            python_wrapper = python_dir / "python3"
            python_wrapper.write_text(
                f"#!{sys.executable}\n"
                "import os, sys\n"
                "os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n",
                encoding="utf-8",
            )
            python_wrapper.chmod(0o755)
            env = dict(
                os.environ,
                PATH=f"{python_dir}:{os.environ.get('PATH', '')}",
                PYTHONPATH=f"{stubs}:{os.environ.get('PYTHONPATH', '')}",
                CAPTURE=str(capture),
                KFP_NAMESPACE="test-ns",
                KFP_HOST="https://kfp.invalid",
                GIT_REPO=REPOS[0]["git_repo"],
                GIT_BRANCH="main",
                GIT_REPO_LIST_CONTENTS=json.dumps(REPOS),
                PIPELINE_RUN_ID="",
                PROJECT_WORKSPACE="",
                PROJECT_SLUG="",
            )
            env.update(overrides)
            result = subprocess.run(
                ["/bin/bash", str(ROOT / "scripts/run_pipelines.sh"), *args],
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
            )
            return result, json.loads(capture.read_text(encoding="utf-8")) if capture.exists() else None

    def test_context_submission_passes_runnable_repos_parameter(self):
        result, request = self.run_real_python_submission(["--single-repo-with-context"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNotNone(request)
        self.assertEqual(json.loads(request["params"]["runnable_repos"]), REPOS)

    def test_context_submission_rejects_unlisted_focal_repo_before_triggering_kfp(self):
        result, request = self.run_real_python_submission(
            ["--single-repo-with-context"],
            GIT_REPO="https://github.com/org/unlisted-focal.git",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not in the repository list", result.stderr)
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
            runnable_repos=json.dumps(REPOS),
            project_workspace="team-a", project_slug="portfolio",
        )
        for stage in ("validate", "generate", "overview-index", "overview-report", "annotate", "focal-index", "focal-report"):
            self.assertEqual(calls[stage]["project_workspace"], "team-a", stage)
        for stage in ("validate", "generate", "annotate"):
            self.assertEqual(calls[stage]["runnable_repos"], json.dumps(REPOS), stage)
        for stage in ("overview-index", "overview-report"):
            self.assertEqual(calls[stage]["project_slug"], "portfolio")
        for stage in ("focal-index", "focal-report"):
            self.assertEqual(calls[stage]["scan_mode"], "single-repo-with-context")

    def test_annotate_focal_repo_op_normalizes_omitted_git_branch(self):
        source = ROOT / "pipelines/kubeflow/single_repo_with_context.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        function = next(
            n for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "annotate_focal_repo_op"
        )
        function.decorator_list = []
        # Strip KFP type annotations (Output[Dataset]) so exec works without kfp installed
        for arg in function.args.args:
            arg.annotation = None

        from contextlib import contextmanager
        captured = {}
        stubs = types.ModuleType("stubs")

        kubeflow_mod = types.ModuleType("utils.kubeflow_utils")
        kubeflow_mod.setup_logging = lambda *a, **kw: None

        @contextmanager
        def _fake_out(_artifact):
            yield "/tmp/fake-codebase"

        kubeflow_mod.write_to_output_artifact = _fake_out

        loader_utils_mod = types.ModuleType("utils.loader_utils")

        def _fake_download(git_repos, parent_target_path):
            # Reproduce loader_utils.download_code_metadata_directories indexing git_data["git_branch"]
            for item in git_repos:
                _ = item["git_repo"], item["git_branch"]
            captured["downloaded"] = list(git_repos)

        loader_utils_mod.download_code_metadata_directories = _fake_download

        repo_catalog_mod = types.ModuleType("utils.repo_catalog")

        def _fake_prepare(git_repo, git_branch, git_repos, parent_target_path, dest_dir):
            captured["prepared"] = list(git_repos)

        repo_catalog_mod.prepare_focal_codebase = _fake_prepare

        from unittest.mock import patch
        with patch.dict(
            sys.modules,
            {
                "utils.kubeflow_utils": kubeflow_mod,
                "utils.loader_utils": loader_utils_mod,
                "utils.repo_catalog": repo_catalog_mod,
            },
        ), patch.dict(os.environ, {"GIT_REPO_LIST_CONTENTS": ""}, clear=False):
            ns = {}
            exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), ns)
            ns["annotate_focal_repo_op"](
                git_repo="https://github.com/org/focal",
                git_branch="main",
                parent_target_path="target",
                codebase_dir=object(),
                runnable_repos=json.dumps([
                    {"git_repo": "https://github.com/org/focal"},
                    {"git_repo": "https://github.com/org/sibling"},
                ]),
                project_workspace="team-a",
            )

        expected = [
            {"git_repo": "https://github.com/org/focal", "git_branch": "main"},
            {"git_repo": "https://github.com/org/sibling", "git_branch": "main"},
        ]
        self.assertEqual(captured["downloaded"], expected)
        self.assertEqual(captured["prepared"], expected)

    def test_local_context_pipeline_passes_resolved_repos_to_overview_stages(self):
        source = ROOT / "pipelines/orchestrator.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        function = next(
            n for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "single_repo_with_context_pipeline"
        )
        function.decorator_list = []

        observed = {}

        class FakeDG:
            def run_multi_repo(self, git_repos):
                observed["generation"] = list(git_repos)

        class FakeIdx:
            def run_multi_repo(self, parent_target_path="", project_slug="", git_repos=None, **kwargs):
                observed["overview_index"] = list(git_repos) if git_repos is not None else "reloaded_from_env"

            def run(self, **kwargs):
                return {"status": "success"}

        class FakeAnalysis:
            def run_multi_repo(self, pipeline_run_id="", project_slug="", git_repos=None, **kwargs):
                observed["overview_analysis"] = list(git_repos) if git_repos is not None else "reloaded_from_env"

            def run(self, **kwargs):
                pass

        loader_mod = types.ModuleType("loaders.default_asset_loader")
        loader_mod.DefaultAssetLoader = lambda: types.SimpleNamespace(download=lambda *_: [])
        metrics_mod = types.ModuleType("utils.code_metrics_tracker")
        metrics_mod.CodeMetricsTracker = types.SimpleNamespace(reset_instance=lambda **_: None)
        catalog_mod = types.ModuleType("utils.repo_catalog")
        catalog_mod.require_focal_in_list = lambda repo, branch, repos: "org-focal-main"

        def _fake_prepare(repo, branch, repos, parent_target, annotated):
            observed["prepare"] = list(repos)

        catalog_mod.prepare_focal_codebase = _fake_prepare

        from unittest.mock import patch
        namespace = {
            "os": os,
            "json": json,
            "uses_kfp": lambda: False,
            "SCAN_MODE": "single-repo-with-context",
            "DataGenerationPipeline": FakeDG,
            "IndexingPipeline": FakeIdx,
            "AnalysisPipeline": FakeAnalysis,
        }
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), namespace)
        with patch.dict(
            sys.modules,
            {
                "loaders.default_asset_loader": loader_mod,
                "utils.code_metrics_tracker": metrics_mod,
                "utils.repo_catalog": catalog_mod,
            },
        ), patch.dict(
            os.environ,
            {"GIT_REPO_LIST_CONTENTS": json.dumps([{"git_repo": "https://github.com/org/stale", "git_branch": "main"}])},
            clear=False,
        ):
            namespace["single_repo_with_context_pipeline"](
                git_repo="https://github.com/org/focal",
                git_branch="main",
                runnable_repos=json.dumps([{"git_repo": "https://github.com/org/focal"}]),
            )

        expected = [{"git_repo": "https://github.com/org/focal", "git_branch": "main"}]
        self.assertEqual(observed["generation"], expected)
        self.assertEqual(observed["overview_index"], expected)
        self.assertEqual(observed["overview_analysis"], expected)
        self.assertEqual(observed["prepare"], expected)
