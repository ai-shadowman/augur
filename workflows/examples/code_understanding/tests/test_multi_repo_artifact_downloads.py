import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from utils.loader_utils import download_code_metadata_directories


# Keep real loaders and services isolated from other tests' global container stubs.
INDEX_QUERY_PROBE = r'''
from contextlib import ExitStack, redirect_stdout
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import MagicMock, patch

json_stdout = sys.stdout
sys.stdout = sys.stderr

for name in ("graphrag", "graphrag.api", "graphrag.config", "graphrag.config.load_config",
             "nest_asyncio", "litellm"):
    stub = MagicMock()
    stub.__path__ = []
    sys.modules[name] = stub

from loaders.asset_loader import AssetLoader
from loaders.default_asset_loader import DefaultAssetLoader
from loaders.local_asset_loader import LocalAssetLoader
from pipelines.base.indexing import IndexingPipeline, generate_graphrag_index
from services.run_adhoc_query import execute_adhoc_query
from utils.graphrag_utils import DependencyAnalyzer

options = json.loads(sys.argv[2])
branch = options.get("git_branch", "feature/api")
focal_slug = "org-focal-feature-api-53a0f7a2" if branch == "feature/api" else "org-focal-main"
repos = [{"git_repo": "https://github.com/org/focal", "git_branch": branch or "main"},
         {"git_repo": "https://github.com/org/sibling", "git_branch": "main"}]
builds = []
def build_index(root):
    builds.append(root)
    Path(root, "output", "indexed.txt").write_text("focal and sibling evidence")

def setup_search(self):
    self.evidence = Path(self.root_dir, "output", "indexed.txt").read_text()

async def query(self, prompt, **kwargs):
    return self.evidence

with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
    root = Path(directory)
    os.chdir(root)
    stack.enter_context(patch.dict(os.environ, {
        "ASSET_LOADER": sys.argv[1], "MLFLOW_TRACKING_URI": (root / "mlruns").as_uri(),
        "MLFLOW_ALLOW_FILE_STORE": "true", "MLFLOW_TRACKING_TOKEN": "",
        "PIPELINE_RUN_ID": "context-run", "KFP_RUN_ID": "", "AUGUR_RUN_ID": "context-run",
        "GIT_REPO": "", "GIT_REPO_LIST_CONTENTS": "[]", "GIT_BRANCH": options.get("ambient_branch", "main"),
    }))
    stack.enter_context(patch.object(AssetLoader, "_ASSETS_DIR", str(root / "assets")))
    asset_root = root / "assets"
    if options.get("custom_asset_root"):
        asset_root = root / "custom-assets"
        original_init = LocalAssetLoader.__init__
        def init_with_custom_root(self, *args, **kwargs):
            original_init(self, *args, **kwargs)
            self.asset_base_uri = asset_root
        stack.enter_context(patch.object(LocalAssetLoader, "__init__", init_with_custom_root))
    stack.enter_context(patch("utils.loader_utils.download_code_metadata_directories"))
    stack.enter_context(patch.object(DependencyAnalyzer, "prepare_settings"))
    stack.enter_context(patch("utils.prompt_utils.prepare_indexing_config"))
    stack.enter_context(patch("utils.duration_tracker.find_all_telemetry_files", return_value=[]))
    stack.enter_context(patch("utils.duration_tracker.DurationTracker.get_instance", return_value=None))
    stack.enter_context(patch("utils.token_tracker.TokenCostTracker.get_instance", return_value=None))
    stack.enter_context(patch("utils.code_metrics_tracker.CodeMetricsTracker.get_instance", return_value=None))
    stack.enter_context(patch("pipelines.graphrag.run_graphrag", side_effect=build_index))
    stack.enter_context(patch("telemetry.default_custom_telemetry.DefaultCustomTelemetry"))
    for slug in (focal_slug, "org-sibling-main"):
        folder = root / "target" / slug
        folder.mkdir(parents=True)
        (folder / "code.txt").write_text("source metadata")
    focal_alias = asset_root / "results/datasets/repos" / focal_slug
    combined_alias = asset_root / "results/datasets/repos/multi-repo/portfolio"
    if options.get("stale_combined_alias"):
        combined_alias.mkdir(parents=True)
        (combined_alias / "obsolete.parquet").write_text("obsolete index data")
        (combined_alias / "indexed.txt").write_text("old evidence")
    if sys.argv[1] == "local":
        focal_alias.mkdir(parents=True)
        (focal_alias / "obsolete.parquet").write_text("obsolete index data")
        (focal_alias / "indexed.txt").write_text("old evidence")
    if options.get("direct_generation"):
        graph = str(root / "graph" / "portfolio")
        generate_graphrag_index(
            str(root / "target"), graph, project_slug="portfolio", multi_repo=True,
            git_repos=repos, scan_mode="single-repo-with-context",
            git_repo=repos[0]["git_repo"], git_branch=branch)
    else:
        graph = IndexingPipeline().run_multi_repo(
            str(root / "target"), str(root / "graph" / "portfolio"), project_slug="portfolio",
            git_repos=repos, scan_mode="single-repo-with-context",
            git_repo=repos[0]["git_repo"], git_branch=branch)
    stack.enter_context(patch.object(DependencyAnalyzer, "_setup_search", setup_search))
    stack.enter_context(patch.object(DependencyAnalyzer, "_setup_prompts"))
    stack.enter_context(patch.object(DependencyAnalyzer, "query_with_llm", query))
    with redirect_stdout(sys.stderr):
        answer = execute_adhoc_query("What depends on the sibling?", git_repo=repos[0]["git_repo"],
                                     git_branch=branch or "main", pipeline_run_id="context-run")
    result = {"answer": answer, "builds": len(builds),
              "combined": Path(graph, "output", "indexed.txt").read_text(),
              "obsolete_alias_file": (focal_alias / "obsolete.parquet").exists(),
              "focal_aliases": sorted(p.name for p in focal_alias.parent.glob("org-focal-*")),
              "private_root_results": (root / "assets/results").exists()}
    if options.get("overview"):
        from pipelines.base.analysis import AnalysisPipeline
        os.environ["KFP_DATA_INDEXING_OUTPUT_PATH"] = str(root / "graph")
        # Leave publication and the overview download real; replace only report generation.
        def read_report_evidence(self, graphrag_source_path, **kwargs):
            return Path(graphrag_source_path, "output", "indexed.txt").read_text()
        Path(graph, "output", "indexed.txt").unlink()
        with patch.object(AnalysisPipeline, "run", read_report_evidence):
            result["overview"] = AnalysisPipeline().run_multi_repo(
                project_slug="portfolio", git_repos=repos)
        result["obsolete_combined_file"] = (combined_alias / "obsolete.parquet").exists()
    if sys.argv[1] == "mlflow":
        from mlflow.tracking import MlflowClient
        loader = DefaultAssetLoader()
        client = MlflowClient()
        exp = client.get_experiment_by_name(loader.RESULT_DIRECTORY_ASSET_EXPERIMENT)
        runs = client.search_runs([exp.experiment_id], filter_string="tags.category = 'indexing'")
        result["publications"] = sorted(
            [{key: run.data.tags.get(key) for key in
              ("git_slug", "multi_repo", "scan_mode", "pipeline_run_id")} for run in runs],
            key=lambda tags: tags["git_slug"])
    print(json.dumps(result), file=json_stdout)
'''


class TestContextIndexQueries(unittest.TestCase):
    def query_saved_context_index(self, backend, **options):
        result = subprocess.run(
            [sys.executable, "-c", INDEX_QUERY_PROBE, backend, json.dumps(options)],
            cwd=BASE_DIR, env={**os.environ, "PYTHONPATH": str(BASE_DIR)},
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["answer"], "focal and sibling evidence")
        self.assertEqual(payload["combined"], "focal and sibling evidence")
        self.assertEqual(payload["builds"], 1)
        return payload

    def test_local_context_index_replaces_stale_alias_before_focal_query(self):
        payload = self.query_saved_context_index("local")
        self.assertFalse(payload["obsolete_alias_file"])

    def test_local_context_index_uses_the_loader_instance_asset_root(self):
        payload = self.query_saved_context_index("local", custom_asset_root=True)
        self.assertFalse(payload["obsolete_alias_file"])
        self.assertFalse(payload["private_root_results"])

    def test_local_context_overview_loads_the_fresh_combined_index(self):
        for stale in (False, True):
            with self.subTest(stale_combined_alias=stale):
                payload = self.query_saved_context_index(
                    "local", overview=True, stale_combined_alias=stale, custom_asset_root=True)
                self.assertEqual(payload["overview"], "focal and sibling evidence")
                self.assertFalse(payload["obsolete_combined_file"])
                self.assertFalse(payload["private_root_results"])

    def test_empty_context_branch_publishes_only_main_despite_ambient_branch(self):
        for ambient_branch in ("develop", ""):
            with self.subTest(ambient_branch=ambient_branch):
                payload = self.query_saved_context_index(
                    "local", git_branch="", ambient_branch=ambient_branch)
                self.assertEqual(payload["focal_aliases"], ["org-focal-main"])

    def test_direct_index_generation_with_blank_branch_defaults_to_main(self):
        payload = self.query_saved_context_index(
            "local", git_branch="", ambient_branch="", direct_generation=True)
        self.assertEqual(payload["focal_aliases"], ["org-focal-main"])

    def test_mlflow_context_index_is_queryable_by_focal_slug_with_scan_mode(self):
        payload = self.query_saved_context_index("mlflow")
        self.assertEqual(payload["publications"], [
            {"git_slug": "org-focal-feature-api-53a0f7a2", "multi_repo": "False",
             "scan_mode": "single-repo-with-context", "pipeline_run_id": "context-run"},
            {"git_slug": "portfolio", "multi_repo": "True",
             "scan_mode": "single-repo-with-context", "pipeline_run_id": "context-run"},
        ])


class TestMultiRepoArtifactDownloads(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.target = self.root / "target"
        self.repos = [
            {"git_repo": "https://github.com/example/first", "git_branch": "main"},
            {"git_repo": "https://github.com/example/second", "git_branch": "main"},
        ]

        # Existing tests install global loader stubs. Load the real classes in a
        # temporary namespace and replace only the remote MLflow boundary here.
        package = types.ModuleType("_multi_repo_test_loaders")
        package.__path__ = [str(BASE_DIR / "loaders")]
        modules = self.enterContext(patch.dict(sys.modules, {
            "_multi_repo_test_loaders": package,
            "mlflow": MagicMock(),
            "mlflow.tracking": MagicMock(),
            "requests": MagicMock(),
        }))
        from _multi_repo_test_loaders.default_asset_loader import DefaultAssetLoader
        from _multi_repo_test_loaders import mlflow_asset_loader

        modules["loaders.default_asset_loader"] = sys.modules[
            "_multi_repo_test_loaders.default_asset_loader"
        ]
        modules["loaders.mlflow_asset_loader"] = mlflow_asset_loader
        self.enterContext(patch.dict(os.environ, {"ASSET_LOADER": "local"}))
        spec = importlib.util.spec_from_file_location(
            "_multi_repo_test_code_utils", BASE_DIR / "utils" / "code_utils.py"
        )
        code_utils = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(code_utils)
        modules["utils.code_utils"] = code_utils
        self.enterContext(patch.dict(os.environ, {
            "ASSET_LOADER": "mlflow", "MLFLOW_TRACKING_TOKEN": "",
        }))

        self.client = MagicMock()
        self.client.get_experiment_by_name.return_value = types.SimpleNamespace(
            experiment_id="9", lifecycle_stage="active",
            artifact_location="mlflow-artifacts:/workspaces/test/9",
        )
        self.runs = {}
        self.artifacts = {}
        self.client.search_runs.side_effect = self.search_runs
        self.enterContext(patch.object(
            mlflow_asset_loader, "MlflowClient", return_value=self.client,
        ))
        self.enterContext(patch.object(
            mlflow_asset_loader.mlflow.artifacts, "download_artifacts",
            side_effect=self.download_artifacts,
        ))

    def add_generated_repo(self, slug):
        source = self.root / slug
        source.mkdir()
        (source / "code.txt").write_text(f"code for {slug}", encoding="utf-8")
        # Literal tags match the artifacts published by data generation.
        self.runs[slug] = {
            "git_slug": slug, "category": "data-generation",
            "code-metadata": "true", "multi_repo": "True",
        }
        self.artifacts[
            f"mlflow-artifacts:/workspaces/test/9/{slug}/artifacts/"
            f"results/metadata/multi-repo/{slug}"
        ] = source

    def search_runs(self, *, filter_string, **kwargs):
        filters = dict(re.findall(r'tags\."([^"]+)" = \'([^\']*)\'', filter_string))
        return [
            types.SimpleNamespace(info=types.SimpleNamespace(
                artifact_uri=f"mlflow-artifacts:/workspaces/test/9/{slug}/artifacts"
            ))
            for slug, tags in self.runs.items()
            if all(tags.get(key) == value for key, value in filters.items())
        ][:1]

    def download_artifacts(self, *, artifact_uri):
        if artifact_uri not in self.artifacts:
            raise FileNotFoundError(f"No such artifact: {artifact_uri}")
        return str(self.artifacts[artifact_uri])

    def test_downloads_generated_artifacts_for_every_requested_repo(self):
        for slug in ("example-first-main", "example-second-main"):
            self.add_generated_repo(slug)

        download_code_metadata_directories(self.repos, str(self.target))

        for slug in ("example-first-main", "example-second-main"):
            self.assertEqual(
                (self.target / slug / "code.txt").read_text(encoding="utf-8"),
                f"code for {slug}",
            )

    def test_missing_repo_stops_download_with_repo_context_and_original_cause(self):
        with self.assertRaises(RuntimeError) as raised:
            download_code_metadata_directories(self.repos, str(self.target))

        self.assertIn("https://github.com/example/first", str(raised.exception))
        self.assertIn("example-first-main", str(raised.exception))
        self.assertIsInstance(raised.exception.__cause__, FileNotFoundError)
        self.assertFalse(self.target.exists())

    def test_missing_second_repo_does_not_silently_accept_a_partial_index(self):
        self.add_generated_repo("example-first-main")

        with self.assertRaisesRegex(RuntimeError, "example-second-main"):
            download_code_metadata_directories(self.repos, str(self.target))

        self.assertTrue((self.target / "example-first-main" / "code.txt").is_file())

    def test_empty_repo_list_is_rejected_before_indexing(self):
        with self.assertRaisesRegex(ValueError, "repositories"):
            download_code_metadata_directories([], str(self.target))


if __name__ == "__main__":
    unittest.main()
