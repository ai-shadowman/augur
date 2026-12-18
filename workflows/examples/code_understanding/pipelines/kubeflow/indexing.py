import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))

from kfp import dsl
from kfp.dsl import Dataset, Input, Metrics, Output
from utils.kubeflow_utils import get_pip_installable_git_url, INDEXING_BASE_IMAGE, inject_secret_as_env

_AGENTMESH_INSTALLABLE_URL = get_pip_installable_git_url(
    git_username=os.getenv("AUGUR_GIT_REPO_USERNAME"),
    git_token=os.getenv("AUGUR_GIT_REPO_TOKEN"),
    repo_url=os.getenv("AUGUR_GIT_REPO_URL", ""),
    repo_ref=os.getenv("AUGUR_GIT_REPO_BRANCH", "main"),
    subdirectory="workflows/examples/code_understanding",
)


##############################################################################
# Components
##############################################################################

@inject_secret_as_env(secret_name="code-understanding-env")
@inject_secret_as_env(secret_name="git-credentials")
@dsl.component(base_image=INDEXING_BASE_IMAGE, install_kfp_package=False)
def graphrag_indexing_op(codebase_dir: Input[Dataset],
                          graphrag_dir: Output[Dataset], result: Output[Metrics],
                          git_repo: str = "", git_branch: str = "", multi_repo: bool = False,
                          pipeline_run_id: str = "", project_slug: str = "",
                          project_workspace: str = "", scan_mode: str = "",
                          graphrag_concurrent_requests: int = 0):

    import logging
    import os
    from pipelines.base.indexing import generate_graphrag_index
    from utils.kubeflow_utils import setup_logging, read_from_input_artifact, write_to_output_artifact
    setup_logging()

    if project_workspace:
        os.environ["PROJECT_WORKSPACE"] = project_workspace
    if graphrag_concurrent_requests and int(graphrag_concurrent_requests) > 0:
        os.environ["GRAPHRAG_CONCURRENT_REQUESTS"] = str(int(graphrag_concurrent_requests))
    if pipeline_run_id:
        with write_to_output_artifact(graphrag_dir):
            pass
        result.log_metric("success", 1)
        return

    git_repo = git_repo or os.getenv("GIT_REPO", "")
    git_branch = git_branch or os.getenv("GIT_BRANCH", "main")

    with read_from_input_artifact(codebase_dir) as tmp_codebase, \
         write_to_output_artifact(graphrag_dir) as tmp_graphrag:

        try:
            generate_graphrag_index(
                codebase_path=tmp_codebase,
                graphrag_source_path=tmp_graphrag,
                git_repo=git_repo,
                git_branch=git_branch,
                multi_repo=multi_repo,
                pipeline_run_id=pipeline_run_id,
                project_slug=project_slug,
                scan_mode=scan_mode,
            )
            result.log_metric("success", 1)
        finally:
            for save_dir in [tmp_graphrag, os.path.join(tmp_graphrag, "output")]:
                try:
                    os.makedirs(save_dir, exist_ok=True)
                    from utils.duration_tracker import DurationTracker
                    from utils.llm_benchmark import save_benchmark_result
                    dur_tr = DurationTracker.get_instance()
                    dur_tr.save_to_file(os.path.join(save_dir, "durations.json"))
                    bench_res = dur_tr.get_benchmark_result()
                    if bench_res:
                        save_benchmark_result(bench_res, save_dir)
                except Exception as e:
                    logging.debug(f"Failed to persist durations.json to {save_dir}: {e}")

                try:
                    from utils.token_tracker import TokenCostTracker
                    tok_tr = TokenCostTracker.get_instance()
                    tok_tr.save_to_file(os.path.join(save_dir, "tokens.json"))
                except Exception as e:
                    logging.debug(f"Failed to persist tokens.json to {save_dir}: {e}")

                try:
                    from utils.code_metrics_tracker import CodeMetricsTracker
                    code_tr = CodeMetricsTracker.get_instance()
                    code_tr.save_to_file(os.path.join(save_dir, "project_metrics.json"))
                except Exception as e:
                    logging.debug(f"Failed to persist project_metrics.json to {save_dir}: {e}")

    try:
        from utils.duration_tracker import DurationTracker
        dur_tr = DurationTracker.get_instance()
        summary = dur_tr.format_summary()
        logging.info("\n" + summary)
    except Exception as e:
        logging.debug(f"Failed to print duration summary in indexing pod: {e}")

    try:
        from utils.token_tracker import TokenCostTracker
        tok_tr = TokenCostTracker.get_instance()
        summary = tok_tr.format_summary()
        logging.info("\n" + summary)
    except Exception as e:
        logging.debug(f"Failed to print token summary in indexing pod: {e}")

    try:
        from utils.code_metrics_tracker import CodeMetricsTracker
        code_tr = CodeMetricsTracker.get_instance()
        summary = code_tr.format_summary()
        logging.info("\n" + summary)
    except Exception as e:
        logging.debug(f"Failed to print code metrics summary in indexing pod: {e}")


@inject_secret_as_env(secret_name="code-understanding-env")
@inject_secret_as_env(secret_name="git-credentials")
@dsl.component(base_image=INDEXING_BASE_IMAGE, install_kfp_package=False)
def graphrag_evaluation_op(graphrag_dir: Input[Dataset], eval_results: Output[Dataset],
                            git_repo: str = "", git_branch: str = "",
                            multi_repo: bool = False,
                            pipeline_run_id: str = "",
                            project_workspace: str = ""):

    import logging
    import os
    import pandas as pd
    from contextlib import nullcontext
    from pipelines.base.data_generation import generate_git_slug
    from utils.kubeflow_utils import setup_logging, read_from_input_artifact
    setup_logging()

    if project_workspace:
        os.environ["PROJECT_WORKSPACE"] = project_workspace
    if pipeline_run_id:
        pd.DataFrame().to_csv(eval_results.path, index=False)
        return

    git_repo = git_repo or os.getenv("GIT_REPO", "")
    git_branch = git_branch or os.getenv("GIT_BRANCH", "main")
    git_slug = generate_git_slug(git_repo, git_branch) if git_repo else None

    if not git_repo or multi_repo:
        logging.info("Skipping evaluation: git_repo not provided or multi_repo=True.")
        pd.DataFrame().to_csv(eval_results.path, index=False)
        return

    from pipelines.base.indexing import evaluate_graphrag_index

    duration_tracker = None
    try:
        from utils.duration_tracker import DurationTracker, find_all_telemetry_files
        duration_tracker = DurationTracker.get_instance(git_slug=git_slug, git_repo=git_repo)
    except Exception as error:
        logging.debug(f"DurationTracker initialization skipped in graphrag_evaluation_op: {error}")

    token_tracker = None
    try:
        from utils.token_tracker import TokenCostTracker
        token_tracker = TokenCostTracker.reset_instance()
        token_tracker.git_slug = git_slug
        token_tracker.git_repo = git_repo
    except Exception as error:
        logging.debug(f"TokenCostTracker initialization skipped in graphrag_evaluation_op: {error}")

    with read_from_input_artifact(graphrag_dir) as tmp_graphrag:
        if duration_tracker:
            try:
                candidate_dirs = [tmp_graphrag, os.path.join(tmp_graphrag, "output"), os.path.join(tmp_graphrag, "input")]
                for duration_file in find_all_telemetry_files(candidate_dirs, "durations.json"):
                    duration_tracker.load_and_merge(duration_file, current_stage="Evaluation")
            except Exception as error:
                logging.debug(f"Failed to load prior durations in graphrag_evaluation_op: {error}")
            try:
                duration_tracker.download_from_mlflow(git_slug=git_slug, multi_repo=multi_repo, current_stage="Evaluation")
            except Exception as error:
                logging.debug(f"Failed to download durations from MLflow in evaluation: {error}")

            try:
                duration_tracker.record_pod_creation_overhead(stage="Evaluation")
            except Exception as error:
                logging.debug(f"Failed to record pod creation overhead in evaluation: {error}")

        evaluation_duration_context = (
            duration_tracker.measure(stage="Evaluation", step="GraphRAG Evaluation")
            if duration_tracker
            else nullcontext()
        )
        with evaluation_duration_context:
            results = evaluate_graphrag_index(
                graphrag_source_path=tmp_graphrag,
                git_repo=git_repo,
                git_branch=git_branch,
                multi_repo=multi_repo,
            )

    evaluation_dataframe = results if isinstance(results, pd.DataFrame) else pd.DataFrame(results or [])
    evaluation_dataframe.to_csv(eval_results.path, index=False)

    if duration_tracker:
        output_directories = [os.path.dirname(eval_results.path)]
        if not os.path.splitext(eval_results.path)[1]:
            output_directories.append(eval_results.path)
        for output_directory in output_directories:
            try:
                os.makedirs(output_directory, exist_ok=True)
                duration_tracker.save_to_file(os.path.join(output_directory, "durations.json"))
            except Exception as error:
                logging.debug(f"Failed to persist durations.json to {output_directory}: {error}")

        try:
            duration_tracker.upload_to_mlflow(git_slug=git_slug, stage="Evaluation", multi_repo=multi_repo)
        except Exception as error:
            logging.debug(f"Failed to upload durations to MLflow in evaluation: {error}")

        try:
            duration_summary = duration_tracker.format_summary()
            logging.info("\n" + duration_summary)
        except Exception as error:
            logging.debug(f"Failed to print duration summary in evaluation pod: {error}")

    if token_tracker:
        output_directories = [os.path.dirname(eval_results.path)]
        if not os.path.splitext(eval_results.path)[1]:
            output_directories.append(eval_results.path)
        for output_directory in output_directories:
            try:
                os.makedirs(output_directory, exist_ok=True)
                token_tracker.save_to_file(os.path.join(output_directory, "tokens.json"))
            except Exception as error:
                logging.debug(f"Failed to persist tokens.json to {output_directory}: {error}")


@inject_secret_as_env(secret_name="code-understanding-env")
@inject_secret_as_env(secret_name="git-credentials")
@dsl.component(base_image=INDEXING_BASE_IMAGE, install_kfp_package=False)
def run_indexing_multi_repo_op(parent_target_path: str,
                                graphrag_dir: Output[Dataset],
                                eval_results: Output[Dataset],
                                pipeline_run_id: str = "",
                                project_slug: str = "",
                                project_workspace: str = "",
                                scan_mode: str = "",
                                git_repo: str = "",
                                git_branch: str = "", runnable_repos: str = "[]",
                                graphrag_concurrent_requests: int = 0):
    """Runs GraphRAG indexing and evaluation across the combined multi-repo codebase."""

    import logging
    import os
    import json
    import pandas as pd
    from pipelines.base.indexing import IndexingPipeline
    from utils.kubeflow_utils import setup_logging, write_to_output_artifact
    setup_logging()

    if project_workspace:
        os.environ["PROJECT_WORKSPACE"] = project_workspace
    if graphrag_concurrent_requests and int(graphrag_concurrent_requests) > 0:
        os.environ["GRAPHRAG_CONCURRENT_REQUESTS"] = str(int(graphrag_concurrent_requests))
    if pipeline_run_id:
        with write_to_output_artifact(graphrag_dir):
            pass
        pd.DataFrame().to_csv(eval_results.path, index=False)
        return

    with write_to_output_artifact(graphrag_dir) as tmp_graphrag:
        try:
            IndexingPipeline().run_multi_repo(
                parent_target_path,
                graphrag_source_path=tmp_graphrag,
                pipeline_run_id=pipeline_run_id,
                project_slug=project_slug,
                scan_mode=scan_mode,
                git_repo=git_repo,
                git_branch=git_branch,
                git_repos=json.loads(runnable_repos or "[]") or None,
            )
        finally:
            for save_dir in [tmp_graphrag, os.path.join(tmp_graphrag, "output")]:
                try:
                    os.makedirs(save_dir, exist_ok=True)
                    from utils.duration_tracker import DurationTracker
                    dur_tr = DurationTracker.get_instance()
                    dur_tr.save_to_file(os.path.join(save_dir, "durations.json"))
                except Exception as e:
                    logging.debug(f"Failed to persist durations.json in run_indexing_multi_repo_op: {e}")

                try:
                    from utils.token_tracker import TokenCostTracker
                    tok_tr = TokenCostTracker.get_instance()
                    tok_tr.save_to_file(os.path.join(save_dir, "tokens.json"))
                except Exception as e:
                    logging.debug(f"Failed to persist tokens.json in run_indexing_multi_repo_op: {e}")

                try:
                    from utils.code_metrics_tracker import CodeMetricsTracker
                    code_tr = CodeMetricsTracker.get_instance()
                    code_tr.save_to_file(os.path.join(save_dir, "project_metrics.json"))
                except Exception as e:
                    logging.debug(f"Failed to persist project_metrics.json in run_indexing_multi_repo_op: {e}")

    pd.DataFrame().to_csv(eval_results.path, index=False)


##############################################################################
# Pipeline
##############################################################################

@dsl.pipeline(name="graphrag-indexing-pipeline")
def _run_pipeline(
    codebase_dir: Input[Dataset],
    git_repo: str = os.getenv("GIT_REPO", ""),
    git_branch: str = os.getenv("GIT_BRANCH", "main"),
    multi_repo: bool = False,
    pipeline_run_id: str = "",
    project_slug: str = "",
    project_workspace: str = "",
    scan_mode: str = "",
    graphrag_concurrent_requests: int = 0,
) -> Dataset:

    task = graphrag_indexing_op(
        codebase_dir=codebase_dir,
        git_repo=git_repo,
        git_branch=git_branch,
        multi_repo=multi_repo,
        pipeline_run_id=pipeline_run_id,
        project_slug=project_slug,
        project_workspace=project_workspace,
        scan_mode=scan_mode,
        graphrag_concurrent_requests=graphrag_concurrent_requests,
    )

    graphrag_evaluation_op(
        graphrag_dir=task.outputs["graphrag_dir"],
        git_repo=git_repo,
        git_branch=git_branch,
        multi_repo=multi_repo,
        pipeline_run_id=pipeline_run_id,
        project_workspace=project_workspace,
    )

    return task.outputs["graphrag_dir"]


##############################################################################
# Pipeline stage
##############################################################################

class IndexingPipeline:
    run = staticmethod(_run_pipeline)
    run_multi_repo = staticmethod(run_indexing_multi_repo_op)
