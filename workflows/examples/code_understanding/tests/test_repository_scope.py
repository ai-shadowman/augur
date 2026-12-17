"""Repository scope comes from invocation arguments, never generated evidence."""

import json
import os
import sys
import types
import unittest
from unittest.mock import patch

from utils import prompt_utils


FOCAL = "https://github.com/org/focal.git"
SUPPORTING = "https://github.com/org/supporting.git"
REPOS = [{"git_repo": FOCAL, "git_branch": "main"},
         {"git_repo": SUPPORTING, "git_branch": "main"}]


class TestRepositoryArguments(unittest.TestCase):
    def test_equivalent_focal_urls_keep_the_listed_identity_once(self):
        for focal in ("https://github.com/org/focal", FOCAL + "/", "https://github.com/org/focal/"):
            with self.subTest(focal=focal):
                self.assertEqual(prompt_utils.resolve_repository_arguments(
                    git_repo=focal, git_branch="", git_repos=REPOS), REPOS)

    def test_same_url_on_a_different_branch_is_a_distinct_repository_argument(self):
        self.assertEqual(prompt_utils.resolve_repository_arguments(
            git_repo=FOCAL, git_branch="develop", git_repos=REPOS),
            [{"git_repo": FOCAL, "git_branch": "develop"}, *REPOS])

    def test_equivalent_focal_with_missing_listed_branch_defaults_to_main(self):
        repos = [{"git_repo": FOCAL}]
        self.assertEqual(prompt_utils.resolve_repository_arguments(
            git_repo="https://github.com/org/focal/", git_repos=repos), repos)

    def test_explicit_repositories_win_over_environment_and_keep_exact_urls(self):
        with patch.dict(os.environ, {"GIT_REPO_LIST_CONTENTS": '[{"git_repo":"wrong"}]'}):
            self.assertEqual(prompt_utils.resolve_repository_arguments(
                git_repo=FOCAL, git_repos=REPOS, use_run_repos=True), REPOS)

    def test_plain_single_repo_does_not_pick_up_supporting_repos_from_environment(self):
        with patch.dict(os.environ, {"GIT_REPO_LIST_CONTENTS": json.dumps(REPOS)}):
            self.assertEqual(prompt_utils.resolve_repository_arguments(git_repo=FOCAL), [REPOS[0]])

    def test_local_repository_list_is_an_argument_source(self):
        with patch.dict(os.environ, {"ASSET_LOADER": "local", "GIT_REPO_LIST_CONTENTS": json.dumps(REPOS)}):
            self.assertEqual(prompt_utils.resolve_repository_arguments(use_run_repos=True), REPOS)

    def test_resume_reads_only_the_original_run_arguments(self):
        calls = []

        class Loader:
            def load_run_repos(self, run_id=None):
                calls.append(run_id)
                return REPOS

        module = types.ModuleType("loaders.default_asset_loader")
        module.DefaultAssetLoader = Loader
        with patch.dict(sys.modules, {"loaders.default_asset_loader": module}), \
             patch.dict(os.environ, {"ASSET_LOADER": "mlflow"}):
            result = prompt_utils.resolve_repository_arguments(
                git_repos=[{"git_repo": "https://github.com/current/other.git"}],
                use_run_repos=True, pipeline_run_id="original-run")
        self.assertEqual(result, REPOS)
        self.assertEqual(calls, ["original-run"])

    def test_local_resume_cannot_substitute_current_arguments_for_original_run(self):
        with patch.dict(os.environ, {"ASSET_LOADER": "local", "GIT_REPO_LIST_CONTENTS": json.dumps(REPOS)}), \
             self.assertRaisesRegex(ValueError, "original run"):
            prompt_utils.resolve_repository_arguments(
                git_repos=REPOS, use_run_repos=True, pipeline_run_id="original-run")

    def test_missing_scope_is_an_input_error(self):
        for kwargs in ({}, {"git_repos": []}, {"git_repo": FOCAL, "git_repos": [], "use_run_repos": True}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "repository arguments"):
                prompt_utils.resolve_repository_arguments(**kwargs)

    def test_mlflow_without_a_run_id_cannot_load_unscoped_repository_history(self):
        with patch.dict(os.environ, {"ASSET_LOADER": "mlflow"}), \
             patch("utils.pipeline_utils.get_pipeline_run_id", return_value=None), \
             self.assertRaisesRegex(ValueError, "run"):
            prompt_utils.resolve_repository_arguments(use_run_repos=True)

    def test_empty_formatter_scope_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "repository arguments"):
            prompt_utils.format_repository_scope([])

    def test_data_generation_does_not_select_repositories_from_the_catalog(self):
        from pipelines.base.data_generation import DataGenerationPipeline

        with patch.dict(os.environ, {"GIT_REPO_LIST_CONTENTS": "[]"}), \
             self.assertRaisesRegex(ValueError, "repository arguments"):
            DataGenerationPipeline.get_repo_list()
