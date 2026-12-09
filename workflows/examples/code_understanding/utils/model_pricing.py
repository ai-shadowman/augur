"""Offline model token pricing catalog, normalization, and layered override resolution."""

from __future__ import annotations

import json
import logging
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
    r"|-fp8(?:-dynamic)?"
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


def invalidate_pricing_cache() -> None:
    """Clears cached override lookups so subsequent calls reload immediately."""
    with _CACHE_LOCK:
        _SAVED_OVERRIDES_CACHE.clear()


def _infer_category(model_id: str, raw_category: Any = None) -> str:
    cat = str(raw_category or "").strip().lower()
    if cat in ("embedding", "embed"):
        return "embedding"
    if cat == "chat":
        return "chat"
    lowered = model_id.lower()
    if any(tok in lowered for tok in ("embed", "bge-", "e5-", "voyage-")):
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

    if input_per_1m < 0 or output_per_1m < 0:
        raise ValueError(f"Token prices for '{clean_model}' must be non-negative.")

    raw_aliases = raw.get("aliases") or []
    if isinstance(raw_aliases, str):
        aliases = [a.strip() for a in raw_aliases.split(",") if a.strip()]
    elif isinstance(raw_aliases, list):
        aliases = [str(a).strip() for a in raw_aliases if str(a).strip()]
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
    deleted_lower = (
        {str(d).strip().lower() for d in deleted_raw if str(d).strip()}
        if isinstance(deleted_raw, list)
        else set()
    )
    raw_models = payload.get("models") if isinstance(payload.get("models"), dict) else payload
    parsed: dict[str, dict[str, Any]] = {}
    for k, v in raw_models.items():
        if k in ("schema_version", "updated_at", "defaults", "models", "deleted"):
            continue
        k_clean = str(k).strip()
        if k_clean.lower() in deleted_lower:
            continue
        if isinstance(v, dict):
            try:
                parsed[k_clean] = normalize_pricing_entry(k_clean, v)
            except Exception as exc:
                logging.warning("Skipping invalid model pricing entry '%s': %s", k, exc)
    return parsed


def mutate_overrides_payload(
    current: Any,
    model_id: str,
    entry: dict[str, Any] | None,
) -> dict[str, Any]:
    """Returns a new overrides dict with model_id upserted (entry!=None) or removed+tombstoned (entry=None)."""
    base_models = {}
    deleted: list[str] = []
    if isinstance(current, dict):
        raw_m = current.get("models")
        if isinstance(raw_m, dict):
            base_models = {str(k): dict(v) for k, v in raw_m.items() if isinstance(v, dict)}
        raw_d = current.get("deleted")
        if isinstance(raw_d, list):
            deleted = [str(x).strip() for x in raw_d if str(x).strip()]

    target_low = model_id.strip().lower()
    matching_keys = [k for k in base_models if k.lower() == target_low]
    for mk in matching_keys:
        base_models.pop(mk, None)
    deleted = [d for d in deleted if d.lower() != target_low]

    if entry is not None:
        stored = {
            "provider": entry.get("provider") or "Custom",
            "category": entry["category"],
            "input_per_1m": entry["input_per_1m"],
            "output_per_1m": entry["output_per_1m"],
            "aliases": list(entry.get("aliases") or []),
        }
        base_models[model_id.strip()] = stored
    else:
        deleted.append(model_id.strip())

    return {"models": base_models, "deleted": deleted}


def load_builtin_pricing_catalog() -> dict[str, Any]:
    """Loads the baked-in offline model pricing catalog from package assets."""
    global _BUILTIN_CACHE
    with _CACHE_LOCK:
        if _BUILTIN_CACHE is not None:
            return _BUILTIN_CACHE
        data: dict[str, Any] = {}
        if BUILTIN_PRICING_PATH.is_file():
            with open(BUILTIN_PRICING_PATH, encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    data = loaded
        defaults_raw = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
        chat_def = defaults_raw.get("chat") if isinstance(defaults_raw.get("chat"), dict) else {}
        emb_def = (
            defaults_raw.get("embedding") if isinstance(defaults_raw.get("embedding"), dict) else {}
        )
        _BUILTIN_CACHE = {
            "schema_version": int(data.get("schema_version", 1)),
            "updated_at": str(data.get("updated_at", "")),
            "defaults": {
                "chat": {
                    "input_per_1m": float(chat_def.get("input_per_1m", DEFAULT_CHAT_INPUT_PER_1M)),
                    "output_per_1m": float(
                        chat_def.get("output_per_1m", DEFAULT_CHAT_OUTPUT_PER_1M)
                    ),
                },
                "embedding": {
                    "input_per_1m": float(emb_def.get("input_per_1m", DEFAULT_EMBED_INPUT_PER_1M)),
                    "output_per_1m": float(
                        emb_def.get("output_per_1m", DEFAULT_EMBED_OUTPUT_PER_1M)
                    ),
                },
            },
            "models": _extract_models_map(data),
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
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _SAVED_OVERRIDES_CACHE.get(cache_key)
        if cached is not None and now < cached[0]:
            return cached[1]

    parsed: dict[str, dict[str, Any]] = {}
    try:
        from loaders.default_asset_loader import DefaultAssetLoader

        loader = DefaultAssetLoader(namespace=namespace, workspace=workspace)
        if hasattr(loader, "load_model_pricing_overrides"):
            raw = loader.load_model_pricing_overrides()
            if type(raw) is dict:
                parsed = _extract_models_map(raw)
    except Exception as exc:
        logging.debug("Saved model pricing overrides lookup skipped: %s", exc)

    with _CACHE_LOCK:
        _SAVED_OVERRIDES_CACHE[cache_key] = (now + _CACHE_TTL_SECONDS, parsed)
    return parsed


def _load_file_overrides() -> dict[str, dict[str, Any]]:
    file_path = os.getenv("MODEL_PRICING_FILE", "").strip()
    if not file_path or not os.path.isfile(file_path):
        return {}
    try:
        with open(file_path, encoding="utf-8") as f:
            return _extract_models_map(json.load(f))
    except Exception as exc:
        logging.warning("Failed to load MODEL_PRICING_FILE '%s': %s", file_path, exc)
        return {}


def _load_env_overrides() -> dict[str, dict[str, Any]]:
    raw_json = os.getenv("MODEL_PRICING_OVERRIDES", "").strip()
    if not raw_json:
        return {}
    try:
        return _extract_models_map(json.loads(raw_json))
    except Exception as exc:
        logging.warning("Failed to parse MODEL_PRICING_OVERRIDES JSON: %s", exc)
        return {}


def _candidate_keys(model_name: str) -> list[str]:
    """Generates ordered lookup keys from most specific to normalized base model."""
    raw = str(model_name or "").strip()
    if not raw:
        return []
    candidates: list[str] = []

    def _add(val: str) -> None:
        k = val.strip().strip("/").lower()
        if k and k not in candidates:
            candidates.append(k)

    _add(raw)

    # Strip container mount paths like /mnt/models/<name> or /opt/models/<org>/<name>
    cleaned = raw.replace("\\", "/")
    for mount_prefix in ("/mnt/models/", "/models/", "/opt/models/"):
        if cleaned.lower().startswith(mount_prefix):
            cleaned = cleaned[len(mount_prefix) :]
            _add(cleaned)

    # Iteratively strip runtime/provider prefixes (e.g., hosted_vllm/RedHatAI/...)
    cur = cleaned
    changed = True
    while changed:
        changed = False
        low = cur.lower()
        for prefix in _RUNTIME_PREFIXES:
            if low.startswith(prefix):
                cur = cur[len(prefix) :]
                _add(cur)
                changed = True
                break

    if "/" in cur:
        _add(cur.rsplit("/", 1)[-1])

    # Strip quantization and date suffixes from each candidate collected so far
    for base_cand in list(candidates):
        stripped = _QUANT_OR_DATE_SUFFIX_RE.sub("", base_cand).strip("-_./ ")
        if stripped and stripped != base_cand:
            _add(stripped)
            if "/" in stripped:
                _add(stripped.rsplit("/", 1)[-1])

    return candidates


def get_effective_pricing_catalog(
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Returns merged model pricing catalog with provenance ('builtin', 'override', 'custom', 'env')."""
    builtin_cat = load_builtin_pricing_catalog()
    builtin_models = builtin_cat["models"]
    saved_overrides = _load_saved_overrides(namespace=namespace, workspace=workspace)
    file_overrides = _load_file_overrides()
    env_overrides = _load_env_overrides()

    # Case-insensitive key canonicalization against built-in keys so overriding 'GPT-4o' updates 'gpt-4o'
    canonical_by_lower: dict[str, str] = {k.lower(): k for k in builtin_models}

    merged: dict[str, dict[str, Any]] = {}
    for model_id, entry in builtin_models.items():
        merged[model_id] = {
            **entry,
            "source": "builtin",
            "has_builtin": True,
        }

    def _apply_layer(layer: dict[str, dict[str, Any]], layer_kind: str) -> None:
        for raw_key, entry in layer.items():
            target_key = canonical_by_lower.get(raw_key.lower(), raw_key)
            canonical_by_lower[target_key.lower()] = target_key
            in_builtin = target_key in builtin_models
            builtin_ref = builtin_models.get(target_key)
            merged_aliases = list(entry.get("aliases") or [])
            if builtin_ref and not merged_aliases:
                merged_aliases = list(builtin_ref.get("aliases") or [])
            provider = entry.get("provider") or (
                builtin_ref["provider"] if builtin_ref else "Custom"
            )
            if provider == "Custom" and builtin_ref:
                provider = builtin_ref["provider"]

            source = (
                "env"
                if layer_kind == "env"
                else ("override" if in_builtin else "custom")
            )
            item: dict[str, Any] = {
                **entry,
                "model": target_key,
                "provider": provider,
                "aliases": merged_aliases,
                "source": source,
                "has_builtin": in_builtin,
            }
            if in_builtin and builtin_ref:
                item["builtin_input_per_1m"] = builtin_ref["input_per_1m"]
                item["builtin_output_per_1m"] = builtin_ref["output_per_1m"]
            merged[target_key] = item

    _apply_layer(saved_overrides, "saved")
    _apply_layer(file_overrides, "env")
    _apply_layer(env_overrides, "env")

    def _sort_key(item: dict[str, Any]) -> tuple[int, str, str]:
        src_rank = {"custom": 0, "override": 1, "env": 2, "builtin": 3}.get(item["source"], 4)
        return (src_rank, item["provider"].lower(), item["model"].lower())

    models_list = sorted(merged.values(), key=_sort_key)
    return {
        "defaults": builtin_cat["defaults"],
        "models": models_list,
    }


def resolve_model_pricing(
    model_name: str | None,
    is_embed: bool | None = None,
    namespace: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    """Resolves per-token and per-1M pricing for any model identifier or alias."""
    catalog = get_effective_pricing_catalog(namespace=namespace, workspace=workspace)
    defaults = catalog["defaults"]

    candidates = _candidate_keys(model_name or "")
    desired_cat = "embedding" if is_embed is True else ("chat" if is_embed is False else None)

    def _find_match(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
        by_exact: dict[str, dict[str, Any]] = {}
        by_basename: dict[str, dict[str, Any]] = {}
        by_alias: dict[str, dict[str, Any]] = {}
        for entry in entries:
            m_low = entry["model"].lower()
            by_exact.setdefault(m_low, entry)
            if "/" in m_low:
                by_basename.setdefault(m_low.rsplit("/", 1)[-1], entry)
            for alias in entry.get("aliases") or []:
                a_low = str(alias).strip().lower()
                if a_low:
                    by_alias.setdefault(a_low, entry)
        for cand in candidates:
            hit = by_exact.get(cand) or by_alias.get(cand) or by_basename.get(cand)
            if hit is not None:
                return hit
        return None

    matched_entry = (
        _find_match([e for e in catalog["models"] if e["category"] == desired_cat])
        if desired_cat
        else None
    ) or _find_match(catalog["models"])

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

    inferred_cat = (
        "embedding"
        if is_embed is True
        else ("chat" if is_embed is False else _infer_category(str(model_name or "")))
    )
    fallback = defaults["embedding"] if inferred_cat == "embedding" else defaults["chat"]
    in_1m = float(fallback["input_per_1m"])
    out_1m = float(fallback["output_per_1m"])
    return {
        "matched": False,
        "canonical_model": str(model_name or "").strip(),
        "provider": "Fallback",
        "category": inferred_cat,
        "source": "default",
        "input_per_1m": in_1m,
        "output_per_1m": out_1m,
        "input_cost_per_token": in_1m / 1_000_000.0,
        "output_cost_per_token": out_1m / 1_000_000.0,
    }
