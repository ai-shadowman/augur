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
for search_path in (str(_CODE_UNDERSTANDING_DIR), str(_REPO_ROOT), str(_REPO_ROOT / "ui")):
    if search_path not in sys.path:
        sys.path.insert(0, search_path)

for package_name in (
    "mlflow",
    "mlflow.tracking",
    "mlflow.version",
    "mlflow.metrics",
    "mlflow.metrics.genai",
):
    if package_name not in sys.modules:
        mock_module = MagicMock()
        mock_module.__path__ = []
        sys.modules[package_name] = mock_module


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
            "muse-glimmer-30b-fp8",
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

        # Muse Glimmer 30B FP8 and OpenShift AI / OpenRouter variants
        for muse_variant in (
            "muse-glimmer-30b-fp8",
            "openai/muse-glimmer-30b-fp8",
            "meta/muse-glimmer-30b",
            "hosted_vllm/RedHatAI/Muse-Glimmer-30B-FP8-block",
        ):
            muse_resolved = resolve_model_pricing(muse_variant)
            self.assertTrue(muse_resolved["matched"], f"Expected match for {muse_variant}")
            self.assertAlmostEqual(muse_resolved["input_per_1m"], 0.30)
            self.assertAlmostEqual(muse_resolved["output_per_1m"], 1.20)

    def test_precedence_env_json_and_file_override_builtin_catalog(self):
        """MODEL_PRICING_OVERRIDES env JSON > MODEL_PRICING_FILE > saved overrides > built-in catalog."""
        from utils.model_pricing import invalidate_pricing_cache, resolve_model_pricing

        with tempfile.TemporaryDirectory() as temp_dir:
            file_override_path = os.path.join(temp_dir, "custom_prices.json")
            with open(file_override_path, "w", encoding="utf-8") as override_file:
                json.dump(
                    {
                        "models": {
                            "gpt-4o": {"input_per_1m": 1.11, "output_per_1m": 4.44, "category": "chat"},
                            "my-airgapped-llm": {"input_per_1m": 0.75, "output_per_1m": 2.25, "category": "chat"},
                        }
                    },
                    override_file,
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
        import utils.token_tracker as token_tracker_module
        from utils.token_tracker import TokenCostTracker

        fake_litellm = MagicMock()
        fake_litellm.success_callback = []
        fake_litellm._async_success_callback = []
        fake_litellm.callbacks = []
        fake_litellm.failure_callback = []
        fake_litellm._async_failure_callback = []

        with patch.object(token_tracker_module, "HAS_LITELLM", True), patch.object(
            token_tracker_module, "litellm", fake_litellm
        ):
            tracker = TokenCostTracker(print_to_console=False)
            tracker.enable_litellm_callbacks(category="Data Generation")

            mock_response = MagicMock()
            mock_response.model = "hosted_vllm/Qwen/Qwen3-32B"
            mock_response.usage.prompt_tokens = 100_000
            mock_response.usage.completion_tokens = 50_000
            mock_response._response_cost = 0.0

            tracker._litellm_callback(
                kwargs={"model": "hosted_vllm/Qwen/Qwen3-32B", "response_cost": 0.0},
                completion_response=mock_response,
                start_time=0.0,
                end_time=1.0,
            )

            record = tracker.records["Data Generation (hosted_vllm/Qwen/Qwen3-32B)"]
            self.assertGreater(record["cost"], 0.0)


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

        with tempfile.TemporaryDirectory() as temp_dir:
            store_file = os.path.join(temp_dir, "model_pricing_overrides.json")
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
                    model_entry
                    for model_entry in after_add["models"]
                    if model_entry["model"] == "internal/rhel-coder-14b"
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
                gpt4o_item = next(
                    model_entry for model_entry in after_override["models"] if model_entry["model"] == "gpt-4o"
                )
                self.assertEqual(gpt4o_item["source"], "override")
                self.assertTrue(gpt4o_item["has_builtin"])
                self.assertAlmostEqual(gpt4o_item["builtin_input_per_1m"], 2.50)
                self.assertAlmostEqual(resolve_model_pricing("gpt-4o")["input_per_1m"], 1.50)

                # 3. Reset built-in override back to factory default via delete_model_pricing
                after_reset = delete_model_pricing("gpt-4o")
                gpt4o_reset = next(
                    model_entry for model_entry in after_reset["models"] if model_entry["model"] == "gpt-4o"
                )
                self.assertEqual(gpt4o_reset["source"], "builtin")
                self.assertAlmostEqual(gpt4o_reset["input_per_1m"], 2.50)

                # 4. Delete custom model removes it completely
                after_delete = delete_model_pricing("internal/rhel-coder-14b")
                self.assertFalse(
                    any(
                        model_entry["model"] == "internal/rhel-coder-14b"
                        for model_entry in after_delete["models"]
                    )
                )

                # 5. Attempting to delete an unmodified built-in model raises ValueError
                with self.assertRaises(ValueError):
                    delete_model_pricing("gpt-4o")

                # Verify list_model_pricing reflects persisted state
                listed = list_model_pricing()
                self.assertTrue(
                    any(model_entry["model"] == "gpt-4o" for model_entry in listed["models"])
                )

    def test_mlflow_asset_loader_persists_overrides_via_global_enrichments(self):
        """MlFlowAssetLoader saves and loads model pricing overrides at results/.enrichments/.assets/pricing/..."""
        import loaders.mlflow_asset_loader as mlflow_loader_module
        from loaders.mlflow_asset_loader import MlFlowAssetLoader

        loader = MlFlowAssetLoader(namespace="demo-ns", workspace="default")
        saved_payloads = []
        requested_uris = []

        def fake_register_enrichments(repo_dir=None, git_slug=None, enrichment_files=None):
            self.assertIsNone(git_slug)
            self.assertIn("pricing/model_pricing_overrides.json", enrichment_files)
            saved_payloads.append(enrichment_files["pricing/model_pricing_overrides.json"])
            return "ok"

        with tempfile.TemporaryDirectory() as temp_dir:
            artifact_file_path = os.path.join(temp_dir, "model_pricing_overrides.json")
            expected_suffix = "/results/.enrichments/.assets/pricing/model_pricing_overrides.json"

            def fake_download_artifacts(artifact_uri):
                requested_uris.append(artifact_uri)
                if not artifact_uri.endswith(expected_suffix) or not saved_payloads:
                    raise RuntimeError(f"404 RESOURCE_DOES_NOT_EXIST: {artifact_uri}")
                with open(artifact_file_path, "w", encoding="utf-8") as temp_artifact:
                    json.dump(saved_payloads[-1], temp_artifact)
                return artifact_file_path

            fake_checkpoint_run = types.SimpleNamespace(
                info=types.SimpleNamespace(
                    run_id="run-enrich-1",
                    artifact_uri="mlflow-artifacts:/100/run-enrich-1/artifacts",
                    start_time=1000,
                ),
                data=types.SimpleNamespace(tags={"category": "enrichments", "latest": "true"}),
            )
            fake_experiment = types.SimpleNamespace(
                experiment_id="100",
                artifact_location="mlflow-artifacts:/100",
                lifecycle_stage="active",
            )
            fake_mlflow = MagicMock()
            fake_mlflow.artifacts.download_artifacts.side_effect = fake_download_artifacts

            with patch.object(mlflow_loader_module, "_ensure_mlflow_imported"), \
                 patch.object(mlflow_loader_module, "mlflow", fake_mlflow, create=True), \
                 patch.object(mlflow_loader_module, "MlflowClient"), \
                 patch.object(loader, "get_or_create_experiment_by_name", return_value=fake_experiment), \
                 patch.object(loader, "_get_global_enrichment_runs", return_value=[fake_checkpoint_run]) as mock_global_runs, \
                 patch.object(loader, "register_enrichments", side_effect=fake_register_enrichments):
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
                self.assertIn("my-vllm/granite-custom", loaded.get("models", {}))
                mock_global_runs.assert_called()
                self.assertTrue(any(uri.endswith(expected_suffix) for uri in requested_uris))

                loader.delete_model_pricing_override("my-vllm/granite-custom")
                loaded_after = loader.load_model_pricing_overrides()
                self.assertNotIn("my-vllm/granite-custom", loaded_after.get("models", {}))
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
            self.headers = {
                header_name.lower(): header_value
                for header_name, header_value in (headers or {}).items()
            }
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
            def _decorator(handler):
                self.routes.append(("GET", self.prefix + path, handler))
                return handler
            return _decorator

        def post(self, path: str, **kwargs):
            def _decorator(handler):
                self.routes.append(("POST", self.prefix + path, handler))
                return handler
            return _decorator

        def delete(self, path: str, **kwargs):
            def _decorator(handler):
                self.routes.append(("DELETE", self.prefix + path, handler))
                return handler
            return _decorator

    class FastAPI(APIRouter):
        def __init__(self, **kwargs):
            super().__init__()
            self.middlewares = []

        def add_middleware(self, middleware_class, **kwargs):
            self.middlewares.append((middleware_class, kwargs))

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
            for field_name, field_value in type(self).__dict__.items():
                if field_name.startswith("_") or callable(field_value):
                    continue
                if isinstance(field_value, _FieldSpec):
                    setattr(
                        self,
                        field_name,
                        field_value.default_factory() if field_value.default_factory else field_value.default,
                    )
                else:
                    setattr(self, field_name, field_value)
            for field_name, field_value in kwargs.items():
                setattr(self, field_name, field_value)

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
    _fastapi_static.StaticFiles = lambda **static_kwargs: static_kwargs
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
            getattr(route, "path", route[1] if isinstance(route, tuple) else "")
            for route in getattr(ui_main.app, "routes", [])
        }
        self.assertIn("/api/v2/model-pricing", route_paths)

        request = Request(headers={"X-CU-Namespace": "demo-ns"})
        with tempfile.TemporaryDirectory() as temp_dir:
            store_file = os.path.join(temp_dir, "overrides.json")
            with patch.dict(
                os.environ,
                {"ASSET_LOADER": "local", "MODEL_PRICING_OVERRIDES_STORE": store_file},
                clear=False,
            ):
                initial_catalog = get_pricing_route(request)
                self.assertIn("defaults", initial_catalog)
                self.assertGreaterEqual(len(initial_catalog["models"]), 35)

                # Validation rejects negative prices and invalid categories
                with self.assertRaises(HTTPException) as negative_price_error:
                    post_pricing_route(
                        UpsertModelPricingRequest(
                            model="bad/model",
                            category="chat",
                            input_per_1m=-1.0,
                            output_per_1m=1.0,
                        ),
                        request,
                    )
                self.assertEqual(negative_price_error.exception.status_code, 422)

                with self.assertRaises(HTTPException) as category_error:
                    post_pricing_route(
                        UpsertModelPricingRequest(
                            model="bad/model",
                            category="audio",
                            input_per_1m=1.0,
                            output_per_1m=1.0,
                        ),
                        request,
                    )
                self.assertEqual(category_error.exception.status_code, 422)

                # Upsert custom embedding model (output_per_1m defaults to 0.0)
                updated_catalog = post_pricing_route(
                    UpsertModelPricingRequest(
                        model="org/custom-embed-v1",
                        provider="Internal",
                        category="embedding",
                        input_per_1m=0.04,
                        aliases=["custom-embed-v1"],
                    ),
                    request,
                )
                added_model = next(
                    model_entry
                    for model_entry in updated_catalog["models"]
                    if model_entry["model"] == "org/custom-embed-v1"
                )
                self.assertEqual(added_model["source"], "custom")
                self.assertEqual(added_model["output_per_1m"], 0.0)

                # Deleting unmodified built-in returns 400; unknown model returns 404
                with self.assertRaises(HTTPException) as builtin_error:
                    delete_pricing_route(request, model="gpt-4o")
                self.assertEqual(builtin_error.exception.status_code, 400)

                with self.assertRaises(HTTPException) as missing_error:
                    delete_pricing_route(request, model="nonexistent/model")
                self.assertEqual(missing_error.exception.status_code, 404)

                # Deleting custom model removes it
                after_delete = delete_pricing_route(request, model="org/custom-embed-v1")
                self.assertFalse(
                    any(
                        model_entry["model"] == "org/custom-embed-v1"
                        for model_entry in after_delete["models"]
                    )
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
        import utils.token_tracker as token_tracker_module
        from utils.token_tracker import TokenCostTracker

        fake_litellm = types.SimpleNamespace(register_model=MagicMock(), model_cost={})
        with patch.object(token_tracker_module, "HAS_LITELLM", True), patch.object(
            token_tracker_module, "litellm", fake_litellm
        ):
            TokenCostTracker(chat_model="openai/gpt-oss-120b", embed_model="mistral", print_to_console=False)
            fake_litellm.register_model.assert_called_once()
            registered_map = fake_litellm.register_model.call_args[0][0]
            model_spec = registered_map["openai/gpt-oss-120b"]
            self.assertEqual(model_spec.get("cache_creation_input_token_cost"), 0.0)
            self.assertEqual(model_spec.get("cache_read_input_token_cost"), 0.0)

    def test_mlflow_missing_enrichment_logs_at_debug_not_info(self):
        """404 RESOURCE_DOES_NOT_EXIST on optional enrichment URIs logs at DEBUG instead of INFO traceback spam."""
        import logging
        import loaders.mlflow_asset_loader as mlflow_loader_module
        from loaders.mlflow_asset_loader import MlFlowAssetLoader

        loader = MlFlowAssetLoader(namespace="demo-ns", workspace="default")
        fake_mlflow = MagicMock()
        fake_mlflow.artifacts.download_artifacts.side_effect = RuntimeError(
            "404 Client Error: RESOURCE_DOES_NOT_EXIST: No such artifact: pricing/model_pricing_overrides.json"
        )
        with patch.object(mlflow_loader_module, "_ensure_mlflow_imported"), patch.object(
            mlflow_loader_module, "mlflow", fake_mlflow, create=True
        ):
            with self.assertLogs(level="DEBUG") as log_context:
                merged_result = loader._download_and_merge_enrichments(
                    ["mlflow-artifacts:/118/run1/artifacts/pricing/model_pricing_overrides.json"]
                )
            self.assertIsNone(merged_result)
            info_404_records = [
                log_record
                for log_record in log_context.records
                if log_record.levelno >= logging.INFO
                and "_download_and_merge_enrichments" in log_record.getMessage()
            ]
            self.assertEqual(info_404_records, [])

    def test_normalize_pricing_rejects_nan_infinity_and_invalid_category(self):
        """normalize_pricing_entry rejects NaN, Infinity, and invalid category values across env/file/API."""
        import math
        from utils.model_pricing import (
            invalidate_pricing_cache,
            normalize_pricing_entry,
            resolve_model_pricing,
        )

        with self.assertRaises(ValueError):
            normalize_pricing_entry("gpt-4o", {"input_per_1m": float("nan"), "output_per_1m": 1.0})
        with self.assertRaises(ValueError):
            normalize_pricing_entry("gpt-4o", {"input_per_1m": 1.0, "output_per_1m": float("inf")})
        with self.assertRaises(ValueError):
            normalize_pricing_entry("gpt-4o", {"category": "audio", "input_per_1m": 1.0, "output_per_1m": 1.0})

        with patch.dict(
            os.environ,
            {"MODEL_PRICING_OVERRIDES": '{"gpt-4o": {"input_per_1m": "NaN", "output_per_1m": 1.0}}'},
            clear=False,
        ):
            invalidate_pricing_cache()
            resolved = resolve_model_pricing("gpt-4o")
            self.assertTrue(math.isfinite(resolved["input_per_1m"]))
            self.assertAlmostEqual(resolved["input_per_1m"], 2.50)

    def test_effective_catalog_and_file_overrides_are_cached_across_calls(self):
        """Repeated resolve_model_pricing calls reuse cached catalog and file overrides until invalidated."""
        import builtins
        from utils.model_pricing import invalidate_pricing_cache, resolve_model_pricing

        with tempfile.TemporaryDirectory() as temp_dir:
            override_file_path = os.path.join(temp_dir, "cached_prices.json")
            with open(override_file_path, "w", encoding="utf-8") as override_file:
                json.dump(
                    {"models": {"cached/model-7b": {"input_per_1m": 0.42, "output_per_1m": 0.84, "category": "chat"}}},
                    override_file,
                )

            open_count = 0
            real_open = builtins.open

            def counting_open(file, *args, **kwargs):
                nonlocal open_count
                if os.path.abspath(str(file)) == os.path.abspath(override_file_path):
                    open_count += 1
                return real_open(file, *args, **kwargs)

            with patch.dict(os.environ, {"MODEL_PRICING_FILE": override_file_path}, clear=False), \
                 patch.object(builtins, "open", side_effect=counting_open):
                invalidate_pricing_cache()
                for _ in range(5):
                    resolved = resolve_model_pricing("cached/model-7b")
                    self.assertAlmostEqual(resolved["input_per_1m"], 0.42)
                self.assertEqual(open_count, 1)

                invalidate_pricing_cache()
                resolve_model_pricing("cached/model-7b")
                self.assertEqual(open_count, 2)

    def test_token_cost_tracker_passes_namespace_and_workspace_to_pricing_resolver(self):
        """TokenCostTracker resolves namespace-scoped pricing overrides rather than falling back to pod default."""
        from utils.model_pricing import invalidate_pricing_cache
        from utils.token_tracker import TokenCostTracker

        def fake_loader_factory(namespace=None, workspace=None):
            mock_loader = MagicMock()
            if namespace == "team-b" and workspace == "ws-1":
                mock_loader.load_model_pricing_overrides.return_value = {
                    "models": {
                        "openai/gpt-oss-120b": {
                            "provider": "OpenAI",
                            "category": "chat",
                            "input_per_1m": 1.23,
                            "output_per_1m": 4.56,
                        }
                    }
                }
            else:
                mock_loader.load_model_pricing_overrides.return_value = {}
            return mock_loader

        with patch.dict(os.environ, {"MLFLOW_WORKSPACE": "demo"}, clear=False), \
             patch("loaders.default_asset_loader.DefaultAssetLoader", side_effect=fake_loader_factory):
            os.environ.pop("CHAT_PRICE_PER_PROMPT_TOKEN", None)
            os.environ.pop("CHAT_PRICE_PER_OUTPUT_TOKEN", None)
            invalidate_pricing_cache()

            tracker = TokenCostTracker(
                chat_model="openai/gpt-oss-120b",
                namespace="team-b",
                workspace="ws-1",
                print_to_console=False,
            )
            cost = tracker.calculate_cost(1_000_000, 1_000_000, model="openai/gpt-oss-120b")
            self.assertAlmostEqual(cost, 1.23 + 4.56, places=5)


if __name__ == "__main__":
    unittest.main()
