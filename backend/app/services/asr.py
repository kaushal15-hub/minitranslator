import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from dataclasses import dataclass

import numpy as np
import torch
from faster_whisper import WhisperModel
from silero_vad import get_speech_timestamps, load_silero_vad


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str
    has_speech: bool


class ASRService:
    """Faster-Whisper ASR with Silero VAD speech gating."""

    def __init__(
        self,
        model_size: str = "small",
        device: str | None = None,
        compute_type: str | None = None,
    ) -> None:
        resolved_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        resolved_compute = compute_type or ("float16" if resolved_device == "cuda" else "int8")

        self.device = resolved_device
        self.vad_model = load_silero_vad()
        self.whisper = WhisperModel(
            model_size,
            device=resolved_device,
            compute_type=resolved_compute,
        )

    def has_speech(self, audio_16k: np.ndarray, sample_rate: int = 16000) -> bool:
        """Check whether a 16kHz float32 audio chunk contains human speech."""
        if audio_16k.size == 0:
            return False
        tensor = torch.from_numpy(audio_16k.astype(np.float32))
        timestamps = get_speech_timestamps(tensor, self.vad_model, sampling_rate=sample_rate)
        return len(timestamps) > 0

    def transcribe_pcm16(
        self,
        pcm_bytes: bytes,
        source_language: str | None = None,
    ) -> TranscriptionResult:
        """Transcribe raw 16kHz, 16-bit signed little-endian mono PCM bytes."""
        audio_int16 = np.frombuffer(pcm_bytes, dtype=np.int16)
        audio_float32 = audio_int16.astype(np.float32) / 32768.0
        return self.transcribe_array(audio_float32, source_language=source_language)

    def transcribe_array(
        self,
        audio_float32: np.ndarray,
        source_language: str | None = None,
    ) -> TranscriptionResult:
        """Transcribe a 16kHz float32 numpy array."""
        if not self.has_speech(audio_float32):
            return TranscriptionResult(text="", language=source_language or "", has_speech=False)

        segments, info = self.whisper.transcribe(
            audio_float32,
            language=source_language,
            beam_size=1,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        return TranscriptionResult(
            text=transcript,
            language=info.language or (source_language or ""),
            has_speech=bool(transcript),
        )
