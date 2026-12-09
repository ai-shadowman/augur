"""FastAPI router for reading, adding/updating, and resetting/deleting model token pricing."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

_CODE_UNDERSTANDING_DIR = str(
    Path(__file__).resolve().parent.parent / "workflows" / "examples" / "code_understanding"
)
if _CODE_UNDERSTANDING_DIR not in sys.path:
    sys.path.insert(0, _CODE_UNDERSTANDING_DIR)

from services.model_pricing import (  # noqa: E402
    delete_model_pricing,
    list_model_pricing,
    upsert_model_pricing,
)

try:
    from ui.cluster import get_active_namespace, get_active_workspace
except ImportError:
    from cluster import get_active_namespace, get_active_workspace

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v2/model-pricing", tags=["model-pricing"])


class UpsertModelPricingRequest(BaseModel):
    model: str = Field(..., min_length=1, description="Model ID (e.g. openai/gpt-oss-120b or gpt-4o)")
    provider: str = Field(default="Custom", description="Model provider or family label")
    category: str | None = Field(default=None, description="'chat' or 'embedding'")
    input_per_1m: float = Field(..., description="USD cost per 1M input/prompt tokens")
    output_per_1m: float | None = Field(
        default=None, description="USD cost per 1M output/completion tokens"
    )
    aliases: list[str] = Field(default_factory=list, description="Optional shorthand aliases")


@router.get("")
def get_pricing_route(request: Request) -> dict[str, Any]:
    """Return the effective model pricing catalog (built-in + overrides + env)."""
    namespace = get_active_namespace(request)
    workspace = get_active_workspace(request)
    try:
        return list_model_pricing(namespace=namespace, workspace=workspace)
    except Exception as error:
        logger.exception("Failed to list model pricing")
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.post("")
def post_pricing_route(body: UpsertModelPricingRequest, request: Request) -> dict[str, Any]:
    """Add a custom model or override a built-in model's per-token pricing."""
    namespace = get_active_namespace(request)
    workspace = get_active_workspace(request)
    try:
        return upsert_model_pricing(
            {
                "model": (body.model or "").strip(),
                "provider": (body.provider or "").strip(),
                "category": body.category,
                "input_per_1m": body.input_per_1m,
                "output_per_1m": body.output_per_1m,
                "aliases": [str(alias).strip() for alias in (body.aliases or []) if str(alias).strip()],
            },
            namespace=namespace,
            workspace=workspace,
        )
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("Failed to upsert model pricing")
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.delete("")
def delete_pricing_route(
    request: Request,
    model: str = Query(..., min_length=1, description="Model ID to delete or reset to default"),
) -> dict[str, Any]:
    """Delete a custom model or reset an overridden built-in model back to factory default."""
    model_id = (model or "").strip()
    if not model_id:
        raise HTTPException(status_code=422, detail="model is required.")
    namespace = get_active_namespace(request)
    workspace = get_active_workspace(request)
    try:
        return delete_model_pricing(model_id, namespace=namespace, workspace=workspace)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error.args[0] if error.args else error)) from error
    except Exception as error:
        logger.exception("Failed to delete/reset model pricing")
        raise HTTPException(status_code=500, detail=str(error)) from error
