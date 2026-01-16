"""Pydantic schemas for API requests and responses."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl


# Provider Schemas


class ProviderBase(BaseModel):
    """Base provider schema."""

    name: str = Field(..., min_length=1, max_length=100)
    base_url: str = Field(..., min_length=1)
    api_key: Optional[str] = Field(None, max_length=500)
    is_active: bool = True


class ProviderCreate(ProviderBase):
    """Schema for creating a provider."""

    pass


class ProviderUpdate(BaseModel):
    """Schema for updating a provider."""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    base_url: Optional[str] = Field(None, min_length=1)
    api_key: Optional[str] = Field(None, max_length=500)
    is_active: Optional[bool] = None


class ProviderResponse(ProviderBase):
    """Schema for provider response."""

    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProviderWithModels(ProviderResponse):
    """Provider response with models."""

    models: list["ModelResponse"] = []


# Model Schemas


class ModelBase(BaseModel):
    """Base model schema."""

    model_id: str = Field(..., min_length=1, max_length=200)
    display_name: Optional[str] = Field(None, max_length=200)
    is_default: bool = False


class ModelCreate(ModelBase):
    """Schema for creating a model."""

    provider_id: int


class ModelResponse(ModelBase):
    """Schema for model response."""

    id: int
    provider_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ModelWithProvider(ModelResponse):
    """Model response with provider info."""

    provider: ProviderResponse


# Settings Schemas


class SettingBase(BaseModel):
    """Base setting schema."""

    key: str = Field(..., min_length=1, max_length=100)
    value: Optional[str] = None
    description: Optional[str] = None


class SettingUpdate(BaseModel):
    """Schema for updating a setting."""

    value: Optional[str] = None


class SettingResponse(SettingBase):
    """Schema for setting response."""

    updated_at: datetime

    class Config:
        from_attributes = True


# Connection Test


class ConnectionTestRequest(BaseModel):
    """Schema for testing provider connection."""

    base_url: str
    api_key: Optional[str] = None


class ConnectionTestResponse(BaseModel):
    """Schema for connection test response."""

    success: bool
    message: str
    models: list[dict] = []


# Default Model Settings


class DefaultModelRequest(BaseModel):
    """Schema for setting default model."""

    model_id: int


# Update forward references
ProviderWithModels.model_rebuild()
