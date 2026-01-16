"""Admin REST API for managing LLM providers and settings."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from database.models import LLMModel, LLMProvider, SystemSetting
from modules.llm import LLMClient

from .schemas import (
    ConnectionTestRequest,
    ConnectionTestResponse,
    DefaultModelRequest,
    ModelCreate,
    ModelResponse,
    ProviderCreate,
    ProviderResponse,
    ProviderUpdate,
    ProviderWithModels,
    SettingResponse,
    SettingUpdate,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])


# ============ Provider Endpoints ============


@router.get("/providers", response_model=list[ProviderWithModels])
async def list_providers(db: AsyncSession = Depends(get_db)):
    """List all LLM providers with their models."""
    result = await db.execute(
        select(LLMProvider).options(selectinload(LLMProvider.models))
    )
    providers = result.scalars().all()
    return providers


@router.get("/providers/{provider_id}", response_model=ProviderWithModels)
async def get_provider(provider_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific provider by ID."""
    result = await db.execute(
        select(LLMProvider)
        .where(LLMProvider.id == provider_id)
        .options(selectinload(LLMProvider.models))
    )
    provider = result.scalar_one_or_none()

    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    return provider


@router.post("/providers", response_model=ProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider(data: ProviderCreate, db: AsyncSession = Depends(get_db)):
    """Create a new LLM provider."""
    provider = LLMProvider(
        name=data.name,
        base_url=data.base_url,
        api_key=data.api_key,
        is_active=data.is_active,
    )
    db.add(provider)
    await db.commit()
    await db.refresh(provider)
    return provider


@router.put("/providers/{provider_id}", response_model=ProviderResponse)
async def update_provider(
    provider_id: int,
    data: ProviderUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update an existing provider."""
    result = await db.execute(
        select(LLMProvider).where(LLMProvider.id == provider_id)
    )
    provider = result.scalar_one_or_none()

    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    # Update fields if provided
    if data.name is not None:
        provider.name = data.name
    if data.base_url is not None:
        provider.base_url = data.base_url
    if data.api_key is not None:
        provider.api_key = data.api_key
    if data.is_active is not None:
        provider.is_active = data.is_active

    await db.commit()
    await db.refresh(provider)
    return provider


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(provider_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a provider and all its models."""
    result = await db.execute(
        select(LLMProvider).where(LLMProvider.id == provider_id)
    )
    provider = result.scalar_one_or_none()

    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    await db.delete(provider)
    await db.commit()


@router.post("/providers/{provider_id}/fetch-models", response_model=list[ModelResponse])
async def fetch_provider_models(provider_id: int, db: AsyncSession = Depends(get_db)):
    """Fetch available models from a provider and save them."""
    result = await db.execute(
        select(LLMProvider).where(LLMProvider.id == provider_id)
    )
    provider = result.scalar_one_or_none()

    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    # Connect to provider and list models
    client = LLMClient(
        base_url=provider.base_url,
        api_key=provider.api_key or "not-needed",
    )

    try:
        models_data = await client.list_models()
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to fetch models: {str(e)}",
        )

    # Get existing model IDs for this provider
    existing_result = await db.execute(
        select(LLMModel.model_id).where(LLMModel.provider_id == provider_id)
    )
    existing_model_ids = set(existing_result.scalars().all())

    # Add new models
    new_models = []
    for model_data in models_data:
        model_id = model_data["id"]
        if model_id not in existing_model_ids:
            model = LLMModel(
                provider_id=provider_id,
                model_id=model_id,
                display_name=model_id,
            )
            db.add(model)
            new_models.append(model)

    await db.commit()

    # Refresh and return all models for this provider
    result = await db.execute(
        select(LLMModel).where(LLMModel.provider_id == provider_id)
    )
    return result.scalars().all()


@router.post("/providers/test-connection", response_model=ConnectionTestResponse)
async def test_provider_connection(data: ConnectionTestRequest):
    """Test connection to a provider."""
    client = LLMClient(
        base_url=data.base_url,
        api_key=data.api_key or "not-needed",
    )

    try:
        models = await client.list_models()
        return ConnectionTestResponse(
            success=True,
            message=f"Successfully connected. Found {len(models)} models.",
            models=models,
        )
    except Exception as e:
        return ConnectionTestResponse(
            success=False,
            message=f"Connection failed: {str(e)}",
            models=[],
        )


# ============ Model Endpoints ============


@router.get("/models", response_model=list[ModelResponse])
async def list_models(
    provider_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
):
    """List all models, optionally filtered by provider."""
    query = select(LLMModel)
    if provider_id:
        query = query.where(LLMModel.provider_id == provider_id)

    result = await db.execute(query)
    return result.scalars().all()


@router.post("/models", response_model=ModelResponse, status_code=status.HTTP_201_CREATED)
async def create_model(data: ModelCreate, db: AsyncSession = Depends(get_db)):
    """Manually add a model."""
    # Verify provider exists
    result = await db.execute(
        select(LLMProvider).where(LLMProvider.id == data.provider_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Provider not found")

    model = LLMModel(
        provider_id=data.provider_id,
        model_id=data.model_id,
        display_name=data.display_name,
        is_default=data.is_default,
    )
    db.add(model)
    await db.commit()
    await db.refresh(model)
    return model


@router.delete("/models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model(model_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a model."""
    result = await db.execute(select(LLMModel).where(LLMModel.id == model_id))
    model = result.scalar_one_or_none()

    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    await db.delete(model)
    await db.commit()


@router.post("/models/set-default")
async def set_default_model(data: DefaultModelRequest, db: AsyncSession = Depends(get_db)):
    """Set a model as the default."""
    # Reset all defaults
    await db.execute(
        select(LLMModel).where(LLMModel.is_default == True)
    )
    result = await db.execute(select(LLMModel).where(LLMModel.is_default == True))
    for model in result.scalars().all():
        model.is_default = False

    # Set new default
    result = await db.execute(select(LLMModel).where(LLMModel.id == data.model_id))
    model = result.scalar_one_or_none()

    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    model.is_default = True
    await db.commit()

    return {"message": f"Model {model.model_id} set as default"}


@router.get("/models/default", response_model=Optional[ModelResponse])
async def get_default_model(db: AsyncSession = Depends(get_db)):
    """Get the current default model."""
    result = await db.execute(
        select(LLMModel).where(LLMModel.is_default == True)
    )
    return result.scalar_one_or_none()


# ============ Settings Endpoints ============


@router.get("/settings", response_model=list[SettingResponse])
async def list_settings(db: AsyncSession = Depends(get_db)):
    """List all system settings."""
    result = await db.execute(select(SystemSetting))
    return result.scalars().all()


@router.get("/settings/{key}", response_model=SettingResponse)
async def get_setting(key: str, db: AsyncSession = Depends(get_db)):
    """Get a specific setting by key."""
    result = await db.execute(
        select(SystemSetting).where(SystemSetting.key == key)
    )
    setting = result.scalar_one_or_none()

    if not setting:
        raise HTTPException(status_code=404, detail="Setting not found")

    return setting


@router.put("/settings/{key}", response_model=SettingResponse)
async def update_setting(
    key: str,
    data: SettingUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update or create a setting."""
    result = await db.execute(
        select(SystemSetting).where(SystemSetting.key == key)
    )
    setting = result.scalar_one_or_none()

    if setting:
        setting.value = data.value
    else:
        setting = SystemSetting(key=key, value=data.value)
        db.add(setting)

    await db.commit()
    await db.refresh(setting)
    return setting
