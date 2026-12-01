import os
import re

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from dataclasses import dataclass

import numpy as np
import torch
from faster_whisper import WhisperModel
from silero_vad import get_speech_timestamps, load_silero_vad

DANGLING_ENDINGS = {
    "to", "you", "how", "that", "which", "who", "where", "when", "why", "what",
    "and", "or", "but", "because", "so", "for", "with", "in", "on", "at", "of",
    "from", "by", "about", "into", "the", "a", "an", "is", "are", "was", "were",
    "will", "can", "should", "would", "could", "have", "has", "had", "do", "does",
    "did", "teach", "explain", "show", "draw", "build", "create", "use", "using",
    "like", "such", "as", "if", "then",
}


def is_incomplete_clause(text: str) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return False
    if cleaned[-1] in ".?!।":
        return False
    words = re.findall(r"[A-Za-z']+", cleaned.lower())
    if not words:
        return False
    return words[-1] in DANGLING_ENDINGS


def _normalize_audio(audio_16k: np.ndarray) -> np.ndarray:
    """Boost quiet laptop mic signals cleanly without clipping."""
    if audio_16k.size == 0:
        return audio_16k
    peak = float(np.max(np.abs(audio_16k)))
    if 0.003 < peak < 0.35:
        gain = min(0.5 / peak, 15.0)
        return np.clip(audio_16k * gain, -1.0, 1.0).astype(np.float32)
    return audio_16k


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str
    has_speech: bool


class ASRService:
    """Faster-Whisper ASR fallback with high-sensitivity Silero VAD."""

    def __init__(
        self,
        model_size: str | None = None,
        device: str | None = None,
        compute_type: str | None = None,
    ) -> None:
        resolved_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        resolved_compute = compute_type or ("float16" if resolved_device == "cuda" else "int8")
        resolved_size = model_size or ("small" if resolved_device == "cuda" else "base")

        self.device = resolved_device
        self.vad_model = load_silero_vad()
        self.whisper = WhisperModel(
            resolved_size,
            device=resolved_device,
            compute_type=resolved_compute,
            cpu_threads=max(4, os.cpu_count() or 4),
        )

    def has_speech(self, audio_16k: np.ndarray, sample_rate: int = 16000) -> bool:
        if audio_16k.size < 512:
            return False
        normed = _normalize_audio(audio_16k)
        rms = float(np.sqrt(np.mean(np.square(normed))))
        if rms < 0.006:
            return False

        tensor = torch.from_numpy(normed.astype(np.float32))
        timestamps = get_speech_timestamps(
            tensor,
            self.vad_model,
            sampling_rate=sample_rate,
            threshold=0.25,
            min_speech_duration_ms=100,
        )
        return len(timestamps) > 0

    def transcribe_pcm16(
        self,
        pcm_bytes: bytes,
        source_language: str | None = None,
        context_prompt: str | None = None,
    ) -> TranscriptionResult:
        audio_int16 = np.frombuffer(pcm_bytes, dtype=np.int16)
        audio_float32 = audio_int16.astype(np.float32) / 32768.0
        return self.transcribe_array(
            audio_float32,
            source_language=source_language,
            context_prompt=context_prompt,
        )

    def transcribe_array(
        self,
        audio_float32: np.ndarray,
        source_language: str | None = None,
        context_prompt: str | None = None,
    ) -> TranscriptionResult:
        normed = _normalize_audio(audio_float32)
        if not self.has_speech(normed):
            return TranscriptionResult(text="", language=source_language or "", has_speech=False)

        segments, info = self.whisper.transcribe(
            normed,
            language=source_language,
            beam_size=1,
            vad_filter=True,
            initial_prompt=context_prompt or None,
            condition_on_previous_text=False,
        )
        transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        return TranscriptionResult(
            text=transcript,
            language=info.language or (source_language or ""),
            has_speech=bool(transcript),
        )


class StreamingVADBuffer:
    """Fallback VAD buffer when browser SpeechRecognition is unavailable."""

    BYTES_PER_SEC = 32_000
    PRE_ROLL_BYTES = 16_000
    MAX_BUFFER_SEC = 8.0

    def __init__(self) -> None:
        self.buffer = bytearray()
        self.in_speech = False
        self.silence_ms = 0.0
        self._checked_current_pause = False

    def push_frame(self, pcm_frame: bytes, asr: ASRService) -> bytes | None:
        self.buffer.extend(pcm_frame)
        frame_ms = (len(pcm_frame) / self.BYTES_PER_SEC) * 1000.0

        tail = bytes(self.buffer[-self.PRE_ROLL_BYTES :])
        tail_f32 = np.frombuffer(tail, dtype=np.int16).astype(np.float32) / 32768.0
        speaking_now = asr.has_speech(tail_f32)

        if speaking_now:
            self.in_speech = True
            self.silence_ms = 0.0
            self._checked_current_pause = False
        else:
            if not self.in_speech:
                if len(self.buffer) > self.PRE_ROLL_BYTES:
                    del self.buffer[: len(self.buffer) - self.PRE_ROLL_BYTES]
                return None
            self.silence_ms += frame_ms

        buffered_sec = len(self.buffer) / self.BYTES_PER_SEC

        if buffered_sec >= self.MAX_BUFFER_SEC:
            return self.flush()

        if self.silence_ms >= 550 and buffered_sec >= 0.8 and not self._checked_current_pause:
            self._checked_current_pause = True
            return bytes(self.buffer)

        if self.silence_ms >= 1500 and buffered_sec >= 0.8:
            return self.flush()

        return None

    def should_hold_clause(self, transcript: str) -> bool:
        buffered_sec = len(self.buffer) / self.BYTES_PER_SEC
        return (
            self.silence_ms < 1500
            and buffered_sec < 6.5
            and is_incomplete_clause(transcript)
        )

    def flush(self) -> bytes:
        out = bytes(self.buffer)
        self.buffer.clear()
        self.in_speech = False
        self.silence_ms = 0.0
        self._checked_current_pause = False
        return out
