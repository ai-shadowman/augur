"""Service helpers for listing, adding/updating, and resetting/deleting model token pricing."""

from __future__ import annotations

from typing import Any

from loaders.default_asset_loader import DefaultAssetLoader
from utils.model_pricing import (
    get_effective_pricing_catalog,
    invalidate_pricing_cache,
    load_builtin_pricing_catalog,
    normalize_pricing_entry,
)


def list_model_pricing(
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Returns the effective model pricing catalog for the active namespace/workspace."""
    return get_effective_pricing_catalog(namespace=namespace, workspace=workspace)


def upsert_model_pricing(
    entry: dict[str, Any],
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Validates and persists a custom model or built-in model price override."""
    if not isinstance(entry, dict):
        raise ValueError("Pricing payload must be a JSON object.")

    raw_model = str(entry.get("model") or "").strip()
    builtin_models = load_builtin_pricing_catalog()["models"]
    canonical_by_lower = {k.lower(): k for k in builtin_models}
    target_model = canonical_by_lower.get(raw_model.lower(), raw_model)

    builtin_ref = builtin_models.get(target_model)
    merged_raw = dict(entry)
    merged_raw["model"] = target_model
    if builtin_ref:
        if not merged_raw.get("provider"):
            merged_raw["provider"] = builtin_ref["provider"]
        if not merged_raw.get("category"):
            merged_raw["category"] = builtin_ref["category"]
        if "aliases" not in merged_raw or merged_raw["aliases"] is None:
            merged_raw["aliases"] = list(builtin_ref.get("aliases") or [])

    normalized = normalize_pricing_entry(target_model, merged_raw)
    loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
    loader.save_model_pricing_override(target_model, normalized)
    invalidate_pricing_cache()
    return get_effective_pricing_catalog(namespace=namespace, workspace=workspace)


def delete_model_pricing(
    model: str,
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Deletes a custom model or resets an overridden built-in model back to its default price."""
    clean_model = str(model or "").strip()
    if not clean_model:
        raise ValueError("model is required.")

    loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
    saved = loader.load_model_pricing_overrides()
    raw_models = saved.get("models") if isinstance(saved, dict) else {}
    deleted_list = saved.get("deleted") if isinstance(saved, dict) else []
    deleted_lower = {str(x).strip().lower() for x in (deleted_list or [])}

    matched_saved_key = None
    if isinstance(raw_models, dict):
        for k in raw_models:
            if k.lower() == clean_model.lower() and k.lower() not in deleted_lower:
                matched_saved_key = k
                break

    if matched_saved_key is None:
        builtin_models = load_builtin_pricing_catalog()["models"]
        for bk in builtin_models:
            if bk.lower() == clean_model.lower():
                raise ValueError(
                    f"Built-in model '{bk}' has no active override to reset; edit its price to override it."
                )
        raise KeyError(f"Model '{clean_model}' was not found in custom or overridden pricing.")

    loader.delete_model_pricing_override(matched_saved_key)
    invalidate_pricing_cache()
    return get_effective_pricing_catalog(namespace=namespace, workspace=workspace)
