"""XiaoZhi Voice Assistant - Main Application."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy import select

from api import admin_router
from config import get_settings
from database import get_db, init_db, LLMModel, LLMProvider
from handlers.websocket_handler import manager, VoiceAssistantSession
from modules.llm import LLMClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting XiaoZhi Voice Assistant...")
    await init_db()
    logger.info("Database initialized")

    yield

    # Shutdown
    logger.info("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="XiaoZhi Voice Assistant",
    description="WebSocket-based voice assistant with ASR, LLM, and TTS",
    version="1.0.0",
    lifespan=lifespan,
)

# Include routers
app.include_router(admin_router)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    """Serve the admin UI."""
    return FileResponse("static/index.html")


@app.get("/demo")
async def demo():
    """Serve the ASR demo client."""
    return FileResponse("static/demo.html")


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


async def get_default_llm_client():
    """Get LLM client for the default model."""
    async for db in get_db():
        # Get default model
        result = await db.execute(
            select(LLMModel).where(LLMModel.is_default == True)
        )
        default_model = result.scalar_one_or_none()

        if not default_model:
            # No default, try to get any model
            result = await db.execute(
                select(LLMModel).limit(1)
            )
            default_model = result.scalar_one_or_none()

        if not default_model:
            return None

        # Get provider
        result = await db.execute(
            select(LLMProvider).where(LLMProvider.id == default_model.provider_id)
        )
        provider = result.scalar_one_or_none()

        if not provider:
            return None

        return LLMClient(
            base_url=provider.base_url,
            api_key=provider.api_key or "not-needed",
            model=default_model.model_id,
        )


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for voice assistant."""
    # Get LLM client
    llm_client = await get_default_llm_client()

    # Accept connection and create session
    session = await manager.connect(websocket, llm_client)

    try:
        # Handle messages until disconnect
        await manager.handle_session(session)
    except WebSocketDisconnect:
        logger.info(f"Client disconnected: {session.session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        manager.disconnect(session.session_id)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
