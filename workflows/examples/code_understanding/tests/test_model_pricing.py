import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_TESTS_DIR = Path(__file__).resolve().parent
_CODE_UNDERSTANDING_DIR = _TESTS_DIR.parent
_REPO_ROOT = _CODE_UNDERSTANDING_DIR.parents[2]
for _p in (str(_CODE_UNDERSTANDING_DIR), str(_REPO_ROOT), str(_REPO_ROOT / "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

for pkg_name in (
    "mlflow",
    "mlflow.tracking",
    "mlflow.version",
    "mlflow.metrics",
    "mlflow.metrics.genai",
):
    if pkg_name not in sys.modules:
        m = MagicMock()
        m.__path__ = []
        sys.modules[pkg_name] = m


class TestModelPricingCatalogAndResolution(unittest.TestCase):
    """TDD tests for offline baked-in model pricing catalog, normalization, and overrides."""

    def setUp(self):
        from utils.model_pricing import invalidate_pricing_cache

        invalidate_pricing_cache()

    def test_baked_in_catalog_contains_popular_frontier_open_weight_and_embedding_models(self):
        """Baked-in catalog must ship offline prices for popular commercial, open-weight, and embedding models."""
        from utils.model_pricing import load_builtin_pricing_catalog

        catalog = load_builtin_pricing_catalog()
        models = catalog.get("models", {})
        self.assertGreaterEqual(len(models), 35)

        required_models = [
            "gpt-5",
            "gpt-5-mini",
            "gpt-4.1",
            "gpt-4.1-mini",
            "gpt-4o",
            "gpt-4o-mini",
            "o3",
            "o4-mini",
            "openai/gpt-oss-120b",
            "claude-opus-4-6",
            "claude-sonnet-4-6",
            "claude-haiku-4-5",
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "meta-llama/Llama-3.3-70B-Instruct",
            "meta-llama/Llama-4-Maverick-17B-128E-Instruct",
            "Qwen/Qwen3-32B",
            "Qwen/Qwen2.5-Coder-32B-Instruct",
            "deepseek-ai/DeepSeek-V3",
            "deepseek-ai/DeepSeek-R1",
            "mistralai/Mistral-Large-Instruct",
            "mistralai/Codestral-22B-v0.1",
            "ibm-granite/granite-3.3-8b-instruct",
            "intfloat/e5-mistral-7b-instruct",
            "text-embedding-3-small",
            "text-embedding-3-large",
            "BAAI/bge-m3",
            "nomic-ai/nomic-embed-text-v1.5",
        ]
        for model_id in required_models:
            self.assertIn(model_id, models, f"Expected baked-in model {model_id}")
            entry = models[model_id]
            self.assertGreaterEqual(entry["input_per_1m"], 0.0)
            self.assertGreaterEqual(entry["output_per_1m"], 0.0)

    def test_resolves_exact_alias_provider_prefix_vllm_path_and_quantization_variants(self):
        """Resolver matches canonical names, aliases, provider prefixes, /mnt/models paths, and RedHatAI quantizations."""
        from utils.model_pricing import resolve_model_pricing

        # Canonical & provider-prefixed AUGUR default chat model
        gpt_oss = resolve_model_pricing("openai/gpt-oss-120b")
        self.assertTrue(gpt_oss["matched"])
        self.assertAlmostEqual(gpt_oss["input_per_1m"], 0.15)
        self.assertAlmostEqual(gpt_oss["output_per_1m"], 0.60)

        gpt_oss_bare = resolve_model_pricing("hosted_vllm/gpt-oss-120b")
        self.assertTrue(gpt_oss_bare["matched"])
        self.assertAlmostEqual(gpt_oss_bare["input_per_1m"], 0.15)

        # RedHatAI / vLLM quantized OpenShift AI model variant
        quantized = resolve_model_pricing("hosted_vllm/RedHatAI/Llama-3.3-70B-Instruct-FP8-dynamic")
        self.assertTrue(quantized["matched"])
        self.assertEqual(quantized["canonical_model"], "meta-llama/Llama-3.3-70B-Instruct")

        w8a8 = resolve_model_pricing("/mnt/models/Qwen2.5-Coder-32B-Instruct-quantized.w8a8")
        self.assertTrue(w8a8["matched"])
        self.assertEqual(w8a8["canonical_model"], "Qwen/Qwen2.5-Coder-32B-Instruct")

        # Date-stamped commercial model ID
        sonnet_dated = resolve_model_pricing("anthropic/claude-sonnet-4-5-20250929")
        self.assertTrue(sonnet_dated["matched"])
        self.assertAlmostEqual(sonnet_dated["input_per_1m"], 3.00)
        self.assertAlmostEqual(sonnet_dated["output_per_1m"], 15.00)

        # Embedding model resolution
        embed = resolve_model_pricing("e5-mistral-7b-instruct")
        self.assertTrue(embed["matched"])
        self.assertEqual(embed["category"], "embedding")
        self.assertEqual(embed["output_per_1m"], 0.0)

    def test_precedence_env_json_and_file_override_builtin_catalog(self):
        """MODEL_PRICING_OVERRIDES env JSON > MODEL_PRICING_FILE > saved overrides > built-in catalog."""
        from utils.model_pricing import invalidate_pricing_cache, resolve_model_pricing

        with tempfile.TemporaryDirectory() as tmp_dir:
            file_override_path = os.path.join(tmp_dir, "custom_prices.json")
            with open(file_override_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "models": {
                            "gpt-4o": {"input_per_1m": 1.11, "output_per_1m": 4.44, "category": "chat"},
                            "my-airgapped-llm": {"input_per_1m": 0.75, "output_per_1m": 2.25, "category": "chat"},
                        }
                    },
                    f,
                )

            env_override_json = json.dumps(
                {"gpt-4o": {"input_per_1m": 9.99, "output_per_1m": 19.99}}
            )

            with patch.dict(
                os.environ,
                {
                    "MODEL_PRICING_FILE": file_override_path,
                    "MODEL_PRICING_OVERRIDES": env_override_json,
                },
                clear=False,
            ):
                invalidate_pricing_cache()
                # Env JSON beats file override
                gpt4o = resolve_model_pricing("gpt-4o")
                self.assertAlmostEqual(gpt4o["input_per_1m"], 9.99)
                self.assertAlmostEqual(gpt4o["output_per_1m"], 19.99)
                self.assertEqual(gpt4o["source"], "env")

                # File override adds new custom model
                custom = resolve_model_pricing("openai/my-airgapped-llm")
                self.assertTrue(custom["matched"])
                self.assertAlmostEqual(custom["input_per_1m"], 0.75)
                self.assertAlmostEqual(custom["output_per_1m"], 2.25)

    def test_token_cost_tracker_uses_per_model_baked_in_pricing_without_clobbering(self):
        """TokenCostTracker resolves distinct real model prices across multi-model pipeline stages."""
        from utils.token_tracker import TokenCostTracker

        with patch.dict(
            os.environ,
            {
                "GRAPHRAG_LLM_ID": "openai/gpt-oss-120b",
                "EMBED_LLM_ID": "e5-mistral-7b-instruct",
            },
            clear=False,
        ):
            os.environ.pop("CHAT_PRICE_PER_PROMPT_TOKEN", None)
            os.environ.pop("CHAT_PRICE_PER_OUTPUT_TOKEN", None)
            os.environ.pop("EMBED_PRICE_PER_PROMPT_TOKEN", None)

            tracker = TokenCostTracker(print_to_console=False)

            # 1M prompt + 1M output on openai/gpt-oss-120b -> $0.15 + $0.60 = $0.75 (NOT generic $10.00!)
            oss_cost = tracker.calculate_cost(1_000_000, 1_000_000, model="openai/gpt-oss-120b")
            self.assertAlmostEqual(oss_cost, 0.75, places=5)

            # Judge call in same tracker using claude-sonnet-4-6 -> $3.00 + $15.00 = $18.00
            judge_cost = tracker.calculate_cost(1_000_000, 1_000_000, model="anthropic/claude-sonnet-4-6")
            self.assertAlmostEqual(judge_cost, 18.00, places=5)

            # Embedding call using text-embedding-3-small -> $0.02
            emb_cost = tracker.calculate_cost(1_000_000, 0, model="text-embedding-3-small")
            self.assertAlmostEqual(emb_cost, 0.02, places=5)

    def test_litellm_zero_response_cost_recalculates_from_pricing_catalog(self):
        """When LiteLLM callback passes response_cost=0.0 for a local vLLM model, tracker computes catalog cost."""
        import utils.token_tracker as tt_mod
        from utils.token_tracker import TokenCostTracker

        fake_litellm = MagicMock()
        fake_litellm.success_callback = []
        fake_litellm._async_success_callback = []
        fake_litellm.callbacks = []
        fake_litellm.failure_callback = []
        fake_litellm._async_failure_callback = []

        with patch.object(tt_mod, "HAS_LITELLM", True), patch.object(tt_mod, "litellm", fake_litellm):
            tracker = TokenCostTracker(print_to_console=False)
            tracker.enable_litellm_callbacks(category="Data Generation")

            mock_resp = MagicMock()
            mock_resp.model = "hosted_vllm/Qwen/Qwen3-32B"
            mock_resp.usage.prompt_tokens = 100_000
            mock_resp.usage.completion_tokens = 50_000
            mock_resp._response_cost = 0.0

            tracker._litellm_callback(
                kwargs={"model": "hosted_vllm/Qwen/Qwen3-32B", "response_cost": 0.0},
                completion_response=mock_resp,
                start_time=0.0,
                end_time=1.0,
            )

            rec = tracker.records["Data Generation (hosted_vllm/Qwen/Qwen3-32B)"]
            self.assertGreater(rec["cost"], 0.0)


class TestModelPricingPersistenceServices(unittest.TestCase):
    """TDD tests for LocalAssetLoader, MlFlowAssetLoader, and services/model_pricing.py."""

    def setUp(self):
        from utils.model_pricing import invalidate_pricing_cache

        invalidate_pricing_cache()

    def test_local_service_upsert_override_reset_and_custom_delete(self):
        """Local mode persists custom models and built-in overrides to disk and supports reset/delete."""
        from services.model_pricing import (
            delete_model_pricing,
            list_model_pricing,
            upsert_model_pricing,
        )
        from utils.model_pricing import resolve_model_pricing

        with tempfile.TemporaryDirectory() as tmp_dir:
            store_file = os.path.join(tmp_dir, "model_pricing_overrides.json")
            with patch.dict(
                os.environ,
                {
                    "ASSET_LOADER": "local",
                    "MODEL_PRICING_OVERRIDES_STORE": store_file,
                },
                clear=False,
            ):
                # 1. Add a brand-new custom air-gapped model
                after_add = upsert_model_pricing(
                    {
                        "model": "internal/rhel-coder-14b",
                        "provider": "Internal vLLM",
                        "category": "chat",
                        "input_per_1m": 0.35,
                        "output_per_1m": 1.05,
                        "aliases": ["rhel-coder-14b"],
                    }
                )
                custom_item = next(
                    m for m in after_add["models"] if m["model"] == "internal/rhel-coder-14b"
                )
                self.assertEqual(custom_item["source"], "custom")
                self.assertFalse(custom_item["has_builtin"])
                self.assertAlmostEqual(
                    resolve_model_pricing("hosted_vllm/rhel-coder-14b")["input_per_1m"], 0.35
                )

                # 2. Override a built-in model (case-insensitive key canonicalization)
                after_override = upsert_model_pricing(
                    {
                        "model": "GPT-4o",
                        "category": "chat",
                        "input_per_1m": 1.50,
                        "output_per_1m": 6.00,
                    }
                )
                gpt4o_item = next(m for m in after_override["models"] if m["model"] == "gpt-4o")
                self.assertEqual(gpt4o_item["source"], "override")
                self.assertTrue(gpt4o_item["has_builtin"])
                self.assertAlmostEqual(gpt4o_item["builtin_input_per_1m"], 2.50)
                self.assertAlmostEqual(resolve_model_pricing("gpt-4o")["input_per_1m"], 1.50)

                # 3. Reset built-in override back to factory default via delete_model_pricing
                after_reset = delete_model_pricing("gpt-4o")
                gpt4o_reset = next(m for m in after_reset["models"] if m["model"] == "gpt-4o")
                self.assertEqual(gpt4o_reset["source"], "builtin")
                self.assertAlmostEqual(gpt4o_reset["input_per_1m"], 2.50)

                # 4. Delete custom model removes it completely
                after_del = delete_model_pricing("internal/rhel-coder-14b")
                self.assertFalse(
                    any(m["model"] == "internal/rhel-coder-14b" for m in after_del["models"])
                )

                # 5. Attempting to delete an unmodified built-in model raises ValueError
                with self.assertRaises(ValueError):
                    delete_model_pricing("gpt-4o")

                # Verify list_model_pricing reflects persisted state
                listed = list_model_pricing()
                self.assertTrue(any(m["model"] == "gpt-4o" for m in listed["models"]))

    def test_mlflow_asset_loader_persists_overrides_via_global_enrichments(self):
        """MlFlowAssetLoader saves and deletes model pricing overrides via register_enrichments."""
        from loaders.mlflow_asset_loader import MlFlowAssetLoader

        loader = MlFlowAssetLoader(namespace="demo-ns", workspace="default")
        saved_payloads = []

        def fake_download(path, *args, **kwargs):
            if path == "pricing/model_pricing_overrides.json":
                return saved_payloads[-1] if saved_payloads else None
            return None

        def fake_register_enrichments(repo_dir=None, git_slug=None, enrichment_files=None):
            self.assertIsNone(git_slug)
            self.assertIn("pricing/model_pricing_overrides.json", enrichment_files)
            saved_payloads.append(enrichment_files["pricing/model_pricing_overrides.json"])
            return "ok"

        with patch.object(loader, "download", side_effect=fake_download), patch.object(
            loader, "register_enrichments", side_effect=fake_register_enrichments
        ):
            loader.save_model_pricing_override(
                "my-vllm/granite-custom",
                {
                    "model": "my-vllm/granite-custom",
                    "provider": "IBM Granite",
                    "category": "chat",
                    "input_per_1m": 0.09,
                    "output_per_1m": 0.29,
                    "aliases": [],
                },
            )
            loaded = loader.load_model_pricing_overrides()
            self.assertIn("my-vllm/granite-custom", loaded["models"])

            loader.delete_model_pricing_override("my-vllm/granite-custom")
            loaded_after = loader.load_model_pricing_overrides()
            self.assertNotIn("my-vllm/granite-custom", loaded_after["models"])
            self.assertIn("my-vllm/granite-custom", loaded_after.get("deleted", []))


def _ensure_fastapi_test_stubs():
    if "fastapi" in sys.modules or importlib.util.find_spec("fastapi") is not None:
        return
    _fastapi = types.ModuleType("fastapi")
    _fastapi_cors = types.ModuleType("fastapi.middleware.cors")
    _fastapi_resp = types.ModuleType("fastapi.responses")
    _fastapi_static = types.ModuleType("fastapi.staticfiles")
    _pydantic = types.ModuleType("pydantic")
    _starlette = types.ModuleType("starlette")
    _starlette_mw = types.ModuleType("starlette.middleware")
    _starlette_base = types.ModuleType("starlette.middleware.base")

    class HTTPException(Exception):
        def __init__(self, status_code: int, detail: str = ""):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

    class Request:
        def __init__(self, cookies=None, headers=None, path="/", method="GET"):
            self.cookies = cookies or {}
            self.headers = {k.lower(): v for k, v in (headers or {}).items()}
            self.url = types.SimpleNamespace(path=path)
            self.method = method

    class Response:
        def __init__(self):
            self.headers = {}
            self.cookies = {}

    def Query(default=None, **kwargs):
        return default

    class APIRouter:
        def __init__(self, prefix: str = "", tags=None):
            self.prefix = prefix
            self.routes = []

        def get(self, path: str, **kwargs):
            def _dec(fn):
                self.routes.append(("GET", self.prefix + path, fn))
                return fn
            return _dec

        def post(self, path: str, **kwargs):
            def _dec(fn):
                self.routes.append(("POST", self.prefix + path, fn))
                return fn
            return _dec

        def delete(self, path: str, **kwargs):
            def _dec(fn):
                self.routes.append(("DELETE", self.prefix + path, fn))
                return fn
            return _dec

    class FastAPI(APIRouter):
        def __init__(self, **kwargs):
            super().__init__()
            self.middlewares = []

        def add_middleware(self, cls, **kwargs):
            self.middlewares.append((cls, kwargs))

        def include_router(self, router):
            self.routes.extend(router.routes)

        def mount(self, *args, **kwargs):
            pass

    class _FieldSpec:
        def __init__(self, default=None, **kwargs):
            self.default = None if default is Ellipsis else default
            self.default_factory = kwargs.get("default_factory")

    def Field(default=None, **kwargs):
        return _FieldSpec(default=default, **kwargs)

    class BaseModel:
        def __init__(self, **kwargs):
            for k, v in type(self).__dict__.items():
                if k.startswith("_") or callable(v):
                    continue
                if isinstance(v, _FieldSpec):
                    setattr(self, k, v.default_factory() if v.default_factory else v.default)
                else:
                    setattr(self, k, v)
            for k, v in kwargs.items():
                setattr(self, k, v)

        def model_dump(self):
            return dict(self.__dict__)

    _fastapi.HTTPException = HTTPException
    _fastapi.Request = Request
    _fastapi.Response = Response
    _fastapi.Query = Query
    _fastapi.APIRouter = APIRouter
    _fastapi.FastAPI = FastAPI
    _fastapi_cors.CORSMiddleware = object
    _fastapi_resp.FileResponse = object
    _fastapi_resp.JSONResponse = object
    _fastapi_static.StaticFiles = lambda **kw: kw
    _pydantic.BaseModel = BaseModel
    _pydantic.Field = Field
    _starlette_base.BaseHTTPMiddleware = object

    sys.modules.update(
        {
            "fastapi": _fastapi,
            "fastapi.middleware.cors": _fastapi_cors,
            "fastapi.responses": _fastapi_resp,
            "fastapi.staticfiles": _fastapi_static,
            "pydantic": _pydantic,
            "starlette": _starlette,
            "starlette.middleware": _starlette_mw,
            "starlette.middleware.base": _starlette_base,
        }
    )


class TestModelPricingFastAPIRoutes(unittest.TestCase):
    """TDD tests for /api/v2/model-pricing CRUD routes and ui/main.py registration."""

    def setUp(self):
        _ensure_fastapi_test_stubs()
        from utils.model_pricing import invalidate_pricing_cache

        invalidate_pricing_cache()

    def test_get_post_delete_validation_and_ui_main_registration(self):
        from fastapi import HTTPException, Request
        from api.model_pricing import (
            UpsertModelPricingRequest,
            delete_pricing_route,
            get_pricing_route,
            post_pricing_route,
        )
        import ui.main as ui_main

        # Verify ui/main.py registers /api/v2/model-pricing
        route_paths = {
            getattr(r, "path", r[1] if isinstance(r, tuple) else "")
            for r in getattr(ui_main.app, "routes", [])
        }
        self.assertIn("/api/v2/model-pricing", route_paths)

        req = Request(headers={"X-CU-Namespace": "demo-ns"})
        with tempfile.TemporaryDirectory() as tmp_dir:
            store_file = os.path.join(tmp_dir, "overrides.json")
            with patch.dict(
                os.environ,
                {"ASSET_LOADER": "local", "MODEL_PRICING_OVERRIDES_STORE": store_file},
                clear=False,
            ):
                initial = get_pricing_route(req)
                self.assertIn("defaults", initial)
                self.assertGreaterEqual(len(initial["models"]), 35)

                # Validation rejects negative prices and invalid categories
                with self.assertRaises(HTTPException) as neg_err:
                    post_pricing_route(
                        UpsertModelPricingRequest(
                            model="bad/model",
                            category="chat",
                            input_per_1m=-1.0,
                            output_per_1m=1.0,
                        ),
                        req,
                    )
                self.assertEqual(neg_err.exception.status_code, 422)

                with self.assertRaises(HTTPException) as cat_err:
                    post_pricing_route(
                        UpsertModelPricingRequest(
                            model="bad/model",
                            category="audio",
                            input_per_1m=1.0,
                            output_per_1m=1.0,
                        ),
                        req,
                    )
                self.assertEqual(cat_err.exception.status_code, 422)

                # Upsert custom embedding model (output_per_1m defaults to 0.0)
                updated = post_pricing_route(
                    UpsertModelPricingRequest(
                        model="org/custom-embed-v1",
                        provider="Internal",
                        category="embedding",
                        input_per_1m=0.04,
                        aliases=["custom-embed-v1"],
                    ),
                    req,
                )
                added = next(
                    m for m in updated["models"] if m["model"] == "org/custom-embed-v1"
                )
                self.assertEqual(added["source"], "custom")
                self.assertEqual(added["output_per_1m"], 0.0)

                # Deleting unmodified built-in returns 400; unknown model returns 404
                with self.assertRaises(HTTPException) as builtin_err:
                    delete_pricing_route(req, model="gpt-4o")
                self.assertEqual(builtin_err.exception.status_code, 400)

                with self.assertRaises(HTTPException) as missing_err:
                    delete_pricing_route(req, model="nonexistent/model")
                self.assertEqual(missing_err.exception.status_code, 404)

                # Deleting custom model removes it
                after_del = delete_pricing_route(req, model="org/custom-embed-v1")
                self.assertFalse(
                    any(m["model"] == "org/custom-embed-v1" for m in after_del["models"])
                )

    def test_mistral_embedding_resolves_to_mistral_embed_pricing(self):
        """EMBED_LLM_ID=mistral and mistral-embed both resolve to hosted $0.10/1M embedding pricing."""
        from utils.model_pricing import resolve_model_pricing
        from utils.token_tracker import TokenCostTracker

        mistral_alias = resolve_model_pricing("mistral", is_embed=True)
        self.assertTrue(mistral_alias["matched"])
        self.assertEqual(mistral_alias["category"], "embedding")
        self.assertAlmostEqual(mistral_alias["input_per_1m"], 0.10)
        self.assertEqual(mistral_alias["output_per_1m"], 0.0)

        api_mistral = resolve_model_pricing("mistral-embed", is_embed=True)
        self.assertTrue(api_mistral["matched"])
        self.assertAlmostEqual(api_mistral["input_per_1m"], 0.10)

        with patch.dict(os.environ, {"EMBED_LLM_ID": "mistral"}, clear=False):
            os.environ.pop("EMBED_PRICE_PER_PROMPT_TOKEN", None)
            tracker = TokenCostTracker(embed_model="mistral", print_to_console=False)
            self.assertAlmostEqual(tracker.calculate_cost(8_878, 0, model="mistral"), 8_878 * 0.10e-6, places=7)

    def test_litellm_registration_includes_cache_cost_fields(self):
        """Registered LiteLLM model specs include zero cache_creation/cache_read costs to avoid startup warning spam."""
        import utils.token_tracker as tt_mod
        from utils.token_tracker import TokenCostTracker

        fake_litellm = types.SimpleNamespace(register_model=MagicMock(), model_cost={})
        with patch.object(tt_mod, "HAS_LITELLM", True), patch.object(tt_mod, "litellm", fake_litellm):
            TokenCostTracker(chat_model="openai/gpt-oss-120b", embed_model="mistral", print_to_console=False)
            fake_litellm.register_model.assert_called_once()
            registered_map = fake_litellm.register_model.call_args[0][0]
            spec = registered_map["openai/gpt-oss-120b"]
            self.assertEqual(spec.get("cache_creation_input_token_cost"), 0.0)
            self.assertEqual(spec.get("cache_read_input_token_cost"), 0.0)

    def test_mlflow_missing_enrichment_logs_at_debug_not_info(self):
        """404 RESOURCE_DOES_NOT_EXIST on optional enrichment URIs logs at DEBUG instead of INFO traceback spam."""
        import logging
        import loaders.mlflow_asset_loader as mal_mod
        from loaders.mlflow_asset_loader import MlFlowAssetLoader

        loader = MlFlowAssetLoader(namespace="demo-ns", workspace="default")
        fake_mlflow = MagicMock()
        fake_mlflow.artifacts.download_artifacts.side_effect = RuntimeError(
            "404 Client Error: RESOURCE_DOES_NOT_EXIST: No such artifact: pricing/model_pricing_overrides.json"
        )
        with patch.object(mal_mod, "_ensure_mlflow_imported"), patch.object(
            mal_mod, "mlflow", fake_mlflow, create=True
        ):
            with self.assertLogs(level="DEBUG") as log_cm:
                res = loader._download_and_merge_enrichments(
                    ["mlflow-artifacts:/118/run1/artifacts/pricing/model_pricing_overrides.json"]
                )
            self.assertIsNone(res)
            info_404 = [
                r for r in log_cm.records
                if r.levelno >= logging.INFO and "_download_and_merge_enrichments" in r.getMessage()
            ]
            self.assertEqual(info_404, [])


if __name__ == "__main__":
    unittest.main()
