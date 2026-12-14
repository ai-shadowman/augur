import json
import logging
import os

logging.basicConfig(level=os.environ.get('LOGLEVEL', 'INFO').upper())

from .asset_loader import AssetLoader


class LocalAssetLoader(AssetLoader):
    """Loads an asset from the local assets directory."""

    def __init__(self, namespace: str | None = None, workspace: str | None = None):
        super().__init__(namespace=namespace, workspace=workspace)
        self.asset_base_uri = self._ASSETS_DIR

    def download(self, asset_file_path: str, download_dir: str = None, **kwargs):
        """Downloads and returns the asset from the local assets directory.

        Args:
            asset_file_path: Absolute path to the asset file.
            download_dir: Optional directory path to save the asset.

        Returns:
            The asset content (parsed dict for .json files, str otherwise), or None if not found.
        """
        try:
            asset_uri = os.path.join(self.asset_base_uri, asset_file_path)
            if not os.path.exists(asset_uri):
                logging.info(f"Asset {asset_uri} not found.")
                return None

            with open(asset_uri, "r") as f:
                content = json.load(f) if asset_uri.endswith(".json") else f.read()

            if download_dir is not None:
                os.makedirs(download_dir, exist_ok=True)
                dest_file = os.path.join(download_dir, os.path.basename(asset_uri))
                with open(dest_file, "w") as f:
                    json.dump(content, f) if asset_uri.endswith(".json") else f.write(content)

            return content
        except Exception as e:
            logging.error(f"Error downloading asset {asset_file_path}: {e}")
            raise e

    def download_dir(self, asset_dir_path: str, download_dir: str, **kwargs):
        """Downloads a directory from the local assets directory to a local directory."""
        import shutil
        try:
            source_dir = os.path.join(self.asset_base_uri, asset_dir_path)
            if not os.path.exists(source_dir):
                raise FileNotFoundError(f"Asset directory {source_dir} not found.")

            os.makedirs(download_dir, exist_ok=True)
            shutil.copytree(source_dir, download_dir, dirs_exist_ok=True)
            return True
        except Exception as e:
            logging.error(f"Error downloading asset directory {asset_dir_path}: {e}")
            raise e

    def load_results(
        self,
        download_dir: str,
        artifact_path: str = None,
        tags: dict = None,
        git_slug: str | None = None,
    ):
        """No-op. Local results are already on disk and require no download step."""
        pass

    def log_results(self, results_path: str, artifact_path: str = None, tags: dict = None,
                    content: str = None):
        """Writes content to results_path if provided. No remote logging step."""
        if content is not None and not os.path.isdir(results_path):
            if os.path.dirname(results_path):
                os.makedirs(os.path.dirname(results_path), exist_ok=True)
            with open(results_path, "w") as f:
                f.write(content)

    def register_static_asset(
        self,
        results_path: str,
        artifact_path: str = None,
        tags: dict = None,
        content: str = None,
    ):
        """Delegates to log_results; no experiment distinction for local storage."""
        self.log_results(results_path, artifact_path, tags, content)

    def upload_all_assets(self, assets_dir: str):
        """No-op. Local assets are already on disk and require no upload step."""
        pass

    def upload_prompt(self, prompt_path: str):
        """No-op. Local prompts are read directly from disk."""
        pass

    def load_skill(self, name: str) -> tuple[str, dict]:
        """Loads a skill from assets/prompts/skills/<name>.txt."""
        skill_path = os.path.join(self._PROMPTS_DIR, "skills", f"{name}.txt")
        if not os.path.exists(skill_path):
            raise FileNotFoundError(f"Skill not found: {skill_path}")
        with open(skill_path, "r") as f:
            raw = f.read()
        return self._get_prompt_body_and_metadata(raw)

    def download_prompt(self, prompt_path: str, **kwargs) -> tuple[str, dict]:
        """Reads a prompt template from the local assets directory and renders it with Jinja2."""
        from jinja2 import Template

        asset_uri = os.path.join(self._PROMPTS_DIR, prompt_path + ".txt")
        with open(asset_uri, "r") as f:
            raw = f.read()

        body, meta = self._get_prompt_body_and_metadata(raw)
        return Template(body).render(**kwargs), meta

    def register_enrichments(
        self,
        repo_dir: str | None = None,
        git_slug: str | None = None,
        enrichment_files: dict | None = None,
    ) -> str:
        """Ensures the enrichments directory exists. No remote upload for local storage."""
        if repo_dir is None:
            return "Logged enrichments (local no-op)"
        enrichments_dir = os.path.join(repo_dir, ".enrichments")
        os.makedirs(enrichments_dir, exist_ok=True)
        return f"Logged enrichments from {enrichments_dir}"

    def log_repos(self, run_repos: list) -> None:
        """No-op. Local mode has no backing store; register_enrichments is in-memory only."""
        pass

    def load_run_repos(self, run_id: str | None = None) -> list:
        """Returns the repo list from GIT_REPO_LIST_CONTENTS (local mode has no backing store)."""
        return json.loads(os.getenv("GIT_REPO_LIST_CONTENTS", "[]") or "[]")

    def load_catalog_repos(self) -> list:
        """Returns the repo catalog from the local asset store, falling back to GIT_REPO_LIST_CONTENTS."""
        return (
            self.download("repos/repo_list.json")
            or self.download("repos/repo_list1.json")
            or json.loads(os.getenv("GIT_REPO_LIST_CONTENTS", "[]") or "[]")
        )

    def delete_repo(self, git_repo: str, git_branch: str = "main") -> list:
        """Filters repo from catalog in memory (local mode has no mutable backing store)."""
        from .mlflow_asset_loader import _remove_from_repo_catalog

        return _remove_from_repo_catalog(self.load_catalog_repos() or [], git_repo, git_branch)

    def _local_pricing_overrides_path(self) -> str:
        override_store = os.getenv("MODEL_PRICING_OVERRIDES_STORE", "").strip()
        if override_store:
            return override_store
        return os.path.join(self.asset_base_uri, "pricing", "model_pricing_overrides.json")

    def load_model_pricing_overrides(self) -> dict:
        """Loads persisted user model pricing overrides from local disk if present."""
        overrides_path = self._local_pricing_overrides_path()
        if not os.path.isfile(overrides_path):
            return {}
        try:
            with open(overrides_path, "r", encoding="utf-8") as overrides_file:
                overrides_data = json.load(overrides_file)
            return overrides_data if isinstance(overrides_data, dict) else {}
        except Exception as error:
            logging.warning(f"Failed to read local model pricing overrides at {overrides_path}: {error}")
            return {}

    def _write_local_pricing_overrides(self, payload: dict) -> dict:
        overrides_path = self._local_pricing_overrides_path()
        parent_dir = os.path.dirname(overrides_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(overrides_path, "w", encoding="utf-8") as overrides_file:
            json.dump(payload, overrides_file, indent=2)
        return payload

    def save_model_pricing_override(self, model_id: str, entry: dict) -> dict:
        from utils.model_pricing import mutate_overrides_payload

        updated_overrides = mutate_overrides_payload(self.load_model_pricing_overrides(), model_id, entry)
        return self._write_local_pricing_overrides(updated_overrides)

    def delete_model_pricing_override(self, model_id: str) -> dict:
        from utils.model_pricing import mutate_overrides_payload

        updated_overrides = mutate_overrides_payload(self.load_model_pricing_overrides(), model_id, None)
        return self._write_local_pricing_overrides(updated_overrides)

    def num_prompts(self, prompt_prefix: str) -> int:
        """Returns the number of .txt files directly under the prefixed prompts directory."""
        prompt_dir = os.path.join(self._PROMPTS_DIR, prompt_prefix)
        return sum(1 for f in os.listdir(prompt_dir) if f.endswith(".txt"))
