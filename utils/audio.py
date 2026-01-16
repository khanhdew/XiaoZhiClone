"""Audio codec utilities."""

import io
import logging
from typing import Optional

import numpy as np

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AudioCodec:
    """Audio codec for encoding/decoding audio data."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        bitrate: int = 24000,
    ):
        """Initialize audio codec.

        Args:
            sample_rate: Audio sample rate
            channels: Number of audio channels
            bitrate: Bitrate in bps
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.bitrate = bitrate

    def encode_opus(self, pcm_data: bytes, frame_size: int = 960) -> list[bytes]:
        """Encode PCM audio to chunks (simplified, returns PCM frames).

        Args:
            pcm_data: Raw PCM int16 audio data
            frame_size: Frame size in samples

        Returns:
            List of audio frames
        """
        # For now, just split into chunks (real Opus encoding would need opuslib)
        frames = []
        audio = np.frombuffer(pcm_data, dtype=np.int16)

        for i in range(0, len(audio), frame_size):
            frame = audio[i : i + frame_size]
            frames.append(frame.tobytes())

        return frames

    def decode_opus(self, opus_data: bytes, frame_size: int = 960) -> bytes:
        """Decode audio frame (passthrough for PCM).

        Args:
            opus_data: Audio data
            frame_size: Frame size in samples

        Returns:
            Raw PCM int16 audio data
        """
        # Passthrough - data should already be PCM or will be converted by ASR
        return opus_data

    def pcm_to_wav(self, pcm_data: bytes, sample_rate: Optional[int] = None) -> bytes:
        """Convert PCM audio to WAV format.

        Args:
            pcm_data: Raw PCM int16 audio data
            sample_rate: Sample rate (uses default if not specified)

        Returns:
            WAV audio bytes
        """
        import soundfile as sf

        sr = sample_rate or self.sample_rate
        audio = np.frombuffer(pcm_data, dtype=np.int16)
        audio_float = audio.astype(np.float32) / 32768.0

        buffer = io.BytesIO()
        sf.write(buffer, audio_float, sr, format="WAV")
        buffer.seek(0)
        return buffer.read()

    def wav_to_pcm(self, wav_data: bytes) -> tuple[bytes, int]:
        """Convert WAV audio to PCM format.

        Args:
            wav_data: WAV audio bytes

        Returns:
            Tuple of (PCM int16 bytes, sample rate)
        """
        import soundfile as sf

        buffer = io.BytesIO(wav_data)
        audio, sr = sf.read(buffer, dtype="float32")
        audio_int16 = (audio * 32768).astype(np.int16)
        return audio_int16.tobytes(), sr

    @staticmethod
    def resample(
        audio: np.ndarray,
        orig_sr: int,
        target_sr: int,
    ) -> np.ndarray:
        """Simple linear interpolation resampling.

        Args:
            audio: Audio as numpy array
            orig_sr: Original sample rate
            target_sr: Target sample rate

        Returns:
            Resampled audio
        """
        if orig_sr == target_sr:
            return audio

        ratio = target_sr / orig_sr
        new_length = int(len(audio) * ratio)
        indices = np.linspace(0, len(audio) - 1, new_length)
        return np.interp(indices, np.arange(len(audio)), audio)


# Global codec instance
_codec: Optional[AudioCodec] = None


def get_codec() -> AudioCodec:
    """Get global audio codec instance."""
    global _codec
    if _codec is None:
        _codec = AudioCodec(
            sample_rate=settings.audio_sample_rate,
            channels=settings.audio_channels,
            bitrate=settings.opus_bitrate,
        )
    return _codec
