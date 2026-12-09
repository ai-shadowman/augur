import asyncio
import logging
import math
import os
import ssl
import tempfile
from urllib.parse import urlparse

import mlflow
import pandas as pd
import requests
from mlflow.metrics.genai import faithfulness, answer_relevance, answer_similarity, answer_correctness

from .basic_custom_evaluator import BasicCustomEvaluator
from .custom_evaluator import CustomEvaluator, _DEFAULT_EVAL_DATASET, build_repo_context
from utils.graphrag_utils import DependencyAnalyzer
from utils.eval_utils import load_evaluation_results
from utils.pipeline_utils import (
    get_pipeline_run_id,
    is_mlflow_tracking_request as _is_mlflow_tracking_request,
    patch_mlflow_session_forwarded_token as _patch_session_forwarded_token,
    resolve_mlflow_prefix,
)

logging.basicConfig(level=os.environ.get('LOGLEVEL', 'INFO').upper())

_TLS_PATCHED = False


def _is_tls_verification_disabled() -> bool:
    """Return True when TLS verification is disabled via environment configuration."""
    return (
        os.getenv("ENABLE_TLS_VERIFICATION", "true").strip().lower() in ("false", "0", "no")
        or os.getenv("GRAPHRAG_LOCAL_QUERY_SKIP_TLS_VERIFY", "false").strip().lower() in ("true", "1", "yes")
    )


def _configure_tls():
    """Configures SSL/TLS verification for MLflow, OpenAI/httpx/aiohttp, and LiteLLM when disabled."""
    global _TLS_PATCHED
    if not _is_tls_verification_disabled():
        return

    os.environ["MLFLOW_TRACKING_INSECURE_TLS"] = "true"
    os.environ["PYTHONHTTPSVERIFY"] = "0"

    if not _TLS_PATCHED:
        _orig_create_default_context = ssl.create_default_context

        def _unverified_context(*args, **kwargs):
            ctx = _orig_create_default_context(*args, **kwargs)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return ctx

        ssl.create_default_context = _unverified_context
        _TLS_PATCHED = True

    try:
        import litellm
        litellm.ssl_verify = False
    except Exception:
        pass


class MlFlowCustomEvaluator(CustomEvaluator):
    """LLM-as-judge evaluator backed by MLflow's genai evaluation API.

    Uses GROUND_TRUTH_LLM to generate a reference answer and JUDGE_LLM as
    the evaluator model for MLflow's built-in faithfulness, answer_relevance,
    and answer_similarity metrics. Falls back to BasicCustomEvaluator (LiteLLM
    judge scoring) if mlflow.evaluate() returns all-NaN scores.
    """

    _EXPERIMENT_NAME = f"{resolve_mlflow_prefix()}/code-refactoring/evaluations"
    _RUN_NAME = "code-understanding-eval"
    _SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
    _METRIC_SCORE_COLS = {
        "faithfulness": ("faithfulness/v1/score", "faithfulness/v1/justification"),
        "answer_relevance": ("answer_relevance/v1/score", "answer_relevance/v1/justification"),
        "answer_similarity": ("answer_similarity/v1/score", "answer_similarity/v1/justification"),
        "answer_correctness": ("answer_correctness/v1/score", "answer_correctness/v1/justification"),
    }

    def __init__(self, namespace: str | None = None, workspace: str | None = None):
        self._EXPERIMENT_NAME = f"{resolve_mlflow_prefix(namespace=namespace, workspace=workspace)}/code-refactoring/evaluations"
        _configure_tls()

        tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
        if tracking_uri:
            try:
                mlflow.set_tracking_uri(tracking_uri)
            except Exception as e:
                logging.debug(f"Failed to set MLflow tracking URI: {e}")

        if not os.environ.get("MLFLOW_TRACKING_TOKEN") and os.path.exists(self._SA_TOKEN_PATH):
            try:
                with open(self._SA_TOKEN_PATH) as f:
                    logging.info("Setting MLFLOW_TRACKING_TOKEN from Kubernetes service account token...")
                    os.environ["MLFLOW_TRACKING_TOKEN"] = f.read().strip()
            except Exception as e:
                logging.debug(f"Failed to read SA token: {e}")

        if os.environ.get("MLFLOW_TRACKING_TOKEN"):
            _patch_session_forwarded_token()

        try:
            from utils.token_tracker import TokenCostTracker
            token_tracker = TokenCostTracker.get_instance()
            token_tracker.enable_litellm_callbacks(category="Evaluation (Ground Truth)")
            token_tracker.enable_openai_tracking(category="Evaluation (Judge)")
        except Exception as error:
            logging.debug(f"Failed to enable token tracking in MlFlowCustomEvaluator: {error}")

    @staticmethod
    def _set_evaluation_category(category: str) -> None:
        try:
            from utils.token_tracker import TokenCostTracker
            TokenCostTracker.get_instance().set_category(category)
        except Exception:
            pass

    def _judge_model_uri(self) -> str:
        """Returns the MLflow judge model URI, using an OpenAI-compatible endpoint."""
        _configure_tls()
        judge_id = os.getenv("JUDGE_LLM_ID")
        judge_api_base = os.getenv("JUDGE_LLM_API_BASE")
        judge_token = os.getenv("JUDGE_LLM_TOKEN")

        if judge_api_base:
            os.environ["OPENAI_API_BASE"] = judge_api_base
            os.environ["OPENAI_BASE_URL"] = judge_api_base

        if judge_token:
            os.environ["OPENAI_API_KEY"] = judge_token
        elif not os.environ.get("OPENAI_API_KEY"):
            os.environ["OPENAI_API_KEY"] = "EMPTY"

        return f"openai:/{judge_id}"

    @classmethod
    def _has_valid_dataframe_scores(cls, evaluation_dataframe: pd.DataFrame | None) -> bool:
        """Return True if evaluation_dataframe contains at least one non-NaN numeric score across the /v1/score columns."""
        if evaluation_dataframe is None or evaluation_dataframe.empty:
            return False
        score_columns = [
            column_pair[0]
            for column_pair in cls._METRIC_SCORE_COLS.values()
            if column_pair[0] in evaluation_dataframe.columns
        ]
        if not score_columns:
            return False
        return any(
            pd.to_numeric(evaluation_dataframe[column_name], errors="coerce").notna().any()
            for column_name in score_columns
        )

    @classmethod
    def _has_valid_metric_scores(cls, metrics: dict | None) -> bool:
        """Return True if a single-sample metrics dict contains at least one valid numeric score."""
        if not metrics or not isinstance(metrics, dict):
            return False
        for metric_name, metric_value in metrics.items():
            if ("/v1/" in metric_name or metric_name in cls._METRIC_SCORE_COLS) and isinstance(metric_value, (int, float)):
                if not math.isnan(float(metric_value)):
                    return True
        return False

    def _apply_basic_judge_fallback_df(self, evaluation_dataframe: pd.DataFrame) -> pd.DataFrame:
        """Populates /v1/score and /v1/justification columns on evaluation_dataframe using BasicCustomEvaluator."""
        logging.warning(
            "mlflow.evaluate() returned all-NaN scores; falling back to BasicCustomEvaluator (LiteLLM judge scoring)..."
        )
        basic_evaluator = BasicCustomEvaluator()
        try:
            from utils.token_tracker import TokenCostTracker
            TokenCostTracker.get_instance().set_category("Evaluation (Judge)")
        except Exception:
            pass

        scored_rows = [
            basic_evaluator.score_answer(
                question=str(dataset_row.get("inputs", dataset_row.get("question", ""))),
                reference=str(dataset_row.get("targets", dataset_row.get("reference", ""))),
                actual=str(dataset_row.get("predictions", dataset_row.get("answer", ""))),
            )
            for _, dataset_row in evaluation_dataframe.iterrows()
        ]
        scored_dataframe = pd.DataFrame(scored_rows, index=evaluation_dataframe.index)
        for metric_key, (score_column, justification_column) in self._METRIC_SCORE_COLS.items():
            if metric_key in scored_dataframe.columns:
                evaluation_dataframe[score_column] = scored_dataframe[metric_key]
            if "reasoning" in scored_dataframe.columns:
                evaluation_dataframe[justification_column] = scored_dataframe["reasoning"]
        return evaluation_dataframe

    def _ground_truth_answer(self, input: str, graphrag_source_dir: str = "") -> str:
        """Generates a reference answer using GROUND_TRUTH_LLM via LiteLLM.

        Returns "Could not process query" if the LLM call fails.
        """
        from litellm import completion

        repo_context = build_repo_context(graphrag_source_dir)
        self._set_evaluation_category("Evaluation (Ground Truth)")

        try:
            response = completion(
                model=f"{os.getenv('GROUND_TRUTH_LLM_PROVIDER')}/{os.getenv('GROUND_TRUTH_LLM_ID')}",
                api_base=os.getenv("GROUND_TRUTH_LLM_API_BASE"),
                api_key=os.getenv("GROUND_TRUTH_LLM_TOKEN"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a senior software architect providing authoritative "
                            "reference answers about code structure and dependencies."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"{repo_context}\n\n{input}" if repo_context else input,
                    },
                ],
            )
            return response.choices[0].message.content
        except Exception as e:
            logging.error(f"Ground truth LLM failed: {e}")
            return "Could not process query"

    def evaluate(self, input: str, graphrag_source_dir: str, git_repo: str, git_branch: str,
                 git_slug: str = None, multi_repo: bool = False):
        """Evaluates a GraphRAG response using MLflow's genai evaluation API.

        Args:
            input: The question or prompt to evaluate.
            graphrag_source_dir: Root directory of the GraphRAG index (must contain output/*.parquet).
            git_repo: Repository URL used as context for the ground truth LLM.
            git_branch: Branch name used as context for the ground truth LLM.
            git_slug: Optional repository slug used to scope results.

        Returns:
            dict of MLflow evaluation metric scores for the single sample.
        """
        try:

            analyzer = DependencyAnalyzer(root_dir=graphrag_source_dir, git_slug=git_slug or "", multi_repo=multi_repo)

            self._set_evaluation_category("Evaluation (GraphRAG Search)")
            actual_answer, context_data = asyncio.run(analyzer.query_with_llm(input, include_context=True))

            context_str = DependencyAnalyzer.extract_context_content(context_data)

            reference_answer = self._ground_truth_answer(input, graphrag_source_dir)

            judge_model = self._judge_model_uri()

            eval_data = pd.DataFrame({
                "inputs": [input],
                "targets": [reference_answer],
                "predictions": [actual_answer],
                "context": [context_str],
            })

            from mlflow.tracking import MlflowClient

            client = MlflowClient()

            experiment = client.get_experiment_by_name(self._EXPERIMENT_NAME)

            if not experiment:

                experiment = client.get_experiment(
                    client.create_experiment(name=self._EXPERIMENT_NAME)
                )

            if mlflow.active_run():
                mlflow.end_run()

            metrics = {}
            pipeline_run_id = get_pipeline_run_id()
            eval_tags = (
                {"pipeline_run_id": pipeline_run_id, "kfp_run_id": pipeline_run_id}
                if pipeline_run_id else {}
            )
            try:
                self._set_evaluation_category("Evaluation (Judge)")
                with mlflow.start_run(
                    experiment_id=experiment.experiment_id, run_name=self._RUN_NAME, tags=eval_tags
                ):
                    results = mlflow.evaluate(
                        data=eval_data,
                        predictions="predictions",
                        targets="targets",
                        extra_metrics=[
                            faithfulness(model=judge_model),
                            answer_relevance(model=judge_model),
                            answer_similarity(model=judge_model),
                        ],
                    )
                metrics = dict(results.metrics or {})
            except Exception as eval_err:
                logging.warning(f"mlflow.evaluate() failed for single sample: {eval_err}")

            if not self._has_valid_metric_scores(metrics):
                logging.warning(
                    "mlflow.evaluate() returned all-NaN scores for single sample; falling back to BasicCustomEvaluator..."
                )
                try:
                    from utils.token_tracker import TokenCostTracker
                    TokenCostTracker.get_instance().set_category("Evaluation (Judge)")
                except Exception:
                    pass
                basic_scores = BasicCustomEvaluator().score_answer(
                    question=input,
                    reference=reference_answer,
                    actual=actual_answer,
                )
                for metric_key, (score_col, _) in self._METRIC_SCORE_COLS.items():
                    if metric_key in basic_scores and basic_scores[metric_key] is not None:
                        metrics[score_col] = basic_scores[metric_key]
                        metrics[metric_key] = basic_scores[metric_key]
                if basic_scores.get("reasoning") is not None:
                    metrics["reasoning"] = basic_scores["reasoning"]

            metrics["question"] = input
            metrics["actual_answer"] = actual_answer
            metrics["reference_answer"] = reference_answer

            logging.info(f"MLflow evaluation complete: {metrics}")

            return metrics

        except Exception as e:

            logging.error(f"Error during MLflow evaluation: {e}")

            raise e

    def evaluate_with_dataset(
        self,
        graphrag_source_dir: str,
        git_repo: str,
        git_branch: str,
        eval_dataset_file: str = _DEFAULT_EVAL_DATASET,
        git_slug: str = None,
        multi_repo: bool = False,
    ):
        """Evaluates all rows in a CSV dataset in a single MLflow run.

        Args:
            graphrag_source_dir: Root directory of the GraphRAG index
                (must contain output/*.parquet files).
            git_repo: Repository URL used as context for the ground truth LLM.
            git_branch: Branch name used as context for the ground truth LLM.
            eval_dataset_file: Path to the evaluation CSV. Defaults to
                assets/datasets/eval/code_understanding.csv.
            git_slug: Optional repository slug used to scope results and artifact paths.
            multi_repo: Whether the index spans multiple repositories.

        Returns:
            The updated pandas DataFrame with "answer", "reference", and metric columns populated.
        """
        from loaders.default_asset_loader import DefaultAssetLoader

        from mlflow.tracking import MlflowClient

        from utils import code_utils

        dataset_dataframe = pd.read_csv(eval_dataset_file)

        analyzer = DependencyAnalyzer(root_dir=graphrag_source_dir, git_slug=git_slug or "", multi_repo=multi_repo)

        dataset_dataframe["inputs"] = (
            dataset_dataframe["question"].astype(str)
            + "\n\n**Example format:**\n"
            + dataset_dataframe["one_shot_example"].astype(str)
        )

        dataset_dataframe["targets"] = dataset_dataframe["inputs"].apply(
            lambda prompt_text: self._ground_truth_answer(prompt_text, graphrag_source_dir)
        )

        def _query(dataset_row):

            input_text = dataset_row["inputs"]

            raw_global_flag = dataset_row.get("global_query", False)
            use_global = bool(raw_global_flag) if pd.notna(raw_global_flag) else False

            try:
                self._set_evaluation_category("Evaluation (GraphRAG Search)")
                answer, context_data = asyncio.run(analyzer.query_with_llm(input_text, include_context=True, use_global=use_global))

                context_text = DependencyAnalyzer.extract_context_content(context_data)

            except Exception as error:

                logging.error(f"GraphRAG query failed: {error}")

                answer = f"ERROR: {error}"

                context_text = ""

            return pd.Series({"predictions": answer, "context": context_text})

        query_results = dataset_dataframe.apply(_query, axis=1)

        dataset_dataframe["predictions"] = query_results["predictions"]

        dataset_dataframe["context"] = query_results["context"]

        evaluation_inputs = dataset_dataframe[["inputs", "targets", "predictions", "context"]]

        judge_model = self._judge_model_uri()

        client = MlflowClient()

        experiment = client.get_experiment_by_name(self._EXPERIMENT_NAME)

        if not experiment:

            experiment = client.get_experiment(
                client.create_experiment(name=self._EXPERIMENT_NAME)
            )

        slug = git_slug or code_utils.generate_slug_from_repo(git_repo, git_branch)

        evaluation_tags = {"category": "evaluation", "git_slug": slug, "multi_repo": str(multi_repo)}
        pipeline_run_id = get_pipeline_run_id()
        if pipeline_run_id:
            evaluation_tags.update(pipeline_run_id=pipeline_run_id, kfp_run_id=pipeline_run_id)

        if mlflow.active_run():
            mlflow.end_run()

        evaluation_results_table = None
        try:
            self._set_evaluation_category("Evaluation (Judge)")
            with mlflow.start_run(experiment_id=experiment.experiment_id, tags=evaluation_tags):

                results = mlflow.evaluate(
                    data=evaluation_inputs,
                    predictions="predictions",
                    targets="targets",
                    extra_metrics=[
                        faithfulness(model=judge_model),
                        answer_relevance(model=judge_model),
                        answer_similarity(model=judge_model),
                        answer_correctness(model=judge_model),
                    ],
                )

                evaluation_results_table = load_evaluation_results(results, self._EXPERIMENT_NAME, evaluation_tags)

            logging.info(f"MLflow batch evaluation complete: {results.metrics}")
        except Exception as evaluation_error:
            logging.warning(f"mlflow.evaluate() failed during batch evaluation: {evaluation_error}")

        if evaluation_results_table is not None:

            for column_name in evaluation_results_table.columns:

                if column_name not in ("inputs", "targets", "predictions"):

                    dataset_dataframe[column_name] = evaluation_results_table[column_name].values

        else:

            logging.info("MLflow eval_results_table not available; metric scores will not be captured from MLflow.")

        if not self._has_valid_dataframe_scores(dataset_dataframe):
            dataset_dataframe = self._apply_basic_judge_fallback_df(dataset_dataframe)

        dataset_dataframe["answer"] = dataset_dataframe["predictions"]

        dataset_dataframe = dataset_dataframe.rename(columns={"targets": "reference"})

        dataset_dataframe = dataset_dataframe.drop(columns=["inputs", "predictions", "reference_answer"], errors="ignore")

        artifact_path = DefaultAssetLoader.get_log_results_artifact_path(

            DefaultAssetLoader.RESULTS_PATH_PREFIX_EVAL,

            git_slug=slug,

            multi_repo=multi_repo,

        )

        dataset_dataframe["git_slug"] = slug

        result_file = os.path.join(tempfile.gettempdir(), f"code_understanding_results_{slug}.csv")

        dataset_dataframe.to_csv(result_file, index=False)

        DefaultAssetLoader().log_results(
            result_file,
            artifact_path=artifact_path,
            tags=evaluation_tags,
        )

        return dataset_dataframe
