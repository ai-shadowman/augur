import asyncio
import logging
import os
import tempfile

import pandas as pd
from litellm import completion

from .custom_evaluator import CustomEvaluator, _DEFAULT_EVAL_DATASET, build_repo_context
from utils.graphrag_utils import DependencyAnalyzer
from utils.json_utils import extract_json_from_string

logging.basicConfig(level=os.environ.get('LOGLEVEL', 'INFO').upper())


def _llm_kwargs(prefix: str) -> dict:
    """Builds litellm completion kwargs from {prefix}_LLM_* env vars."""
    return {
        "model": f"{os.getenv(f'{prefix}_LLM_PROVIDER')}/{os.getenv(f'{prefix}_LLM_ID')}",
        "api_base": os.getenv(f"{prefix}_LLM_API_BASE"),
        "api_key": os.getenv(f"{prefix}_LLM_TOKEN"),
    }


class BasicCustomEvaluator(CustomEvaluator):
    """LLM-as-judge evaluator using direct LiteLLM calls without an external evaluation framework.
    """

    _METRIC_KEYS = [
        "faithfulness",
        "answer_relevance",
        "answer_similarity",
        "answer_correctness",
        "reasoning",
    ]

    _JUDGE_PROMPT = """Evaluate the following answer against the reference answer.

Question: {question}

Reference Answer:
{reference}

Actual Answer:
{actual}

Rate the actual answer on each dimension from 1 to 5:
- faithfulness: Does the actual answer stay true to the reference without hallucinations?
- answer_relevance: Does the actual answer address the question?
- answer_similarity: Does the actual answer cover the key points from the reference?
- answer_correctness: Is the actual answer factually correct based on the reference?

Respond ONLY with valid JSON in this exact format:
{{"faithfulness": <score>, "answer_relevance": <score>, "answer_similarity": <score>, "answer_correctness": <score>, "reasoning": "<brief explanation>"}}"""

    def score_answer(self, question: str, reference: str, actual: str) -> dict:
        """Scores a single (question, reference, actual) triple using JUDGE_LLM via LiteLLM."""
        try:
            from utils.token_tracker import TokenCostTracker
            token_tracker = TokenCostTracker.get_instance()
            if getattr(token_tracker, "_litellm_callback", None) is None:
                token_tracker.enable_litellm_callbacks(category="Evaluation (Judge)")
            token_tracker.set_category("Evaluation (Judge)")
        except Exception:
            pass
        try:
            response = completion(
                **_llm_kwargs("JUDGE"),
                messages=[
                    {
                        "role": "user",
                        "content": self._JUDGE_PROMPT.format(
                            question=question,
                            reference=reference,
                            actual=actual,
                        ),
                    }
                ],
            )
            result = extract_json_from_string(response.choices[0].message.content)
            if not isinstance(result, dict):
                logging.error("Judge LLM returned no valid JSON object")
                return {k: None for k in self._METRIC_KEYS}
            out = {}
            for k in self._METRIC_KEYS:
                val = result.get(k)
                if k != "reasoning" and val is not None:
                    try:
                        val = float(val)
                    except (ValueError, TypeError):
                        val = None
                out[k] = val
            return out
        except Exception as e:
            logging.error(f"Judge LLM failed: {e}")
            return {k: None for k in self._METRIC_KEYS}

    def evaluate(self, input: str, graphrag_source_dir: str, git_repo: str, git_branch: str,
                 git_slug: str = None, multi_repo: bool = False):
        """Evaluates a GraphRAG response using LLM-as-judge with a generated reference answer.

        Queries GraphRAG with the input, generates a reference answer via GROUND_TRUTH_LLM,
        then scores the response using JUDGE_LLM.

        Args:
            input: The question or prompt to evaluate.
            graphrag_source_dir: Root directory of the GraphRAG index (must contain output/*.parquet).
            git_repo: Repository URL used as context for the ground truth LLM.
            git_branch: Branch name used as context for the ground truth LLM.
            git_slug: Optional repository slug used to scope results.

        Returns:
            dict with keys: faithfulness, answer_relevance, answer_similarity, answer_correctness, reasoning,
            question, actual_answer, reference_answer.
        """
        try:

            analyzer = DependencyAnalyzer(root_dir=graphrag_source_dir, git_slug=git_slug or "", multi_repo=multi_repo)
            try:
                from utils.token_tracker import TokenCostTracker
                token_tracker = TokenCostTracker.get_instance()
                if getattr(token_tracker, "_litellm_callback", None) is None:
                    token_tracker.enable_litellm_callbacks(category="Evaluation (GraphRAG Search)")
                token_tracker.set_category("Evaluation (GraphRAG Search)")
            except Exception:
                token_tracker = None

            actual_answer = asyncio.run(analyzer.query_with_llm(input))

            repo_context = build_repo_context(graphrag_source_dir)
            if token_tracker is not None:
                token_tracker.set_category("Evaluation (Ground Truth)")

            reference_response = completion(
                **_llm_kwargs("GROUND_TRUTH"),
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

            reference_answer = reference_response.choices[0].message.content

            if token_tracker is not None:
                token_tracker.set_category("Evaluation (Judge)")
            judge_response = completion(
                **_llm_kwargs("JUDGE"),
                messages=[
                    {
                        "role": "user",
                        "content": self._JUDGE_PROMPT.format(
                            question=input,
                            reference=reference_answer,
                            actual=actual_answer,
                        ),
                    }
                ],
            )

            metrics = extract_json_from_string(judge_response.choices[0].message.content)
            if not isinstance(metrics, dict):
                logging.error("Judge LLM returned no valid JSON object")
                metrics = {}

            metrics["question"] = input
            metrics["actual_answer"] = actual_answer
            metrics["reference_answer"] = reference_answer

            logging.info(
                f"Evaluation complete: faithfulness={metrics.get('faithfulness')}, "
                f"answer_relevance={metrics.get('answer_relevance')}, "
                f"answer_similarity={metrics.get('answer_similarity')}, "
                f"answer_correctness={metrics.get('answer_correctness')}"
            )

            return metrics

        except Exception as e:

            logging.error(f"Error during basic evaluation: {e}")

            return {}

    def evaluate_with_dataset(
        self,
        graphrag_source_dir: str,
        git_repo: str,
        git_branch: str,
        eval_dataset_file: str = _DEFAULT_EVAL_DATASET,
        git_slug: str = None,
        multi_repo: bool = False,
    ):
        """Evaluates all rows in a CSV dataset using a DataFrame-based pipeline and uploads the results.

        Builds inputs from question and one_shot_example columns, generates reference answers
        via GROUND_TRUTH_LLM, queries GraphRAG for actual answers, then scores each row
        using JUDGE_LLM.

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

        dataset_dataframe = pd.read_csv(eval_dataset_file)

        analyzer = DependencyAnalyzer(root_dir=graphrag_source_dir, git_slug=git_slug or "", multi_repo=multi_repo)

        dataset_dataframe["inputs"] = dataset_dataframe.apply(
            lambda dataset_row: (
                f"{dataset_row['question']}\n\n**Example format:**\n{dataset_row['one_shot_example']}"
                if pd.notna(dataset_row.get("one_shot_example")) and str(dataset_row.get("one_shot_example", "")).strip()
                else str(dataset_row["question"])
            ),
            axis=1,
        )

        repo_context = build_repo_context(graphrag_source_dir)

        try:
            from utils.token_tracker import TokenCostTracker
            evaluation_token_tracker = TokenCostTracker.get_instance()
            if getattr(evaluation_token_tracker, "_litellm_callback", None) is None:
                evaluation_token_tracker.enable_litellm_callbacks(category="Evaluation (Ground Truth)")
        except Exception:
            evaluation_token_tracker = None

        def _ground_truth(input_text):
            if evaluation_token_tracker is not None:
                evaluation_token_tracker.set_category("Evaluation (Ground Truth)")
            try:
                return completion(
                    **_llm_kwargs("GROUND_TRUTH"),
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
                            "content": f"{repo_context}\n\n{input_text}" if repo_context else input_text,
                        },
                    ],
                ).choices[0].message.content
            except Exception as error:
                logging.error(f"Ground truth LLM failed: {error}")
                return "Could not process query"

        dataset_dataframe["targets"] = dataset_dataframe["inputs"].apply(_ground_truth)

        def _query(dataset_row):
            if evaluation_token_tracker is not None:
                evaluation_token_tracker.set_category("Evaluation (GraphRAG Search)")
            raw_global_flag = dataset_row.get("global_query", False)
            use_global = bool(raw_global_flag) if pd.notna(raw_global_flag) else False
            try:
                return asyncio.run(analyzer.query_with_llm(dataset_row["inputs"], use_global=use_global))
            except Exception as error:
                logging.error(f"GraphRAG query failed: {error}")
                return f"ERROR: {error}"

        dataset_dataframe["predictions"] = dataset_dataframe.apply(_query, axis=1)

        metric_keys = ["faithfulness", "answer_relevance", "answer_similarity", "answer_correctness", "reasoning"]

        def _judge(dataset_row):
            if evaluation_token_tracker is not None:
                evaluation_token_tracker.set_category("Evaluation (Judge)")
            try:
                response = completion(
                    **_llm_kwargs("JUDGE"),
                    messages=[
                        {
                            "role": "user",
                            "content": self._JUDGE_PROMPT.format(
                                question=dataset_row["inputs"],
                                reference=dataset_row["targets"],
                                actual=dataset_row["predictions"],
                            ),
                        }
                    ],
                )
                parsed_result = extract_json_from_string(response.choices[0].message.content)
                if not isinstance(parsed_result, dict):
                    logging.error("Judge LLM returned no valid JSON object")
                return parsed_result if isinstance(parsed_result, dict) else {metric_key: None for metric_key in metric_keys}
            except Exception as error:
                logging.error(f"Judge LLM failed: {error}")
                return {metric_key: None for metric_key in metric_keys}

        scored_metrics_dataframe = pd.DataFrame(dataset_dataframe.apply(_judge, axis=1).tolist(), index=dataset_dataframe.index)
        for column_name in scored_metrics_dataframe.columns:
            dataset_dataframe[column_name] = scored_metrics_dataframe[column_name]

        dataset_dataframe["answer"] = dataset_dataframe["predictions"]
        dataset_dataframe = dataset_dataframe.rename(columns={"targets": "reference"})
        dataset_dataframe = dataset_dataframe.drop(columns=["inputs", "predictions", "reference_answer"], errors="ignore")

        from utils import code_utils
        slug = git_slug or code_utils.generate_slug_from_repo(git_repo, git_branch)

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
            tags={"category": "evaluation", "git_slug": slug},
        )

        return dataset_dataframe
