"""Offline model token pricing catalog, normalization, and layered override resolution."""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

_ASSETS_PRICING_DIR = Path(__file__).resolve().parent.parent / "assets" / "pricing"
BUILTIN_PRICING_PATH = _ASSETS_PRICING_DIR / "model_pricing.json"
PRICING_ASSET_REL_PATH = "pricing/model_pricing.json"
PRICING_OVERRIDES_REL_PATH = "pricing/model_pricing_overrides.json"

DEFAULT_CHAT_INPUT_PER_1M = 2.0
DEFAULT_CHAT_OUTPUT_PER_1M = 8.0
DEFAULT_EMBED_INPUT_PER_1M = 0.2
DEFAULT_EMBED_OUTPUT_PER_1M = 0.0

_RUNTIME_PREFIXES = (
    "hosted_vllm/",
    "vllm/",
    "litellm_proxy/",
    "openai/",
    "anthropic/",
    "gemini/",
    "vertex_ai/",
    "bedrock/",
    "azure/",
    "ollama_chat/",
    "ollama/",
    "openrouter/",
    "together_ai/",
    "fireworks_ai/",
    "deepinfra/",
    "models/",
    "redhatai/",
)

_QUANT_OR_DATE_SUFFIX_RE = re.compile(
    r"(?:"
    r"-quantized\.[a-z0-9._-]+"
    r"|-fp8(?:-dynamic|-block)?"
    r"|-(?:nv)?fp4"
    r"|-bf16|-fp16"
    r"|-int[48]"
    r"|-awq|-gptq|-gguf"
    r"|-bnb-4bit"
    r"|-(?:20\d{2}-\d{2}-\d{2}|20\d{6})"
    r"|@20\d{6}"
    r"|:latest"
    r")+$",
    re.IGNORECASE,
)

# shortcut: 300s process-local cache for MLflow/disk overrides, invalidated on API writes
_CACHE_TTL_SECONDS = 300.0
_CACHE_LOCK = threading.RLock()
_BUILTIN_CACHE: dict[str, Any] | None = None
_SAVED_OVERRIDES_CACHE: dict[tuple[str, str], tuple[float, dict[str, dict[str, Any]]]] = {}
_EFFECTIVE_CATALOG_CACHE: dict[
    tuple[str, str, str, str],
    tuple[float, dict[str, Any], dict[str | None, dict[str, dict[str, Any]]]],
] = {}


def invalidate_pricing_cache() -> None:
    """Clears cached override lookups so subsequent calls reload immediately."""
    with _CACHE_LOCK:
        _SAVED_OVERRIDES_CACHE.clear()
        _EFFECTIVE_CATALOG_CACHE.clear()


def _infer_category(model_id: str, raw_category: Any = None) -> str:
    normalized_category = str(raw_category or "").strip().lower()
    if normalized_category in ("embedding", "embed"):
        return "embedding"
    if normalized_category == "chat":
        return "chat"
    if normalized_category:
        raise ValueError(f"Invalid category '{raw_category}'; must be 'chat' or 'embedding'.")
    lowered_model_id = model_id.lower()
    if any(token_hint in lowered_model_id for token_hint in ("embed", "bge-", "e5-", "voyage-")):
        return "embedding"
    return "chat"


def normalize_pricing_entry(model_id: str, raw: Any) -> dict[str, Any]:
    """Normalizes a model pricing dict into canonical USD-per-1M and per-token fields."""
    clean_model = str(model_id or "").strip()
    if not clean_model:
        raise ValueError("Model ID must be non-empty.")
    if not isinstance(raw, dict):
        raise ValueError(f"Pricing entry for '{clean_model}' must be a JSON object.")

    category = _infer_category(clean_model, raw.get("category"))

    if "input_per_1m" in raw and raw["input_per_1m"] is not None:
        input_per_1m = float(raw["input_per_1m"])
    elif "input_cost_per_token" in raw and raw["input_cost_per_token"] is not None:
        input_per_1m = float(raw["input_cost_per_token"]) * 1_000_000.0
    elif "prompt_price" in raw and raw["prompt_price"] is not None:
        input_per_1m = float(raw["prompt_price"]) * 1_000_000.0
    else:
        raise ValueError(f"Missing 'input_per_1m' for model '{clean_model}'.")

    if "output_per_1m" in raw and raw["output_per_1m"] is not None:
        output_per_1m = float(raw["output_per_1m"])
    elif "output_cost_per_token" in raw and raw["output_cost_per_token"] is not None:
        output_per_1m = float(raw["output_cost_per_token"]) * 1_000_000.0
    elif "output_price" in raw and raw["output_price"] is not None:
        output_per_1m = float(raw["output_price"]) * 1_000_000.0
    elif category == "embedding":
        output_per_1m = 0.0
    else:
        raise ValueError(f"Missing 'output_per_1m' for model '{clean_model}'.")

    if (
        not math.isfinite(input_per_1m)
        or not math.isfinite(output_per_1m)
        or input_per_1m < 0
        or output_per_1m < 0
    ):
        raise ValueError(f"Token prices for '{clean_model}' must be finite non-negative numbers.")

    raw_aliases = raw.get("aliases") or []
    if isinstance(raw_aliases, str):
        aliases = [alias.strip() for alias in raw_aliases.split(",") if alias.strip()]
    elif isinstance(raw_aliases, list):
        aliases = [str(alias).strip() for alias in raw_aliases if str(alias).strip()]
    else:
        aliases = []

    provider = str(raw.get("provider") or "Custom").strip() or "Custom"
    return {
        "model": clean_model,
        "provider": provider,
        "category": category,
        "input_per_1m": round(input_per_1m, 6),
        "output_per_1m": round(output_per_1m, 6),
        "input_cost_per_token": input_per_1m / 1_000_000.0,
        "output_cost_per_token": output_per_1m / 1_000_000.0,
        "aliases": aliases,
    }


def _extract_models_map(payload: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(payload, dict):
        return {}
    deleted_raw = payload.get("deleted")
    deleted_models_lower = (
        {str(deleted_model).strip().lower() for deleted_model in deleted_raw if str(deleted_model).strip()}
        if isinstance(deleted_raw, list)
        else set()
    )
    raw_models = payload.get("models") if isinstance(payload.get("models"), dict) else payload
    parsed_models: dict[str, dict[str, Any]] = {}
    for model_key, raw_entry in raw_models.items():
        if model_key in ("schema_version", "updated_at", "defaults", "models", "deleted"):
            continue
        clean_model_key = str(model_key).strip()
        if clean_model_key.lower() in deleted_models_lower:
            continue
        if isinstance(raw_entry, dict):
            try:
                parsed_models[clean_model_key] = normalize_pricing_entry(clean_model_key, raw_entry)
            except Exception as error:
                logging.warning("Skipping invalid model pricing entry '%s': %s", model_key, error)
    return parsed_models


def mutate_overrides_payload(
    current: Any,
    model_id: str,
    entry: dict[str, Any] | None,
) -> dict[str, Any]:
    """Returns a new overrides dict with model_id upserted (entry!=None) or removed+tombstoned (entry=None)."""
    base_models = {}
    deleted_models: list[str] = []
    if isinstance(current, dict):
        raw_models = current.get("models")
        if isinstance(raw_models, dict):
            base_models = {
                str(model_key): dict(model_entry)
                for model_key, model_entry in raw_models.items()
                if isinstance(model_entry, dict)
            }
        raw_deleted = current.get("deleted")
        if isinstance(raw_deleted, list):
            deleted_models = [str(deleted_name).strip() for deleted_name in raw_deleted if str(deleted_name).strip()]

    target_model_lower = model_id.strip().lower()
    matching_keys = [existing_key for existing_key in base_models if existing_key.lower() == target_model_lower]
    for matching_key in matching_keys:
        base_models.pop(matching_key, None)
    deleted_models = [deleted_name for deleted_name in deleted_models if deleted_name.lower() != target_model_lower]

    if entry is not None:
        stored_entry = {
            "provider": entry.get("provider") or "Custom",
            "category": entry["category"],
            "input_per_1m": entry["input_per_1m"],
            "output_per_1m": entry["output_per_1m"],
            "aliases": list(entry.get("aliases") or []),
        }
        base_models[model_id.strip()] = stored_entry
    else:
        deleted_models.append(model_id.strip())

    return {"models": base_models, "deleted": deleted_models}


def load_builtin_pricing_catalog() -> dict[str, Any]:
    """Loads the baked-in offline model pricing catalog from package assets."""
    global _BUILTIN_CACHE
    with _CACHE_LOCK:
        if _BUILTIN_CACHE is not None:
            return _BUILTIN_CACHE
        catalog_data: dict[str, Any] = {}
        if BUILTIN_PRICING_PATH.is_file():
            with open(BUILTIN_PRICING_PATH, encoding="utf-8") as catalog_file:
                loaded_catalog = json.load(catalog_file)
                if isinstance(loaded_catalog, dict):
                    catalog_data = loaded_catalog
        defaults_raw = catalog_data.get("defaults") if isinstance(catalog_data.get("defaults"), dict) else {}
        chat_defaults = defaults_raw.get("chat") if isinstance(defaults_raw.get("chat"), dict) else {}
        embedding_defaults = (
            defaults_raw.get("embedding") if isinstance(defaults_raw.get("embedding"), dict) else {}
        )
        _BUILTIN_CACHE = {
            "schema_version": int(catalog_data.get("schema_version", 1)),
            "updated_at": str(catalog_data.get("updated_at", "")),
            "defaults": {
                "chat": {
                    "input_per_1m": float(chat_defaults.get("input_per_1m", DEFAULT_CHAT_INPUT_PER_1M)),
                    "output_per_1m": float(
                        chat_defaults.get("output_per_1m", DEFAULT_CHAT_OUTPUT_PER_1M)
                    ),
                },
                "embedding": {
                    "input_per_1m": float(embedding_defaults.get("input_per_1m", DEFAULT_EMBED_INPUT_PER_1M)),
                    "output_per_1m": float(
                        embedding_defaults.get("output_per_1m", DEFAULT_EMBED_OUTPUT_PER_1M)
                    ),
                },
            },
            "models": _extract_models_map(catalog_data),
        }
        return _BUILTIN_CACHE


def _load_saved_overrides(
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, dict[str, Any]]:
    cache_key = (
        str(namespace or os.getenv("MLFLOW_WORKSPACE") or ""),
        str(workspace or os.getenv("PROJECT_WORKSPACE") or "default"),
    )
    current_time = time.monotonic()
    with _CACHE_LOCK:
        cached_entry = _SAVED_OVERRIDES_CACHE.get(cache_key)
        if cached_entry is not None and current_time < cached_entry[0]:
            return cached_entry[1]

    parsed_overrides: dict[str, dict[str, Any]] = {}
    try:
        from loaders.default_asset_loader import DefaultAssetLoader

        loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
        if hasattr(loader, "load_model_pricing_overrides"):
            raw_overrides = loader.load_model_pricing_overrides()
            if type(raw_overrides) is dict:
                parsed_overrides = _extract_models_map(raw_overrides)
    except Exception as error:
        logging.debug("Saved model pricing overrides lookup skipped: %s", error)

    with _CACHE_LOCK:
        _SAVED_OVERRIDES_CACHE[cache_key] = (current_time + _CACHE_TTL_SECONDS, parsed_overrides)
    return parsed_overrides


def _load_file_overrides() -> dict[str, dict[str, Any]]:
    file_path = os.getenv("MODEL_PRICING_FILE", "").strip()
    if not file_path or not os.path.isfile(file_path):
        return {}
    try:
        with open(file_path, encoding="utf-8") as override_file:
            return _extract_models_map(json.load(override_file))
    except Exception as error:
        logging.warning("Failed to load MODEL_PRICING_FILE '%s': %s", file_path, error)
        return {}


def _load_env_overrides() -> dict[str, dict[str, Any]]:
    raw_json = os.getenv("MODEL_PRICING_OVERRIDES", "").strip()
    if not raw_json:
        return {}
    try:
        return _extract_models_map(json.loads(raw_json))
    except Exception as error:
        logging.warning("Failed to parse MODEL_PRICING_OVERRIDES JSON: %s", error)
        return {}


def _candidate_keys(model_name: str) -> list[str]:
    """Generates ordered lookup keys from most specific to normalized base model."""
    raw_name = str(model_name or "").strip()
    if not raw_name:
        return []
    candidates: list[str] = []

    def _add_candidate(candidate_value: str) -> None:
        normalized_key = candidate_value.strip().strip("/").lower()
        if normalized_key and normalized_key not in candidates:
            candidates.append(normalized_key)

    _add_candidate(raw_name)

    # Strip container mount paths like /mnt/models/<name> or /opt/models/<org>/<name>
    cleaned_name = raw_name.replace("\\", "/")
    for mount_prefix in ("/mnt/models/", "/models/", "/opt/models/"):
        if cleaned_name.lower().startswith(mount_prefix):
            cleaned_name = cleaned_name[len(mount_prefix) :]
            _add_candidate(cleaned_name)

    # Iteratively strip runtime/provider prefixes (e.g., hosted_vllm/RedHatAI/...)
    current_name = cleaned_name
    changed = True
    while changed:
        changed = False
        current_lower = current_name.lower()
        for prefix in _RUNTIME_PREFIXES:
            if current_lower.startswith(prefix):
                current_name = current_name[len(prefix) :]
                _add_candidate(current_name)
                changed = True
                break

    if "/" in current_name:
        _add_candidate(current_name.rsplit("/", 1)[-1])

    # Strip quantization and date suffixes from each candidate collected so far
    for base_candidate in list(candidates):
        stripped_candidate = _QUANT_OR_DATE_SUFFIX_RE.sub("", base_candidate).strip("-_./ ")
        if stripped_candidate and stripped_candidate != base_candidate:
            _add_candidate(stripped_candidate)
            if "/" in stripped_candidate:
                _add_candidate(stripped_candidate.rsplit("/", 1)[-1])

    return candidates


def _build_lookup_index(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_exact: dict[str, dict[str, Any]] = {}
    by_basename: dict[str, dict[str, Any]] = {}
    by_alias: dict[str, dict[str, Any]] = {}
    for entry in entries:
        model_lower = entry["model"].lower()
        by_exact.setdefault(model_lower, entry)
        if "/" in model_lower:
            by_basename.setdefault(model_lower.rsplit("/", 1)[-1], entry)
        for alias in entry.get("aliases") or []:
            alias_lower = str(alias).strip().lower()
            if alias_lower:
                by_alias.setdefault(alias_lower, entry)
    return {"exact": by_exact, "alias": by_alias, "basename": by_basename}


def _get_cached_catalog_and_indexes(
    namespace: str | None = None,
    workspace: str | None = None,
) -> tuple[dict[str, Any], dict[str | None, dict[str, dict[str, Any]]]]:
    namespace_key = str(namespace or os.getenv("MLFLOW_WORKSPACE") or "")
    workspace_key = str(workspace or os.getenv("PROJECT_WORKSPACE") or "default")
    file_path = os.getenv("MODEL_PRICING_FILE", "").strip()
    raw_env_json = os.getenv("MODEL_PRICING_OVERRIDES", "").strip()
    cache_key = (namespace_key, workspace_key, file_path, raw_env_json)

    current_time = time.monotonic()
    with _CACHE_LOCK:
        cached = _EFFECTIVE_CATALOG_CACHE.get(cache_key)
        if cached is not None and current_time < cached[0]:
            return cached[1], cached[2]

    builtin_catalog = load_builtin_pricing_catalog()
    builtin_models = builtin_catalog["models"]
    saved_overrides = _load_saved_overrides(namespace=namespace, workspace=workspace)
    file_overrides = _load_file_overrides()
    env_overrides = _load_env_overrides()

    # Case-insensitive key canonicalization against built-in keys so overriding 'GPT-4o' updates 'gpt-4o'
    canonical_by_lower: dict[str, str] = {model_key.lower(): model_key for model_key in builtin_models}

    merged_models: dict[str, dict[str, Any]] = {}
    for model_id, entry in builtin_models.items():
        merged_models[model_id] = {
            **entry,
            "source": "builtin",
            "has_builtin": True,
        }

    def _apply_layer(layer: dict[str, dict[str, Any]], layer_kind: str) -> None:
        for raw_key, entry in layer.items():
            target_key = canonical_by_lower.get(raw_key.lower(), raw_key)
            canonical_by_lower[target_key.lower()] = target_key
            is_builtin = target_key in builtin_models
            builtin_entry = builtin_models.get(target_key)
            merged_aliases = list(entry.get("aliases") or [])
            if builtin_entry and not merged_aliases:
                merged_aliases = list(builtin_entry.get("aliases") or [])
            provider = entry.get("provider") or (
                builtin_entry["provider"] if builtin_entry else "Custom"
            )
            if provider == "Custom" and builtin_entry:
                provider = builtin_entry["provider"]

            source = (
                "env"
                if layer_kind == "env"
                else ("override" if is_builtin else "custom")
            )
            catalog_item: dict[str, Any] = {
                **entry,
                "model": target_key,
                "provider": provider,
                "aliases": merged_aliases,
                "source": source,
                "has_builtin": is_builtin,
            }
            if is_builtin and builtin_entry:
                catalog_item["builtin_input_per_1m"] = builtin_entry["input_per_1m"]
                catalog_item["builtin_output_per_1m"] = builtin_entry["output_per_1m"]
            merged_models[target_key] = catalog_item

    _apply_layer(saved_overrides, "saved")
    _apply_layer(file_overrides, "env")
    _apply_layer(env_overrides, "env")

    def _sort_key(catalog_item: dict[str, Any]) -> tuple[int, str, str]:
        source_rank = {"custom": 0, "override": 1, "env": 2, "builtin": 3}.get(catalog_item["source"], 4)
        return (source_rank, catalog_item["provider"].lower(), catalog_item["model"].lower())

    models_list = sorted(merged_models.values(), key=_sort_key)
    catalog = {
        "defaults": builtin_catalog["defaults"],
        "models": models_list,
    }
    lookup_indexes: dict[str | None, dict[str, dict[str, Any]]] = {
        None: _build_lookup_index(models_list),
        "chat": _build_lookup_index([item for item in models_list if item["category"] == "chat"]),
        "embedding": _build_lookup_index([item for item in models_list if item["category"] == "embedding"]),
    }
    with _CACHE_LOCK:
        _EFFECTIVE_CATALOG_CACHE[cache_key] = (current_time + _CACHE_TTL_SECONDS, catalog, lookup_indexes)
    return catalog, lookup_indexes


def get_effective_pricing_catalog(
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Returns merged model pricing catalog with provenance ('builtin', 'override', 'custom', 'env')."""
    catalog, _ = _get_cached_catalog_and_indexes(namespace=namespace, workspace=workspace)
    return {
        "defaults": catalog["defaults"],
        "models": list(catalog["models"]),
    }


def resolve_model_pricing(
    model_name: str | None,
    is_embed: bool | None = None,
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Resolves per-token and per-1M pricing for any model identifier or alias."""
    catalog, lookup_indexes = _get_cached_catalog_and_indexes(namespace=namespace, workspace=workspace)
    defaults = catalog["defaults"]

    candidates = _candidate_keys(model_name or "")
    desired_category = "embedding" if is_embed is True else ("chat" if is_embed is False else None)

    def _find_in_index(index_map: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
        by_exact = index_map["exact"]
        by_alias = index_map["alias"]
        by_basename = index_map["basename"]
        for candidate_key in candidates:
            matched_model = by_exact.get(candidate_key) or by_alias.get(candidate_key) or by_basename.get(candidate_key)
            if matched_model is not None:
                return matched_model
        return None

    matched_entry = (
        _find_in_index(lookup_indexes[desired_category]) if desired_category else None
    ) or _find_in_index(lookup_indexes[None])

    if matched_entry is not None:
        return {
            "matched": True,
            "canonical_model": matched_entry["model"],
            "provider": matched_entry["provider"],
            "category": matched_entry["category"],
            "source": matched_entry["source"],
            "input_per_1m": matched_entry["input_per_1m"],
            "output_per_1m": matched_entry["output_per_1m"],
            "input_cost_per_token": matched_entry["input_cost_per_token"],
            "output_cost_per_token": matched_entry["output_cost_per_token"],
        }

    inferred_category = (
        "embedding"
        if is_embed is True
        else ("chat" if is_embed is False else _infer_category(str(model_name or "")))
    )
    fallback_defaults = defaults["embedding"] if inferred_category == "embedding" else defaults["chat"]
    input_per_1m = float(fallback_defaults["input_per_1m"])
    output_per_1m = float(fallback_defaults["output_per_1m"])
    return {
        "matched": False,
        "canonical_model": str(model_name or "").strip(),
        "provider": "Fallback",
        "category": inferred_category,
        "source": "default",
        "input_per_1m": input_per_1m,
        "output_per_1m": output_per_1m,
        "input_cost_per_token": input_per_1m / 1_000_000.0,
        "output_cost_per_token": output_per_1m / 1_000_000.0,
    }
