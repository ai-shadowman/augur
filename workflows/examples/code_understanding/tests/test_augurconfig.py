"""Offline tests for host-level .augurconfig repo-list configuration and Make recipes."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
MAKEFILE_PATH = REPO_ROOT / "Makefile"
LEGACY_REPO_LIST_REL = "workflows/examples/code_understanding/assets/repos/repo_list1.json"
SUBPROCESS_TIMEOUT_S = 30

EXPECTED_PUBLIC_REPOS = [
    {
        "git_repo": "https://github.com/kfrankli/northpolesouthern-timetable",
        "git_branch": "main",
    },
    {
        "git_repo": "https://github.com/kfrankli/northpolesouthern-train",
        "git_branch": "main",
    },
]


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _create_fake_clis(bin_dir: Path) -> None:
    python_shebang = f"#!{sys.executable}\n"

    fake_oc = python_shebang + textwrap.dedent(
        """\
        import json
        import os
        import sys

        args = sys.argv[1:]
        log_path = os.environ["FAKE_CLI_LOG"]
        entry = {"cmd": "oc", "argv": args}

        if len(args) >= 2 and args[0] == "set" and args[1] == "data":
            for arg in args[2:]:
                if arg.startswith("--from-file=GIT_REPO_LIST_CONTENTS="):
                    file_path = arg.split("=", 2)[2]
                    entry["repo_list_file"] = file_path
                    if os.path.isfile(file_path):
                        with open(file_path, "r", encoding="utf-8") as fh:
                            entry["repo_list_contents"] = fh.read()

        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\\n")

        if (
            os.environ.get("FAKE_OC_FAIL_SET_DATA") == "1"
            and len(args) >= 2
            and args[0] == "set"
            and args[1] == "data"
            and any(a.startswith("--from-file=GIT_REPO_LIST_CONTENTS=") for a in args)
        ):
            sys.stderr.write("simulated oc set data failure\\n")
            sys.exit(1)

        if args and args[0] == "apply" and "-f" in args:
            sys.stdin.read()

        sys.exit(0)
        """
    )

    fake_helm = python_shebang + textwrap.dedent(
        """\
        import json
        import os
        import sys

        log_path = os.environ["FAKE_CLI_LOG"]
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"cmd": "helm", "argv": sys.argv[1:]}) + "\\n")

        sys.stdout.write("apiVersion: batch/v1\\nkind: Job\\n")
        sys.exit(0)
        """
    )

    _write_executable(bin_dir / "oc", fake_oc)
    _write_executable(bin_dir / "helm", fake_helm)


def _read_cli_log(log_path: Path) -> list[dict]:
    if not log_path.exists():
        return []
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def _set_data_repo_calls(calls: list[dict]) -> list[dict]:
    return [
        c
        for c in calls
        if c["cmd"] == "oc"
        and c["argv"][:2] == ["set", "data"]
        and any(a.startswith("--from-file=GIT_REPO_LIST_CONTENTS=") for a in c["argv"])
    ]


class TestAugurconfigFiles(unittest.TestCase):
    """Verify behavioral git ignore rules for .augurconfig."""

    def test_gitignore_protects_active_and_custom_augurconfig_files(self):
        ignored_paths = [
            ".augurconfig/repo_list.json",
            ".augurconfig/private_team.json",
            ".augurconfig/local_settings.yaml",
        ]
        tracked_allowed_paths = [
            ".augurconfig/repo_list.example.json",
            ".augurconfig/future.example.json",
            ".augurconfig/README.md",
        ]

        for rel_path in ignored_paths:
            with self.subTest(ignored=rel_path):
                res = subprocess.run(
                    ["git", "check-ignore", "--no-index", "-q", rel_path],
                    cwd=REPO_ROOT,
                    check=False,
                    timeout=SUBPROCESS_TIMEOUT_S,
                )
                self.assertEqual(res.returncode, 0, f"{rel_path} should be ignored by .gitignore")

        for rel_path in tracked_allowed_paths:
            with self.subTest(allowed=rel_path):
                res = subprocess.run(
                    ["git", "check-ignore", "--no-index", "-q", rel_path],
                    cwd=REPO_ROOT,
                    check=False,
                    timeout=SUBPROCESS_TIMEOUT_S,
                )
                self.assertEqual(
                    res.returncode, 1, f"{rel_path} should NOT be ignored by .gitignore"
                )


class TestMakefileRepoListConfig(unittest.TestCase):
    """End-to-end offline tests of real Makefile apply-secrets/update-secrets/run-pipelines."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.workdir = Path(self._tmp.name)
        self.bin_dir = self.workdir / "fake_bin"
        self.bin_dir.mkdir()
        _create_fake_clis(self.bin_dir)

        (self.workdir / "Makefile").symlink_to(MAKEFILE_PATH)
        (self.workdir / "workflows").symlink_to(REPO_ROOT / "workflows")
        self.log_path = self.workdir / "cli_calls.jsonl"
        self.addCleanup(self._tmp.cleanup)

    def _write_env(self, lines: list[str], name: str = "test.env") -> Path:
        env_path = self.workdir / name
        base = ["KFP_NAMESPACE=test-ns"]
        env_path.write_text("\n".join(base + lines) + "\n", encoding="utf-8")
        return env_path

    def _write_json(self, rel_or_abs: str | Path, payload) -> Path:
        target = Path(rel_or_abs)
        if not target.is_absolute():
            target = self.workdir / target
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return target

    def _run_make(
        self,
        target: str,
        env_file: Path,
        cli_vars: dict[str, str] | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> tuple[subprocess.CompletedProcess, list[dict]]:
        if self.log_path.exists():
            self.log_path.unlink()

        env = os.environ.copy()
        for key in (
            "GIT_REPO_LIST",
            "PIPELINE_GIT_REPO_LIST",
            "GIT_REPO_LIST_CONTENTS",
            "PIPELINE_GIT_REPO",
            "PIPELINE_GIT_BRANCH",
            "PIPELINE_RUN_ID",
            "ARGS",
            "KFP_NAMESPACE",
            "FAKE_OC_FAIL_SET_DATA",
        ):
            env.pop(key, None)

        env["PATH"] = f"{self.bin_dir}{os.pathsep}{env.get('PATH', '')}"
        env["FAKE_CLI_LOG"] = str(self.log_path)
        if extra_env:
            env.update(extra_env)

        cmd = [
            "make",
            target,
            f"ENV_FILE={env_file}",
            "AUGUR_GIT_REPO_URL=https://example.com/augur.git",
            "AUGUR_GIT_REPO_BRANCH=main",
            "CLUSTER_DOMAIN=apps.test.local",
        ]
        for key, value in (cli_vars or {}).items():
            cmd.append(f"{key}={value}")

        res = subprocess.run(
            cmd,
            cwd=self.workdir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )
        return res, _read_cli_log(self.log_path)

    def test_apply_secrets_and_update_secrets_load_canonical_active_file(self):
        active = [{"git_repo": "https://example.com/org/canonical", "git_branch": "main"}]
        self._write_json(".augurconfig/repo_list.json", active)
        env_file = self._write_env(["GIT_REPO_LIST=.augurconfig/repo_list.json"])

        for target in ("apply-secrets", "update-secrets"):
            with self.subTest(target=target):
                res, calls = self._run_make(target, env_file)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(uploads[0]["repo_list_file"], ".augurconfig/repo_list.json")
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), active)

    def test_run_pipelines_loads_canonical_active_file_and_preserves_focal_vars(self):
        active = [{"git_repo": "https://example.com/org/focal", "git_branch": "develop"}]
        self._write_json(".augurconfig/repo_list.json", active)
        env_file = self._write_env(["GIT_REPO_LIST=.augurconfig/repo_list.json"])

        res, calls = self._run_make(
            "run-pipelines",
            env_file,
            cli_vars={
                "ARGS": "--single-repo-with-context",
                "PIPELINE_GIT_REPO": "https://example.com/org/focal",
                "PIPELINE_GIT_BRANCH": "develop",
                "PIPELINE_RUN_ID": "run-123",
            },
        )
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

        uploads = _set_data_repo_calls(calls)
        self.assertEqual(len(uploads), 1)
        self.assertEqual(uploads[0]["repo_list_file"], ".augurconfig/repo_list.json")
        self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), active)

        patch_payloads = [
            " ".join(c["argv"]) for c in calls if c["cmd"] == "oc" and c["argv"][:1] == ["patch"]
        ]
        self.assertTrue(any("https://example.com/org/focal" in p for p in patch_payloads))
        self.assertTrue(any("develop" in p for p in patch_payloads))
        self.assertTrue(any("run-123" in p for p in patch_payloads))
        self.assertTrue(any(c["cmd"] == "helm" for c in calls))

    def test_precedence_pipeline_override_and_make_cli_beat_dotenv(self):
        env_repos = [{"git_repo": "https://example.com/org/from-env", "git_branch": "main"}]
        cli_git_repos = [{"git_repo": "https://example.com/org/from-cli-git", "git_branch": "main"}]
        env_pipe_repos = [{"git_repo": "https://example.com/org/from-env-pipe", "git_branch": "main"}]
        cli_pipe_repos = [{"git_repo": "https://example.com/org/from-cli-pipe", "git_branch": "main"}]

        self._write_json("env_list.json", env_repos)
        self._write_json("cli_git.json", cli_git_repos)
        self._write_json("env_pipe.json", env_pipe_repos)
        self._write_json("cli_pipe.json", cli_pipe_repos)

        for target in ("apply-secrets", "run-pipelines"):
            with self.subTest(target=target, case="cli_git_beats_dotenv_git"):
                env_file = self._write_env(["GIT_REPO_LIST=env_list.json"])
                res, calls = self._run_make(target, env_file, cli_vars={"GIT_REPO_LIST": "cli_git.json"})
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), cli_git_repos)

            with self.subTest(target=target, case="dotenv_pipeline_beats_dotenv_git"):
                env_file = self._write_env(
                    ["GIT_REPO_LIST=env_list.json", "PIPELINE_GIT_REPO_LIST=env_pipe.json"]
                )
                res, calls = self._run_make(target, env_file)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), env_pipe_repos)

            with self.subTest(target=target, case="cli_pipeline_beats_dotenv_pipeline_and_cli_git"):
                env_file = self._write_env(
                    ["GIT_REPO_LIST=env_list.json", "PIPELINE_GIT_REPO_LIST=env_pipe.json"]
                )
                res, calls = self._run_make(
                    target,
                    env_file,
                    cli_vars={
                        "GIT_REPO_LIST": "cli_git.json",
                        "PIPELINE_GIT_REPO_LIST": "cli_pipe.json",
                    },
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), cli_pipe_repos)

    def test_external_legacy_and_paths_with_spaces_are_preserved(self):
        with tempfile.TemporaryDirectory() as ext_tmp:
            spaced_path = Path(ext_tmp) / "team configs" / "my repo list.json"
            spaced_repos = [{"git_repo": "https://example.com/org/spaced", "git_branch": "main"}]
            self._write_json(spaced_path, spaced_repos)

            for target in ("apply-secrets", "run-pipelines"):
                with self.subTest(target=target, case="dotenv_external_path_with_spaces"):
                    env_file = self._write_env([f'GIT_REPO_LIST="{spaced_path}"'])
                    res, calls = self._run_make(target, env_file)
                    self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                    uploads = _set_data_repo_calls(calls)
                    self.assertEqual(len(uploads), 1)
                    self.assertEqual(uploads[0]["repo_list_file"], str(spaced_path))
                    self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), spaced_repos)

                with self.subTest(target=target, case="cli_pipeline_path_with_spaces"):
                    env_file = self._write_env([])
                    res, calls = self._run_make(
                        target,
                        env_file,
                        cli_vars={"PIPELINE_GIT_REPO_LIST": str(spaced_path)},
                    )
                    self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                    uploads = _set_data_repo_calls(calls)
                    self.assertEqual(len(uploads), 1)
                    self.assertEqual(uploads[0]["repo_list_file"], str(spaced_path))

                with self.subTest(target=target, case="legacy_bundled_path"):
                    env_file = self._write_env([f"GIT_REPO_LIST={LEGACY_REPO_LIST_REL}"])
                    res, calls = self._run_make(target, env_file)
                    self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                    uploads = _set_data_repo_calls(calls)
                    self.assertEqual(len(uploads), 1)
                    self.assertEqual(uploads[0]["repo_list_file"], LEGACY_REPO_LIST_REL)
                    self.assertEqual(
                        json.loads(uploads[0]["repo_list_contents"]), EXPECTED_PUBLIC_REPOS
                    )

    def test_cli_paths_preserve_literal_dollars_and_embedded_quotes(self):
        fallback_repos = [{"git_repo": "https://example.com/org/fallback", "git_branch": "main"}]
        dollar_repos = [{"git_repo": "https://example.com/org/literal-dollar", "git_branch": "main"}]
        quoted_repos = [{"git_repo": "https://example.com/org/quoted-dollar", "git_branch": "main"}]

        self._write_json("env_fallback.json", fallback_repos)
        self._write_json("literal$repo.json", dollar_repos)
        self._write_json('quoted"repo$name.json', quoted_repos)

        for target in ("apply-secrets", "run-pipelines"):
            with self.subTest(target=target, case="pipeline_cli_literal_dollar"):
                env_file = self._write_env(
                    [
                        "GIT_REPO_LIST=env_fallback.json",
                        "PIPELINE_GIT_REPO_LIST=env_fallback.json",
                    ]
                )
                res, calls = self._run_make(
                    target,
                    env_file,
                    cli_vars={"PIPELINE_GIT_REPO_LIST": "literal$$repo.json"},
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(uploads[0]["repo_list_file"], "literal$repo.json")
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), dollar_repos)

            with self.subTest(target=target, case="git_cli_embedded_quote_and_dollar"):
                env_file = self._write_env(["GIT_REPO_LIST=env_fallback.json"])
                res, calls = self._run_make(
                    target,
                    env_file,
                    cli_vars={"GIT_REPO_LIST": 'quoted"repo$$name.json'},
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(uploads[0]["repo_list_file"], 'quoted"repo$name.json')
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), quoted_repos)

            with self.subTest(target=target, case="pipeline_cli_embedded_quote_and_dollar"):
                env_file = self._write_env(
                    [
                        "GIT_REPO_LIST=env_fallback.json",
                        "PIPELINE_GIT_REPO_LIST=env_fallback.json",
                    ]
                )
                res, calls = self._run_make(
                    target,
                    env_file,
                    cli_vars={"PIPELINE_GIT_REPO_LIST": 'quoted"repo$$name.json'},
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(uploads[0]["repo_list_file"], 'quoted"repo$name.json')
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), quoted_repos)

    def test_unset_vars_use_root_active_default_when_present(self):
        default_repos = [{"git_repo": "https://example.com/org/default-active", "git_branch": "main"}]
        self._write_json(".augurconfig/repo_list.json", default_repos)
        env_file = self._write_env([])

        for target in ("apply-secrets", "run-pipelines"):
            with self.subTest(target=target):
                res, calls = self._run_make(target, env_file)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(uploads[0]["repo_list_file"], ".augurconfig/repo_list.json")
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), default_repos)

    def test_unset_vars_without_active_file_preserve_no_list_mode_and_ignore_example(self):
        # Even if repo_list.example.json exists in .augurconfig/, it must never be auto-loaded.
        self._write_json(".augurconfig/repo_list.example.json", EXPECTED_PUBLIC_REPOS)
        env_file = self._write_env([])

        for target in ("apply-secrets", "run-pipelines"):
            with self.subTest(target=target):
                res, calls = self._run_make(target, env_file, cli_vars={"ARGS": "--single-repo"})
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                self.assertEqual(_set_data_repo_calls(calls), [])
                combined = res.stdout + res.stderr
                self.assertIn(".augurconfig/repo_list.json", combined)

    def test_valid_empty_array_optional_branch_and_no_credential_logging(self):
        secret_token = "ghp_super_secret_do_not_log_987654321"
        minimal_and_private = [
            {"git_repo": "https://example.com/org/no-branch-field"},
            {
                "git_repo": "https://example.com/org/private-repo",
                "git_branch": "release/1.0",
                "git_username": "ci-bot",
                "git_token": secret_token,
                "custom_metadata": {"team": "platform"},
            },
        ]
        self._write_json("empty_array.json", [])
        self._write_json("private_and_optional.json", minimal_and_private)

        for target in ("apply-secrets", "run-pipelines"):
            with self.subTest(target=target, case="valid_empty_json_array"):
                env_file = self._write_env(["GIT_REPO_LIST=empty_array.json"])
                res, calls = self._run_make(target, env_file)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), [])

            with self.subTest(target=target, case="optional_branch_extra_fields_no_secret_leak"):
                env_file = self._write_env(["GIT_REPO_LIST=private_and_optional.json"])
                res, calls = self._run_make(target, env_file)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                uploads = _set_data_repo_calls(calls)
                self.assertEqual(len(uploads), 1)
                self.assertEqual(json.loads(uploads[0]["repo_list_contents"]), minimal_and_private)
                combined = res.stdout + res.stderr
                self.assertNotIn(secret_token, combined)
                self.assertNotIn("no-branch-field", combined)

    def test_missing_explicit_paths_fail_before_cluster_mutations_without_fallback(self):
        self._write_json(".augurconfig/repo_list.example.json", EXPECTED_PUBLIC_REPOS)
        self._write_json("valid_fallback.json", EXPECTED_PUBLIC_REPOS)

        for target in ("apply-secrets", "run-pipelines"):
            with self.subTest(target=target, case="missing_canonical_active_file_prints_copy_hint"):
                (self.workdir / ".augurconfig" / "repo_list.json").unlink(missing_ok=True)
                env_file = self._write_env(["GIT_REPO_LIST=.augurconfig/repo_list.json"])
                res, calls = self._run_make(target, env_file)
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(calls, [], f"Expected zero oc/helm calls before preflight, got: {calls}")
                combined = res.stdout + res.stderr
                self.assertIn(".augurconfig/repo_list.example.json", combined)

            with self.subTest(target=target, case="missing_pipeline_override_never_falls_back"):
                self._write_json(".augurconfig/repo_list.json", EXPECTED_PUBLIC_REPOS)
                env_file = self._write_env(["GIT_REPO_LIST=valid_fallback.json"])
                res, calls = self._run_make(
                    target,
                    env_file,
                    cli_vars={"PIPELINE_GIT_REPO_LIST": "does_not_exist.json"},
                )
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(calls, [], f"Expected zero oc/helm calls before preflight, got: {calls}")
                self.assertIn("does_not_exist.json", res.stdout + res.stderr)

            with self.subTest(target=target, case="missing_explicit_git_repo_list_never_falls_back"):
                self._write_json(".augurconfig/repo_list.json", EXPECTED_PUBLIC_REPOS)
                env_file = self._write_env(["GIT_REPO_LIST=missing_external.json"])
                res, calls = self._run_make(target, env_file)
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(calls, [], f"Expected zero oc/helm calls before preflight, got: {calls}")
                self.assertIn("missing_external.json", res.stdout + res.stderr)

    def test_invalid_repo_list_files_fail_before_cluster_mutations(self):
        (self.workdir / ".augurconfig").mkdir(exist_ok=True)
        secret_marker = "ghp_invalid_file_secret_marker_12345"

        invalid_files: dict[str, str] = {
            "empty.json": "",
            "whitespace.json": "   \n\t ",
            "malformed.json": f'[{{"git_repo": "https://example.com/a", "git_token": "{secret_marker}",}}]',
            "json_object.json": '{"git_repo": "https://example.com/a"}',
            "non_object_entry.json": '["https://example.com/a"]',
            "missing_git_repo.json": '[{"git_branch": "main"}]',
            "blank_git_repo.json": '[{"git_repo": "   "}]',
            "non_string_git_repo.json": '[{"git_repo": 123}]',
            "blank_git_branch.json": '[{"git_repo": "https://example.com/a", "git_branch": "  "}]',
            "non_string_git_branch.json": '[{"git_repo": "https://example.com/a", "git_branch": 42}]',
        }
        for filename, raw in invalid_files.items():
            (self.workdir / filename).write_text(raw, encoding="utf-8")

        cases = list(invalid_files.keys()) + [".augurconfig"]

        for target in ("apply-secrets", "run-pipelines"):
            for path_arg in cases:
                with self.subTest(target=target, invalid=path_arg):
                    env_file = self._write_env([f"GIT_REPO_LIST={path_arg}"])
                    res, calls = self._run_make(target, env_file)
                    self.assertNotEqual(res.returncode, 0, f"Expected failure for {path_arg}")
                    self.assertEqual(
                        calls,
                        [],
                        f"Expected zero oc/helm calls for invalid {path_arg}, got: {calls}",
                    )
                    self.assertNotIn(secret_marker, res.stdout + res.stderr)

    def test_secret_upload_failure_propagates_and_blocks_pipeline_submission(self):
        self._write_json(".augurconfig/repo_list.json", EXPECTED_PUBLIC_REPOS)
        env_file = self._write_env(["GIT_REPO_LIST=.augurconfig/repo_list.json"])

        with self.subTest(target="apply-secrets"):
            res, calls = self._run_make(
                "apply-secrets",
                env_file,
                extra_env={"FAKE_OC_FAIL_SET_DATA": "1"},
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertEqual(len(_set_data_repo_calls(calls)), 1)
            self.assertFalse(
                any(c["cmd"] == "oc" and c["argv"][:1] == ["patch"] for c in calls),
                "apply-secrets must abort after oc set data fails",
            )

        with self.subTest(target="run-pipelines"):
            res, calls = self._run_make(
                "run-pipelines",
                env_file,
                extra_env={"FAKE_OC_FAIL_SET_DATA": "1"},
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertEqual(len(_set_data_repo_calls(calls)), 1)
            self.assertFalse(
                any(c["cmd"] == "helm" for c in calls),
                "run-pipelines must not submit pipeline job when secret upload fails",
            )
            self.assertFalse(
                any(c["cmd"] == "oc" and c["argv"][:1] in (["apply"], ["logs"]) for c in calls),
                "run-pipelines must not apply/tail job when secret upload fails",
            )


if __name__ == "__main__":
    unittest.main()
