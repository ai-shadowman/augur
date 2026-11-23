"""Behavioral regression tests for Makefile console deployment and route independence."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[4]


def _find_helm() -> str | None:
    return shutil.which("helm") or (
        "/opt/homebrew/bin/helm" if Path("/opt/homebrew/bin/helm").is_file() else None
    )


def _write_fake_oc(bin_dir: Path, log_path: Path, manifests_path: Path) -> None:
    oc_path = bin_dir / "oc"
    oc_path.write_text(
        textwrap.dedent(
            f"""\
            #!/bin/sh
            printf '%s\\n' "$*" >> "{log_path}"
            case "$1:$2:$3" in
              whoami:*) echo "test-user" ;;
              get:route:console) echo "console-openshift-console.apps.example.com" ;;
              get:route:code-understanding-console) echo "code-understanding-console-test-ns.apps.example.com" ;;
              get:ingress.config:cluster) echo "apps.example.com" ;;
              get:consoles.operator.openshift.io:cluster) echo '["code-understanding-console"]' ;;
              apply:*) cat >> "{manifests_path}" ;;
            esac
            exit 0
            """
        ),
        encoding="utf-8",
    )
    oc_path.chmod(oc_path.stat().st_mode | stat.S_IEXEC)


class TestConsoleInstallRouting(unittest.TestCase):
    def _run_deploy_console_plugin_manifests(
        self, route_enabled: str
    ) -> tuple[list[dict], list[str], str]:
        helm_bin = _find_helm()
        if not helm_bin:
            self.skipTest("helm binary not available")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bin_dir = tmp_dir / "bin"
            bin_dir.mkdir()
            log_path = tmp_dir / "oc.log"
            manifests_path = tmp_dir / "applied.yaml"
            env_file = tmp_dir / ".env"
            env_file.write_text(
                "KFP_NAMESPACE=test-ns\nKFP_IMAGE_REGISTRY=quay.io/test-org\n",
                encoding="utf-8",
            )
            _write_fake_oc(bin_dir, log_path, manifests_path)
            (bin_dir / "helm").symlink_to(helm_bin)

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

            proc = subprocess.run(
                [
                    "make",
                    "-f",
                    str(_REPO_ROOT / "Makefile"),
                    "_deploy-console-plugin-manifests",
                    f"ENV_FILE={env_file}",
                    "CONSOLE_IMG=quay.io/test-org/console-app:latest",
                    "PLUGIN_IMG=quay.io/test-org/console-plugin:latest",
                    f"CONSOLE_ROUTE_ENABLED={route_enabled}",
                    "AUGUR_GIT_REPO_URL=https://github.com/org/augur.git",
                    "AUGUR_GIT_REPO_BRANCH=main",
                    "CLUSTER_DOMAIN=apps.example.com",
                ],
                cwd=str(_REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"make failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )

            applied_yaml = manifests_path.read_text(encoding="utf-8") if manifests_path.exists() else ""
            # Other test modules replace yaml globally; parse with the real package in a fresh process.
            parsed = subprocess.run(
                [sys.executable, "-c", "import json, sys, yaml; json.dump(list(yaml.safe_load_all(sys.stdin)), sys.stdout)"],
                input=applied_yaml, capture_output=True, text=True, check=True,
            )
            docs = [d for d in json.loads(parsed.stdout) if isinstance(d, dict)]
            oc_commands = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
            return docs, oc_commands, proc.stdout

    def test_route_disabled_still_renders_console_deployment_and_service(self):
        docs, oc_commands, stdout = self._run_deploy_console_plugin_manifests("false")
        resources = {(d.get("kind"), (d.get("metadata") or {}).get("name")) for d in docs}

        self.assertIn(("Deployment", "code-understanding-console"), resources)
        self.assertIn(("Service", "code-understanding-console"), resources)
        self.assertNotIn(("Route", "code-understanding-console"), resources)
        self.assertFalse(any(d.get("kind") == "Route" for d in docs))
        self.assertIn(("Deployment", "code-understanding-console-plugin"), resources)
        self.assertIn(("Deployment", "code-understanding-plugin-api"), resources)
        self.assertIn(("ConsolePlugin", "code-understanding-console"), resources)

        self.assertIn(
            "delete route code-understanding-console -n test-ns --ignore-not-found=true",
            oc_commands,
        )
        self.assertIn(
            "rollout restart deployment/code-understanding-console -n test-ns",
            oc_commands,
        )
        self.assertIn(
            "rollout status deployment/code-understanding-console -n test-ns --timeout=300s",
            oc_commands,
        )
        self.assertFalse(any("get route code-understanding-console" in c for c in oc_commands))
        self.assertNotIn("Open console app via Route:", stdout)

    def test_route_enabled_renders_console_and_route(self):
        docs, oc_commands, stdout = self._run_deploy_console_plugin_manifests("true")
        resources = {(d.get("kind"), (d.get("metadata") or {}).get("name")) for d in docs}

        self.assertIn(("Deployment", "code-understanding-console"), resources)
        self.assertIn(("Service", "code-understanding-console"), resources)
        self.assertIn(("Route", "code-understanding-console"), resources)
        self.assertIn(("Deployment", "code-understanding-console-plugin"), resources)
        self.assertIn(("Deployment", "code-understanding-plugin-api"), resources)

        self.assertNotIn(
            "delete route code-understanding-console -n test-ns --ignore-not-found=true",
            oc_commands,
        )
        self.assertIn(
            "rollout restart deployment/code-understanding-console -n test-ns",
            oc_commands,
        )
        self.assertIn(
            "rollout status deployment/code-understanding-console -n test-ns --timeout=300s",
            oc_commands,
        )
        self.assertIn("Open console app via Route:", stdout)


if __name__ == "__main__":
    unittest.main()
