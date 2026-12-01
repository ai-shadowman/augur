"""Single-run deletion safety, using only local data and service doubles."""

import os
import sys
import types
import unittest
from unittest import mock

# The shared optional-dependency stubs need a concrete MLflow version module.
sys.modules.setdefault("mlflow.version", types.ModuleType("mlflow.version"))
from . import test_ui_and_multi_project  # noqa: F401 - lightweight API/MLflow stubs
from loaders import mlflow_asset_loader as mlflow_loader
from services import delete_run


def _run(state="SUCCEEDED", experiment_id="exp-default", workspace=""):
    return types.SimpleNamespace(
        run_id="run-delete",
        experiment_id=experiment_id,
        display_name="single_repo_test",
        state=state,
        runtime_config=types.SimpleNamespace(parameters={"project_workspace": workspace}),
    )


class TestDeleteRunSafety(unittest.TestCase):
    def setUp(self):
        self.client = mock.MagicMock()
        self.client.get_run.return_value = _run()
        self.client.get_experiment.return_value = types.SimpleNamespace(experiment_id="exp-default")
        self.loader = mock.MagicMock()
        self.loader.purge_run_records.return_value = 2
        self.elapsed = 0

        def advance(seconds):
            self.elapsed += seconds

        for patcher in (
            mock.patch.object(delete_run, "_is_kfp_configured", return_value=True),
            mock.patch.object(delete_run, "create_client", return_value=self.client),
            mock.patch.object(delete_run, "DefaultAssetLoader", return_value=self.loader),
            mock.patch.object(delete_run.time, "monotonic", side_effect=lambda: self.elapsed),
            mock.patch.object(delete_run.time, "sleep", side_effect=advance),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def assert_preserved(self):
        self.loader.purge_run_records.assert_not_called()
        self.client.delete_run.assert_not_called()

    def test_workspace_experiment_must_match_before_destructive_calls(self):
        cases = [
            ("team-a", "", "exp-default", "exp-a"),
            ("team-a", "team-a", "exp-b", "exp-a"),
            ("default", "", "exp-a", "exp-default"),
            ("team-a", "team-b", "exp-a", "exp-a"),
            ("team-a", "", "", "exp-a"),
            ("team-a", "", "exp-a", ""),
        ]
        for requested, parameter, actual_id, expected_id in cases:
            with self.subTest(requested=requested, parameter=parameter, actual_id=actual_id):
                self.client.get_run.return_value = _run("RUNNING", actual_id, parameter)
                self.client.get_experiment.return_value = types.SimpleNamespace(experiment_id=expected_id)
                with self.assertRaises(LookupError):
                    delete_run.delete_kfp_run("run-delete", workspace=requested)
                self.client.terminate_run.assert_not_called()
                self.assert_preserved()

    def test_legacy_named_workspace_is_proven_by_owning_experiment(self):
        self.client.get_run.return_value = _run(experiment_id="exp-a")
        self.client.get_experiment.return_value = types.SimpleNamespace(experiment_id="exp-a")
        result = delete_run.delete_kfp_run("run-delete", namespace="ns", workspace="team-a")
        self.client.get_experiment.assert_called_once_with(experiment_name="workspace-team-a")
        self.assertTrue(result["deleted"])
        self.loader.purge_run_records.assert_called_once_with("run-delete")

    def test_unspecified_workspace_means_default_even_with_named_environment(self):
        with mock.patch.dict(os.environ, {"PROJECT_WORKSPACE": "team-a"}):
            delete_run.delete_kfp_run("run-delete")
        self.client.get_experiment.assert_called_once_with(experiment_name="Default")
        delete_run.DefaultAssetLoader.assert_called_once_with(namespace=None, workspace="default")

    def test_workspace_is_canonicalized_for_ownership_and_loader_scope(self):
        self.client.get_run.return_value = _run(experiment_id="exp-a", workspace="team-alpha")
        self.client.get_experiment.return_value = types.SimpleNamespace(experiment_id="exp-a")
        delete_run.delete_kfp_run("run-delete", namespace="ns", workspace="Team Alpha")
        self.client.get_experiment.assert_called_once_with(experiment_name="workspace-team-alpha")
        delete_run.DefaultAssetLoader.assert_called_once_with(namespace="ns", workspace="team-alpha")

    def test_experiment_lookup_failure_preserves_all_records(self):
        self.client.get_run.return_value = _run("RUNNING")
        self.client.get_experiment.side_effect = RuntimeError("KFP unavailable")
        with self.assertRaises(RuntimeError):
            delete_run.delete_kfp_run("run-delete", workspace="default")
        self.client.terminate_run.assert_not_called()
        self.client.list_runs.assert_not_called()
        self.assert_preserved()

    def test_get_run_service_failure_is_not_reported_as_not_found(self):
        self.client.get_run.side_effect = RuntimeError("KFP unavailable")
        with self.assertRaises(RuntimeError):
            delete_run.delete_kfp_run("run-delete", workspace="default")
        self.assert_preserved()

    def test_get_run_404_maps_to_not_found(self):
        class NotFound(Exception):
            status = 404

        self.client.get_run.side_effect = NotFound("missing")
        with self.assertRaises(LookupError):
            delete_run.delete_kfp_run("run-delete", workspace="default")
        self.assert_preserved()

    def test_unconfigured_kfp_cannot_bypass_ownership_verification(self):
        with mock.patch.object(delete_run, "_is_kfp_configured", return_value=False):
            with self.assertRaises(RuntimeError):
                delete_run.delete_kfp_run("run-delete", workspace="default")
        self.assert_preserved()

    def test_termination_failure_preserves_metadata_for_retry(self):
        self.client.get_run.return_value = _run("RUNNING")
        self.client.terminate_run.side_effect = RuntimeError("termination unavailable")
        with self.assertRaises(RuntimeError):
            delete_run.delete_kfp_run("run-delete", workspace="default")
        self.assert_preserved()

    def test_nonterminal_run_times_out_after_30_seconds_without_cleanup(self):
        self.client.get_run.return_value = _run("RUNNING")
        with self.assertRaises(TimeoutError):
            delete_run.delete_kfp_run("run-delete", workspace="default")
        self.assertEqual(self.elapsed, 30)
        self.client.terminate_run.assert_called_once_with("run-delete")
        self.assert_preserved()

    def test_cleanup_waits_for_terminal_completion_including_canceling(self):
        for initial_state in ("RUNNING", "CANCELING", "CANCELLING", "PAUSED", ""):
            with self.subTest(state=initial_state):
                events = []
                states = iter((initial_state, "CANCELING", "CANCELED"))

                def get_run(**kwargs):
                    state = next(states)
                    events.append(state)
                    return _run(state)

                self.client.get_run.side_effect = get_run
                self.client.terminate_run.reset_mock()
                self.client.terminate_run.side_effect = lambda rid: events.append("terminate")
                self.loader.purge_run_records.side_effect = lambda rid: events.append("purge") or 2
                self.client.delete_run.side_effect = lambda rid: events.append("delete")
                result = delete_run.delete_kfp_run("run-delete", workspace="default")
                expected = [initial_state]
                if initial_state not in ("CANCELING", "CANCELLING"):
                    expected.append("terminate")
                expected += ["CANCELING", "CANCELED", "purge", "delete"]
                self.assertEqual(events, expected)
                self.assertEqual(result["deleted_mlflow_runs"], 2)

    def test_polling_failure_preserves_metadata(self):
        self.client.get_run.side_effect = [_run("RUNNING"), RuntimeError("poll unavailable")]
        with self.assertRaises(RuntimeError):
            delete_run.delete_kfp_run("run-delete", workspace="default")
        self.assert_preserved()


class TestPurgeRunOwnership(unittest.TestCase):
    def test_only_exact_owned_records_are_deleted(self):
        loader = mlflow_loader.MlFlowAssetLoader(namespace="ns", workspace="team-a")
        experiments = {
            "ns/team-a/code-refactoring/assets/result-directories": "10",
            "ns/team-a/code-refactoring/assets/results": "11",
            "ns/team-a/code-refactoring/evaluations": "12",
            "ns/AIP-default": "13",
        }
        records = {
            "owned-index": {"pipeline_run_id": "run-delete"},
            "owned-report": {"kfp_run_id": "run-delete"},
            "owned-global-enrichments": {"category": "enrichments", "git_slug": "", "pipeline_run_id": "run-delete"},
            "owned-repo-enrichments": {"category": "enrichments", "pipeline_run_id": "run-delete"},
            "other-run": {"pipeline_run_id": "run-keep"},
            "legacy-evaluation": {"category": "evaluation"},
            "independent-query": {"adhoc_query": "true"},
            "repo-enrichments": {"category": "enrichments"},
            "global-enrichments": {"category": "enrichments", "git_slug": ""},
        }
        for tags in records.values():
            tags.setdefault("git_slug", "org-repo-main")
        client = mock.MagicMock()
        client.get_experiment_by_name.side_effect = lambda name: (
            types.SimpleNamespace(experiment_id=experiments[name], lifecycle_stage="active")
            if name in experiments else None
        )

        def search_runs(experiment_ids, filter_string, **kwargs):
            self.assertEqual(experiment_ids, ["10", "11", "12", "13"])
            # Include overlapping records as defense against a broad server response.
            return [types.SimpleNamespace(
                info=types.SimpleNamespace(run_id=rid, start_time=20_000),
                data=types.SimpleNamespace(tags=tags),
            ) for rid, tags in records.items()]

        client.search_runs.side_effect = search_runs
        client.search_traces.return_value = []
        with mock.patch.object(mlflow_loader, "MlflowClient", return_value=client):
            count = loader.purge_run_records("run-delete")
        self.assertEqual(count, 3)
        self.assertEqual(
            {call.args[0] for call in client.delete_run.call_args_list},
            {"owned-index", "owned-report", "owned-repo-enrichments"},
        )
        self.assertEqual(
            {call.kwargs["filter_string"] for call in client.search_runs.call_args_list},
            {'tags."pipeline_run_id" = \'run-delete\'', 'tags."kfp_run_id" = \'run-delete\''},
        )
        client.search_traces.assert_called_once_with(
            locations=["13"], filter_string="tags.`kfp.run_id` = 'run-delete'", include_spans=False,
        )


class TestEvaluationRunOwnership(unittest.TestCase):
    def test_both_evaluation_writers_tag_current_pipeline_run(self):
        from tests import test_token_tracker  # noqa: F401 - optional evaluator dependencies
        from eval import mlflow_custom_evaluator as evaluator_module
        from utils import code_utils  # noqa: F401 - load mappings before mocking the asset loader

        evaluator = object.__new__(evaluator_module.MlFlowCustomEvaluator)
        evaluator._ground_truth_answer = mock.Mock(return_value="reference")
        evaluator._judge_model_uri = mock.Mock(return_value="openai:/judge")
        evaluator._has_valid_metric_scores = mock.Mock(return_value=True)
        evaluator._has_valid_dataframe_scores = mock.Mock(return_value=True)
        analyzer = mock.MagicMock()
        analyzer.query_with_llm = mock.AsyncMock(return_value=("answer", {}))
        mlflow = mock.MagicMock()
        mlflow.active_run.return_value = None
        mlflow.evaluate.return_value.metrics = {"faithfulness": 4}
        frame = mock.MagicMock()
        frame.apply.return_value = {"predictions": ["answer"], "context": ["context"]}
        pandas = mock.MagicMock()
        pandas.read_csv.return_value = frame
        with mock.patch.dict(os.environ, {"PIPELINE_RUN_ID": "run-current"}), \
             mock.patch.object(evaluator_module, "mlflow", mlflow), \
             mock.patch.object(evaluator_module, "pd", pandas), \
             mock.patch.object(evaluator_module, "DependencyAnalyzer", return_value=analyzer), \
             mock.patch.object(evaluator_module, "load_evaluation_results", return_value=None), \
             mock.patch("loaders.default_asset_loader.DefaultAssetLoader"):
            evaluator.evaluate("question", "/unused", "https://github.com/org/repo", "main")
            evaluator.evaluate_with_dataset("/unused", "https://github.com/org/repo", "main", git_slug="org-repo-main")
        self.assertEqual(mlflow.start_run.call_count, 2)
        for call in mlflow.start_run.call_args_list:
            self.assertEqual(call.kwargs.get("tags", {}).get("pipeline_run_id"), "run-current")
            self.assertEqual(call.kwargs["tags"]["kfp_run_id"], "run-current")
