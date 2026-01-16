"""ASR (Automatic Speech Recognition) module using faster-whisper."""

import io
import logging
from typing import Optional

import numpy as np

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ASRProcessor:
    """Speech-to-Text processor using faster-whisper."""

    def __init__(
        self,
        model_size: Optional[str] = None,
        device: Optional[str] = None,
        compute_type: Optional[str] = None,
        language: Optional[str] = None,
    ):
        """Initialize ASR processor.

        Args:
            model_size: Whisper model size (tiny, base, small, medium, large-v3)
            device: Device to use (cuda, cpu, auto)
            compute_type: Compute type (float16, float32, int8)
            language: Language code (vi, en, etc.)
        """
        self.model_size = model_size or settings.asr_model_size
        self.device = device or settings.asr_device
        self.compute_type = compute_type or settings.asr_compute_type
        self.language = language or settings.asr_language
        self._model = None

    def _load_model(self):
        """Lazy load the whisper model."""
        if self._model is None:
            try:
                from faster_whisper import WhisperModel

                logger.info(
                    f"Loading Whisper model: {self.model_size} "
                    f"(device={self.device}, compute_type={self.compute_type})"
                )
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
                logger.info("Whisper model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}")
                raise

    @property
    def model(self):
        """Get the whisper model, loading if necessary."""
        self._load_model()
        return self._model

    def transcribe(
        self,
        audio_data: bytes | np.ndarray,
        sample_rate: int = 16000,
        language: Optional[str] = None,
    ) -> str:
        """Transcribe audio to text.

        Args:
            audio_data: Audio data as bytes (WAV/PCM) or numpy array
            sample_rate: Sample rate of the audio
            language: Override language for this transcription

        Returns:
            Transcribed text
        """
        # Convert bytes to numpy array if needed
        if isinstance(audio_data, bytes):
            audio_array = self._bytes_to_array(audio_data, sample_rate)
        else:
            audio_array = audio_data

        # Ensure float32 and normalize
        if audio_array.dtype != np.float32:
            audio_array = audio_array.astype(np.float32)

        # Normalize to [-1, 1] range if needed
        if audio_array.max() > 1.0 or audio_array.min() < -1.0:
            audio_array = audio_array / 32768.0

        # Transcribe
        lang = language or self.language
        segments, info = self.model.transcribe(
            audio_array,
            language=lang,
            beam_size=5,
            vad_filter=True,
            vad_parameters=dict(
                min_silence_duration_ms=500,
                speech_pad_ms=200,
            ),
        )

        # Combine all segments
        text = " ".join(segment.text.strip() for segment in segments)
        logger.debug(f"Transcription: {text} (language={info.language})")

        return text

    def _bytes_to_array(self, audio_bytes: bytes, sample_rate: int) -> np.ndarray:
        """Convert audio bytes to numpy array.

        Args:
            audio_bytes: Raw audio bytes (PCM, WAV, WebM, etc.)
            sample_rate: Expected sample rate

        Returns:
            Audio as numpy float32 array
        """
        import subprocess
        import tempfile
        import os

        # Check if it's WebM/Opus (browser recording) by magic bytes
        is_webm = audio_bytes[:4] == b'\x1a\x45\xdf\xa3'

        if is_webm:
            # Convert WebM to WAV using ffmpeg
            try:
                with tempfile.NamedTemporaryFile(suffix='.webm', delete=False) as f:
                    f.write(audio_bytes)
                    webm_path = f.name

                wav_path = webm_path.replace('.webm', '.wav')

                # Convert using ffmpeg
                result = subprocess.run([
                    'ffmpeg', '-y', '-i', webm_path,
                    '-ar', str(sample_rate),
                    '-ac', '1',
                    '-f', 'wav',
                    wav_path
                ], capture_output=True, text=True)

                if result.returncode != 0:
                    logger.error(f"ffmpeg error: {result.stderr}")
                    raise Exception(f"ffmpeg conversion failed: {result.stderr}")

                # Read the converted WAV
                import soundfile as sf
                audio_array, sr = sf.read(wav_path, dtype="float32")

                # Cleanup temp files
                os.unlink(webm_path)
                os.unlink(wav_path)

                return audio_array

            except Exception as e:
                logger.error(f"WebM conversion error: {e}")
                raise

        # Try reading as WAV/standard format
        try:
            import soundfile as sf

            audio_io = io.BytesIO(audio_bytes)
            audio_array, sr = sf.read(audio_io, dtype="float32")

            # Resample if needed (simple linear interpolation)
            if sr != sample_rate:
                logger.warning(f"Resampling from {sr} to {sample_rate}")
                ratio = sample_rate / sr
                new_length = int(len(audio_array) * ratio)
                indices = np.linspace(0, len(audio_array) - 1, new_length)
                audio_array = np.interp(indices, np.arange(len(audio_array)), audio_array)

            return audio_array

        except Exception:
            # Fallback: assume raw PCM int16
            audio_array = np.frombuffer(audio_bytes, dtype=np.int16)
            return audio_array.astype(np.float32) / 32768.0

    async def transcribe_async(
        self,
        audio_data: bytes | np.ndarray,
        sample_rate: int = 16000,
        language: Optional[str] = None,
    ) -> str:
        """Async wrapper for transcribe (runs in thread pool).

        Args:
            audio_data: Audio data as bytes or numpy array
            sample_rate: Sample rate of the audio
            language: Override language for this transcription

        Returns:
            Transcribed text
        """
        import asyncio

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, lambda: self.transcribe(audio_data, sample_rate, language)
        )
