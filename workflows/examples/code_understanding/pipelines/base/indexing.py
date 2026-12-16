import logging
import os
import json
import sys
from contextlib import nullcontext
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))

from utils.kubeflow_utils import setup_logging
setup_logging()

from utils.otel_utils import enable_telemetry


@enable_telemetry
def generate_graphrag_index(codebase_path: str, graphrag_source_path: str,
                            git_repo: str = "", git_branch: str = "", multi_repo: bool = False,
                            pipeline_run_id: str = "", project_slug: str = "",
                            scan_mode: str = "", git_repos: list | None = None):
    """Generates a GraphRAG index from the provided codebase."""
    if pipeline_run_id:
        return

    import shutil, traceback, nest_asyncio
    from loaders.default_asset_loader import DefaultAssetLoader
    from pipelines.base.data_generation import generate_git_slug
    from utils.graphrag_utils import DependencyAnalyzer
    from pipelines.graphrag import run_graphrag
    from utils.pipeline_utils import sanitize_slug
    from utils.prompt_utils import resolve_repository_arguments
    from utils.repo_catalog import SCAN_MODE

    nest_asyncio.apply()

    git_branch = (git_branch or os.getenv("GIT_BRANCH", "")).strip() or "main"
    focal_slug = (
        generate_git_slug(git_repo, git_branch)
        if multi_repo and scan_mode == SCAN_MODE and git_repo else None
    )
    git_repo = "" if multi_repo else git_repo or os.getenv("GIT_REPO", "")
    git_repos = resolve_repository_arguments(
        git_repo=git_repo, git_branch=git_branch, git_repos=git_repos, use_run_repos=multi_repo)
    clean_project_slug = sanitize_slug(project_slug)
    git_slug = (
        clean_project_slug
        if (multi_repo and clean_project_slug)
        else (generate_git_slug(git_repo, git_branch) if git_repo else None)
    )
    scan_tags = {"scan_mode": scan_mode} if scan_mode else {}

    status = "fail"

    try:

        logging.info("Starting process...")

        os.makedirs(f"{graphrag_source_path}/input", exist_ok=True)

        os.makedirs(f"{graphrag_source_path}/output", exist_ok=True)

        from utils.duration_tracker import find_all_telemetry_files

        candidate_dirs = [
            codebase_path,
            os.path.join(codebase_path, "input"),
            os.path.join(codebase_path, "output"),
            graphrag_source_path,
            os.path.join(graphrag_source_path, "input"),
            os.path.join(graphrag_source_path, "output"),
        ]
        if multi_repo:
            candidate_dirs.extend([
                os.path.dirname(codebase_path),
                os.path.dirname(graphrag_source_path),
                os.getenv("PARENT_TARGET_PATH", "target"),
                os.getenv("PARENT_SOURCE_PATH", "source"),
            ])
        if git_slug:
            candidate_dirs.extend([
                os.path.join(os.getenv("PARENT_TARGET_PATH", "target"), git_slug),
                os.path.join(os.getenv("PARENT_SOURCE_PATH", "source"), git_slug),
                os.path.join(os.path.dirname(codebase_path), git_slug),
            ])

        dur_tracker = None
        try:
            from utils.duration_tracker import DurationTracker, extract_benchmark_duration
            dur_tracker = DurationTracker.get_instance()
            for dur_file in find_all_telemetry_files(candidate_dirs, "durations.json"):
                dur_tracker.load_and_merge(dur_file, current_stage="Indexing")
                if not multi_repo and not git_slug and dur_tracker.git_slug:
                    git_slug = dur_tracker.git_slug
                if not multi_repo and not git_repo and dur_tracker.git_repo:
                    git_repo = dur_tracker.git_repo
            try:
                dur_tracker.download_from_mlflow(git_slug=git_slug, multi_repo=multi_repo, current_stage="Indexing")
            except Exception as e:
                logging.debug(f"Failed to download durations from MLflow in indexing: {e}")
            extract_benchmark_duration(candidate_dirs, dur_tracker)
            try:
                dur_tracker.record_pod_creation_overhead(stage="Indexing")
            except Exception as e:
                logging.debug(f"Failed to record pod creation overhead in indexing: {e}")
        except Exception as e:
            logging.debug(f"DurationTracker handling in indexing: {e}")

        token_tracker = None
        try:
            from utils.token_tracker import TokenCostTracker, extract_benchmark_tokens
            token_tracker = TokenCostTracker.get_instance()
            token_tracker.enable_litellm_callbacks(category="GraphRAG Indexing")
            token_tracker.enable_openai_tracking(category="GraphRAG Indexing")
            for tokens_file in find_all_telemetry_files(candidate_dirs, "tokens.json"):
                token_tracker.load_and_merge(tokens_file, current_stage="Indexing")
                if not multi_repo and not git_slug and token_tracker.git_slug:
                    git_slug = token_tracker.git_slug
                if not multi_repo and not git_repo and token_tracker.git_repo:
                    git_repo = token_tracker.git_repo
            try:
                token_tracker.download_from_mlflow(git_slug=git_slug, multi_repo=multi_repo, current_stage="Indexing", only_current_run=False)
            except Exception as e:
                logging.debug(f"Failed to download tokens from MLflow in indexing: {e}")
            extract_benchmark_tokens(candidate_dirs, token_tracker)
        except Exception as e:
            logging.debug(f"TokenCostTracker handling in indexing: {e}")

        code_tracker = None
        try:
            from utils.code_metrics_tracker import CodeMetricsTracker, extract_data_generation_code_metrics
            code_tracker = CodeMetricsTracker.get_instance(git_slug=git_slug, git_repo=git_repo)
            extract_data_generation_code_metrics(candidate_dirs, code_tracker)
            if not multi_repo:
                git_slug = git_slug or code_tracker.git_slug
                git_repo = git_repo or code_tracker.git_repo
            code_tracker.download_from_mlflow(git_slug=git_slug, multi_repo=multi_repo, current_stage="Indexing")
        except Exception as e:
            logging.debug("Code metrics handling in indexing: %s", e)

        # Immediately preserve prior durations.json, benchmark_results.json, tokens.json, and project_metrics.json in graphrag_source_path
        for bench_file in find_all_telemetry_files(candidate_dirs, "benchmark_results.json"):
            for d in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                try:
                    dst = os.path.join(d, "benchmark_results.json")
                    if os.path.abspath(bench_file) != os.path.abspath(dst):
                        shutil.copy2(bench_file, dst)
                except Exception:
                    pass
            break
        if dur_tracker:
            for d in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                try:
                    dur_tracker.save_to_file(os.path.join(d, "durations.json"))
                except Exception:
                    pass
        if token_tracker:
            for d in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                try:
                    token_tracker.save_to_file(os.path.join(d, "tokens.json"))
                except Exception:
                    pass
        if code_tracker and code_tracker.total_repo_files > 0:
            for d in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                try:
                    code_tracker.save_to_file(os.path.join(d, "project_metrics.json"))
                except Exception:
                    pass

        try:
            try:
                from utils.llm_benchmark import apply_best_concurrency, load_benchmark_result
                for bench_file in find_all_telemetry_files(candidate_dirs, "benchmark_results.json"):
                    bench_data = load_benchmark_result(bench_file)
                    if bench_data and bench_data.get("best_concurrency"):
                        apply_best_concurrency(int(bench_data["best_concurrency"]))
                        break
            except Exception as e:
                logging.debug(f"Benchmark concurrency loading in indexing: {e}")

            cm_settings = dur_tracker.measure(stage="Indexing", step="Prepare Settings & Config") if dur_tracker else nullcontext()
            with cm_settings:
                DependencyAnalyzer.prepare_settings(template_dir="templates", output_dir="templates")
                from utils.prompt_utils import prepare_indexing_config
                logging.info("Preparing GraphRAG config files...")
                prepare_indexing_config(graphrag_source_path,
                                        git_slug=git_slug or "",
                                        git_repo=git_repo or "",
                                        multi_repo=multi_repo,
                                        git_repos=git_repos,
                                        **({"scan_mode": scan_mode} if scan_mode else {}))
            cm_copy = dur_tracker.measure(stage="Indexing", step="Copy Source to Input") if dur_tracker else nullcontext()
            with cm_copy:
                logging.info("Copying source code to GraphRAG directory...")
                shutil.copytree(codebase_path, f"{graphrag_source_path}/input", dirs_exist_ok=True)
                excluded_files = {
                    f"{base_t}{suffix}"
                    for base_t in ["durations", "tokens", "project_metrics", "benchmark_results"]
                    for suffix in [".json", ".txt", "_metadata.txt"]
                }
                excluded_files.add("repo_catalog.json")
                # Multi-repo artifacts and reused inputs can contain nested telemetry.
                # Let removal failures stop indexing rather than ingesting those files.
                for root, _, files in os.walk(f"{graphrag_source_path}/input"):
                    for fname in files:
                        if fname in excluded_files:
                            os.remove(os.path.join(root, fname))
                # The provenance sidecars rode along with the code metadata.
                # Lift them out of the corpus and merge them at the project
                # root, where the in-pipeline stitch stage reads them.
                try:
                    from provenance.pipeline import consolidate as consolidate_provenance
                    consolidate_provenance(f"{graphrag_source_path}/input",
                                           graphrag_source_path,
                                           multi_repo=multi_repo)
                except Exception as e:
                    logging.warning(f"Provenance facts not consolidated: {e}")
                txt_files = [f for _, _, files in os.walk(f"{graphrag_source_path}/input") for f in files if f.endswith(".txt")]
                if not txt_files:
                    raise RuntimeError(
                        f"No .txt files found in codebase input directory ({graphrag_source_path}/input) "
                        f"for git_slug='{git_slug}'. Ensure data generation produced code files."
                    )
            cm_exec = (
                dur_tracker.measure(
                    stage="Indexing",
                    step="GraphRAG Indexing Execution",
                    metadata={"is_aggregate": True, "is_parent": True},
                )
                if dur_tracker
                else nullcontext()
            )
            with cm_exec:
                logging.info(f"Running index for git_slug={git_slug}, multi_repo={multi_repo}...")
                # Only single-repo-with-context passes a scan_mode; other runs skip this and never see the flag.
                per_repository_env = None
                if scan_mode:
                    from provenance.pipeline import PER_REPOSITORY_ENV
                    if scan_mode == SCAN_MODE:
                        per_repository_env = PER_REPOSITORY_ENV
                        os.environ[per_repository_env] = "1"
                try:
                    run_graphrag(graphrag_source_path)
                finally:
                    if per_repository_env:
                        os.environ.pop(per_repository_env, None)
        finally:
            # Extract indexing tokens from GraphRAG output files (stats.json, text_units.parquet)
            if token_tracker:
                try:
                    from utils.token_tracker import extract_graphrag_indexing_tokens
                    extract_graphrag_indexing_tokens(graphrag_source_path, token_tracker)
                except Exception as e:
                    logging.debug(f"Indexing token extraction: {e}")

            if token_tracker:
                for save_dir in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                    try:
                        token_tracker.save_to_file(os.path.join(save_dir, "tokens.json"))
                    except Exception:
                        pass
                try:
                    token_tracker.upload_to_mlflow(git_slug=git_slug, stage="Indexing", multi_repo=multi_repo)
                except Exception as e:
                    logging.debug(f"Failed to upload token metrics to MLflow: {e}")

            if dur_tracker:
                try:
                    from utils.duration_tracker import extract_graphrag_indexing_durations
                    extract_graphrag_indexing_durations(graphrag_source_path, dur_tracker)
                except Exception as e:
                    logging.debug(f"Failed to extract indexing durations: {e}")
                for save_dir in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                    try:
                        dur_tracker.save_to_file(os.path.join(save_dir, "durations.json"))
                    except Exception as e:
                        logging.debug(f"Failed to save durations to {save_dir}: {e}")
                try:
                    dur_tracker.upload_to_mlflow(git_slug=git_slug, stage="Indexing", multi_repo=multi_repo)
                except Exception as e:
                    logging.debug(f"Failed to upload duration metrics to MLflow: {e}")

            if dur_tracker:
                try:
                    summary = dur_tracker.format_summary()
                    logging.info("\n" + summary)
                except Exception as e:
                    logging.debug(f"Failed to log duration summary: {e}")

            if token_tracker:
                try:
                    summary = token_tracker.format_summary()
                    logging.info("\n" + summary)
                except Exception as e:
                    logging.debug(f"Failed to log token summary: {e}")

            if code_tracker and code_tracker.total_repo_files > 0:
                for save_dir in [graphrag_source_path, f"{graphrag_source_path}/output"]:
                    try:
                        code_tracker.save_to_file(os.path.join(save_dir, "project_metrics.json"))
                    except Exception as e:
                        logging.debug(f"Failed to save code metrics to {save_dir}: {e}")
                try:
                    code_tracker.log_to_mlflow()
                    code_tracker.upload_to_mlflow(git_slug=git_slug, stage="Indexing", multi_repo=multi_repo)
                except Exception as e:
                    logging.debug(f"Failed to upload code metrics to MLflow in indexing: {e}")
                try:
                    summary = code_tracker.format_summary()
                    logging.info("\n" + summary)
                except Exception as e:
                    logging.debug(f"Failed to log code metrics summary: {e}")

        artifact_path = DefaultAssetLoader.get_log_results_artifact_path(
            DefaultAssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS,
            git_slug=git_slug,
            multi_repo=multi_repo,
        )

        DefaultAssetLoader().log_results(f"{graphrag_source_path}/output",
                                         artifact_path=artifact_path,
                                         tags={"git_slug": str(git_slug or "multi-repo"),
                                               "category": "indexing",
                                               "multi_repo": str(multi_repo), **scan_tags})

        if focal_slug:
            loader = DefaultAssetLoader()
            focal_artifact_path = DefaultAssetLoader.get_log_results_artifact_path(
                DefaultAssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS,
                git_slug=focal_slug,
                multi_repo=False,
            )
            # Local logging leaves directories in place; queries read from the asset store.
            if os.getenv("ASSET_LOADER") != "mlflow":
                base_dir = getattr(loader._loader, "asset_base_uri", None)
                if isinstance(base_dir, (str, os.PathLike)):
                    for local_artifact_path in (artifact_path, focal_artifact_path):
                        local_path = os.path.join(base_dir, local_artifact_path)
                        if os.path.exists(local_path):
                            shutil.rmtree(local_path)
                        shutil.copytree(f"{graphrag_source_path}/output", local_path)
            loader.log_results(
                f"{graphrag_source_path}/output", artifact_path=focal_artifact_path,
                tags={"git_slug": focal_slug, "category": "indexing", "multi_repo": "False", **scan_tags},
            )

        status = "success"

    except Exception as e:

        logging.error(f"Error processing GraphRAG DB: {e}")

        logging.error(traceback.format_exc())

        raise e

    finally:

        result = {"codebase_path": codebase_path, "graphrag_source_path": graphrag_source_path,
                  "status": status, "fail_message": "" if status == "success" else traceback.format_exc()}

        result_file = "indexing_result_multi_repo.json" if multi_repo else f"indexing_result_{git_slug}.json"

        DefaultAssetLoader().log_results(

            result_file,

            artifact_path=DefaultAssetLoader.get_log_results_artifact_path(

                DefaultAssetLoader.RESULTS_PATH_PREFIX_PIPELINES,

                git_slug=git_slug,

                multi_repo=multi_repo,

            ),

            content=json.dumps(result),

            tags={"git_slug": git_slug, "category": "indexing", "multi_repo": multi_repo, **scan_tags},

        )


@enable_telemetry
def evaluate_graphrag_index(graphrag_source_path: str, git_repo: str, git_branch: str,
                            multi_repo: bool = False, pipeline_run_id: str = ""):
    """Evaluates a GraphRAG index using DefaultCustomEvaluator.evaluate_with_dataset."""
    if pipeline_run_id:
        return None
    import os
    from pipelines.base.data_generation import generate_git_slug
    from eval.default_custom_evaluator import DefaultCustomEvaluator

    logging.info("Starting GraphRAG index evaluation...")

    git_repo = git_repo or os.getenv("GIT_REPO", "")
    git_branch = git_branch or os.getenv("GIT_BRANCH", "main")
    git_slug = generate_git_slug(git_repo, git_branch) if git_repo else None

    duration_tracker = None
    token_tracker = None
    candidate_dirs = [
        graphrag_source_path,
        os.path.join(graphrag_source_path, "output"),
        os.path.join(graphrag_source_path, "input"),
    ]
    try:
        from utils.duration_tracker import DurationTracker, find_all_telemetry_files
        duration_tracker = DurationTracker.get_instance(git_slug=git_slug, git_repo=git_repo)

        for duration_file in find_all_telemetry_files(candidate_dirs, "durations.json"):
            duration_tracker.load_and_merge(duration_file, current_stage="Evaluation")
            if not git_slug and duration_tracker.git_slug:
                git_slug = duration_tracker.git_slug
            if not git_repo and duration_tracker.git_repo:
                git_repo = duration_tracker.git_repo
        try:
            duration_tracker.download_from_mlflow(git_slug=git_slug, multi_repo=multi_repo, current_stage="Evaluation")
        except Exception as error:
            logging.debug(f"Failed to download durations from MLflow in evaluation: {error}")
        try:
            duration_tracker.record_pod_creation_overhead(stage="Evaluation")
        except Exception as error:
            logging.debug(f"Failed to record pod creation overhead in evaluation: {error}")
    except Exception as error:
        logging.debug(f"DurationTracker handling in evaluate_graphrag_index: {error}")

    try:
        from utils.token_tracker import TokenCostTracker
        from utils.duration_tracker import find_all_telemetry_files
        token_tracker = TokenCostTracker.get_instance()
        if git_slug and not token_tracker.git_slug:
            token_tracker.git_slug = git_slug
        if git_repo and not token_tracker.git_repo:
            token_tracker.git_repo = git_repo
        for tokens_file in find_all_telemetry_files(candidate_dirs, "tokens.json"):
            token_tracker.load_and_merge(tokens_file, current_stage="Evaluation")
            if not git_slug and token_tracker.git_slug:
                git_slug = token_tracker.git_slug
            if not git_repo and token_tracker.git_repo:
                git_repo = token_tracker.git_repo
        try:
            token_tracker.download_from_mlflow(
                git_slug=git_slug,
                multi_repo=multi_repo,
                current_stage="Evaluation",
                only_current_run=False,
            )
        except Exception as error:
            logging.debug(f"Failed to download tokens from MLflow in evaluation: {error}")
    except Exception as error:
        logging.debug(f"TokenCostTracker handling in evaluate_graphrag_index: {error}")

    try:
        already_measuring = False
        if duration_tracker and hasattr(duration_tracker, "_active_measurements"):
            already_measuring = any(
                measurement.get("step") == "GraphRAG Evaluation"
                for measurement in duration_tracker._active_measurements
            )

        evaluation_duration_context = (
            nullcontext()
            if (not duration_tracker or already_measuring)
            else duration_tracker.measure(stage="Evaluation", step="GraphRAG Evaluation")
        )
        with evaluation_duration_context:
            results = DefaultCustomEvaluator().evaluate_with_dataset(graphrag_source_path,
                                                                     git_repo, git_branch,
                                                                     multi_repo=multi_repo)

        logging.info("GraphRAG index evaluation complete.")

        if duration_tracker:
            for output_directory in [graphrag_source_path, os.path.join(graphrag_source_path, "output")]:
                try:
                    duration_tracker.save_to_file(os.path.join(output_directory, "durations.json"))
                except Exception as error:
                    logging.debug(f"Failed to save durations to {output_directory}: {error}")
            try:
                duration_tracker.upload_to_mlflow(git_slug=git_slug, stage="Evaluation", multi_repo=multi_repo)
            except Exception as error:
                logging.debug(f"Failed to upload evaluation durations to MLflow: {error}")
            try:
                duration_summary = duration_tracker.format_summary()
                logging.info("\n" + duration_summary)
            except Exception as error:
                logging.debug(f"Failed to log duration summary in evaluation: {error}")

        if token_tracker:
            for output_directory in [graphrag_source_path, os.path.join(graphrag_source_path, "output")]:
                try:
                    token_tracker.save_to_file(os.path.join(output_directory, "tokens.json"))
                except Exception as error:
                    logging.debug(f"Failed to save evaluation tokens to {output_directory}: {error}")
            try:
                token_tracker.upload_to_mlflow(git_slug=git_slug, stage="Evaluation", multi_repo=multi_repo)
            except Exception as error:
                logging.debug(f"Failed to upload evaluation tokens to MLflow: {error}")
            try:
                token_summary = token_tracker.format_summary()
                logging.info("\n" + token_summary)
            except Exception as error:
                logging.debug(f"Failed to log token summary in evaluation: {error}")

        return results

    except Exception as e:

        logging.warning(f"GraphRAG index evaluation failed: {e}")


##############################################################################
# Pipeline stage
##############################################################################

class IndexingPipeline:

    @enable_telemetry
    def run(self, codebase_path: str, graphrag_source_path: str, git_repo: str, git_branch: str,
            multi_repo: bool = False, project_slug: str = "", scan_mode: str = "",
            git_repos: list | None = None):
        """Generates a GraphRAG index and returns a status dict."""
        import traceback
        import os

        try:

            generate_graphrag_index(codebase_path=codebase_path,
                                    graphrag_source_path=graphrag_source_path,
                                    git_repo=git_repo, git_branch=git_branch,
                                    multi_repo=multi_repo,
                                    project_slug=project_slug, scan_mode=scan_mode, git_repos=git_repos)

            logging.info("GraphRAG index generation complete.")

        except Exception as e:

            logging.error(f"Error processing Sample Codebase Index: {e}")

            error_message = traceback.format_exc()

            logging.error(error_message)

            return {"codebase_path": codebase_path, "graphrag_source_path": graphrag_source_path,
                    "status": "fail", "fail_message": error_message}

        if multi_repo:

            logging.info("*** No-op: skipping evaluation for multi-repo index. ***")

        else:

            try:

                evaluate_graphrag_index(graphrag_source_path=graphrag_source_path,
                                        git_repo=git_repo, git_branch=git_branch,
                                        multi_repo=False)

            except Exception as e:

                logging.warning(f"GraphRAG index evaluation failed: {e}")

        return {"codebase_path": codebase_path, "graphrag_source_path": graphrag_source_path,
                "status": "success", "fail_message": ""}

    def run_multi_repo(
        self,
        parent_target_path: str,
        graphrag_source_path: str = None,
        pipeline_run_id: str = "",
        project_slug: str = "",
        git_repos: list | None = None,
        scan_mode: str = "",
        git_repo: str = "",
        git_branch: str = "",
    ):
        """Runs GraphRAG indexing and evaluation across the combined multi-repo codebase.

        In single-repo-with-context mode (``scan_mode``) the index is built from an annotated copy
        that also names the focal repository's imports of sibling code; the path is returned for
        the focal report.
        """
        if pipeline_run_id:
            return

        import os
        from loaders.default_asset_loader import DefaultAssetLoader
        from utils.loader_utils import download_code_metadata_directories
        from utils.pipeline_utils import generate_multi_repo_slug

        from utils.prompt_utils import resolve_repository_arguments
        git_repos = resolve_repository_arguments(git_repos=git_repos, use_run_repos=True)
        resolved_slug = generate_multi_repo_slug(git_repos, project_slug=project_slug)

        if graphrag_source_path is None:
            base_source = os.getenv("KFP_DATA_INDEXING_OUTPUT_PATH", "graph_rag_app/source")
            graphrag_source_path = (
                os.path.join(base_source, resolved_slug)
                if resolved_slug and resolved_slug != "multi-repo"
                else base_source
            )

        download_code_metadata_directories(git_repos, parent_target_path)

        codebase_path = parent_target_path
        if scan_mode:
            from utils.repo_catalog import SCAN_MODE, prepare_context_codebase

            if scan_mode == SCAN_MODE:
                git_branch = (git_branch or "").strip() or "main"
                # A sibling of parent_target_path, never inside it, so a plain multi-repo index cannot pick it up.
                codebase_path = f"{os.path.normpath(parent_target_path)}-{SCAN_MODE}"
                prepare_context_codebase(git_repo, git_branch, git_repos,
                                         parent_target_path, codebase_path)

        result = self.run(
            codebase_path=codebase_path,
            graphrag_source_path=graphrag_source_path,
            git_repo=git_repo,
            git_branch=git_branch,
            multi_repo=True,
            project_slug=resolved_slug,
            scan_mode=scan_mode,
            git_repos=git_repos,
        )

        if result.get("status") != "success":
            raise Exception(f"GraphRAG indexing failed: {result.get('fail_message', '')}")
        return graphrag_source_path


##############################################################################
# Module-level aliases for external callers (notebooks)
##############################################################################

def run_full_pipeline(*args, **kwargs):
    return IndexingPipeline().run(*args, **kwargs)

def run_full_pipeline_multi_repo(*args, **kwargs):
    return IndexingPipeline().run_multi_repo(*args, **kwargs)
