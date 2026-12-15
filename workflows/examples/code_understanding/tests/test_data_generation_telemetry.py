import __future__
import ast
import io
import json
import logging
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure code_understanding package is on sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Provide mock stubs for container dependencies when running in local environments
for pkg_name in [
    "graphrag", "graphrag.api", "graphrag.config", "graphrag.config.load_config",
    "pandas", "yaml", "mlflow", "mlflow.version", "mlflow.tracking", "mlflow.metrics", "mlflow.metrics.genai",
    "requests", "deepeval",
    "pyvis", "pyvis.network", "networkx", "matplotlib", "matplotlib.pyplot", "litellm",
    "sdg_hub", "sdg_hub.core", "sdg_hub.core.flow", "flows.flow_extensions", "datasets",
    "lancedb", "nest_asyncio", "jsonpath_ng", "github", "pygments", "pygments.lexers", "pygments.util"
]:
    if pkg_name not in sys.modules:
        m = MagicMock()
        m.__path__ = []
        sys.modules[pkg_name] = m

from utils.duration_tracker import DurationTracker
from utils.token_tracker import TokenCostTracker


def setUpModule():
    # Loader doubles must not replace the real language mappings used by these tests.
    mappings = json.loads((Path(BASE_DIR) / "assets/mappings/language_mappings.json").read_text())
    mapping_patch = patch("utils.code_utils._MAPPINGS", mappings)
    mapping_patch.start()
    unittest.addModuleCleanup(mapping_patch.stop)


class TestDataGenerationDurationTelemetry(unittest.TestCase):
    """Tests for Data Generation stage duration tracking."""

    def setUp(self):
        DurationTracker.reset_instance()
        self.tracker = DurationTracker.get_instance()

    def tearDown(self):
        DurationTracker.reset_instance()

    def test_data_generation_substeps_recorded(self):
        """Verify that all Data Generation sub-steps are recorded under Data Generation stage."""
        steps = [
            ("Reset Environment", 0.5),
            ("GitHub Checkout", 1.2),
            ("Detect Languages", 0.3),
            ("Load External Data", 0.4),
            ("Parse Raw Code (python)", 2.5),
            ("LLM Metadata Extraction (python)", 5.0),
            ("Save Metadata Files (python)", 0.2),
            ("Log Metadata Results (python)", 0.8),
            ("Log Pipeline Result (python)", 0.6),
        ]
        for step, dur in steps:
            self.tracker.record_step(stage="Data Generation", step=step, duration=dur)

        # Aggregate total step
        total_time = sum(d for _, d in steps)
        self.tracker.record_step(
            stage="Data Generation",
            step="Data Generation Total",
            duration=total_time,
            metadata={"is_aggregate": True},
        )

        all_records = self.tracker.get_all_records()
        self.assertEqual(len(all_records), 10)

        # Check stage duration does NOT double count Data Generation Total
        stage_durations = self.tracker.get_stage_durations()
        self.assertIn("Data Generation", stage_durations)
        self.assertAlmostEqual(stage_durations["Data Generation"], total_time, places=2)

    def test_canonical_stage_ordering_in_duration_summary(self):
        """Verify Data Generation comes before Indexing and Analysis in duration summary."""
        self.tracker.record_step(stage="Analysis", step="Adhoc Query", duration=3.0)
        self.tracker.record_step(stage="Indexing", step="GraphRAG Indexing", duration=15.0)
        self.tracker.record_step(stage="Data Generation", step="Detect Languages", duration=1.0)

        summary = self.tracker.format_summary()

        pos_datagen = summary.find("Data Generation")
        pos_indexing = summary.find("Indexing")
        pos_analysis = summary.find("Analysis")

        self.assertTrue(pos_datagen != -1 and pos_indexing != -1 and pos_analysis != -1)
        self.assertLess(pos_datagen, pos_indexing)
        self.assertLess(pos_indexing, pos_analysis)

    def test_stage_breakdown_includes_data_generation(self):
        """Verify stage breakdown section includes Data Generation with percentage."""
        self.tracker.record_step(stage="Data Generation", step="Detect Languages", duration=10.0)
        self.tracker.record_step(stage="Indexing", step="Prepare Config", duration=30.0)
        self.tracker.record_step(stage="Analysis", step="Generate Report", duration=60.0)

        summary = self.tracker.format_summary()
        self.assertIn("Stage Breakdown:", summary)
        self.assertIn("Data Generation: 10.00s (10.0%)", summary)
        self.assertIn("Indexing: 30.00s (30.0%)", summary)
        self.assertIn("Analysis: 1m 0.0s (60.0%)", summary)


class TestDataGenerationTokenTelemetry(unittest.TestCase):
    """Tests for Data Generation stage LLM token and cost tracking."""

    def setUp(self):
        TokenCostTracker.reset_instance()
        self.tracker = TokenCostTracker.get_instance()

    def tearDown(self):
        TokenCostTracker.reset_instance()

    def test_set_category_updates_active_category(self):
        """Verify set_category updates the active category on singleton instance."""
        self.tracker.set_category("Data Generation (python)")
        self.assertEqual(self.tracker._active_category, "Data Generation (python)")

        self.tracker.set_category("Data Generation (yaml)")
        self.assertEqual(self.tracker._active_category, "Data Generation (yaml)")

    def test_canonical_stage_ordering_in_token_summary(self):
        """Verify Data Generation appears first in LLM Token Usage summary table."""
        self.tracker.track("GraphRAG Chat (gpt-oss-120b)", calls=4, prompt_tokens=10008, output_tokens=7200, model="gpt-oss-120b")
        self.tracker.track("GraphRAG Indexing (gpt-oss-120b)", calls=9, prompt_tokens=18000, output_tokens=3600, model="gpt-oss-120b")
        self.tracker.track("Data Generation (python)", calls=12, prompt_tokens=12000, output_tokens=2400, model="gpt-oss-120b")

        summary = self.tracker.format_summary()

        pos_datagen = summary.find("Data Generation (python)")
        pos_indexing = summary.find("GraphRAG Indexing (gpt-oss-120b)")
        pos_chat = summary.find("GraphRAG Chat (gpt-oss-120b)")

        self.assertTrue(pos_datagen != -1 and pos_indexing != -1 and pos_chat != -1)
        self.assertLess(pos_datagen, pos_indexing)
        self.assertLess(pos_indexing, pos_chat)

    def test_token_tracker_deduplication_on_merge(self):
        """Verify merging identical tokens.json files does not double-count calls or tokens."""
        self.tracker.track("Data Generation (python)", calls=5, prompt_tokens=5000, output_tokens=1000, model="gpt-oss-120b")

        other = TokenCostTracker()
        other.track("Data Generation (python)", calls=5, prompt_tokens=5000, output_tokens=1000, model="gpt-oss-120b")

        self.tracker.merge(other)

        # Should remain 5 calls, not 10
        self.assertEqual(self.tracker.records["Data Generation (python)"]["calls"], 5)
        self.assertEqual(self.tracker.records["Data Generation (python)"]["prompt_tokens"], 5000)

    def test_fallback_token_estimation_in_data_generation(self):
        """Verify fallback token estimation calculates reasonable token counts when callbacks intercept 0 calls."""
        from pipelines.base.data_generation import get_parsed_code_metadata

        mock_rows = [
            {"code": "def hello():\n    return 'world'\n" * 10, "file_name": "test1.py", "repo": "https://github.com/test/repo"},
            {"code": "def foo():\n    return 'bar'\n" * 10, "file_name": "test2.py", "repo": "https://github.com/test/repo"},
            {"code": "def baz():\n    return 'qux'\n" * 10, "file_name": "test3.py", "repo": "https://github.com/test/repo"},
        ]

        class DummyDF:
            def __len__(self):
                return len(mock_rows)
            def iterrows(self):
                return [(i, row) for i, row in enumerate(mock_rows)]
            def copy(self):
                return self
            def __getitem__(self, key):
                return [r.get(key) for r in mock_rows]

        mock_df = DummyDF()
        mock_flow = MagicMock()
        mock_flow.run.return_value = mock_df

        orig_flow = getattr(sys.modules["sdg_hub.core.flow"], "Flow", None)
        orig_ds = getattr(sys.modules["datasets"], "Dataset", None)
        try:
            sys.modules["sdg_hub.core.flow"].Flow = MagicMock(return_value=mock_flow)
            sys.modules["datasets"].Dataset = MagicMock()

            calls_before = self.tracker.get_totals()["total_calls"]

            get_parsed_code_metadata(
                mock_df,
                language="python",
            )
        finally:
            if orig_flow is not None:
                sys.modules["sdg_hub.core.flow"].Flow = orig_flow
            if orig_ds is not None:
                sys.modules["datasets"].Dataset = orig_ds

        calls_after = self.tracker.get_totals()["total_calls"]
        # Fallback should have recorded 3 calls (one per row)
        self.assertEqual(calls_after - calls_before, 3)
        matching_keys = [k for k in self.tracker.records if "Data Generation (python)" in k]
        self.assertTrue(len(matching_keys) > 0)
        record = self.tracker.records[matching_keys[0]]
        self.assertEqual(record["calls"], 3)
        self.assertGreater(record["prompt_tokens"], 0)
        self.assertGreater(record["output_tokens"], 0)


class TestMultiStageReportAssembly(unittest.TestCase):
    """Tests verifying full multi-stage telemetry integration across Data Generation, Indexing, and Analysis."""

    def test_multi_stage_report_contains_all_three_stages(self):
        """Verify that duration and token tables across all 3 stages format cleanly together."""
        dur_tracker = DurationTracker()
        dur_tracker.record_step(stage="Data Generation", step="Detect Languages", duration=2.1)
        dur_tracker.record_step(stage="Data Generation", step="LLM Metadata Extraction (python)", duration=14.5)
        dur_tracker.record_step(stage="Indexing", step="Prepare Settings & Config", duration=1.8)
        dur_tracker.record_step(stage="Indexing", step="GraphRAG Indexing", duration=120.0)
        dur_tracker.record_step(stage="Analysis", step="Migration Plan Generation", duration=45.2)

        tok_tracker = TokenCostTracker()
        tok_tracker.track("Data Generation (python)", calls=8, prompt_tokens=8500, output_tokens=1700, model="gpt-oss-120b")
        tok_tracker.track("GraphRAG Indexing (gpt-oss-120b)", calls=9, prompt_tokens=18000, output_tokens=3600, model="gpt-oss-120b")
        tok_tracker.track("GraphRAG Chat (gpt-oss-120b)", calls=4, prompt_tokens=10008, output_tokens=7200, model="gpt-oss-120b")

        dur_summary = dur_tracker.format_summary()
        tok_summary = tok_tracker.format_summary()

        # Check duration summary order
        idx_dg_dur = dur_summary.find("Data Generation")
        idx_idx_dur = dur_summary.find("Indexing")
        idx_an_dur = dur_summary.find("Analysis")
        self.assertTrue(idx_dg_dur < idx_idx_dur < idx_an_dur)

        # Check token summary order
        idx_dg_tok = tok_summary.find("Data Generation (python)")
        idx_idx_tok = tok_summary.find("GraphRAG Indexing (gpt-oss-120b)")
        idx_an_tok = tok_summary.find("GraphRAG Chat (gpt-oss-120b)")
        self.assertTrue(idx_dg_tok < idx_idx_tok < idx_an_tok)

        # Check Markdown sections formatting
        dur_section = dur_tracker.format_markdown_section()
        tok_section = tok_tracker.format_markdown_section()

        self.assertIn("### Pipeline Execution Duration Summary", dur_section)
        self.assertIn("### LLM Token Usage & Cost Summary", tok_section)
        self.assertIn("Data Generation", dur_section)
        self.assertIn("Indexing", dur_section)
        self.assertIn("Analysis", dur_section)


class TestFallbackExtraction(unittest.TestCase):
    """Tests for fallback extraction of Data Generation telemetry from files."""

    def setUp(self):
        TokenCostTracker.reset_instance()
        DurationTracker.reset_instance()
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        TokenCostTracker.reset_instance()
        DurationTracker.reset_instance()
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_extract_data_generation_tokens_from_metadata_files(self):
        """Verify extract_data_generation_tokens scans _metadata.txt files and tracks usage."""
        from utils.token_tracker import extract_data_generation_tokens

        input_dir = os.path.join(self.temp_dir, "input")
        os.makedirs(input_dir, exist_ok=True)

        # Create dummy code and metadata files
        code_file = os.path.join(input_dir, "app.py.txt")
        with open(code_file, "w", encoding="utf-8") as f:
            f.write("def run():\n    print('hello world')\n" * 20)

        meta_file = os.path.join(input_dir, "app.py_metadata.txt")
        with open(meta_file, "w", encoding="utf-8") as f:
            f.write("Functions: run\nSummary: Prints hello world\nDependencies: none\n")

        tracker = TokenCostTracker()
        extracted = extract_data_generation_tokens(self.temp_dir, tracker)

        self.assertTrue(extracted)
        matching = [k for k in tracker.records if "Data Generation" in k]
        self.assertEqual(len(matching), 1)
        record = tracker.records[matching[0]]
        self.assertEqual(record["calls"], 1)
        self.assertGreater(record["prompt_tokens"], 0)
        self.assertGreater(record["output_tokens"], 0)

    def test_extract_data_generation_durations_from_metadata_files(self):
        """Verify extract_data_generation_durations reconstructs canonical duration steps."""
        from utils.duration_tracker import extract_data_generation_durations

        input_dir = os.path.join(self.temp_dir, "input")
        os.makedirs(input_dir, exist_ok=True)

        meta_file = os.path.join(input_dir, "service.java_metadata.txt")
        with open(meta_file, "w", encoding="utf-8") as f:
            f.write("class Service {}\n")

        dur_tr = DurationTracker()
        extracted = extract_data_generation_durations(self.temp_dir, dur_tr)

        self.assertTrue(extracted)
        stage_records = [r for r in dur_tr.records if r.get("stage") == "Data Generation"]
        self.assertGreaterEqual(len(stage_records), 5)
        step_names = [r.get("step") for r in stage_records]
        self.assertIn("Load External Data", step_names)
        self.assertIn("Detect Languages", step_names)
        self.assertIn("Parse Raw Code", step_names)
        self.assertIn("LLM Metadata Extraction", step_names)

    def test_cross_pod_run_id_merge_for_upstream_stages(self):
        """Verify TokenCostTracker.merge allows upstream stages (Data Generation, Indexing) from different run_id across pods."""
        tok_tracker_analysis = TokenCostTracker(run_id="analysis-pod-run-123")
        tok_tracker_analysis.track("GraphRAG Chat (gpt-oss-120b)", calls=4, prompt_tokens=1000, output_tokens=500, model="gpt-oss-120b")

        tok_tracker_datagen = TokenCostTracker(run_id="datagen-pod-run-456")
        tok_tracker_datagen.track("Data Generation (python)", calls=10, prompt_tokens=8000, output_tokens=1500, model="gpt-oss-120b")

        # When current_stage is Analysis, upstream stage should merge despite different run_id across pods
        tok_tracker_analysis.merge(tok_tracker_datagen, current_stage="Analysis")

        self.assertIn("Data Generation (python)", tok_tracker_analysis.records)
        self.assertEqual(tok_tracker_analysis.records["Data Generation (python)"]["calls"], 10)

    def test_single_repo_report_assembly_includes_data_generation_and_indexing(self):
        """Verify report generation includes Data Generation and Indexing when telemetry files exist in input/."""
        import asyncio
        from utils.graphrag_utils import DependencyAnalyzer

        graphrag_dir = os.path.join(self.temp_dir, "graphrag")
        input_dir = os.path.join(graphrag_dir, "input")
        output_dir = os.path.join(graphrag_dir, "output")
        os.makedirs(input_dir, exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)

        from utils.code_metrics_tracker import CodeMetricsTracker
        from utils.repository_ignore import RepositoryIgnorePolicy
        source = Path(self.temp_dir) / "source-repo"
        source.mkdir()
        (source / ".augurignore").write_text("ignored-config.yaml\n")
        (source / "ignored-config.yaml").write_text("secret")
        (source / "missing-config.yaml").symlink_to("missing")
        policy = RepositoryIgnorePolicy.from_repository(source)
        policy.filter_files(source, ["missing-config.yaml", "ignored-config.yaml"])
        code_tracker = CodeMetricsTracker.reset_instance(git_slug="test-repo_main")
        code_tracker.record_ignored_locations(policy)
        code_tracker.save_to_file(os.path.join(input_dir, "project_metrics.json"))
        CodeMetricsTracker.reset_instance()

        # Place Data Generation durations.json and tokens.json in input_dir
        dg_dur = DurationTracker(run_id="dg-run-1")
        dg_dur.record_step(stage="Data Generation", step="Detect Languages", duration=1.2)
        dg_dur.record_step(stage="Data Generation", step="LLM Metadata Extraction (python)", duration=8.5)
        dg_dur.save_to_file(os.path.join(input_dir, "durations.json"))

        dg_tok = TokenCostTracker(run_id="dg-run-1")
        dg_tok.track("Data Generation (python)", calls=5, prompt_tokens=5200, output_tokens=1100, model="gpt-oss-120b")
        dg_tok.save_to_file(os.path.join(input_dir, "tokens.json"))

        # Place stats.json in output_dir
        stats_file = os.path.join(output_dir, "stats.json")
        with open(stats_file, "w") as f:
            json.dump({
                "total_runtime": 45.0,
                "workflows": {
                    "generate_text_embeddings": {"overall": 10.0},
                    "extract_graph": {"overall": 35.0},
                }
            }, f)

        # Build DependencyAnalyzer with mock query_with_llm
        analyzer = DependencyAnalyzer(graphrag_dir, git_slug="test-repo_main")
        analyzer.token_tracker = TokenCostTracker(run_id="analysis-run-3")
        async def mock_query(*args, **kwargs):
            relevant = args[0].startswith(("Analyze analysis/migration-report/1", "Analyze analysis/migration-report/7"))
            self.assertEqual("missing-config.yaml" in args[0], relevant)
            self.assertEqual("ignored-config.yaml" in args[0], relevant)
            return "Mocked analysis answer"
        analyzer.query_with_llm = mock_query
        analyzer._extract_indexed_git_urls = MagicMock(return_value=["https://github.com/test/repo"])

        from loaders.default_asset_loader import DefaultAssetLoader
        with patch.object(DefaultAssetLoader, "num_prompts", side_effect=lambda path: 8 if "enhanced" not in path else 0), \
             patch.object(DefaultAssetLoader, "download_prompt", side_effect=lambda path, **kwargs: (f"Analyze {path}", {"title": "Service Summary"})):

            report = asyncio.run(analyzer.generate_migration_report(git_repos=[{"git_repo": "https://github.com/org/repo", "git_branch": "main"}]))

            # Verify Data Generation appears in both tables
            self.assertIn("Data Generation", report)
            self.assertIn("Data Generation (python)", report)
            # Verify Indexing appears in both tables
            self.assertIn("Indexing", report)
            self.assertIn("GraphRAG", report)
            # Verify Analysis appears in both tables
            self.assertIn("Analysis", report)
            # Verify totals and tables
            self.assertIn("### Project Codebase & Scope Summary", report)
            self.assertEqual(report.count("### Ignored / unexplored locations"), 1)
            self.assertIn("missing-config.yaml", report)
            self.assertIn("ignored-config.yaml", report)
            self.assertIn("### LLM Token Usage & Cost Summary", report)
            self.assertIn("### Pipeline Execution Duration Summary", report)

    def test_single_repo_report_assembly_includes_code_metrics_with_language_breakdown(self):
        """Verify report generation includes detailed Codebase & Scope Summary table with language breakdown."""
        import asyncio
        from utils.graphrag_utils import DependencyAnalyzer
        from utils.code_metrics_tracker import CodeMetricsTracker
        CodeMetricsTracker.reset_instance()

        graphrag_dir = os.path.join(self.temp_dir, "graphrag_metrics")
        input_dir = os.path.join(graphrag_dir, "input")
        output_dir = os.path.join(graphrag_dir, "output")
        os.makedirs(input_dir, exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)

        # Place project_metrics.json in input_dir
        metrics_tr = CodeMetricsTracker(run_id="dg-metrics-run", git_slug="test-repo_main")
        metrics_tr.languages["python"] = {
            "source_files": 8, "config_files": 2, "total_files": 10,
            "code_lines": 400, "comment_lines": 50, "blank_lines": 50, "total_lines": 500,
        }
        metrics_tr.languages["java"] = {
            "source_files": 4, "config_files": 1, "total_files": 5,
            "code_lines": 200, "comment_lines": 25, "blank_lines": 25, "total_lines": 250,
        }
        metrics_tr.total_repo_files = 15
        metrics_tr.total_repo_lines = 750
        metrics_tr.save_to_file(os.path.join(input_dir, "project_metrics.json"))

        analyzer = DependencyAnalyzer(graphrag_dir, git_slug="test-repo_main")
        analyzer.token_tracker = TokenCostTracker(run_id="analysis-run-metrics")
        async def mock_query(*args, **kwargs):
            return "Mocked analysis answer"
        analyzer.query_with_llm = mock_query
        analyzer._extract_indexed_git_urls = MagicMock(return_value=["https://github.com/test/repo"])

        from loaders.default_asset_loader import DefaultAssetLoader
        with patch.object(DefaultAssetLoader, "num_prompts", side_effect=lambda path: 1 if "enhanced" not in path else 0), \
             patch.object(DefaultAssetLoader, "download_prompt", return_value=("What is this service?", {"title": "Service Summary"})):

            report = asyncio.run(analyzer.generate_migration_report(git_repos=[{"git_repo": "https://github.com/org/repo", "git_branch": "main"}]))

            self.assertIn("### Project Codebase & Scope Summary", report)
            self.assertIn("Python", report)
            self.assertIn("Java", report)
            self.assertIn("15", report)
            self.assertIn("750", report)

    def test_save_code_and_metadata_files_fallback_when_metadata_missing(self):
        """Verify save_code_and_metadata_files still writes .txt and _metadata.txt even when extracted_data is missing."""
        import pandas as pd
        from pipelines.base.data_generation import save_code_and_metadata_files

        target_dir = os.path.join(self.temp_dir, "fallback_target")
        os.makedirs(target_dir, exist_ok=True)

        df = MagicMock()
        df.iterrows.return_value = [
            (0, {"file_path": "src/Main.java", "code": "public class Main {}"})
        ]

        with patch("utils.json_utils.flatten_code_metadata", return_value="mock_meta: true"):
            save_code_and_metadata_files(
                df=df,
                target_path=target_dir,
                git_repo="https://github.com/test/repo",
                git_slug="test-repo-main",
                language="java",
                config=False,
            )

        code_txt = os.path.join(target_dir, "src", "Main.txt")
        meta_txt = os.path.join(target_dir, "src", "Main_metadata.txt")

        self.assertTrue(os.path.exists(code_txt), "Expected Main.txt to be created")
        self.assertTrue(os.path.exists(meta_txt), "Expected Main_metadata.txt to be created")

        with open(code_txt) as f:
            content = f.read()
            self.assertIn("public class Main {}", content)

    def test_indexing_raises_descriptive_error_when_no_txt_files(self):
        """Verify generate_graphrag_index raises a clear RuntimeError when input codebase has 0 .txt files."""
        from pipelines.base.indexing import generate_graphrag_index

        codebase_dir = os.path.join(self.temp_dir, "empty_codebase")
        graphrag_source = os.path.join(self.temp_dir, "empty_graphrag")
        os.makedirs(codebase_dir, exist_ok=True)
        # Put only a JSON file
        with open(os.path.join(codebase_dir, "durations.json"), "w") as f:
            f.write("{}")

        with patch("utils.graphrag_utils.DependencyAnalyzer.prepare_settings"), \
             patch("utils.prompt_utils.prepare_indexing_config"):
            with self.assertRaises(RuntimeError) as ctx:
                generate_graphrag_index(
                    codebase_path=codebase_dir,
                    graphrag_source_path=graphrag_source,
                    git_repo="https://github.com/test/repo",
                    git_branch="main",
                )
            self.assertIn("No .txt files found", str(ctx.exception))


class TestIndexingTelemetryExclusion(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.codebase = self.root / "codebase"
        self.graphrag = self.root / "graphrag"
        self.codebase.mkdir()
        (self.graphrag / "input").mkdir(parents=True)

    def run_indexing(self, inspect_input, **kwargs):
        from pipelines.base.indexing import generate_graphrag_index

        with patch("utils.graphrag_utils.DependencyAnalyzer.prepare_settings"), \
             patch("utils.prompt_utils.prepare_indexing_config"), \
             patch("utils.duration_tracker.find_all_telemetry_files", return_value=[]), \
             patch("utils.duration_tracker.DurationTracker.get_instance", return_value=None), \
             patch("utils.token_tracker.TokenCostTracker.get_instance", return_value=None), \
             patch("utils.code_metrics_tracker.CodeMetricsTracker.get_instance", return_value=None), \
             patch("loaders.default_asset_loader.DefaultAssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS", "results/repo-datasets", create=True), \
             patch("loaders.default_asset_loader.DefaultAssetLoader.log_results") as log_results, \
             patch("pipelines.graphrag.run_graphrag", side_effect=inspect_input), \
             patch.dict(os.environ, {"GIT_REPO": ""}):
            generate_graphrag_index.__wrapped__(
                str(self.codebase), str(self.graphrag), multi_repo=True,
                git_repos=[{"git_repo": "https://github.com/test/repo"}], **kwargs,
            )
        return log_results

    def test_root_and_nested_telemetry_are_absent_when_indexing_starts(self):
        names = (
            "tokens.json", "tokens.txt", "tokens_metadata.txt",
            "durations.json", "durations.txt", "durations_metadata.txt",
            "project_metrics.json", "project_metrics.txt", "project_metrics_metadata.txt",
            "benchmark_results.json", "benchmark_results.txt", "benchmark_results_metadata.txt",
        )
        for relative in ("", "repo-a", "repo-b/deep"):
            folder = self.codebase / relative
            folder.mkdir(parents=True, exist_ok=True)
            for name in names:
                (folder / name).write_text("{}", encoding="utf-8")
        (self.codebase / "Main.txt").write_text("application source", encoding="utf-8")
        (self.codebase / "repo-a" / "Main_metadata.txt").write_text("source metadata", encoding="utf-8")
        observed = []

        def inspect_input(root):
            observed.extend(sorted(
                str(path.relative_to(Path(root) / "input"))
                for path in (Path(root) / "input").rglob("*") if path.is_file()
            ))

        self.run_indexing(inspect_input)
        self.assertEqual(observed, ["Main.txt", "repo-a/Main_metadata.txt"])
        self.assertTrue((self.codebase / "repo-a" / "tokens.txt").exists())

    def test_repo_catalog_is_removed_from_index_input(self):
        # Review Focus 4: a catalog left in <parent_target> by an earlier run is not indexed.
        (self.codebase / "repo_catalog.json").write_text("{}", encoding="utf-8")
        (self.codebase / "Main_metadata.txt").write_text("source metadata", encoding="utf-8")
        # Generated docs for a source file whose stem is repo_catalog must still be indexed.
        (self.codebase / "utils").mkdir()
        (self.codebase / "utils" / "repo_catalog.txt").write_text("source doc", encoding="utf-8")
        (self.codebase / "utils" / "repo_catalog_metadata.txt").write_text("source metadata", encoding="utf-8")
        observed = []

        def inspect_input(root):
            observed.extend(sorted(
                str(path.relative_to(Path(root) / "input"))
                for path in (Path(root) / "input").rglob("*") if path.is_file()
            ))

        self.run_indexing(inspect_input)
        self.assertEqual(observed, [
            "Main_metadata.txt", "utils/repo_catalog.txt", "utils/repo_catalog_metadata.txt",
        ])

    def test_indexing_tags_carry_scan_mode_when_given(self):
        (self.codebase / "Main.txt").write_text("application source", encoding="utf-8")
        log_results = self.run_indexing(lambda root: None, scan_mode="single-repo-with-context")
        self.assertEqual(log_results.call_count, 2)
        for call in log_results.call_args_list:
            self.assertEqual(call.kwargs["tags"]["scan_mode"], "single-repo-with-context")

    def test_indexing_tags_have_no_scan_mode_key_by_default(self):
        (self.codebase / "Main.txt").write_text("application source", encoding="utf-8")
        log_results = self.run_indexing(lambda root: None)
        # Exactly today's tags: no scan_mode key on either call.
        self.assertEqual([call.kwargs["tags"] for call in log_results.call_args_list], [
            {"git_slug": "multi-repo", "category": "indexing", "multi_repo": "True"},
            {"git_slug": None, "category": "indexing", "multi_repo": True},
        ])

    def flag_during_indexing(self, **kwargs):
        from provenance.pipeline import PER_REPOSITORY_ENV

        (self.codebase / "Main.txt").write_text("application source", encoding="utf-8")
        seen = []
        with patch.dict(os.environ, {}):
            os.environ.pop(PER_REPOSITORY_ENV, None)
            self.run_indexing(lambda root: seen.append(os.environ.get(PER_REPOSITORY_ENV)), **kwargs)
            after = os.environ.get(PER_REPOSITORY_ENV)
        return seen, after

    def test_context_mode_grounds_each_repository_only_while_graphrag_runs(self):
        self.assertEqual(self.flag_during_indexing(scan_mode="single-repo-with-context"), (["1"], None))

    def test_other_runs_never_set_the_per_repository_flag(self):
        self.assertEqual(self.flag_during_indexing(), ([None], None))
        self.assertEqual(self.flag_during_indexing(scan_mode="something-else"), ([None], None))

    def test_stale_nested_telemetry_is_removed_from_reused_input(self):
        stale = self.graphrag / "input" / "old-repo" / "tokens_metadata.txt"
        stale.parent.mkdir()
        stale.write_text("old telemetry", encoding="utf-8")
        (self.codebase / "Main.txt").write_text("application source", encoding="utf-8")
        observed = []

        def inspect_input(root):
            observed.append(stale.exists())
            self.assertEqual((Path(root) / "input" / "Main.txt").read_text(), "application source")

        self.run_indexing(inspect_input)
        self.assertEqual(observed, [False])

    def test_cleanup_failure_prevents_indexing(self):
        (self.codebase / "Main.txt").write_text("application source", encoding="utf-8")
        (self.codebase / "tokens.txt").write_text("telemetry", encoding="utf-8")
        observed = []

        with patch("os.remove", side_effect=PermissionError("cannot remove telemetry")):
            with self.assertRaises(PermissionError):
                self.run_indexing(lambda root: observed.append(root))
        self.assertEqual(observed, [])

    def test_telemetry_only_input_does_not_count_as_application_text(self):
        folder = self.codebase / "repo-a"
        folder.mkdir()
        (folder / "tokens_metadata.txt").write_text("telemetry", encoding="utf-8")
        observed = []

        with self.assertRaisesRegex(RuntimeError, "No .txt files found"):
            self.run_indexing(lambda root: observed.append(root))
        self.assertEqual(observed, [])

    def test_kubeflow_wrappers_keep_telemetry_outside_input(self):
        from types import SimpleNamespace
        from utils.code_metrics_tracker import CodeMetricsTracker

        component_path = Path(BASE_DIR) / "pipelines" / "kubeflow" / "indexing.py"
        tree = ast.parse(component_path.read_text(encoding="utf-8"))
        for name in ("graphrag_indexing_op", "run_indexing_multi_repo_op"):
            with self.subTest(component=name):
                root = self.root / name
                (root / "input").mkdir(parents=True)
                (root / "output").mkdir()
                (root / "input" / "Main.txt").write_text("application source", encoding="utf-8")
                component = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
                component.decorator_list = []
                namespace = {}
                exec(compile(ast.Module(body=[component], type_ignores=[]), str(component_path), "exec",
                             flags=__future__.annotations.compiler_flag), namespace)

                with patch("utils.kubeflow_utils.read_from_input_artifact", side_effect=lambda _: nullcontext(str(self.codebase))), \
                     patch("utils.kubeflow_utils.write_to_output_artifact", side_effect=lambda _: nullcontext(str(root))), \
                     patch("pipelines.base.indexing.generate_graphrag_index"), \
                     patch("pipelines.base.indexing.IndexingPipeline.run_multi_repo"), \
                     patch.object(DurationTracker, "get_instance", return_value=DurationTracker()), \
                     patch.object(TokenCostTracker, "get_instance", return_value=TokenCostTracker()), \
                     patch.object(CodeMetricsTracker, "get_instance", return_value=CodeMetricsTracker()):
                    if name == "graphrag_indexing_op":
                        namespace[name](None, None, SimpleNamespace(log_metric=lambda *_: None))
                    else:
                        namespace[name](str(self.codebase), None, SimpleNamespace(path=str(root / "eval.csv")))

                self.assertEqual(sorted(path.name for path in (root / "input").iterdir()), ["Main.txt"])
                for folder in (root, root / "output"):
                    for filename in ("tokens.json", "durations.json", "project_metrics.json"):
                        self.assertTrue((folder / filename).is_file())


class TestFocalCodeMetricsIsolation(unittest.TestCase):
    def setUp(self):
        from loaders.asset_loader import AssetLoader
        from pipelines.base.analysis import AnalysisPipeline
        from pipelines.base.data_generation import generate_git_slug
        from pipelines.base.indexing import IndexingPipeline
        from utils.code_metrics_tracker import CodeMetricsTracker
        from utils.repo_catalog import SCAN_MODE

        self.metrics = CodeMetricsTracker
        CodeMetricsTracker.reset_instance()
        self.addCleanup(CodeMetricsTracker.reset_instance)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.target = self.root / "target"
        self.source = self.root / "source"
        self.graph = self.root / "graph"
        self.focal_repo = "https://github.com/example/focal"
        self.focal_slug = generate_git_slug(self.focal_repo, "main")
        self.repos = [
            {"git_repo": "https://github.com/example/sibling", "git_branch": "main"},
            {"git_repo": self.focal_repo, "git_branch": "main"},
        ]
        # Measure real files, then persist the per-repository data-generation artifacts.
        for repo, language, count, extension in (
            (self.repos[0], "java", 4, ".java"),
            (self.repos[1], "python", 1, ".py"),
        ):
            slug = generate_git_slug(repo["git_repo"], "main")
            source, target = self.source / slug, self.target / slug
            source.mkdir(parents=True)
            target.mkdir(parents=True)
            for i in range(count):
                text = "public class Main {}\n" if language == "java" else "print('focal')\n"
                (source / f"file{i}{extension}").write_text(text, encoding="utf-8")
                (target / f"file{i}.txt").write_text(text, encoding="utf-8")
            tracker = CodeMetricsTracker(git_slug=slug, git_repo=repo["git_repo"])
            tracker.measure_repository(str(source), languages=[language])
            tracker.save_to_file(str(target / "project_metrics.json"))
            tracker.save_to_file(str(source / "project_metrics.json"))

        self.enterContext(patch.dict(os.environ, {
            "GIT_REPO": self.focal_repo, "GIT_BRANCH": "main",
            "GIT_REPO_LIST_CONTENTS": json.dumps(self.repos),
            "PARENT_TARGET_PATH": str(self.target), "PARENT_SOURCE_PATH": str(self.source),
            "KFP_DATA_INDEXING_OUTPUT_PATH": str(self.graph),
        }))
        loader = self.enterContext(patch("loaders.default_asset_loader.DefaultAssetLoader"))
        loader.RESULTS_PATH_PREFIX_PIPELINES = AssetLoader.RESULTS_PATH_PREFIX_PIPELINES
        loader.RESULTS_PATH_PREFIX_REPO_DATASETS = AssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS
        loader.return_value._loader.asset_base_uri = str(self.root / "assets")
        loader.get_log_results_artifact_path.side_effect = AssetLoader.get_log_results_artifact_path
        loader.return_value.num_prompts.return_value = 0
        self.reports = {}
        self.logged_results = {}

        def save_report(path, **kwargs):
            self.logged_results[path] = kwargs
            if path.endswith(".md"):
                self.reports[path] = kwargs["content"]

        self.log_results = loader.return_value.log_results
        self.log_results.side_effect = save_report
        tokens = MagicMock(records={"Indexing": {}, "Data Generation": {}})
        tokens.git_slug = tokens.git_repo = None
        tokens.format_markdown_section.return_value = ""
        self.enterContext(patch.object(TokenCostTracker, "get_instance", return_value=tokens))
        self.enterContext(patch.object(DurationTracker, "get_instance", return_value=None))
        for method in ("download_from_mlflow", "upload_to_mlflow", "log_to_mlflow"):
            self.enterContext(patch.object(CodeMetricsTracker, method))
        for name in (
            "utils.graphrag_utils.DependencyAnalyzer.prepare_settings",
            "utils.graphrag_utils.DependencyAnalyzer._setup_search",
            "utils.graphrag_utils.DependencyAnalyzer._setup_prompts",
            "utils.prompt_utils.prepare_indexing_config",
            "pipelines.base.indexing.evaluate_graphrag_index",
            "telemetry.default_custom_telemetry.DefaultCustomTelemetry.track",
        ):
            self.enterContext(patch(name))
        self.visualization = self.enterContext(patch("utils.visualization_utils.log_interactive_dependency_graph"))
        self.enterContext(patch(
            "utils.graphrag_utils.DependencyAnalyzer._extract_indexed_git_urls", return_value=frozenset(),
        ))
        self.indexed_metrics = {}

        def index(path):
            self.indexed_metrics[path] = CodeMetricsTracker.get_instance().to_dict()

        self.enterContext(patch("pipelines.graphrag.run_graphrag", side_effect=index))

        # Run the local orchestrator bodies without KFP compiling their decorators.
        path = Path(BASE_DIR) / "pipelines" / "orchestrator.py"
        functions = [node for node in ast.parse(path.read_text()).body
                     if isinstance(node, ast.FunctionDef) and node.name in (
                         "single_repo_pipeline", "single_repo_with_context_pipeline",
                     )]
        for node in functions:
            node.decorator_list = []
        self.pipeline = {
            "os": os, "json": json, "uses_kfp": lambda: False, "SCAN_MODE": SCAN_MODE,
            "DataGenerationPipeline": MagicMock(),
            "IndexingPipeline": IndexingPipeline, "AnalysisPipeline": AnalysisPipeline,
        }
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), self.pipeline)

        def index_overview(pipeline, parent_target_path, project_slug="", git_repos=None, scan_mode="", **_):
            pipeline.run(str(self.target), str(self.graph),
                         git_repo=self.focal_repo, git_branch="main", multi_repo=True,
                         project_slug=project_slug, scan_mode=scan_mode, git_repos=git_repos)
            return str(self.graph)

        def analyze_overview(pipeline, project_slug="", git_repos=None):
            return pipeline.run(str(self.graph), git_repo=self.focal_repo, multi_repo=True,
                                project_slug=project_slug, git_repos=git_repos)

        self.enterContext(patch.object(IndexingPipeline, "run_multi_repo", index_overview))
        self.enterContext(patch.object(AnalysisPipeline, "run_multi_repo", analyze_overview))

    def assert_focal_metrics(self):
        indexed = self.indexed_metrics[str(self.graph / self.focal_slug)]
        self.assertEqual(indexed["total_repo_files"], 1)
        self.assertEqual(set(indexed["languages"]), {"python"})
        self.assertEqual(indexed["git_slug"], self.focal_slug)
        tracker = self.metrics.get_instance()
        self.assertEqual(tracker.total_repo_files, 1)
        self.assertEqual(set(tracker.languages), {"python"})
        self.assertEqual(tracker.git_slug, self.focal_slug)
        self.assertEqual(tracker.git_repo, self.focal_repo)
        report = self.reports[f"migration_report_{self.focal_slug}.md"]
        self.assertIn("**1** file analyzed across **1** language (Python)", report)
        self.assertNotIn("Java", report)

    def test_local_focal_report_reads_every_repository_from_the_combined_index(self):
        self.pipeline["single_repo_with_context_pipeline"](
            git_repo=self.focal_repo, git_branch="main",
            parent_source_path=str(self.source), parent_target_path=str(self.target),
            project_slug="portfolio", project_workspace="team-a",
        )

        self.assertEqual(os.environ["PROJECT_WORKSPACE"], "team-a")
        overview = self.indexed_metrics[str(self.graph)]
        self.assertEqual(overview["total_repo_files"], 5)
        self.assertEqual(set(overview["languages"]), {"python", "java"})
        self.assertIn("**5** files analyzed across **2** languages", self.reports["migration_report_portfolio.md"])
        self.assertEqual(set(self.reports), {"migration_report_portfolio.md", f"migration_report_{self.focal_slug}.md"})
        report = self.logged_results["migration_report_portfolio.md"]
        self.assertEqual(report["artifact_path"], "results/pipelines/multi-repo/portfolio")
        self.assertEqual(report["tags"]["git_slug"], "portfolio")
        indexes = [call.kwargs for call in self.log_results.call_args_list
                   if call.args[0] == str(self.graph / "output")]
        self.assertEqual(indexes, [
            {"artifact_path": "results/datasets/repos/multi-repo/portfolio",
             "tags": {"git_slug": "portfolio", "category": "indexing", "multi_repo": "True",
                      "scan_mode": "single-repo-with-context"}},
            {"artifact_path": f"results/datasets/repos/{self.focal_slug}",
             "tags": {"git_slug": self.focal_slug, "category": "indexing", "multi_repo": "False",
                      "scan_mode": "single-repo-with-context"}},
        ])
        self.assertEqual(self.visualization.call_args_list[0].args[0].git_slug, "portfolio")
        # No focal-only index: the focal report reads the combined one, so its scope covers every repository.
        self.assertEqual(list(self.indexed_metrics), [str(self.graph)])
        self.assertEqual(self.visualization.call_args_list[1].args[0].git_slug, self.focal_slug)
        focal = self.reports[f"migration_report_{self.focal_slug}.md"]
        self.assertIn("**5** files analyzed across **2** languages", focal)
        self.assertEqual(self.logged_results[f"migration_report_{self.focal_slug}.md"]["tags"]["scan_mode"],
                         "single-repo-with-context")

    def test_plain_single_repo_report_excludes_sibling_artifacts(self):
        self.pipeline["single_repo_pipeline"](
            git_repo=self.focal_repo, git_branch="main",
            parent_source_path=str(self.source), parent_target_path=str(self.target),
        )

        self.assert_focal_metrics()


if __name__ == "__main__":
    unittest.main()
