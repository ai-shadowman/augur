import contextlib
import importlib
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

_TESTS_DIR = Path(__file__).resolve().parent
_CODE_UNDERSTANDING_DIR = _TESTS_DIR.parent
_REPO_ROOT = _CODE_UNDERSTANDING_DIR.parents[2]

for _p in (str(_CODE_UNDERSTANDING_DIR), str(_REPO_ROOT), str(_REPO_ROOT / "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from provenance import corpus, facts, stitch
from utils.code_utils import generate_slug_from_repo
from utils.pipeline_utils import generate_multi_repo_slug, sanitize_slug

MONOREPO_URL = "https://github.com/kfrankli/northpolesouthern-monorepo"
TORTURE_BRANCH = "a.-/-.-/b.lock.not/-.--./z-"
EXPECTED_TORTURE_SLUG = (
    "kfrankli-northpolesouthern-monorepo-a.---.--b.lock.not--.--.-z--fe639635"
)

GITLAB_URL = "https://gitlab-workbench.example/xxxxxx/fdp"
SLASH_BRANCH = "rj/bl15.1/redhat"
EXPECTED_SLASH_SLUG = "xxxxxx-fdp-rj-bl15.1-redhat-16b49c10"

SINGLE_SEGMENT_URL = "https://git.company.com/FDP.git"
EXPECTED_SINGLE_SEGMENT_SLUG = "FDP-rj-bl15.1-redhat-16b49c10"


@contextlib.contextmanager
def _in_memory_mlflow_env():
    """Provides a minimal in-memory MLflow store matching real os.path.basename upload semantics."""
    stored_runs: list[dict] = []
    active_stack: list[dict] = []

    fake_mlflow = mock.MagicMock()
    fake_tracking = types.ModuleType("mlflow.tracking")

    class _RunCtx:
        def __init__(self, rec: dict):
            self.rec = rec
            self.info = types.SimpleNamespace(run_id=rec["run_id"])

        def __enter__(self):
            active_stack.append(self.rec)
            return self

        def __exit__(self, exc_type, exc, tb):
            active_stack.pop()
            return False

    def _start_run(experiment_id="1", **_kwargs):
        rec = {
            "run_id": f"run-{len(stored_runs) + 1}",
            "experiment_id": str(experiment_id),
            "tags": {},
            "artifacts": {},
        }
        stored_runs.append(rec)
        return _RunCtx(rec)

    def _log_artifact(local_path: str, artifact_path: str | None = None):
        rel_key = (
            f"{artifact_path.strip('/')}/{os.path.basename(local_path)}"
            if artifact_path
            else os.path.basename(local_path)
        )
        with open(local_path, encoding="utf-8") as fh:
            active_stack[-1]["artifacts"][rel_key] = fh.read()

    fake_mlflow.active_run.return_value = None
    fake_mlflow.start_run.side_effect = _start_run
    fake_mlflow.set_tags.side_effect = lambda tags: active_stack[-1]["tags"].update(
        {k: str(v) for k, v in tags.items()}
    )
    fake_mlflow.log_artifact.side_effect = _log_artifact

    class _FakeClient:
        def get_experiment_by_name(self, name: str):
            return types.SimpleNamespace(experiment_id=name, lifecycle_stage="active")

    fake_tracking.MlflowClient = _FakeClient

    stub_mods = {"mlflow": fake_mlflow, "mlflow.tracking": fake_tracking}
    if "requests" not in sys.modules:
        req_mod = types.ModuleType("requests")
        req_mod.Session = type("_StubSession", (), {"send": lambda self, req, **kw: None})
        stub_mods["requests"] = req_mod

    env = {"ASSET_LOADER": "mlflow", "MLFLOW_TRACKING_URI": "http://mlflow.test"}
    with mock.patch.dict(sys.modules, stub_mods), mock.patch.dict(os.environ, env, clear=False):
        import loaders.default_asset_loader as dloader_mod
        import loaders.mlflow_asset_loader as mloader_mod
        import services.fetch_reports as fetch_reports_mod

        mloader_mod.mlflow = fake_mlflow
        mloader_mod.MlflowClient = _FakeClient
        importlib.reload(fetch_reports_mod)

        def _fake_download(self_loader, asset_file_path: str, experiment_name: str = None, asset_tags: dict = None, **_kwargs):
            for rec in reversed(stored_runs):
                if experiment_name and rec["experiment_id"] != experiment_name:
                    continue
                if asset_tags and not all(rec["tags"].get(k) == str(v) for k, v in asset_tags.items()):
                    continue
                if asset_file_path in rec["artifacts"]:
                    return rec["artifacts"][asset_file_path]
            raise FileNotFoundError(f"404 Not Found: {asset_file_path}")

        with mock.patch.object(dloader_mod, "DefaultAssetLoader", dloader_mod.DefaultAssetLoader), \
             mock.patch.object(mloader_mod.MlFlowAssetLoader, "download", _fake_download):
            # Restore the real loader for this test without leaking it to offline tests.
            importlib.reload(dloader_mod)
            with mock.patch.object(fetch_reports_mod, "DefaultAssetLoader", dloader_mod.DefaultAssetLoader):
                yield dloader_mod, mloader_mod, fetch_reports_mod


class TestBranchSlugs(unittest.TestCase):
    @staticmethod
    def _slug(repo_url: str, branch: str | None = "master") -> str:
        return generate_slug_from_repo(repo_url, branch)

    def _assert_safe_single_segment_slug(self, slug: str) -> None:
        self.assertTrue(slug)
        self.assertNotIn("/", slug)
        self.assertNotIn("\\", slug)
        self.assertNotIn("..", slug)
        self.assertFalse(slug.startswith("."), f"slug starts with dot: {slug!r}")
        self.assertFalse(slug.endswith("."), f"slug ends with dot: {slug!r}")
        self.assertEqual(os.path.basename(slug), slug)
        self.assertLessEqual(len(slug), 200)
        self.assertRegex(slug, r"^[A-Za-z0-9:@._-]+$")

    def test_clean_single_segment_branches_remain_unchanged(self):
        cases = [
            ("https://github.com/celery/celery.git", "main", "celery-celery-main"),
            ("https://github.com/celery/celery", "master", "celery-celery-master"),
            ("https://github.com/celery/celery", "v2.5.5", "celery-celery-v2.5.5"),
            ("https://github.com/org/repo", "feature_1-rc2", "org-repo-feature_1-rc2"),
            ("git@github.com:celery/celery.git", "main", "git@github.com:celery-celery-main"),
        ]
        for repo_url, branch, expected in cases:
            with self.subTest(repo_url=repo_url, branch=branch):
                self.assertEqual(self._slug(repo_url, branch), expected)

    def test_slash_and_torture_branches_produce_safe_exact_slugs(self):
        self.assertEqual(self._slug(GITLAB_URL, SLASH_BRANCH), EXPECTED_SLASH_SLUG)
        self.assertEqual(self._slug(MONOREPO_URL, TORTURE_BRANCH), EXPECTED_TORTURE_SLUG)
        self.assertEqual(self._slug(f"{MONOREPO_URL}.git/", TORTURE_BRANCH), EXPECTED_TORTURE_SLUG)

        for branch in (
            SLASH_BRANCH,
            TORTURE_BRANCH,
            "feature/" + ("x" * 260),
            "-.--./b.lock.not",
            "feature/ümlaut",
        ):
            with self.subTest(branch=branch):
                slug = self._slug(MONOREPO_URL, branch)
                self._assert_safe_single_segment_slug(slug)
                derived_filename = f"data_generation_result_{slug}_javascript_config.json"
                self.assertLessEqual(len(derived_filename.encode("utf-8")), 255)

    def test_whitespace_and_blank_branches_normalize_consistently(self):
        self.assertEqual(self._slug(GITLAB_URL, "  rj/bl15.1/redhat  "), EXPECTED_SLASH_SLUG)
        self.assertEqual(
            self._slug("https://github.com/celery/celery.git", " main "),
            "celery-celery-main",
        )
        for blank in ("", "   ", None):
            with self.subTest(blank=blank):
                self.assertEqual(
                    self._slug("https://github.com/celery/celery.git", blank),
                    "celery-celery-master",
                )
                self.assertEqual(
                    generate_multi_repo_slug(
                        [{"git_repo": "https://github.com/org/svc-a.git", "git_branch": blank}]
                    ),
                    "multi-repo-svc-a-main",
                )

        fake_graphrag = types.SimpleNamespace(DependencyAnalyzer=mock.MagicMock())
        with _in_memory_mlflow_env(), mock.patch.dict(
            sys.modules, {"utils.graphrag_utils": fake_graphrag}
        ):
            import utils.loader_utils as loader_utils_mod

            seen_slugs: list[str | None] = []
            with mock.patch.object(
                loader_utils_mod,
                "download_result_directory",
                side_effect=lambda **kw: seen_slugs.append(kw.get("git_slug")),
            ), mock.patch.dict(os.environ, {"GIT_BRANCH": ""}, clear=False):
                loader_utils_mod.download_graphrag_output_directory(
                    graphrag_source_path="/tmp/gr",
                    pipeline_run_id="run-1",
                    git_repo="https://github.com/celery/celery.git",
                    git_branch="",
                )
            self.assertEqual(seen_slugs, ["celery-celery-main"])

    def test_sibling_branches_do_not_collide(self):
        torture_variants = [
            "a.-/-.-/b.lock.not/-.--./z-",
            "a.-/-.-/b.lock.not/-.--./z",
            "a.--/-./b.lock.not/-.--./z-",
            "a.---.--b.lock.not--.--.-z-",
        ]
        slugs = [self._slug(MONOREPO_URL, b) for b in torture_variants]
        self.assertEqual(len(set(slugs)), len(torture_variants), f"Colliding slugs: {slugs}")

        self.assertNotEqual(
            self._slug(GITLAB_URL, "rj/bl15.1/redhat"),
            self._slug(GITLAB_URL, "rj-bl15.1-redhat"),
        )

        long_a = "feature/" + ("x" * 240) + "a"
        long_b = "feature/" + ("x" * 240) + "b"
        self.assertNotEqual(
            self._slug(MONOREPO_URL, long_a),
            self._slug(MONOREPO_URL, long_b),
        )

    def test_sanitize_slug_and_multi_repo_slug_handle_torture_branches(self):
        self.assertEqual(sanitize_slug("-..-"), "")
        self.assertEqual(sanitize_slug("-.-"), "")
        self.assertEqual(sanitize_slug("..foo..bar.."), "foo.bar")

        self.assertEqual(
            generate_multi_repo_slug(
                [{"git_repo": "https://github.com/org/svc-a.git", "git_branch": "main"}]
            ),
            "multi-repo-svc-a-main",
        )

        multi_a = generate_multi_repo_slug(
            [{"git_repo": MONOREPO_URL, "git_branch": "a.-/-.-/b.lock.not/-.--./z-"}]
        )
        multi_b = generate_multi_repo_slug(
            [{"git_repo": MONOREPO_URL, "git_branch": "a.--/-./b.lock.not/-.--./z-"}]
        )
        self._assert_safe_single_segment_slug(multi_a)
        self._assert_safe_single_segment_slug(multi_b)
        self.assertNotEqual(multi_a, multi_b)

    def test_single_segment_urls_and_fallbacks_match_canonical_slug(self):
        with _in_memory_mlflow_env() as (_dloader, mloader_mod, _fetch_reports):
            import indexes as ui_indexes

            for blocked in (False, True):
                ctx = (
                    mock.patch.dict(sys.modules, {"utils.code_utils": None})
                    if blocked
                    else contextlib.nullcontext()
                )
                with self.subTest(code_utils_blocked=blocked), ctx:
                    self.assertEqual(
                        mloader_mod._repo_slug(MONOREPO_URL, TORTURE_BRANCH),
                        EXPECTED_TORTURE_SLUG,
                    )
                    self.assertEqual(
                        ui_indexes._slug_for(MONOREPO_URL, TORTURE_BRANCH),
                        EXPECTED_TORTURE_SLUG,
                    )
                    self.assertEqual(
                        mloader_mod._repo_slug(SINGLE_SEGMENT_URL, SLASH_BRANCH),
                        EXPECTED_SINGLE_SEGMENT_SLUG,
                    )
                    self.assertEqual(
                        ui_indexes._slug_for(SINGLE_SEGMENT_URL, SLASH_BRANCH),
                        EXPECTED_SINGLE_SEGMENT_SLUG,
                    )

    def test_mlflow_report_upload_and_fetch_roundtrip_for_slash_and_torture_branches(self):
        with _in_memory_mlflow_env() as (dloader_mod, _mloader_mod, fetch_reports_mod), \
             tempfile.TemporaryDirectory() as tmpdir:
            loader = dloader_mod.DefaultAssetLoader(namespace="codearcheology")

            for repo_url, branch in ((GITLAB_URL, SLASH_BRANCH), (MONOREPO_URL, TORTURE_BRANCH)):
                with self.subTest(repo_url=repo_url, branch=branch):
                    slug = self._slug(repo_url, branch)
                    expected_md = f"# Migration report for {branch}\n"
                    eval_csv = "question,answer\nq1,a1\n"

                    loader.log_results(
                        os.path.join(tmpdir, f"migration_report_{slug}.md"),
                        dloader_mod.DefaultAssetLoader.get_log_results_artifact_path(
                            dloader_mod.DefaultAssetLoader.RESULTS_PATH_PREFIX_PIPELINES,
                            git_slug=slug,
                            multi_repo=False,
                        ),
                        tags={
                            "git_slug": slug,
                            "multi_repo": str(False),
                            "category": "analysis",
                            "pipeline_run_id": "run-xyz",
                        },
                        content=expected_md,
                    )
                    loader.log_results(
                        os.path.join(tmpdir, f"code_understanding_results_{slug}.csv"),
                        dloader_mod.DefaultAssetLoader.get_log_results_artifact_path(
                            dloader_mod.DefaultAssetLoader.RESULTS_PATH_PREFIX_EVAL,
                            git_slug=slug,
                            multi_repo=False,
                        ),
                        tags={
                            "git_slug": slug,
                            "multi_repo": str(False),
                            "category": "evaluation",
                        },
                        content=eval_csv,
                    )

                    got_md, got_csv, got_slug = fetch_reports_mod.fetch_reports(
                        git_repo=repo_url,
                        git_branch=branch,
                        multi_repo=False,
                        namespace="codearcheology",
                    )
                    self.assertEqual(got_slug, slug)
                    self.assertEqual(got_md, expected_md)
                    self.assertEqual(got_csv, eval_csv)

    def test_provenance_headers_and_stitch_roundtrip_torture_branch_slug(self):
        slug = facts._slug_for(MONOREPO_URL, TORTURE_BRANCH)
        self.assertEqual(slug, EXPECTED_TORTURE_SLUG)

        header_text = (
            f"# This file is located at src/app.py from repository url {MONOREPO_URL}, "
            f"repository slug {slug}, multi_repo false, runtime Python 3.12\n"
            "print('ok')\n"
        )
        parsed = corpus.parse_header(header_text)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.git_slug, EXPECTED_TORTURE_SLUG)

        yaml_doc = (
            f"file_path: src/app.py\n"
            f"git_repo: {MONOREPO_URL}\n"
            f"git_slug: {slug}\n"
            f"multi_repo: false\n"
        )
        parsed_yaml = corpus.parse_header(yaml_doc)
        self.assertIsNotNone(parsed_yaml)
        self.assertEqual(parsed_yaml.git_slug, EXPECTED_TORTURE_SLUG)

        sentence = f"Core service. Repository hosted at {MONOREPO_URL}, slug {slug}. Handles jobs."
        stripped = stitch.REPO_SENTENCE.sub("", sentence)
        self.assertEqual(stripped, "Core service. Handles jobs.")


if __name__ == "__main__":
    unittest.main()
