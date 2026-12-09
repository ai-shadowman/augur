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
    canonical_by_lower = {model_key.lower(): model_key for model_key in builtin_models}
    target_model = canonical_by_lower.get(raw_model.lower(), raw_model)

    builtin_entry = builtin_models.get(target_model)
    merged_entry = dict(entry)
    merged_entry["model"] = target_model
    if builtin_entry:
        if not merged_entry.get("provider"):
            merged_entry["provider"] = builtin_entry["provider"]
        if not merged_entry.get("category"):
            merged_entry["category"] = builtin_entry["category"]
        if "aliases" not in merged_entry or merged_entry["aliases"] is None:
            merged_entry["aliases"] = list(builtin_entry.get("aliases") or [])

    normalized_entry = normalize_pricing_entry(target_model, merged_entry)
    loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
    loader.save_model_pricing_override(target_model, normalized_entry)
    invalidate_pricing_cache()
    return get_effective_pricing_catalog(namespace=namespace, workspace=workspace)


def delete_model_pricing(
    model: str,
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Deletes a custom model or resets an overridden built-in model back to its default price."""
    model_id = str(model or "").strip()
    if not model_id:
        raise ValueError("model is required.")

    loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
    saved_overrides = loader.load_model_pricing_overrides()
    raw_models = saved_overrides.get("models") if isinstance(saved_overrides, dict) else {}
    deleted_list = saved_overrides.get("deleted") if isinstance(saved_overrides, dict) else []
    deleted_models_lower = {str(deleted_name).strip().lower() for deleted_name in (deleted_list or [])}

    matched_saved_key = None
    if isinstance(raw_models, dict):
        for saved_key in raw_models:
            if saved_key.lower() == model_id.lower() and saved_key.lower() not in deleted_models_lower:
                matched_saved_key = saved_key
                break

    if matched_saved_key is None:
        builtin_models = load_builtin_pricing_catalog()["models"]
        for builtin_key in builtin_models:
            if builtin_key.lower() == model_id.lower():
                raise ValueError(
                    f"Built-in model '{builtin_key}' has no active override to reset; edit its price to override it."
                )
        raise KeyError(f"Model '{model_id}' was not found in custom or overridden pricing.")

    loader.delete_model_pricing_override(matched_saved_key)
    invalidate_pricing_cache()
    return get_effective_pricing_catalog(namespace=namespace, workspace=workspace)
