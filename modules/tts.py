"""TTS (Text-to-Speech) module using Coqui XTTS."""

import io
import logging
from pathlib import Path
from typing import AsyncGenerator, Optional

import numpy as np

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class TTSProcessor:
    """Text-to-Speech processor using Coqui XTTS."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        language: Optional[str] = None,
        speaker_wav: Optional[str] = None,
    ):
        """Initialize TTS processor.

        Args:
            model_name: TTS model name
            device: Device to use (cuda, cpu)
            language: Language code (vi, en, etc.)
            speaker_wav: Path to speaker WAV file for voice cloning
        """
        self.model_name = model_name or settings.tts_model
        self.device = device or settings.tts_device
        self.language = language or settings.tts_language
        self.speaker_wav = speaker_wav
        self._model = None
        self._sample_rate = 24000  # XTTS default

    def _load_model(self):
        """Lazy load the TTS model."""
        if self._model is None:
            try:
                from TTS.api import TTS

                logger.info(f"Loading TTS model: {self.model_name} (device={self.device})")
                self._model = TTS(self.model_name).to(self.device)
                logger.info("TTS model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load TTS model: {e}")
                raise

    @property
    def model(self):
        """Get the TTS model, loading if necessary."""
        self._load_model()
        return self._model

    @property
    def sample_rate(self) -> int:
        """Get the output sample rate."""
        return self._sample_rate

    def synthesize(
        self,
        text: str,
        language: Optional[str] = None,
        speaker_wav: Optional[str] = None,
    ) -> np.ndarray:
        """Synthesize speech from text.

        Args:
            text: Text to synthesize
            language: Override language
            speaker_wav: Override speaker WAV path

        Returns:
            Audio as numpy float32 array
        """
        lang = language or self.language
        speaker = speaker_wav or self.speaker_wav

        try:
            if speaker:
                # Voice cloning mode
                audio = self.model.tts(
                    text=text,
                    language=lang,
                    speaker_wav=speaker,
                )
            else:
                # Default speaker mode
                # Get available speakers
                speakers = getattr(self.model, "speakers", None)
                if speakers:
                    audio = self.model.tts(
                        text=text,
                        language=lang,
                        speaker=speakers[0],
                    )
                else:
                    audio = self.model.tts(
                        text=text,
                        language=lang,
                    )

            # Convert to numpy array if needed
            if not isinstance(audio, np.ndarray):
                audio = np.array(audio, dtype=np.float32)

            return audio

        except Exception as e:
            logger.error(f"TTS synthesis error: {e}")
            raise

    def synthesize_to_wav(
        self,
        text: str,
        language: Optional[str] = None,
        speaker_wav: Optional[str] = None,
    ) -> bytes:
        """Synthesize speech and return as WAV bytes.

        Args:
            text: Text to synthesize
            language: Override language
            speaker_wav: Override speaker WAV path

        Returns:
            WAV audio as bytes
        """
        import soundfile as sf

        audio = self.synthesize(text, language, speaker_wav)

        # Write to bytes buffer
        buffer = io.BytesIO()
        sf.write(buffer, audio, self.sample_rate, format="WAV")
        buffer.seek(0)

        return buffer.read()

    async def synthesize_async(
        self,
        text: str,
        language: Optional[str] = None,
        speaker_wav: Optional[str] = None,
    ) -> np.ndarray:
        """Async wrapper for synthesize (runs in thread pool).

        Args:
            text: Text to synthesize
            language: Override language
            speaker_wav: Override speaker WAV path

        Returns:
            Audio as numpy float32 array
        """
        import asyncio

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, lambda: self.synthesize(text, language, speaker_wav)
        )

    async def synthesize_streaming(
        self,
        text: str,
        chunk_size: int = 4096,
        language: Optional[str] = None,
        speaker_wav: Optional[str] = None,
    ) -> AsyncGenerator[bytes, None]:
        """Synthesize speech and stream as audio chunks.

        Args:
            text: Text to synthesize
            chunk_size: Size of each audio chunk in samples
            language: Override language
            speaker_wav: Override speaker WAV path

        Yields:
            Audio chunks as bytes (PCM int16)
        """
        # Synthesize full audio
        audio = await self.synthesize_async(text, language, speaker_wav)

        # Convert to int16 for streaming
        audio_int16 = (audio * 32767).astype(np.int16)

        # Stream in chunks
        for i in range(0, len(audio_int16), chunk_size):
            chunk = audio_int16[i : i + chunk_size]
            yield chunk.tobytes()

    def split_text_for_streaming(
        self, text: str, max_chars: int = 200
    ) -> list[str]:
        """Split text into chunks for streaming TTS.

        Args:
            text: Text to split
            max_chars: Maximum characters per chunk

        Returns:
            List of text chunks
        """
        # Split by sentence endings
        import re

        sentences = re.split(r"(?<=[.!?])\s+", text)
        chunks = []
        current_chunk = ""

        for sentence in sentences:
            if len(current_chunk) + len(sentence) <= max_chars:
                current_chunk += " " + sentence if current_chunk else sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks if chunks else [text]
