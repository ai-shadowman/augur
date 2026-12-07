import logging
import os

logging.basicConfig(level=os.environ.get('LOGLEVEL', 'INFO').upper())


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
                            scan_mode: str = ""):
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
    if scan_mode:
        from utils.repo_catalog import SCAN_MODE

        if scan_mode == SCAN_MODE:
            add_context_rules(os.path.join(graphrag_source_path, "prompts"))

    logging.info(f"GraphRAG prompts prepared for git_slug={git_slug}, multi_repo={multi_repo}.")
