"""LLM module with OpenAI-compatible API interface."""

import logging
from typing import Any, AsyncGenerator, Optional

import httpx
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


class LLMClient:
    """LLM client with OpenAI-compatible API interface.

    Supports any provider that implements the OpenAI API format:
    - Ollama (http://localhost:11434/v1)
    - vLLM (http://localhost:8000/v1)
    - OpenAI (https://api.openai.com/v1)
    - etc.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str = "not-needed",
        model: str = "llama3.2",
        timeout: float = 60.0,
    ):
        """Initialize LLM client.

        Args:
            base_url: Base URL of the OpenAI-compatible API
            api_key: API key (use "not-needed" for local providers)
            model: Default model to use
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

        # Initialize OpenAI client
        self._client = AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=httpx.Timeout(timeout),
        )

    async def chat(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        stream: bool = False,
        **kwargs: Any,
    ) -> str | AsyncGenerator[str, None]:
        """Send chat completion request.

        Args:
            messages: List of messages [{"role": "user", "content": "Hello"}]
            model: Model to use (overrides default)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
            **kwargs: Additional parameters passed to the API

        Returns:
            Complete response text if stream=False,
            AsyncGenerator yielding text chunks if stream=True
        """
        model = model or self.model

        if stream:
            return self._stream_chat(messages, model, temperature, max_tokens, **kwargs)
        else:
            return await self._complete_chat(
                messages, model, temperature, max_tokens, **kwargs
            )

    async def _complete_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs: Any,
    ) -> str:
        """Non-streaming chat completion."""
        try:
            response = await self._client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=False,
                **kwargs,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"LLM chat error: {e}")
            raise

    async def _stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion."""
        try:
            stream = await self._client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs,
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            logger.error(f"LLM stream error: {e}")
            raise

    async def list_models(self) -> list[dict[str, Any]]:
        """List available models from the provider.

        Returns:
            List of model info dictionaries
        """
        try:
            response = await self._client.models.list()
            return [
                {
                    "id": model.id,
                    "created": model.created,
                    "owned_by": model.owned_by,
                }
                for model in response.data
            ]
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            raise

    async def test_connection(self) -> bool:
        """Test connection to the provider.

        Returns:
            True if connection successful
        """
        try:
            await self.list_models()
            return True
        except Exception as e:
            logger.warning(f"Connection test failed: {e}")
            return False


class ConversationManager:
    """Manage conversation history for a session."""

    def __init__(
        self,
        system_prompt: str = "You are a helpful voice assistant. Keep your responses concise and natural for speech.",
        max_history: int = 10,
    ):
        """Initialize conversation manager.

        Args:
            system_prompt: System prompt for the conversation
            max_history: Maximum number of messages to keep in history
        """
        self.system_prompt = system_prompt
        self.max_history = max_history
        self.messages: list[dict[str, str]] = []

    def add_user_message(self, content: str) -> None:
        """Add a user message to history."""
        self.messages.append({"role": "user", "content": content})
        self._trim_history()

    def add_assistant_message(self, content: str) -> None:
        """Add an assistant message to history."""
        self.messages.append({"role": "assistant", "content": content})
        self._trim_history()

    def get_messages(self) -> list[dict[str, str]]:
        """Get all messages including system prompt."""
        return [{"role": "system", "content": self.system_prompt}] + self.messages

    def clear(self) -> None:
        """Clear conversation history."""
        self.messages = []

    def _trim_history(self) -> None:
        """Trim history to max_history messages."""
        if len(self.messages) > self.max_history * 2:
            # Keep only recent messages
            self.messages = self.messages[-self.max_history * 2 :]
