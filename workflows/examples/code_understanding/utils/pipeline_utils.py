import os
import re
from urllib.parse import urlparse


def uses_jupyter_runtime():
    """Returns True if the current process is running inside a Jupyter notebook."""
    try:
        from IPython import get_ipython
        return get_ipython() is not None
    except ImportError:
        return False


def _running_in_kubernetes_pod() -> bool:
    """Returns True if the process is running inside a Kubernetes pod."""
    return os.path.exists("/var/run/secrets/kubernetes.io/serviceaccount/token")


def uses_kfp():
    """Returns True if KFP is installed and the process is not running in a Jupyter notebook."""
    try:
        if uses_jupyter_runtime():
            return False
        import kfp  # noqa: F401
        return True
    except ImportError:
        return False


def get_pipeline_run_id(allow_generate: bool = False) -> str | None:
    """Returns a stable identifier for the current pipeline run.

    - Checks ``PIPELINE_RUN_ID`` or ``_AGENTMESH_PIPELINE_RUN_ID`` if already set.
    - KFP (RHOAI): checks ``KFP_RUN_ID`` or reads the ``pipeline/runid`` pod label via
      ``get_kfp_run_id()``.
    - Local/non-KFP: when ``allow_generate=True``, a UUID is generated once per process
      and cached in ``_AGENTMESH_PIPELINE_RUN_ID``.
    """
    if explicit_id := os.environ.get("PIPELINE_RUN_ID", "").strip():
        return explicit_id

    if "_AGENTMESH_PIPELINE_RUN_ID" in os.environ:
        return os.environ["_AGENTMESH_PIPELINE_RUN_ID"]

    try:
        from utils.kubeflow_utils import get_kfp_run_id

        pipeline_run_id = get_kfp_run_id()
        if pipeline_run_id:
            os.environ["_AGENTMESH_PIPELINE_RUN_ID"] = pipeline_run_id
            return pipeline_run_id
    except Exception:
        pass

    if os.getenv("KFP_POD_NAME") and uses_kfp() and _running_in_kubernetes_pod():
        raise RuntimeError(
            "Running in KFP but could not read the pipeline/runid pod label. "
            "Ensure KFP_RUN_ID or KFP_POD_NAME and KFP_NAMESPACE are set."
        )

    if allow_generate:
        import uuid

        generated = str(uuid.uuid4())
        if os.environ.get("AUGUR_SERVER_MODE") == "1":
            return generated
        os.environ["_AGENTMESH_PIPELINE_RUN_ID"] = generated
        return generated

    return None


_MLFLOW_SESSION_PATCHED = False


def escape_mlflow_filter_value(value: object) -> str:
    """Escapes backslashes and single quotes for MLflow filter strings."""
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


def is_mlflow_tracking_request(request_url: str | None) -> bool:
    """Return True only when the request targets the configured MLFLOW_TRACKING_URI."""
    tracking_uri = (os.environ.get("MLFLOW_TRACKING_URI") or "").strip()
    if not tracking_uri or not tracking_uri.startswith(("http://", "https://")):
        return True
    if not request_url:
        return False
    from urllib.parse import urlparse

    req_parsed = urlparse(str(request_url))
    trk_parsed = urlparse(tracking_uri)
    if not req_parsed.netloc or not trk_parsed.netloc:
        return False
    return req_parsed.netloc.lower() == trk_parsed.netloc.lower()


def patch_mlflow_session_forwarded_token() -> None:
    """Patches requests.Session.send once to attach X-Forwarded-Access-Token strictly for MLflow."""
    global _MLFLOW_SESSION_PATCHED
    if _MLFLOW_SESSION_PATCHED:
        return
    import requests

    _orig_send = requests.Session.send

    def _send_with_forwarded_token(self, request, **kwargs):
        token = os.environ.get("MLFLOW_TRACKING_TOKEN")
        if token and is_mlflow_tracking_request(getattr(request, "url", None)):
            request.headers["X-Forwarded-Access-Token"] = token
        return _orig_send(self, request, **kwargs)

    requests.Session.send = _send_with_forwarded_token
    _MLFLOW_SESSION_PATCHED = True


MAX_GIT_SLUG_LEN = 200
_MAX_REPO_PREFIX_LEN = 150
_CLEAN_BRANCH_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _fnv1a_32_hex(text: str) -> str:
    # Matches ui/static/app.js fnv1a32Hex so frontend and backend derive identical slugs.
    hash_val = 0x811C9DC5
    for byte in text.encode("utf-8"):
        hash_val = ((hash_val ^ byte) * 0x01000193) & 0xFFFFFFFF
    return f"{hash_val:08x}"


def _is_clean_branch_segment(branch: str, max_len: int) -> bool:
    return (
        bool(branch)
        and len(branch) <= max_len
        and bool(_CLEAN_BRANCH_RE.fullmatch(branch))
        and ".." not in branch
        and not branch.startswith(".")
        and not branch.endswith(".")
    )


def format_branch_slug(
    branch: str | None,
    max_len: int = MAX_GIT_SLUG_LEN,
    default_branch: str = "master",
) -> str:
    """Formats a Git branch into a single-segment, collision-resistant slug component."""
    raw = ("" if branch is None else str(branch)).strip() or default_branch
    if _is_clean_branch_segment(raw, max_len):
        return raw

    digest = _fnv1a_32_hex(raw)
    if max_len <= len(digest):
        return digest[: max(1, max_len)]

    stem_budget = max(0, max_len - len(digest) - 1)
    safe_chars = re.sub(r"[^A-Za-z0-9._-]", "-", raw)
    collapsed_dots = re.sub(r"\.{2,}", ".", safe_chars).strip(".")
    stem = collapsed_dots[:stem_budget].rstrip(".")
    return f"{stem}-{digest}" if stem else digest


def extract_git_owner_and_repo(git_url: str) -> tuple[str, str]:
    path = urlparse(git_url.strip()).path.strip("/")
    parts = path.removesuffix(".git").split("/")
    if len(parts) < 2:
        raise ValueError(f"Could not extract owner and repo from URL: {git_url}")
    return (parts[-2], parts[-1])


def _format_repo_prefix(raw_prefix: str) -> str:
    if len(raw_prefix) <= _MAX_REPO_PREFIX_LEN:
        return raw_prefix
    trimmed = raw_prefix[:140].rstrip(".")
    return f"{trimmed}-{_fnv1a_32_hex(raw_prefix)}-"


def generate_slug_from_repo(repo_url: str, repo_branch: str | None = "master") -> str:
    owner, repo_name = extract_git_owner_and_repo(repo_url)
    prefix = _format_repo_prefix(f"{owner}-{repo_name}-")
    branch_budget = MAX_GIT_SLUG_LEN - len(prefix)
    return f"{prefix}{format_branch_slug(repo_branch, max_len=branch_budget, default_branch='master')}"


def safe_repo_slug(repo_url: str, repo_branch: str | None = "main") -> str:
    """Derives a repository slug, falling back to the repo name for single-segment URLs."""
    cleaned_url = (repo_url or "").strip()
    if not cleaned_url:
        return ""
    branch = ("" if repo_branch is None else str(repo_branch)).strip() or "main"
    try:
        from utils.code_utils import generate_slug_from_repo as _code_slug

        return _code_slug(cleaned_url, branch)
    except Exception:
        pass
    try:
        return generate_slug_from_repo(cleaned_url, branch)
    except ValueError:
        path = urlparse(cleaned_url).path.strip("/").removesuffix(".git")
        parts = [part for part in path.split("/") if part]
        if not parts:
            return ""
        prefix = _format_repo_prefix(f"{parts[-1]}-")
        branch_budget = MAX_GIT_SLUG_LEN - len(prefix)
        return f"{prefix}{format_branch_slug(branch, max_len=branch_budget, default_branch='main')}"


def sanitize_slug(value: str | None) -> str:
    """Sanitizes a project slug or workspace identifier to URL/path-safe characters."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", (value or "").strip().lower())
    cleaned = re.sub(r"\.{2,}", ".", cleaned).strip(".-")
    return cleaned[:120].rstrip(".-")


def resolve_mlflow_prefix(namespace: str | None = None, workspace: str | None = None) -> str:
    """Resolves the MLflow experiment prefix for a given Kubernetes namespace and Project Workspace.

    When ``workspace`` is empty or ``"default"``, returns ``{namespace}`` for backward compatibility.
    When a custom ``workspace`` is active, returns ``{namespace}/{workspace}`` so multiple project
    workspaces inside the same Kubernetes namespace have isolated MLflow experiments.
    """
    ns = (
        namespace
        or os.environ.get("MLFLOW_NAMESPACE")
        or os.environ.get("MLFLOW_WORKSPACE")
        or os.environ.get("KFP_NAMESPACE")
        or "demo"
    ).strip()
    ws_raw = workspace if workspace is not None else os.environ.get("PROJECT_WORKSPACE", "")
    ws = sanitize_slug(ws_raw)
    if ws and ws.lower() != "default":
        return f"{ns}/{ws}"
    return ns


def generate_multi_repo_slug(repo_list: list[dict] | None = None, project_slug: str = "") -> str:
    """Returns an explicit sanitized project_slug or derives a deterministic slug from repo_list."""
    explicit = sanitize_slug(project_slug)
    if explicit:
        return explicit

    if not repo_list:
        return "multi-repo"

    parts = []
    for item in repo_list:
        if isinstance(item, dict) and item.get("git_repo"):
            branch = (item.get("git_branch") or "main").strip() or "main"
            repo_url = item["git_repo"].strip().rstrip("/").removesuffix(".git")
            short_name = repo_url.split("/")[-1] or generate_slug_from_repo(item["git_repo"], branch)
            branch_budget = max(16, 118 - len(short_name))
            branch_slug = format_branch_slug(branch, max_len=branch_budget, default_branch="main")
            parts.append(sanitize_slug(f"{short_name}-{branch_slug}"))
    parts = sorted(filter(None, parts))
    if not parts:
        return "multi-repo"
    combined = "multi-repo-" + "--".join(parts)
    if len(combined) > 120:
        import hashlib

        digest = hashlib.sha1(combined.encode("utf-8")).hexdigest()[:8]
        combined = f"{combined[:110].rstrip('-')}-{digest}"
    return combined
