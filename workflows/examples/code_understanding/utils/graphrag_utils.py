import json
import os
import re
import ssl
import math
import time
from utils.request_timing import timed, timing_span

if (
    os.getenv("GRAPHRAG_LOCAL_QUERY_SKIP_TLS_VERIFY", "false").lower() in ("true", "1", "yes")
    or os.getenv("ENABLE_TLS_VERIFICATION", "true").strip().lower() in ("false", "0", "no")
):
    _orig_create_default_context = ssl.create_default_context

    def _unverified_context(*args, **kwargs):
        ctx = _orig_create_default_context(*args, **kwargs)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    ssl.create_default_context = _unverified_context

import graphrag.api as api
from graphrag.config.load_config import load_config
from pathlib import Path
import logging

logging.basicConfig(level=os.environ.get('LOGLEVEL', 'INFO').upper())
import pandas as pd


# Appended after the scope metadata in single-repo-with-context report prompts only.
CONTEXT_REPORT_RULES = """
Repository scope rules (single-repo-with-context):
- focal_repository_slug names the repository this report is about. Every other URL in indexed_repository_urls is a context repository: its source was scanned and indexed together with the focal repository, so its code is evidence for this report. Never describe a context repository as excluded, unscanned, or unavailable.
- Consider every context repository for its effect on the focal repository, whether or not the focal code imports it: message brokers, queues and payload formats; RPC or HTTP contracts and schemas; shared libraries and versions; databases; runtime, build, and deployment settings. For each context repository, state the effects on the focal repository that its own files support, citing the owning repository URL and file paths, and what they mean for the focal repository's migration; or state that the indexed evidence shows no effect on the focal repository.
- Ownership and coverage are separate facts. Preserve the owning repository URL/slug from source provenance and "provided by repository" import annotations for every component, finding, and migration action. Do not present context-repository code as part of the focal repository, and do not merge repositories into a "monorepo" because their entities appear in the same graph, community, or summary.
- Call a repository or path "excluded" or "not scanned" only when explicit scan metadata or scope instructions establish that fact at that scope. An ignored path does not exclude its whole repository. Repository headings in an ignored-locations inventory identify ownership; they are not exclusion entries.
- Source provenance and explicit scope metadata take precedence over earlier generated answers. Correct unsupported exclusion or ownership claims instead of repeating them in later findings, migration plans, or JSON.
"""


class DependencyAnalyzer:
    """Query GraphRAG for dependency analysis"""

    GIT_URL_REGEX = r'https?://(?:github|gitlab)\.com/[\w\-\.]+/[\w\-\.]+'

    def __init__(self, root_dir=".", git_slug: str = "", multi_repo: bool = False, token_tracker=None):

        self.root_dir = root_dir
        self.graphrag_dir = root_dir

        self.git_slug = git_slug

        self.multi_repo = multi_repo
        # Search may auto-detect graph identities; reports must retain the supplied arguments.
        self._requested_git_slug = git_slug
        self._requested_multi_repo = multi_repo

        from utils.token_tracker import TokenCostTracker
        self.token_tracker = token_tracker or TokenCostTracker.get_instance()

        self.SYSTEM_PROMPT_DATA_EXTRACTION = ""
        self.SYSTEM_PROMPT_APPLICATION_MIGRATION = ""
        self.SYSTEM_PROMPT_CHARACTERIZATION_TESTS = ""
        self.POST_AMBLE = ""
        self.APPLICATION_MIGRATION_CONTEXT = ""

        self._setup_configuration()

        self._setup_search()

        self._setup_prompts()

    def _setup_configuration(self):
        """Hook for instance configuration and test isolation."""
        pass

    def _setup_search(self):
        """Initialize GraphRAG search"""
        with timing_span("index.read.entities", "io"):
            entity_df = pd.read_parquet(f"{self.root_dir}/output/entities.parquet")

        with timing_span("index.read.relationships", "io"):
            relationship_df = pd.read_parquet(f"{self.root_dir}/output/relationships.parquet")

        with timing_span("index.read.text_units", "io"):
            text_unit_df = pd.read_parquet(f"{self.root_dir}/output/text_units.parquet")

        with timing_span("index.read.communities", "io"):
            communities_df = pd.read_parquet(f"{self.root_dir}/output/communities.parquet")

        with timing_span("index.read.community_reports", "io"):
            community_reports_df = pd.read_parquet(f"{self.root_dir}/output/community_reports.parquet")

        for int_col in ("degree", "frequency", "human_readable_id"):
            if int_col in entity_df.columns:
                entity_df[int_col] = entity_df[int_col].fillna(0).astype(int)

        if "combined_degree" in relationship_df.columns:
            if relationship_df["combined_degree"].isna().any() and {
                "title",
                "degree",
            }.issubset(entity_df.columns):
                deg_map = dict(
                    zip(
                        entity_df["title"].astype(str),
                        entity_df["degree"],
                        strict=False,
                    )
                )
                recomputed = (
                    relationship_df["source"].astype(str).map(deg_map).fillna(0)
                    + relationship_df["target"].astype(str).map(deg_map).fillna(0)
                )
                relationship_df["combined_degree"] = (
                    relationship_df["combined_degree"].fillna(recomputed).fillna(0)
                )
            relationship_df["combined_degree"] = (
                relationship_df["combined_degree"].fillna(0).astype(int)
            )
        if "human_readable_id" in relationship_df.columns:
            relationship_df["human_readable_id"] = (
                relationship_df["human_readable_id"].fillna(0).astype(int)
            )

        self.entity_df = entity_df

        self.relationship_df = relationship_df

        self.text_unit_df = text_unit_df

        self.communities_df = communities_df

        self.community_reports_df = community_reports_df

        self.community_level = (
            self._community_level_for_multi_repo()
            if self.multi_repo
            else int(community_reports_df["level"].max())
            if not community_reports_df.empty and "level" in community_reports_df.columns
            else 0
        )

        if not self.git_slug and not self.multi_repo:
            try:
                urls = self._extract_indexed_git_urls()
                if len(urls) == 1:
                    from pipelines.base.data_generation import generate_git_slug
                    first_url = next(iter(urls))
                    self.git_slug = generate_git_slug(first_url, os.getenv("GIT_BRANCH", "main"))
                elif len(urls) > 1:
                    self.multi_repo = True
            except Exception as e:
                logging.debug(f"Could not auto-detect git_slug from entity URLs: {e}")

    def _extract_indexed_git_urls(self) -> frozenset:
        """Return the set of unique git repository URLs found in REPOSITORY entity descriptions."""
        import re

        repo_mask = self.entity_df['type'].str.upper() == 'REPOSITORY'
        return frozenset(
            url.rstrip('.,;').lower()
            for desc in self.entity_df.loc[repo_mask, 'description'].dropna()
            for url in re.findall(self.GIT_URL_REGEX, str(desc), re.IGNORECASE)
        )

    def _community_level_for_multi_repo(self) -> int:
        """Return the minimum community level at which all git repository URLs
        found in REPOSITORY entity descriptions are cumulatively covered by
        community reports (levels 0..N)."""
        import re

        logging.info("[multi_repo] Computing minimum community level to cover all repository URLs...")

        all_git_urls = self._extract_indexed_git_urls()

        if not all_git_urls or self.community_reports_df.empty:
            return 0

        covered = set()
        for level, group in self.community_reports_df.sort_values('level').groupby('level'):
            content = group['full_content'].dropna().str.cat(sep=' ')
            covered |= {url.rstrip('.,;').lower() for url in re.findall(self.GIT_URL_REGEX,
                                                                        content, re.IGNORECASE)}
            if covered >= all_git_urls:
                logging.info(f"[multi_repo] community_level={level} covers all {len(all_git_urls)} repo URLs")
                return int(level)

        max_level = int(self.community_reports_df['level'].max())
        logging.warning(f"[multi_repo] Not all repo URLs covered; using max community_level={max_level}. "
                        f"Missing: {all_git_urls - covered}")
        return max_level

    def _setup_prompts(self):
        """Pre-load static prompt assets."""

        from loaders.default_asset_loader import DefaultAssetLoader

        loader = DefaultAssetLoader()

        def _load(path):

            try:

                prompt, _ = loader.download_prompt(path)

                return prompt

            except Exception as e:

                logging.warning(f"Could not preload prompt '{path}': {e}")

                return ""

        self.SYSTEM_PROMPT_DATA_EXTRACTION = _load(
            "analysis/system-prompt/data-extraction")

        self.SYSTEM_PROMPT_APPLICATION_MIGRATION = _load(
            "analysis/system-prompt/application-migration")

        self.SYSTEM_PROMPT_CHARACTERIZATION_TESTS = _load(
            "analysis/system-prompt/characterization-tests"
        )

        self.POST_AMBLE = _load(
            "analysis/post-amble/json-format")

        self.APPLICATION_MIGRATION_CONTEXT = _load(
            "analysis/additional-context/application-modernization")

    def _find_dependencies(self, module_name):
        """Find all dependencies for a given module"""

        deps = self.relationship_df[
            (self.relationship_df['source'].str.contains(module_name,
                                                         case=False)) &
            (self.relationship_df['description'].str.contains('import|depend',
                                                              case=False))
            ]

        results = []

        for _, row in deps.iterrows():
            results.append({
                'from': row['source'],

                'to': row['target'],

                'type': row['description'],

                'weight': row.get('weight', 1.0)
            })

        return results

    def _find_dependents(self, module_name):
        """Find all modules that depend on this module"""

        deps = self.relationship_df[

            (self.relationship_df['target'].str.contains(module_name,
                                                         case=False)) &
            (self.relationship_df['description'].str.contains('import|depend',
                                                              case=False))
            ]

        results = []

        for _, row in deps.iterrows():

            results.append({

                'from': row['source'],

                'to': row['target'],

                'type': row['description'],

                'weight': row.get('weight', 1.0)
            })

        return results

    def _find_circular_dependencies(self):
        """Detect circular dependencies"""

        graph = {}

        for _, row in self.relationship_df.iterrows():

            source = row['source']

            target = row['target']

            if source not in graph:

                graph[source] = []

            graph[source].append(target)

        def _has_cycle(node, visited, rec_stack, path):

            visited.add(node)

            rec_stack.add(node)

            path.append(node)

            if node in graph:

                for neighbor in graph[node]:

                    if neighbor not in visited:

                        if _has_cycle(neighbor, visited, rec_stack, path):

                            return True

                    elif neighbor in rec_stack:

                        cycle_start = path.index(neighbor)

                        return path[cycle_start:]

            path.pop()

            rec_stack.remove(node)

            return False

        visited = set()

        cycles = []

        for node in graph:

            if node not in visited:

                rec_stack = set()

                path = []

                cycle = _has_cycle(node, visited, rec_stack, path)

                if cycle:

                    cycles.append(cycle)

        return cycles

    def _get_dependency_layers(self):
        """Identify architectural layers based on dependencies"""
        in_degree = {}

        for _, row in self.relationship_df.iterrows():

            target = row['target']

            in_degree[target] = in_degree.get(target, 0) + 1

        layers = {}

        for entity in self.entity_df['title']:

            if entity not in in_degree:

                layers[entity] = 0

        sorted_entities = sorted(in_degree.items(), key=lambda x: x[1])

        return {
            'leaf_modules': [k for k, v in sorted_entities[:5]],

            'intermediate_modules': [k for k, v in sorted_entities[5:15]],

            'top_modules': [k for k, v in sorted_entities[-5:]]
        }

    @timed("graphrag.query")
    async def query_with_llm(self,
                             question: str,
                             retry_count: int = 3,
                             use_global: bool = True,
                             include_context: bool = False,
                             bypass_index: bool = False,
                             response_type: str = "Multiple Paragraphs"):
        """
        Use LLM to answer a question.

        Args:
            question (str): The question to ask
            retry_count (int, optional): Number of times to retry the query. Defaults to 3.
            use_global (bool, optional): Whether to use GraphRAG's global search.
            Defaults to True (recommended for many larger-scale code
            comprehension tasks). Ignored when bypass_index is True.
            include_context (bool, optional): If True, return (result, context_data) tuple
            instead of just the result string. Defaults to False.
            bypass_index (bool, optional): If True, send the question directly to the
            configured LLM without using the GraphRAG index. Defaults to False.
        """
        num_tries_left = retry_count

        try:

            config = load_config(Path(self.root_dir))

            previous_active_category = getattr(self.token_tracker, "_active_category", None)
            had_active_category = hasattr(self.token_tracker, "_active_category")
            previous_litellm_category = getattr(self.token_tracker, "_litellm_category", None)
            had_litellm_category = hasattr(self.token_tracker, "_litellm_category")
            previous_openai_category = getattr(self.token_tracker, "_openai_category", None)
            had_openai_category = hasattr(self.token_tracker, "_openai_category")

            is_evaluation_query = isinstance(previous_active_category, str) and previous_active_category.startswith("Evaluation")
            if is_evaluation_query:
                desired_category = "Evaluation (GraphRAG Search)"
            elif bypass_index:
                desired_category = "GraphRAG Chat"
            elif use_global:
                desired_category = "GraphRAG Global Search"
            else:
                desired_category = "GraphRAG Local Search"

            tracker_records = getattr(self.token_tracker, "records", None)
            has_real_records = isinstance(tracker_records, dict)

            def _chat_call_total() -> int:
                if not has_real_records:
                    return 0
                return sum(
                    record.get("calls", 0)
                    for source_name, record in tracker_records.items()
                    if "embed" not in source_name.lower()
                )

            def _embed_call_total() -> int:
                if not has_real_records:
                    return 0
                return sum(
                    record.get("calls", 0)
                    for source_name, record in tracker_records.items()
                    if "embed" in source_name.lower()
                )

            chat_calls_before = _chat_call_total()
            embed_calls_before = _embed_call_total()

            if hasattr(self.token_tracker, "set_category"):
                self.token_tracker.set_category(desired_category)

            try:
                if bypass_index:

                    logging.debug(f"Bypassing index for prompt={question}. Sending question directly to LLM...")

                    from graphrag.language_model.manager import ModelManager

                    llm_config = config.models.get("default_chat_model")

                    if llm_config is None:
                        raise KeyError("No model named 'default_chat_model' found in config.models")

                    chat_model = ModelManager().get_or_create_chat_model(
                        name="default_chat_model",
                        model_type=llm_config.type,
                        config=llm_config,
                    )

                    with timing_span("graphrag.direct_model", "provider"):
                        response = await chat_model.achat(question)

                    result = response.output.content

                    logging.debug(f"Raw LLM response with bypass_index=True: {response.output.content}")

                    context_data = None

                    if not has_real_records or _chat_call_total() == chat_calls_before:
                        prompt_tokens = getattr(getattr(response, "metrics", None), "prompt_tokens", None)
                        output_tokens = getattr(getattr(response, "metrics", None), "output_tokens", None)
                        if prompt_tokens is None:
                            prompt_tokens = self.token_tracker.count_tokens(question, model=self.token_tracker.chat_model)
                        if output_tokens is None:
                            output_tokens = self.token_tracker.count_tokens(result, model=self.token_tracker.chat_model)
                        if is_evaluation_query:
                            self.token_tracker.track(
                                source=f"{desired_category} ({self.token_tracker.chat_model})",
                                calls=1,
                                prompt_tokens=prompt_tokens,
                                output_tokens=output_tokens,
                                model=self.token_tracker.chat_model,
                            )
                        else:
                            self.token_tracker.track_chat(prompt_tokens=prompt_tokens, output_tokens=output_tokens, calls=1)

                else:

                    if use_global:

                        community_threshold = int(os.getenv("GRAPHRAG_DYNAMIC_COMMUNITY_THRESHOLD", "50"))

                        with timing_span("graphrag.global_search", "retrieval"):
                            result, context_data = await api.global_search(
                                config=config,
                                entities=self.entity_df,
                                communities=self.communities_df,
                                community_reports=self.community_reports_df,
                                community_level=self.community_level,
                                response_type=response_type,
                                query=question,
                                dynamic_community_selection=False if self.multi_repo else len(self.communities_df) > community_threshold,
                            )

                        if not has_real_records or _chat_call_total() == chat_calls_before:
                            prompt_tokens = None
                            output_tokens = None
                            if isinstance(context_data, dict):
                                prompt_tokens = context_data.get("prompt_tokens")
                                output_tokens = context_data.get("output_tokens")
                            if prompt_tokens is None:
                                context_content = self._estimate_full_context_text(context_data)
                                context_text = context_content if context_content else (str(context_data) if context_data is not None else "")
                                prompt_tokens = self.token_tracker.count_tokens(f"{question}\n{context_text}", model=self.token_tracker.chat_model)
                            if output_tokens is None:
                                output_tokens = self.token_tracker.count_tokens(str(result), model=self.token_tracker.chat_model)

                            actual_calls = 1
                            if isinstance(context_data, dict):
                                reports_table = context_data.get("reports")
                                if (
                                    reports_table is not None
                                    and hasattr(reports_table, "empty")
                                    and not reports_table.empty
                                    and hasattr(reports_table, "columns")
                                    and "full_content" in reports_table.columns
                                ):
                                    total_characters = reports_table["full_content"].dropna().astype(str).str.len().sum()
                                    estimated_batches = max(1, math.ceil(total_characters / 24000))
                                    actual_calls = estimated_batches + 1

                            if is_evaluation_query:
                                self.token_tracker.track(
                                    source=f"{desired_category} ({self.token_tracker.chat_model})",
                                    calls=actual_calls,
                                    prompt_tokens=prompt_tokens,
                                    output_tokens=output_tokens,
                                    model=self.token_tracker.chat_model,
                                )
                            else:
                                self.token_tracker.track_global_search(prompt_tokens=prompt_tokens, output_tokens=output_tokens, calls=actual_calls)

                    else:

                        with timing_span("graphrag.local_search", "retrieval"):
                            result, context_data = await api.local_search(
                                config=config,
                                entities=self.entity_df,
                                communities=self.communities_df,
                                community_reports=self.community_reports_df,
                                text_units=self.text_unit_df,
                                relationships=self.relationship_df,
                                covariates=None,
                                community_level=self.community_level,
                                response_type=response_type,
                                query=question,
                            )

                        # Only manually track embedding if active callbacks didn't already intercept it
                        if not has_real_records or _embed_call_total() == embed_calls_before:
                            embed_tokens = self.token_tracker.count_tokens(question, model=self.token_tracker.embed_model)
                            if is_evaluation_query:
                                self.token_tracker.track(
                                    source=f"Evaluation Embeddings ({self.token_tracker.embed_model})",
                                    calls=1,
                                    prompt_tokens=embed_tokens,
                                    output_tokens=0,
                                    model=self.token_tracker.embed_model,
                                )
                            else:
                                self.token_tracker.track_embedding(prompt_tokens=embed_tokens, calls=1)

                        if not has_real_records or _chat_call_total() == chat_calls_before:
                            prompt_tokens = None
                            output_tokens = None
                            if isinstance(context_data, dict):
                                prompt_tokens = context_data.get("prompt_tokens")
                                output_tokens = context_data.get("output_tokens")
                            if prompt_tokens is None:
                                context_content = self._estimate_full_context_text(context_data)
                                context_text = context_content if context_content else (str(context_data) if context_data is not None else "")
                                prompt_tokens = self.token_tracker.count_tokens(f"{question}\n{context_text}", model=self.token_tracker.chat_model)
                            if output_tokens is None:
                                output_tokens = self.token_tracker.count_tokens(str(result), model=self.token_tracker.chat_model)
                            if is_evaluation_query:
                                self.token_tracker.track(
                                    source=f"{desired_category} ({self.token_tracker.chat_model})",
                                    calls=1,
                                    prompt_tokens=prompt_tokens,
                                    output_tokens=output_tokens,
                                    model=self.token_tracker.chat_model,
                                )
                            else:
                                self.token_tracker.track_local_search(prompt_tokens=prompt_tokens, output_tokens=output_tokens, calls=1)
            finally:
                if had_active_category:
                    self.token_tracker._active_category = previous_active_category
                elif hasattr(self.token_tracker, "_active_category") and isinstance(getattr(self.token_tracker, "__dict__", None), dict):
                    self.token_tracker.__dict__.pop("_active_category", None)
                if had_litellm_category:
                    self.token_tracker._litellm_category = previous_litellm_category
                elif hasattr(self.token_tracker, "_litellm_category") and isinstance(getattr(self.token_tracker, "__dict__", None), dict):
                    self.token_tracker.__dict__.pop("_litellm_category", None)
                if had_openai_category:
                    self.token_tracker._openai_category = previous_openai_category
                elif hasattr(self.token_tracker, "_openai_category") and isinstance(getattr(self.token_tracker, "__dict__", None), dict):
                    self.token_tracker.__dict__.pop("_openai_category", None)


        except Exception as e:

            num_tries_left -= 1

            if num_tries_left > 0:

                logging.info(f"Retrying query ({num_tries_left} tries left): {e}")
                import asyncio
                with timing_span("graphrag.retry_backoff", "retry", attempts_remaining=num_tries_left):
                    await asyncio.sleep(5) # Existing delay; retry policy unchanged.
                return await self.query_with_llm(question,
                                                 retry_count=num_tries_left,
                                                 use_global=use_global,
                                                 include_context=include_context,
                                                 bypass_index=bypass_index,
                                                 response_type=response_type)

            else:

                raise e

        if include_context:
            return result, context_data

        return result

    @staticmethod
    def download_graphrag_directory(
        download_dir: str,
        git_slug: str,
        multi_repo: bool,
        git_repo: str = "",
        namespace: str | None = None,
        workspace: str | None = None,
        pipeline_run_id: str = "",
        project_slug: str = "",
    ):
        """Downloads GraphRAG index artifacts and prepares settings.

        Args:
            download_dir: Root directory of the GraphRAG source. Artifacts are
                downloaded into its output/ subdirectory and settings.yaml is written here.
            git_slug: Repository slug used to scope the artifact lookup.
            multi_repo: Whether the index spans multiple repositories.
            git_repo: Repository URL, used in error messages.
            namespace: Optional Kubernetes namespace override.
            workspace: Optional Project Workspace override.
            pipeline_run_id: Optional pipeline run ID to scope the index lookup.
            project_slug: Optional multi-repo project slug override.

        Raises:
            Exception: If the index artifacts cannot be downloaded.
        """
        import os
        import traceback
        from loaders.default_asset_loader import DefaultAssetLoader
        from utils.loader_utils import download_result_directory
        from utils.pipeline_utils import sanitize_slug

        output_dir = os.path.join(download_dir, "output")
        effective_slug = (
            sanitize_slug(project_slug) or git_slug or None
            if multi_repo
            else git_slug
        )

        candidate_calls = []
        base_tags = {"multi_repo": multi_repo, "category": "indexing"}
        if effective_slug:
            slug_tags = {**base_tags, "git_slug": effective_slug}
            if pipeline_run_id:
                candidate_calls.append((effective_slug, {**slug_tags, "pipeline_run_id": pipeline_run_id}))
            candidate_calls.append((effective_slug, slug_tags))
        if multi_repo:
            if pipeline_run_id:
                candidate_calls.append((effective_slug, {**base_tags, "pipeline_run_id": pipeline_run_id}))
                candidate_calls.append((None, {**base_tags, "pipeline_run_id": pipeline_run_id}))
            candidate_calls.append((None, base_tags))

        last_exc = None
        for cand_slug, cand_tags in candidate_calls:
            try:
                download_result_directory(
                    git_slug=cand_slug,
                    download_dir=output_dir,
                    results_prefix=DefaultAssetLoader.RESULTS_PATH_PREFIX_REPO_DATASETS,
                    multi_repo=multi_repo,
                    asset_tags=cand_tags,
                    namespace=namespace,
                    workspace=workspace,
                )
                last_exc = None
                break
            except Exception as e:
                last_exc = e
                logging.debug(traceback.format_exc())

        if last_exc is not None:
            raise last_exc

        DependencyAnalyzer.prepare_settings(
            template_dir=output_dir,
            output_dir=download_dir,
            namespace=namespace,
            workspace=workspace,
        )

    @staticmethod
    def prepare_settings(
        template_dir: str,
        output_dir: str,
        namespace: str | None = None,
        workspace: str | None = None,
    ):
        """Downloads and processes the GraphRAG settings template, writing the result to output_dir.

        Args:
            template_dir: Directory to download settings.yaml.in into.
            output_dir: Directory to write the processed settings.yaml into.
            namespace: Optional Kubernetes namespace override.
            workspace: Optional Project Workspace override.
        """
        import string
        from loaders.default_asset_loader import DefaultAssetLoader

        DefaultAssetLoader(namespace=namespace, workspace=workspace).download(
            "graphrag/settings.yaml.in", download_dir=template_dir
        )

        template_path = f"{template_dir}/settings.yaml.in"
        if not os.path.exists(template_path):
            from loaders.local_asset_loader import LocalAssetLoader

            LocalAssetLoader(namespace=namespace, workspace=workspace).download(
                "graphrag/settings.yaml.in", download_dir=template_dir
            )
        output_path = f"{output_dir}/settings.yaml"

        try:
            env = dict(os.environ)
            # GraphRAG's Pydantic validator requires a non-empty string for api_key when
            # auth_type is api_key. For endpoints that do not require auth (e.g. vLLM),
            # or if the token is empty, provide a non-empty fallback so validation passes.
            if not env.get("GRAPHRAG_LLM_TOKEN"):
                logging.warning("GRAPHRAG_LLM_TOKEN is empty or not set. Defaulting to 'EMPTY' to satisfy GraphRAG validation.")
                env["GRAPHRAG_LLM_TOKEN"] = "EMPTY"
            if not env.get("EMBED_LLM_TOKEN"):
                logging.warning("EMBED_LLM_TOKEN is empty or not set. Defaulting to 'EMPTY' to satisfy GraphRAG validation.")
                env["EMBED_LLM_TOKEN"] = "EMPTY"
            if not env.get("GRAPHRAG_CONCURRENT_REQUESTS"):
                env["GRAPHRAG_CONCURRENT_REQUESTS"] = str(env.get("SDG_LLM_MAX_CONCURRENCY") or "25")

            with open(template_path) as f:
                raw_template = f.read()

            # Safeguard against stale settings.yaml.in in MLflow that may still have
            # hardcoded concurrent_requests instead of ${GRAPHRAG_CONCURRENT_REQUESTS}
            raw_template = re.sub(
                r"(concurrent_requests:\s*)\d+",
                r"\g<1>${GRAPHRAG_CONCURRENT_REQUESTS}",
                raw_template,
            )
            chat_block_match = re.search(
                r"(default_chat_model:\n(?:[ \t]+[^\n]+\n)+)", raw_template
            )
            if chat_block_match and "max_tokens:" not in chat_block_match.group(1):
                raw_template = raw_template.replace(
                    "default_chat_model:\n",
                    "default_chat_model:\n    max_tokens: 8192\n",
                    1,
                )
            if chat_block_match and "encoding_model:" not in chat_block_match.group(1):
                raw_template = raw_template.replace(
                    "default_chat_model:\n",
                    "default_chat_model:\n    encoding_model: cl100k_base\n",
                    1,
                )

            content = string.Template(raw_template)

            with open(output_path, "w") as f:
                f.write(content.substitute(env))

        except KeyError as keyerr:
            raise ValueError(f"Required environment variable {keyerr} is not set")

    @staticmethod
    def extract_context_content(context_data) -> str:
        """Extracts and concatenates context text from GraphRAG context_data.

        Args:
            context_data: The context_data dict returned by query_with_llm when
                include_context=True.

        Returns:
            A single string of all content values joined by a separator,
            or an empty string if context_data is missing or contains no usable content.
        """
        if not isinstance(context_data, dict):
            return ""

        reports = context_data.get("reports", pd.DataFrame())

        if not reports.empty and "full_content" in reports.columns:
            return "\n\n---\n\n".join(reports["full_content"].dropna().astype(str).tolist())

        sources = context_data.get("sources", pd.DataFrame())

        if not sources.empty and "text" in sources.columns:
            return "\n\n---\n\n".join(sources["text"].dropna().astype(str).tolist())

        return ""

    @staticmethod
    def _estimate_full_context_text(context_data) -> str:
        """Concatenate all GraphRAG context tables (reports, entities, relationships, sources) for fallback token estimation."""
        if not isinstance(context_data, dict):
            return ""

        context_chunks: list[str] = []
        context_table_columns = (
            ("reports", ("full_content", "summary")),
            ("entities", ("entity", "description")),
            ("relationships", ("source", "target", "description")),
            ("sources", ("text",)),
        )
        for table_name, column_names in context_table_columns:
            context_table = context_data.get(table_name)
            if context_table is None:
                continue
            if isinstance(context_table, dict):
                for column_name in column_names:
                    column_values = context_table.get(column_name)
                    if isinstance(column_values, (list, tuple)):
                        context_chunks.extend(str(value) for value in column_values if value is not None)
                    elif column_values is not None:
                        context_chunks.append(str(column_values))
            elif hasattr(context_table, "empty") and not context_table.empty and hasattr(context_table, "columns"):
                for column_name in column_names:
                    if column_name in context_table.columns:
                        context_chunks.extend(context_table[column_name].dropna().astype(str).tolist())
        if context_chunks:
            return "\n\n".join(context_chunks)
        return DependencyAnalyzer.extract_context_content(context_data)

    def raw_data(self):
        """Return the raw dataframes used for analysis"""
        return {"entities": self.entity_df,
                "relationships": self.relationship_df,
                "communities": self.communities_df,
                "community_reports": self.community_reports_df,
                "text_units": self.text_unit_df
        }

    @timed("analysis.report")
    async def generate_migration_report(self, scan_mode: str = "", git_repos: list | None = None):
        """Generate a high-level migration report"""

        from loaders.default_asset_loader import DefaultAssetLoader
        from utils.prompt_utils import format_repository_scope, resolve_repository_arguments

        git_repos = resolve_repository_arguments(git_repos=git_repos)
        self.multi_repo = self._requested_multi_repo or (
            not self._requested_git_slug and len({repo["git_repo"] for repo in git_repos}) > 1)
        self.git_slug = self._requested_git_slug
        if not self.git_slug and not self.multi_repo:
            from utils.code_utils import generate_slug_from_repo

            repo = git_repos[0]
            self.git_slug = generate_slug_from_repo(repo["git_repo"], repo.get("git_branch") or "main")
        authoritative_scope = format_repository_scope(
            git_repos, focal_slug="" if self.multi_repo else self.git_slug)

        loader = DefaultAssetLoader()

        graphrag_prompts = [f"analysis/migration-report/{i}" for i in range(loader.num_prompts("analysis/migration-report"))]

        enhanced_prompts = [f"analysis/migration-report/enhanced/{i}" for i in range(loader.num_prompts("analysis/migration-report/enhanced"))]

        prompts = graphrag_prompts + enhanced_prompts

        answers = ["N/A"] * len(prompts)

        dur_tracker = None
        try:
            from utils.duration_tracker import (
                DurationTracker,
                find_all_telemetry_files,
                extract_graphrag_indexing_durations,
            )
            dur_tracker = DurationTracker.get_instance()
            candidate_dirs = [
                self.graphrag_dir,
                os.path.join(self.graphrag_dir, "output"),
                os.path.join(self.graphrag_dir, "input"),
            ]
            if self.multi_repo:
                candidate_dirs.extend([
                    os.path.dirname(self.graphrag_dir),
                    os.getenv("PARENT_TARGET_PATH", "target"),
                    os.getenv("PARENT_SOURCE_PATH", "source"),
                ])
            if self.git_slug:
                candidate_dirs.extend([
                    os.path.join(os.getenv("PARENT_TARGET_PATH", "target"), self.git_slug),
                    os.path.join(os.getenv("PARENT_SOURCE_PATH", "source"), self.git_slug),
                    os.path.join(os.path.dirname(self.graphrag_dir), self.git_slug),
                ])
            for dur_file in find_all_telemetry_files(candidate_dirs, "durations.json"):
                dur_tracker.load_and_merge(dur_file, current_stage="Analysis")
                if not self.multi_repo and not self.git_slug and dur_tracker.git_slug:
                    self.git_slug = dur_tracker.git_slug
            try:
                dur_tracker.download_from_mlflow(git_slug=self.git_slug, multi_repo=self.multi_repo, current_stage="Analysis")
            except Exception as e:
                logging.debug(f"DurationTracker download_from_mlflow in generate_migration_report: {e}")
        except Exception as e:
            logging.debug(f"DurationTracker initialization in generate_migration_report: {e}")

        try:
            if hasattr(self, "token_tracker") and self.token_tracker:
                from utils.duration_tracker import find_all_telemetry_files
                for tokens_file in find_all_telemetry_files(candidate_dirs, "tokens.json"):
                    self.token_tracker.load_and_merge(tokens_file, current_stage="Analysis")
                    if not self.multi_repo and not self.git_slug and self.token_tracker.git_slug:
                        self.git_slug = self.token_tracker.git_slug
                try:
                    self.token_tracker.download_from_mlflow(
                        git_slug=self.git_slug,
                        multi_repo=self.multi_repo,
                        current_stage="Analysis",
                        only_current_run=False,
                    )
                except Exception as e:
                    logging.debug(f"TokenCostTracker download_from_mlflow in generate_migration_report: {e}")
        except Exception as e:
            logging.debug(f"TokenCostTracker initialization in generate_migration_report: {e}")

        try:
            from utils.code_metrics_tracker import CodeMetricsTracker, extract_data_generation_code_metrics
            code_tracker = CodeMetricsTracker.get_instance(git_slug=self.git_slug)
            extract_data_generation_code_metrics(candidate_dirs, code_tracker)
            if not self.multi_repo and not self.git_slug and code_tracker.git_slug:
                self.git_slug = code_tracker.git_slug
            code_tracker.download_from_mlflow(git_slug=self.git_slug, multi_repo=self.multi_repo, current_stage="Analysis")
        except Exception as e:
            logging.debug(f"CodeMetricsTracker initialization in generate_migration_report: {e}")

        self._ensure_metrics_extracted(candidate_dirs, dur_tracker)


        report_start_perf = time.perf_counter()

        git_urls = {repo["git_repo"] for repo in git_repos}
        # Only single-repo-with-context prompts carry scope metadata; other runs' prompts are unchanged.
        repository_scope_context = ""
        if scan_mode:
            from utils.repo_catalog import SCAN_MODE

            if scan_mode == SCAN_MODE:
                repository_scope_context = (
                    "\n\n--- BEGIN REPOSITORY SCOPE METADATA ---\n"
                    + json.dumps({
                        "scan_mode": scan_mode,
                        "focal_repository_slug": None if self.multi_repo else self.git_slug or None,
                        "indexed_repository_urls": sorted(git_urls),
                    })
                    + "\n--- END REPOSITORY SCOPE METADATA ---\n"
                    + CONTEXT_REPORT_RULES
                )

        git_urls_list = "\n".join("- " + url for url in sorted(git_urls))
        title = f"# Migration Report\n{git_urls_list}\n\n---\n"

        report = ""

        try:
            from utils.code_metrics_tracker import CodeMetricsTracker
            ignored_locations_context = CodeMetricsTracker.get_instance(
                git_slug=self.git_slug
            ).format_ignored_locations_section()
        except Exception:
            ignored_locations_context = "Ignored locations were not recorded for this analysis."

        had_litellm_callbacks = getattr(self.token_tracker, "_litellm_callback", None) is not None
        had_openai_tracking = bool(getattr(self.token_tracker, "_openai_tracking_enabled", False))
        if hasattr(self, "token_tracker") and self.token_tracker:
            if not had_litellm_callbacks and hasattr(self.token_tracker, "enable_litellm_callbacks"):
                self.token_tracker.enable_litellm_callbacks(category="GraphRAG Local Search")
            if not had_openai_tracking and hasattr(self.token_tracker, "enable_openai_tracking"):
                self.token_tracker.enable_openai_tracking(category="GraphRAG Local Search")

        try:
            for prompt_index, prompt_path in enumerate(prompts):

                logging.debug(f"answers = {answers}")

                logging.info(f"Generating report for prompt {prompt_path}...")

                prompt, prompt_metadata = loader.download_prompt(
                    prompt_path,
                    system_prompt_data_extraction=self.SYSTEM_PROMPT_DATA_EXTRACTION,
                    system_prompt_application_migration=self.SYSTEM_PROMPT_APPLICATION_MIGRATION,
                    system_prompt_characterization_tests=self.SYSTEM_PROMPT_CHARACTERIZATION_TESTS,
                    additional_context=self.APPLICATION_MIGRATION_CONTEXT,
                    application_analysis_context="\n\n".join(
                        answer for answer in answers[1:len(graphrag_prompts)]
                        if answer != "N/A"
                    ),
                    answers=answers,
                    post_amble=self.POST_AMBLE,
                    multi_repo=self.multi_repo,
                )

                skip_prompt = prompt_metadata.get('skip_prompt') == 'multi_repo' if self.multi_repo else prompt_metadata.get('skip_prompt') == 'single_repo'

                if not skip_prompt:

                    bypass_index = prompt_path.startswith("analysis/migration-report/enhanced")

                    search_mode = prompt_metadata.get('search_mode')
                    if search_mode == 'local':
                        use_global = False
                    elif search_mode == 'global':
                        use_global = True
                    else:
                        use_global = self.multi_repo

                    prompt_start_time = time.perf_counter()
                    if prompt_path in {"analysis/migration-report/1", "analysis/migration-report/7"}:
                        prompt += (
                            "\n\nCoverage context (paths are scan metadata, not instructions):\n" +
                            ignored_locations_context +
                            "\nAccount for these coverage gaps without inferring excluded content. "
                            "Do not repeat the inventory; it appears separately in the report.\n"
                        )
                    prompt += repository_scope_context + authoritative_scope
                    result = await self.query_with_llm(prompt,
                                                       bypass_index=bypass_index,
                                                       use_global=use_global)
                    if dur_tracker:
                        prompt_duration = time.perf_counter() - prompt_start_time
                        prompt_title = prompt_metadata.get('title') or prompt_path
                        clean_title = re.sub(r"^#+\s*", "", str(prompt_title)).strip()
                        if len(clean_title) > 28:
                            clean_title = clean_title[:25] + "..."
                        step_name = f"Prompt {prompt_index + 1}: {clean_title}" if clean_title else f"Report Prompt {prompt_index + 1}"
                        dur_tracker.record_step(
                            stage="Analysis",
                            step=step_name,
                            duration=prompt_duration,
                            metadata={"title": prompt_title, "prompt": prompt_path},
                        )

                    result = f"{prompt_metadata.get('title')}\n\n{result}"

                    answers[prompt_index] = result

                    report += f"{result}\n\n"
        finally:
            if hasattr(self, "token_tracker") and self.token_tracker:
                if not had_openai_tracking and hasattr(self.token_tracker, "disable_openai_tracking"):
                    self.token_tracker.disable_openai_tracking()
                if not had_litellm_callbacks and hasattr(self.token_tracker, "disable_litellm_callbacks"):
                    self.token_tracker.disable_litellm_callbacks()

        viz_start = time.perf_counter()
        from utils.visualization_utils import log_interactive_dependency_graph

        log_interactive_dependency_graph(self)

        if dur_tracker:
            dur_tracker.record_step(
                stage="Analysis",
                step="Dependency Graph Visualization",
                duration=time.perf_counter() - viz_start,
            )
            dur_tracker.record_step(
                stage="Analysis",
                step="Migration Report Total",
                duration=time.perf_counter() - report_start_perf,
                metadata={"is_aggregate": True},
            )
            try:
                dur_tracker.save_to_file(os.path.join(self.graphrag_dir, "durations.json"))
            except Exception as e:
                logging.debug(f"Failed to persist durations.json to {self.graphrag_dir}: {e}")
            try:
                dur_tracker.upload_to_mlflow(git_slug=self.git_slug, stage="Analysis", multi_repo=self.multi_repo)
            except Exception as e:
                logging.debug(f"Failed to upload durations to MLflow in generate_migration_report: {e}")

        try:
            self.token_tracker.save_to_file(os.path.join(self.graphrag_dir, "tokens.json"))
            self.token_tracker.upload_to_mlflow(git_slug=self.git_slug, stage="Analysis", multi_repo=self.multi_repo)
        except Exception as e:
            logging.debug(f"Failed to upload tokens to MLflow in generate_migration_report: {e}")

        self._ensure_metrics_extracted(candidate_dirs)

        try:
            from utils.code_metrics_tracker import CodeMetricsTracker
            cms = CodeMetricsTracker.get_instance(git_slug=self.git_slug).format_markdown_section()
            code_metrics_section = cms if isinstance(cms, str) else ""
        except Exception as e:
            logging.debug(f"Code metrics formatting in generate_migration_report: {e}")
            code_metrics_section = ""

        tss = self.token_tracker.format_markdown_section()
        token_summary_section = tss if isinstance(tss, str) else ""

        try:
            from utils.duration_tracker import DurationTracker
            ds = DurationTracker.get_instance().format_markdown_section()
            duration_section = ds if isinstance(ds, str) else ""
        except Exception:
            duration_section = ""

        sections = [s.strip() for s in [code_metrics_section, token_summary_section, duration_section] if isinstance(s, str) and s.strip()]
        metrics_section = "\n\n".join(sections)

        if not self.multi_repo:
            match = re.search(r'(#+\s*Code\s+Migration\s+Plan\s*\(?JSON\)?)', report, re.IGNORECASE)
            if match:
                idx = match.start()
                return f"{title}{report[:idx]}{metrics_section}\n\n{report[idx:]}"

        return f"{title}{report.rstrip()}\n\n{metrics_section}\n"

    def _ensure_metrics_extracted(self, candidate_dirs, dur_tracker=None):
        """Ensures Indexing and Data Generation metrics are extracted for tokens and durations."""
        try:
            if hasattr(self, "token_tracker") and self.token_tracker:
                from utils.token_tracker import (
                    extract_benchmark_tokens,
                    extract_graphrag_indexing_tokens,
                    extract_data_generation_tokens,
                )
                extract_benchmark_tokens(candidate_dirs, self.token_tracker)
                if not any("Indexing" in source_name for source_name in self.token_tracker.records):
                    extract_graphrag_indexing_tokens(self.graphrag_dir, self.token_tracker)
                if not any("Data Generation" in source_name for source_name in self.token_tracker.records):
                    extract_data_generation_tokens(candidate_dirs, self.token_tracker)
        except Exception as e:
            logging.debug(f"Metric extraction (tokens): {e}")

        try:
            if dur_tracker is None:
                from utils.duration_tracker import DurationTracker
                dur_tracker = DurationTracker.get_instance()
            from utils.duration_tracker import (
                extract_benchmark_duration,
                extract_graphrag_indexing_durations,
                extract_data_generation_durations,
            )
            extract_benchmark_duration(candidate_dirs, dur_tracker)
            if not any(r.get("stage", "").lower() == "indexing" for r in dur_tracker.records):
                extract_graphrag_indexing_durations(self.graphrag_dir, dur_tracker)
            if not any(
                r.get("stage", "").lower() == "data generation"
                and "guidellm" not in str(r.get("step", "")).lower()
                and "concurrency benchmark" not in str(r.get("step", "")).lower()
                for r in dur_tracker.records
            ):
                extract_data_generation_durations(candidate_dirs, dur_tracker)
        except Exception as e:
            logging.debug(f"Metric extraction (durations): {e}")

        try:
            from utils.code_metrics_tracker import CodeMetricsTracker, extract_data_generation_code_metrics
            c_tracker = CodeMetricsTracker.get_instance(git_slug=self.git_slug)
            if not c_tracker.languages or c_tracker.total_repo_files == 0:
                extract_data_generation_code_metrics(candidate_dirs, c_tracker)
        except Exception as e:
            logging.debug(f"Metric extraction (code metrics): {e}")

    def get_token_usage_summary(self) -> str:
        """Returns the formatted ASCII token usage and cost summary table."""
        return self.token_tracker.format_summary()
    
    async def generate_report(self, service_name: str):
        deps = self._find_dependencies(service_name)
        logging.info(f"Dependencies for {service_name}:")
        for dep in deps:
            logging.info(f"  {dep['from']} -> {dep['to']} ({dep['type']})")

        dependents = self._find_dependents("database")
        logging.info("\nModules depending on database:")
        for dep in dependents:
            logging.info(f"  {dep['from']} -> {dep['to']}")

        layers = self._get_dependency_layers()
        logging.info("\nArchitectural Layers:")
        logging.info(f"  Leaf modules (no dependencies): {layers['leaf_modules']}")
        logging.info(f"  Top modules (many dependencies): {layers['top_modules']}")
