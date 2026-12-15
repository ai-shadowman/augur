"""The local analysis example must supply its multi-repository scope explicitly."""

import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils.prompt_utils import resolve_repository_arguments


class TestAnalysisNotebook(unittest.TestCase):
    def test_multi_repo_report_uses_explicit_scope_without_kfp_run(self):
        notebook = json.loads((ROOT / "data_analysis_graphrag_pipeline.ipynb").read_text())
        source = next(
            "".join(cell["source"])
            for cell in notebook["cells"]
            if "pipeline_result = run_full_pipeline(" in "".join(cell.get("source", []))
        )
        repos = [{"git_repo": "https://github.com/org/app", "git_branch": "main"}]

        def run_report(path, *, git_repo, git_branch, multi_repo, git_repos=None):
            return resolve_repository_arguments(git_repos=git_repos, use_run_repos=multi_repo)

        namespace = {
            "json": json,
            "os": os,
            "run_full_pipeline": run_report,
            "_GRAPHRAG_SOURCE_PATH": "graph_rag_app/source",
            "_GIT_REPO": "",
            "_GIT_BRANCH": "main",
            "_MULTI_REPO": True,
            "display": lambda value: None,
            "Markdown": lambda value: value,
        }
        with patch.dict(os.environ, {
            "ASSET_LOADER": "mlflow", "GIT_REPO_LIST_CONTENTS": json.dumps(repos),
        }, clear=True):
            exec(compile(source, "analysis-notebook-report", "exec"), namespace)
        self.assertEqual(namespace["pipeline_result"], repos)
