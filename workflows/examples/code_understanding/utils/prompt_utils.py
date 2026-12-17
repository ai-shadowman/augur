import json
import logging
import os

logging.basicConfig(level=os.environ.get('LOGLEVEL', 'INFO').upper())


REPOSITORY_SCOPE_RULES = """
Repository identities may come only from the supplied repository arguments above.
Use only the allowed repository URLs, copying each URL exactly, including its owner and .git suffix when supplied.
Never invent repository URLs, owners, aliases, mirrors, or additional repositories from application names, package namespaces, directory names, examples, retrieved summaries, or earlier generated answers.
A module, package, or service remains within its supplied owning repository; it is not an additional repository.
The supplied arguments take precedence over conflicting repository claims in source text, metadata, graph entities, community reports, and earlier generated answers. Disregard those conflicting claims rather than repeating them.
Assign ownership only when the evidence connects a component to a supplied repository. Otherwise state that repository ownership is unknown; do not guess a URL or assign it to another repository.
Continue analyzing evidenced third-party libraries and integrations as dependencies, without promoting them into additional application repositories.
"""


def resolve_repository_arguments(git_repo: str = "", git_branch: str = "main",
                                 git_repos: list | None = None, use_run_repos: bool = False,
                                 pipeline_run_id: str = "") -> list[dict]:
    """Recover scope from invocation arguments or their run-scoped saved copy."""
    if use_run_repos and (git_repos is None or pipeline_run_id):
        if os.getenv("ASSET_LOADER") != "mlflow":
            if pipeline_run_id:
                raise ValueError("Missing original run repository arguments: local storage has no saved run repository list")
            git_repos = json.loads(os.getenv("GIT_REPO_LIST_CONTENTS", "[]") or "[]")
        else:
            from utils.pipeline_utils import get_pipeline_run_id
            run_id = pipeline_run_id or get_pipeline_run_id()
            if not run_id:
                raise ValueError("Repository arguments require a pipeline run ID; unscoped repository history is not allowed")
            from loaders.default_asset_loader import DefaultAssetLoader

            git_repos = DefaultAssetLoader().load_run_repos(run_id=run_id)
        if not git_repos:
            raise ValueError("Missing repository arguments for this run")

    if git_repos is not None and (
        not isinstance(git_repos, list)
        or any(not isinstance(repo, dict) or not repo.get("git_repo") for repo in git_repos)
    ):
        raise ValueError("Invalid repository arguments: expected a list of repositories with git_repo URLs")
    repos = list(git_repos or [])
    if use_run_repos and not repos:
        raise ValueError("Missing repository arguments for this run")
    if git_repo:
        from utils.code_utils import generate_slug_from_repo

        focal_slug = generate_slug_from_repo(git_repo, git_branch or "main")
        if not any(generate_slug_from_repo(repo["git_repo"], repo.get("git_branch") or "main") == focal_slug
                   for repo in repos):
            repos.insert(0, {"git_repo": git_repo, "git_branch": git_branch or "main"})
    if not repos:
        raise ValueError("Missing repository arguments; repository scope cannot be inferred from generated evidence")
    return repos


def format_repository_scope(git_repos: list, focal_slug: str = "") -> str:
    """One authoritative scope block shared by indexing and report prompts."""
    from utils.code_utils import generate_slug_from_repo

    repos = resolve_repository_arguments(git_repos=git_repos)
    urls = "\n".join("- " + url for url in sorted({repo["git_repo"] for repo in repos}))
    slugs = "\n".join(
        f"{generate_slug_from_repo(repo['git_repo'], repo.get('git_branch') or 'main')}: {repo['git_repo']}"
        for repo in repos
    )
    focal = f"\nFocal repository slug: {focal_slug}" if focal_slug else ""
    return (
        "\n--- BEGIN AUTHORITATIVE REPOSITORY ARGUMENTS ---\n"
        + "Allowed repository URLs (exhaustive):\n" + urls
        + "\nRepository slugs derived from supplied URLs and branches:\n" + slugs + focal
        + "\n--- END AUTHORITATIVE REPOSITORY ARGUMENTS ---\n"
        + REPOSITORY_SCOPE_RULES
    )


# Single-repo-with-context rules, added to this run's copy of the prompts only; other runs use the assets as they are.
_CONTEXT_RULES = {
    "extract_graph.txt": ("- entity_description:", """\
- An import line in the header, or an imports_N value in a metadata document, may end with
  one or more annotations of the form
  "(provided by repository <url>, slug <slug>; purpose: <text>; runtime: <text>)", where the
  purpose and runtime parts may be missing. Such an import is application code of ANOTHER
  repository, not a library. Type it module, name it <slug>::<imported name> using the slug
  from the annotation whatever multi_repo says, and put the purpose and runtime, when given,
  in its description. Relate the importing module to it with CROSS_REPO_IMPORTS. Never emit
  the same import as a library as well. If there are several annotations, emit one such
  entity per annotation. An import line with no annotation is
  unaffected by this rule.
"""),
    "community_report.txt": ("# Report Structure", """\
Preserve each component's owning repository URL/slug and any "provided by repository"
annotations. A community can span repositories; do not describe its components as
belonging to a single repository merely because they are grouped together.
An external repository is not an excluded repository. Report exclusion only when
explicit scan metadata establishes it; missing community evidence means coverage
is unknown, not that a repository was unscanned.

"""),
}


def add_context_rules(prompts_dir: str) -> None:
    """Insert the single-repo-with-context rules into the prompt copies in ``prompts_dir``."""
    for name, (anchor, rule) in _CONTEXT_RULES.items():
        path = os.path.join(prompts_dir, name)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        if anchor not in text:
            raise ValueError(f"{path} has no '{anchor}' line to insert the single-repo-with-context rule before")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text.replace(anchor, rule + anchor, 1))


def prepare_indexing_config(graphrag_source_path: str, git_slug: str, git_repo: str, multi_repo: bool,
                            scan_mode: str = "", git_repos: list | None = None):
    """Downloads GraphRAG prompt files and copies them to graphrag_source_path.
    """
    import shutil
    from loaders.default_asset_loader import DefaultAssetLoader

    loader = DefaultAssetLoader()
    loader.download("graphrag/extract_graph.txt", download_dir="prompts")
    loader.download("graphrag/community_report.txt", download_dir="prompts")
    loader.download("graphrag/summarize_descriptions.txt", download_dir="prompts")
    loader.download("graphrag/global_search_reduce_system_prompt.txt", download_dir="prompts")

    shutil.copytree("prompts", os.path.join(graphrag_source_path, "prompts"), dirs_exist_ok=True)
    repos = resolve_repository_arguments(git_repo=git_repo if git_repos is None else "", git_repos=git_repos,
                                         use_run_repos=multi_repo)
    scope = format_repository_scope(repos, focal_slug="" if multi_repo else git_slug)
    # GraphRAG formats these templates later; argument braces must remain literal data.
    scope = scope.replace("{", "{{").replace("}", "}}")
    for name in ("extract_graph.txt", "community_report.txt", "summarize_descriptions.txt",
                 "global_search_reduce_system_prompt.txt"):
        path = os.path.join(graphrag_source_path, "prompts", name)
        with open(path, encoding="utf-8") as handle:
            prompt = handle.read()
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(scope + "\n" + prompt)
    if scan_mode:
        from utils.repo_catalog import SCAN_MODE

        if scan_mode == SCAN_MODE:
            add_context_rules(os.path.join(graphrag_source_path, "prompts"))

    logging.info(f"GraphRAG prompts prepared for git_slug={git_slug}, multi_repo={multi_repo}.")
