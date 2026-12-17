"""KFP pipeline definitions spanning all three pipeline stages, plus the compile entry point.

Run directly to compile all pipelines to YAML:

    PIPELINE_COMPILE_ONLY=1 \
    KFP_PIPELINE_OUTPUT_DIR=compiled_pipelines \
    PYTHONPATH=<code_understanding_dir> \
    python3 pipelines/orchestrator.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from kfp import dsl
from utils.kubeflow_utils import compile_all_and_exit, setup_logging
from utils.pipeline_utils import uses_kfp
from utils.repo_catalog import SCAN_MODE

setup_logging()

if uses_kfp():
    from pipelines.kubeflow.data_generation import DataGenerationPipeline
    from pipelines.kubeflow.indexing import IndexingPipeline
    from pipelines.kubeflow.analysis import AnalysisPipeline
    from pipelines.kubeflow.single_repo_with_context import validate_focal_repo_op
else:
    from pipelines.base.data_generation import DataGenerationPipeline
    from pipelines.base.indexing import IndexingPipeline
    from pipelines.base.analysis import AnalysisPipeline

##############################################################################
# Pipeline definitions
##############################################################################

def _apply_local_benchmark_env(
    run_llm_benchmark: str = "",
    guidellm_concurrency_levels: str = "",
    guidellm_max_seconds: int = 0,
    guidellm_max_requests: int = 0,
    guidellm_prompt_tokens: int = 0,
    guidellm_output_tokens: int = 0,
    sdg_llm_max_concurrency: int = 0,
    graphrag_concurrent_requests: int = 0,
):
    if run_llm_benchmark and str(run_llm_benchmark).strip():
        os.environ["RUN_LLM_BENCHMARK"] = str(run_llm_benchmark).strip().lower()
    if guidellm_concurrency_levels and str(guidellm_concurrency_levels).strip():
        os.environ["GUIDELLM_CONCURRENCY_LEVELS"] = str(guidellm_concurrency_levels).strip()
    if guidellm_max_seconds and int(guidellm_max_seconds) > 0:
        os.environ["GUIDELLM_MAX_SECONDS"] = str(int(guidellm_max_seconds))
    if guidellm_max_requests and int(guidellm_max_requests) > 0:
        os.environ["GUIDELLM_MAX_REQUESTS"] = str(int(guidellm_max_requests))
    if guidellm_prompt_tokens and int(guidellm_prompt_tokens) > 0:
        os.environ["GUIDELLM_PROMPT_TOKENS"] = str(int(guidellm_prompt_tokens))
    if guidellm_output_tokens and int(guidellm_output_tokens) > 0:
        os.environ["GUIDELLM_OUTPUT_TOKENS"] = str(int(guidellm_output_tokens))
    if sdg_llm_max_concurrency and int(sdg_llm_max_concurrency) > 0:
        os.environ["SDG_LLM_MAX_CONCURRENCY"] = str(int(sdg_llm_max_concurrency))
    if graphrag_concurrent_requests and int(graphrag_concurrent_requests) > 0:
        os.environ["GRAPHRAG_CONCURRENT_REQUESTS"] = str(int(graphrag_concurrent_requests))


@dsl.pipeline(name="single-repo-pipeline")
def single_repo_pipeline(
    git_repo: str = os.getenv("GIT_REPO", ""),
    git_branch: str = os.getenv("GIT_BRANCH", "main"),
    git_username: str = "",
    git_token: str = "",
    parent_source_path: str = os.getenv("PARENT_SOURCE_PATH", "source"),
    parent_target_path: str = os.getenv("PARENT_TARGET_PATH", "target"),
    multi_repo: bool = False,
    pipeline_run_id: str = "",
    project_workspace: str = "",
    run_llm_benchmark: str = "",
    guidellm_concurrency_levels: str = "",
    guidellm_max_seconds: int = 0,
    guidellm_max_requests: int = 0,
    guidellm_prompt_tokens: int = 0,
    guidellm_output_tokens: int = 0,
    sdg_llm_max_concurrency: int = 0,
    graphrag_concurrent_requests: int = 0,
):
    if uses_kfp():
        data_generation_task = DataGenerationPipeline.run(
            git_repo=git_repo,
            git_branch=git_branch,
            git_username=git_username,
            git_token=git_token,
            multi_repo=multi_repo,
            pipeline_run_id=pipeline_run_id,
            project_workspace=project_workspace,
            run_llm_benchmark=run_llm_benchmark,
            guidellm_concurrency_levels=guidellm_concurrency_levels,
            guidellm_max_seconds=guidellm_max_seconds,
            guidellm_max_requests=guidellm_max_requests,
            guidellm_prompt_tokens=guidellm_prompt_tokens,
            guidellm_output_tokens=guidellm_output_tokens,
            sdg_llm_max_concurrency=sdg_llm_max_concurrency,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        )
        indexing_task = IndexingPipeline.run(
            codebase_dir=data_generation_task.output,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=multi_repo,
            pipeline_run_id=pipeline_run_id,
            project_workspace=project_workspace,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        )
        AnalysisPipeline.run(
            graphrag_dir=indexing_task.output,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=multi_repo,
            pipeline_run_id=pipeline_run_id,
            project_workspace=project_workspace,
        ).after(indexing_task)
    else:
        from pipelines.base.data_generation import generate_git_slug

        if project_workspace:
            os.environ["PROJECT_WORKSPACE"] = project_workspace
        _apply_local_benchmark_env(
            run_llm_benchmark=run_llm_benchmark,
            guidellm_concurrency_levels=guidellm_concurrency_levels,
            guidellm_max_seconds=guidellm_max_seconds,
            guidellm_max_requests=guidellm_max_requests,
            guidellm_prompt_tokens=guidellm_prompt_tokens,
            guidellm_output_tokens=guidellm_output_tokens,
            sdg_llm_max_concurrency=sdg_llm_max_concurrency,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        )

        git_slug = generate_git_slug(git_repo, git_branch)
        source_path = f"{parent_source_path}/{git_slug}"
        target_path = f"{parent_target_path}/{git_slug}"
        graphrag_source_path = os.path.join(
            os.getenv("KFP_DATA_INDEXING_OUTPUT_PATH", "graph_rag_app/source"), git_slug
        )

        if not pipeline_run_id:
            DataGenerationPipeline().run(
                git_repo=git_repo,
                git_branch=git_branch,
                source_path=source_path,
                target_path=target_path,
                multi_repo=multi_repo,
                git_username=git_username,
                git_token=git_token,
            )
            IndexingPipeline().run(
                codebase_path=target_path,
                graphrag_source_path=graphrag_source_path,
                git_repo=git_repo,
                git_branch=git_branch,
                multi_repo=multi_repo,
            )
        AnalysisPipeline().run(
            graphrag_source_path=graphrag_source_path,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=multi_repo,
            pipeline_run_id=pipeline_run_id,
        )


@dsl.pipeline(name="multi-repo-pipeline")
def multi_repo_pipeline(
    parent_source_path: str = os.getenv("PARENT_SOURCE_PATH", "source"),
    parent_target_path: str = os.getenv("PARENT_TARGET_PATH", "target"),
    pipeline_run_id: str = "",
    runnable_repos: str = "[]",
    project_slug: str = "",
    project_workspace: str = "",
    run_llm_benchmark: str = "",
    guidellm_concurrency_levels: str = "",
    guidellm_max_seconds: int = 0,
    guidellm_max_requests: int = 0,
    guidellm_prompt_tokens: int = 0,
    guidellm_output_tokens: int = 0,
    sdg_llm_max_concurrency: int = 0,
    graphrag_concurrent_requests: int = 0,
):
    if uses_kfp():
        data_generation_task = DataGenerationPipeline.run_multi_repo(
            pipeline_run_id=pipeline_run_id,
            runnable_repos=runnable_repos,
            project_workspace=project_workspace,
            run_llm_benchmark=run_llm_benchmark,
            guidellm_concurrency_levels=guidellm_concurrency_levels,
            guidellm_max_seconds=guidellm_max_seconds,
            guidellm_max_requests=guidellm_max_requests,
            guidellm_prompt_tokens=guidellm_prompt_tokens,
            guidellm_output_tokens=guidellm_output_tokens,
            sdg_llm_max_concurrency=sdg_llm_max_concurrency,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        )
        indexing_task = IndexingPipeline.run_multi_repo(
            parent_target_path=parent_target_path,
            pipeline_run_id=pipeline_run_id,
            project_slug=project_slug,
            project_workspace=project_workspace,
            runnable_repos=runnable_repos,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        ).after(data_generation_task)
        AnalysisPipeline.run_multi_repo(
            graphrag_dir=indexing_task.outputs["graphrag_dir"],
            pipeline_run_id=pipeline_run_id,
            project_slug=project_slug,
            project_workspace=project_workspace,
            runnable_repos=runnable_repos,
        )
    else:
        if project_workspace:
            os.environ["PROJECT_WORKSPACE"] = project_workspace
        _apply_local_benchmark_env(
            run_llm_benchmark=run_llm_benchmark,
            guidellm_concurrency_levels=guidellm_concurrency_levels,
            guidellm_max_seconds=guidellm_max_seconds,
            guidellm_max_requests=guidellm_max_requests,
            guidellm_prompt_tokens=guidellm_prompt_tokens,
            guidellm_output_tokens=guidellm_output_tokens,
            sdg_llm_max_concurrency=sdg_llm_max_concurrency,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        )

        git_repos = None
        if not pipeline_run_id:
            git_repos = DataGenerationPipeline.get_repo_list(runnable_repos)
            DataGenerationPipeline().run_multi_repo(git_repos)
            IndexingPipeline().run_multi_repo(
                parent_target_path=parent_target_path,
                project_slug=project_slug,
                git_repos=git_repos,
            )
        AnalysisPipeline().run_multi_repo(
            pipeline_run_id=pipeline_run_id,
            project_slug=project_slug,
            git_repos=git_repos,
        )


@dsl.pipeline(name="single-repo-with-context-pipeline")
def single_repo_with_context_pipeline(
    git_repo: str = os.getenv("GIT_REPO", ""),
    git_branch: str = os.getenv("GIT_BRANCH", "main"),
    parent_source_path: str = os.getenv("PARENT_SOURCE_PATH", "source"),
    parent_target_path: str = os.getenv("PARENT_TARGET_PATH", "target"),
    runnable_repos: str = "[]",
    project_slug: str = "",
    project_workspace: str = "",
    run_llm_benchmark: str = "",
    guidellm_concurrency_levels: str = "",
    guidellm_max_seconds: int = 0,
    guidellm_max_requests: int = 0,
    guidellm_prompt_tokens: int = 0,
    guidellm_output_tokens: int = 0,
    sdg_llm_max_concurrency: int = 0,
    graphrag_concurrent_requests: int = 0,
):
    if uses_kfp():
        check = validate_focal_repo_op(
            git_repo=git_repo,
            git_branch=git_branch,
            runnable_repos=runnable_repos,
            project_workspace=project_workspace,
        )
        dg = DataGenerationPipeline.run_multi_repo(
            runnable_repos=runnable_repos,
            project_workspace=project_workspace,
            run_llm_benchmark=run_llm_benchmark,
            guidellm_concurrency_levels=guidellm_concurrency_levels,
            guidellm_max_seconds=guidellm_max_seconds,
            guidellm_max_requests=guidellm_max_requests,
            guidellm_prompt_tokens=guidellm_prompt_tokens,
            guidellm_output_tokens=guidellm_output_tokens,
            sdg_llm_max_concurrency=sdg_llm_max_concurrency,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        ).after(check)
        # One index of every listed repository, the focal imports of sibling code annotated;
        # the overview report and the focal report both read it.
        idx = IndexingPipeline.run_multi_repo(
            parent_target_path=parent_target_path,
            project_slug=project_slug,
            project_workspace=project_workspace,
            scan_mode=SCAN_MODE,
            git_repo=git_repo,
            git_branch=git_branch,
            runnable_repos=runnable_repos,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        ).after(dg)
        AnalysisPipeline.run_multi_repo(
            graphrag_dir=idx.outputs["graphrag_dir"],
            project_slug=project_slug,
            project_workspace=project_workspace,
            runnable_repos=runnable_repos,
        )
        AnalysisPipeline.run(
            graphrag_dir=idx.outputs["graphrag_dir"],
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=False,
            scan_mode=SCAN_MODE,
            project_workspace=project_workspace,
            runnable_repos=runnable_repos,
        )
    else:
        if project_workspace:
            os.environ["PROJECT_WORKSPACE"] = project_workspace
        _apply_local_benchmark_env(
            run_llm_benchmark=run_llm_benchmark,
            guidellm_concurrency_levels=guidellm_concurrency_levels,
            guidellm_max_seconds=guidellm_max_seconds,
            guidellm_max_requests=guidellm_max_requests,
            guidellm_prompt_tokens=guidellm_prompt_tokens,
            guidellm_output_tokens=guidellm_output_tokens,
            sdg_llm_max_concurrency=sdg_llm_max_concurrency,
            graphrag_concurrent_requests=graphrag_concurrent_requests,
        )

        from utils.code_metrics_tracker import CodeMetricsTracker
        from utils.duration_tracker import DurationTracker
        from utils.repo_catalog import require_focal_in_list
        from utils.token_tracker import TokenCostTracker

        parsed_runnable = json.loads(runnable_repos or "[]") if runnable_repos else []
        env_repos = os.getenv("GIT_REPO_LIST_CONTENTS")
        raw_repos = parsed_runnable or json.loads(env_repos or "[]")
        git_repos = [
            {**r, "git_branch": r.get("git_branch") or "main"}
            for r in raw_repos
            if isinstance(r, dict) and r.get("git_repo")
        ]
        focal_slug = require_focal_in_list(git_repo, git_branch, git_repos)

        DataGenerationPipeline().run_multi_repo(git_repos)
        # One index of every listed repository; the overview report and the focal report both read it.
        graphrag_source_path = IndexingPipeline().run_multi_repo(
            parent_target_path=parent_target_path,
            project_slug=project_slug,
            git_repos=git_repos,
            scan_mode=SCAN_MODE,
            git_repo=git_repo,
            git_branch=git_branch,
        )
        AnalysisPipeline().run_multi_repo(
            project_slug=project_slug,
            git_repos=git_repos,
        )

        CodeMetricsTracker.reset_instance(git_slug=focal_slug, git_repo=git_repo)
        DurationTracker.reset_instance()
        TokenCostTracker.reset_instance()
        AnalysisPipeline().run(
            graphrag_source_path=graphrag_source_path,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=False,
            scan_mode=SCAN_MODE,
            git_repos=git_repos,
        )


##############################################################################
# Compile entry point
##############################################################################

if __name__ == "__main__":
    compile_all_and_exit({
        "data_generation": DataGenerationPipeline.run,
        "single_repo":     single_repo_pipeline,
        "multi_repo":      multi_repo_pipeline,
        "single_repo_with_context": single_repo_with_context_pipeline,
        "indexing":        IndexingPipeline.run,
        "analysis":        AnalysisPipeline.run,
    })
