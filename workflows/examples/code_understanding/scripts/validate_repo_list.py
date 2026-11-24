"""Validate an Augur host repository-list JSON file before uploading to a cluster Secret."""

from __future__ import annotations

import json
import sys


def validate_repo_list_file(path: str) -> str | None:
    """Return None if *path* contains a valid repo list JSON, otherwise an error message.

    Error messages intentionally omit raw file contents and credentials.
    """
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except UnicodeDecodeError:
        return f"ERROR: Repository list {path} is not valid UTF-8."
    except OSError as exc:
        return f"ERROR: Unable to read repository list {path}: {exc.strerror or exc}"

    if not raw.strip():
        return f"ERROR: Repository list file is empty: {path}"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return (
            f"ERROR: Invalid JSON in {path}: "
            f"{exc.msg} (line {exc.lineno}, column {exc.colno})"
        )

    if not isinstance(data, list):
        return f"ERROR: Repository list in {path} must be a JSON array."

    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            return f"ERROR: Entry {idx} in {path} must be a JSON object."

        repo = item.get("git_repo")
        if not isinstance(repo, str) or not repo.strip():
            return (
                f"ERROR: Entry {idx} in {path} must define a non-empty string git_repo."
            )

        if "git_branch" in item:
            branch = item["git_branch"]
            if not isinstance(branch, str) or not branch.strip():
                return (
                    f"ERROR: Entry {idx} in {path} has invalid git_branch "
                    "(must be a non-empty string when present)."
                )

    return None


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not argv[1]:
        sys.stderr.write("Usage: validate_repo_list.py <repo_list.json>\n")
        return 1

    error = validate_repo_list_file(argv[1])
    if error is not None:
        sys.stderr.write(error + "\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
