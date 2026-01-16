"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/app.db"

    # ASR Settings
    asr_model_size: Literal["tiny", "base", "small", "medium", "large-v3"] = "base"
    asr_device: Literal["cuda", "cpu", "auto"] = "auto"
    asr_compute_type: Literal["float16", "float32", "int8"] = "float16"
    asr_language: str = "vi"

    # TTS Settings
    tts_model: str = "tts_models/multilingual/multi-dataset/xtts_v2"
    tts_device: Literal["cuda", "cpu"] = "cuda"
    tts_language: str = "vi"

    # Audio Settings
    audio_sample_rate: int = 16000
    audio_channels: int = 1
    opus_bitrate: int = 24000


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
