"""WebSocket handler for voice assistant sessions."""

import asyncio
import base64
import json
import logging
from typing import Any, Optional
from uuid import uuid4

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect

from config import get_settings
from models.messages import (
    AudioMessage,
    AudioResponseMessage,
    ConfigMessage,
    ErrorMessage,
    LLMChunkMessage,
    MessageType,
    SessionStatus,
    StatusMessage,
    TextMessage,
    TranscriptionMessage,
    parse_message,
)
from modules.asr import ASRProcessor
from modules.llm import ConversationManager, LLMClient
from modules.tts import TTSProcessor
from utils.audio import get_codec

logger = logging.getLogger(__name__)
settings = get_settings()


class VoiceAssistantSession:
    """A voice assistant session for a single WebSocket connection."""

    def __init__(
        self,
        session_id: str,
        websocket: WebSocket,
        asr: ASRProcessor,
        tts: TTSProcessor,
        llm_client: Optional[LLMClient] = None,
    ):
        """Initialize voice assistant session.

        Args:
            session_id: Unique session identifier
            websocket: WebSocket connection
            asr: ASR processor instance
            tts: TTS processor instance
            llm_client: LLM client instance (optional, can be set via config)
        """
        self.session_id = session_id
        self.websocket = websocket
        self.asr = asr
        self.tts = tts
        self.llm_client = llm_client
        self.conversation = ConversationManager()
        self.audio_codec = get_codec()

        # Session state
        self.status = SessionStatus.IDLE
        self.is_listening = False
        self.audio_buffer: list[bytes] = []

        # Configuration
        self.language = settings.asr_language
        self.model: Optional[str] = None

    async def send_message(self, message: dict[str, Any]) -> None:
        """Send a JSON message to the client."""
        try:
            await self.websocket.send_json(message)
        except Exception as e:
            logger.error(f"Failed to send message: {e}")

    async def send_status(self, status: SessionStatus) -> None:
        """Send status update to client."""
        self.status = status
        msg = StatusMessage(status=status)
        await self.send_message(msg.model_dump(mode="json"))

    async def send_error(self, message: str, code: Optional[str] = None) -> None:
        """Send error message to client."""
        msg = ErrorMessage(message=message, code=code)
        await self.send_message(msg.model_dump(mode="json"))

    async def handle_start_listening(self) -> None:
        """Handle start listening command."""
        self.is_listening = True
        self.audio_buffer = []
        await self.send_status(SessionStatus.LISTENING)
        logger.debug(f"Session {self.session_id}: Started listening")

    async def handle_stop_listening(self) -> None:
        """Handle stop listening command and process audio."""
        self.is_listening = False
        await self.send_status(SessionStatus.PROCESSING)
        logger.debug(f"Session {self.session_id}: Stopped listening, processing audio")

        if not self.audio_buffer:
            await self.send_error("No audio data received")
            await self.send_status(SessionStatus.IDLE)
            return

        try:
            # Combine all audio chunks
            audio_data = b"".join(self.audio_buffer)

            # Transcribe audio
            text = await self.asr.transcribe_async(audio_data, language=self.language)

            if not text.strip():
                await self.send_error("Could not transcribe audio")
                await self.send_status(SessionStatus.IDLE)
                return

            # Send transcription to client
            trans_msg = TranscriptionMessage(text=text, language=self.language)
            await self.send_message(trans_msg.model_dump(mode="json"))

            # Process with LLM and TTS
            await self.process_text(text)

        except Exception as e:
            logger.error(f"Error processing audio: {e}")
            await self.send_error(str(e))
            await self.send_status(SessionStatus.IDLE)

    async def handle_audio(self, message: AudioMessage) -> None:
        """Handle incoming audio data."""
        if not self.is_listening:
            return

        try:
            # Decode audio data from base64
            audio_bytes = base64.b64decode(message.data)

            # For webm/opus from browser, keep raw bytes for ASR to convert via ffmpeg
            if message.format in ("webm", "opus"):
                # Keep as-is, ASR will handle conversion
                self.audio_buffer.append(audio_bytes)
            elif message.format == "wav":
                audio_bytes, _ = self.audio_codec.wav_to_pcm(audio_bytes)
                self.audio_buffer.append(audio_bytes)
            elif message.format == "pcm":
                self.audio_buffer.append(audio_bytes)
            else:
                # Default: assume raw bytes
                self.audio_buffer.append(audio_bytes)

        except Exception as e:
            logger.error(f"Error handling audio: {e}")

    async def handle_text(self, message: TextMessage) -> None:
        """Handle text message (skip ASR)."""
        await self.send_status(SessionStatus.PROCESSING)
        await self.process_text(message.content)

    async def handle_config(self, message: ConfigMessage) -> None:
        """Handle configuration update."""
        if message.language:
            self.language = message.language

        if message.model:
            self.model = message.model

        logger.debug(
            f"Session {self.session_id}: Config updated - "
            f"language={self.language}, model={self.model}"
        )

    async def process_text(self, text: str) -> None:
        """Process text through LLM and TTS pipeline.

        Args:
            text: User's text input
        """
        if not self.llm_client:
            await self.send_error("No LLM provider configured")
            await self.send_status(SessionStatus.IDLE)
            return

        try:
            # Add user message to conversation
            self.conversation.add_user_message(text)

            # Get LLM response (streaming)
            full_response = ""
            async for chunk in await self.llm_client.chat(
                messages=self.conversation.get_messages(),
                model=self.model,
                stream=True,
            ):
                full_response += chunk
                msg = LLMChunkMessage(text=chunk, is_final=False)
                await self.send_message(msg.model_dump(mode="json"))

            # Send final LLM chunk
            msg = LLMChunkMessage(text="", is_final=True)
            await self.send_message(msg.model_dump(mode="json"))

            # Add assistant response to conversation
            self.conversation.add_assistant_message(full_response)

            # Generate and send TTS audio
            await self.send_status(SessionStatus.SPEAKING)
            await self.synthesize_and_send(full_response)

            await self.send_status(SessionStatus.IDLE)

        except Exception as e:
            logger.error(f"Error processing text: {e}")
            await self.send_error(str(e))
            await self.send_status(SessionStatus.IDLE)

    async def synthesize_and_send(self, text: str) -> None:
        """Synthesize text to speech and send to client.

        Args:
            text: Text to synthesize
        """
        try:
            # Split text for streaming
            chunks = self.tts.split_text_for_streaming(text)

            for i, chunk_text in enumerate(chunks):
                is_final = i == len(chunks) - 1

                # Synthesize audio
                audio = await self.tts.synthesize_async(chunk_text, language=self.language)

                # Convert to int16 PCM
                audio_int16 = (audio * 32767).astype(np.int16)

                # Encode to Opus
                opus_frames = self.audio_codec.encode_opus(audio_int16.tobytes())

                # Send each Opus frame
                for j, frame in enumerate(opus_frames):
                    frame_is_final = is_final and j == len(opus_frames) - 1
                    audio_b64 = base64.b64encode(frame).decode("utf-8")
                    msg = AudioResponseMessage(
                        data=audio_b64,
                        format="opus",
                        sample_rate=self.tts.sample_rate,
                        is_final=frame_is_final,
                    )
                    await self.send_message(msg.model_dump(mode="json"))

        except Exception as e:
            logger.error(f"TTS error: {e}")
            await self.send_error(f"TTS error: {e}")

    async def process_message(self, data: dict[str, Any]) -> None:
        """Process incoming WebSocket message.

        Args:
            data: Message data dictionary
        """
        try:
            message = parse_message(data)

            if message.type == MessageType.START_LISTENING:
                await self.handle_start_listening()
            elif message.type == MessageType.STOP_LISTENING:
                await self.handle_stop_listening()
            elif message.type == MessageType.AUDIO:
                await self.handle_audio(message)
            elif message.type == MessageType.TEXT:
                await self.handle_text(message)
            elif message.type == MessageType.CONFIG:
                await self.handle_config(message)
            else:
                await self.send_error(f"Unknown message type: {message.type}")

        except Exception as e:
            logger.error(f"Error processing message: {e}")
            await self.send_error(str(e))


class ConnectionManager:
    """Manage WebSocket connections and sessions."""

    def __init__(self):
        """Initialize connection manager."""
        self.sessions: dict[str, VoiceAssistantSession] = {}
        self._asr: Optional[ASRProcessor] = None
        self._tts: Optional[TTSProcessor] = None

    @property
    def asr(self) -> ASRProcessor:
        """Get shared ASR processor."""
        if self._asr is None:
            self._asr = ASRProcessor()
        return self._asr

    @property
    def tts(self) -> TTSProcessor:
        """Get shared TTS processor."""
        if self._tts is None:
            self._tts = TTSProcessor()
        return self._tts

    async def connect(
        self,
        websocket: WebSocket,
        llm_client: Optional[LLMClient] = None,
    ) -> VoiceAssistantSession:
        """Accept a new WebSocket connection.

        Args:
            websocket: WebSocket connection
            llm_client: LLM client to use for this session

        Returns:
            New VoiceAssistantSession
        """
        await websocket.accept()

        session_id = str(uuid4())
        session = VoiceAssistantSession(
            session_id=session_id,
            websocket=websocket,
            asr=self.asr,
            tts=self.tts,
            llm_client=llm_client,
        )

        self.sessions[session_id] = session
        logger.info(f"New session connected: {session_id}")

        return session

    def disconnect(self, session_id: str) -> None:
        """Remove a session.

        Args:
            session_id: Session ID to remove
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Session disconnected: {session_id}")

    async def handle_session(self, session: VoiceAssistantSession) -> None:
        """Handle messages for a session until disconnect.

        Args:
            session: Voice assistant session
        """
        try:
            while True:
                # Receive message (can be text or binary)
                message = await session.websocket.receive()

                if message["type"] == "websocket.disconnect":
                    break

                if "text" in message:
                    data = json.loads(message["text"])
                    await session.process_message(data)
                elif "bytes" in message:
                    # Binary audio data - treat as audio message
                    audio_b64 = base64.b64encode(message["bytes"]).decode("utf-8")
                    await session.process_message(
                        {
                            "type": "audio",
                            "data": audio_b64,
                            "format": "opus",
                            "sample_rate": settings.audio_sample_rate,
                        }
                    )

        except WebSocketDisconnect:
            logger.info(f"Session {session.session_id} disconnected")
        except Exception as e:
            logger.error(f"Session error: {e}")
        finally:
            self.disconnect(session.session_id)


# Global connection manager
manager = ConnectionManager()
