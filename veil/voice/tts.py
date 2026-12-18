"""Text-to-Speech engine: Clause-chunked low-latency Edge Neural (PyAV in-memory decode) & Kokoro ONNX + SAPI."""

from __future__ import annotations

import asyncio
import concurrent.futures
import ctypes
import io
import os
import queue
import re
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx

from ..config import default_config_dir

KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
)
KOKORO_VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"
)


@dataclass(frozen=True)
class VoicePreset:
    id: str
    label: str
    edge_voice: str
    edge_rate: str
    edge_pitch: str
    kokoro_voice: str
    kokoro_speed: float


VOICE_PRESETS: dict[str, VoicePreset] = {
    "female": VoicePreset(
        id="female",
        label="Ava — Warm Fluent Female",
        edge_voice="en-US-AvaNeural",
        edge_rate="+4%",
        edge_pitch="+0Hz",
        kokoro_voice="af_heart",
        kokoro_speed=1.02,
    ),
    "male": VoicePreset(
        id="male",
        label="Andrew — Fluent Natural Male",
        edge_voice="en-US-AndrewNeural",
        edge_rate="+5%",
        edge_pitch="-2Hz",
        kokoro_voice="am_adam",
        kokoro_speed=1.03,
    ),
    "jarvis": VoicePreset(
        id="jarvis",
        label="Jarvis — Crisp British AI",
        edge_voice="en-GB-OliverNeural",
        edge_rate="+6%",
        edge_pitch="-6Hz",
        kokoro_voice="bm_george",
        kokoro_speed=1.05,
    ),
}


def clean_speech_text(text: str) -> str:
    """Strip markdown symbols and URLs so TTS sounds fluent and conversational."""
    cleaned = re.sub(r"```[\s\S]*?```", " code snippet ", text)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = re.sub(r"[*_#>~]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def split_speech_clauses(text: str, min_chars: int = 26) -> list[str]:
    """Split text into natural spoken clauses so clause 1 starts playing immediately."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?;])\s+", cleaned)
    clauses: list[str] = []
    buf = ""
    for part in parts:
        p = part.strip()
        if not p:
            continue
        buf = f"{buf} {p}".strip() if buf else p
        if len(buf) >= min_chars:
            clauses.append(buf)
            buf = ""
    if buf:
        if clauses and len(buf) < 16:
            clauses[-1] = f"{clauses[-1]} {buf}".strip()
        else:
            clauses.append(buf)
    return clauses or [cleaned]


def ensure_kokoro_models() -> tuple[Path, Path]:
    """Download Kokoro v1.0 ONNX & voices into %APPDATA%/Veil/models/kokoro if absent."""
    model_dir = default_config_dir() / "models" / "kokoro"
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "kokoro-v1.0.onnx"
    voices_path = model_dir / "voices-v1.0.bin"

    for url, target in ((KOKORO_VOICES_URL, voices_path), (KOKORO_MODEL_URL, model_path)):
        if target.is_file() and target.stat().st_size > 1024:
            continue
        tmp = target.with_suffix(target.suffix + ".tmp")
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            with client.stream("GET", url) as resp:
                resp.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                        f.write(chunk)
        tmp.replace(target)
    return model_path, voices_path


def _decode_mp3_pcm(mp3_bytes: bytes):
    """Decode MP3 bytes purely in memory using PyAV (no temp files or winmm MCI lag)."""
    import av
    import numpy as np

    pcm_parts: list[np.ndarray] = []
    sample_rate = 24000
    with av.open(io.BytesIO(mp3_bytes), format="mp3") as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            return None, sample_rate
        resampler = av.audio.resampler.AudioResampler(format="flt", layout="mono", rate=stream.rate or 24000)
        sample_rate = stream.rate or 24000
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                arr = out.to_ndarray().reshape(-1).astype(np.float32)
                if arr.size:
                    pcm_parts.append(arr)
    if not pcm_parts:
        return None, sample_rate
    return np.concatenate(pcm_parts), sample_rate


class TextToSpeech:
    """Non-blocking clause-streaming TTS with Female/Male/Jarvis presets and race-free barge-in."""

    def __init__(
        self,
        enabled: bool = True,
        engine: str = "edge",
        preset: str = "jarvis",
        voice: str = "en-GB-OliverNeural",
        kokoro_voice: str = "bm_george",
        rate: int = 1,
        on_speaking_change: Callable[[bool, str], None] | None = None,
    ) -> None:
        self.enabled = enabled
        self.engine = engine
        self.preset = preset
        self.voice = voice
        self.kokoro_voice = kokoro_voice
        self.rate = rate
        self.on_speaking_change = on_speaking_change
        self._queue: queue.Queue[tuple[int, str] | None] = queue.Queue()
        self._cancel_event = threading.Event()
        self._utterance_lock = threading.Lock()
        self._utterance_seq = 0
        self._active_seq = 0
        self._sapi_voice = None
        self._kokoro = None
        self._worker = threading.Thread(target=self._run_worker, daemon=True)
        self._worker.start()

    def configure(
        self,
        enabled: bool,
        engine: str,
        preset: str = "jarvis",
        voice: str = "en-GB-OliverNeural",
        kokoro_voice: str = "bm_george",
        rate: int = 1,
    ) -> None:
        self.enabled = enabled
        self.engine = engine
        self.preset = preset
        self.voice = voice
        self.kokoro_voice = kokoro_voice
        self.rate = rate
        if not enabled or engine == "off":
            self.stop()

    def _resolved_edge_params(self) -> tuple[str, str, str]:
        p = VOICE_PRESETS.get(self.preset)
        if p and self.preset != "custom":
            return p.edge_voice, p.edge_rate, p.edge_pitch
        return self.voice or "en-GB-OliverNeural", "+4%", "+0Hz"

    def _resolved_kokoro_params(self) -> tuple[str, float]:
        p = VOICE_PRESETS.get(self.preset)
        if p and self.preset != "custom":
            return p.kokoro_voice, p.kokoro_speed
        return self.kokoro_voice or "bm_george", 1.0

    def speak(self, text: str) -> None:
        if not self.enabled or self.engine == "off":
            return
        spoken = clean_speech_text(text)
        if not spoken:
            return
        self.stop(notify=False)
        with self._utterance_lock:
            self._utterance_seq += 1
            seq = self._utterance_seq
            self._active_seq = seq
            self._cancel_event.clear()
        self._queue.put((seq, spoken))

    def stop(self, notify: bool = True) -> None:
        with self._utterance_lock:
            self._utterance_seq += 1
            self._cancel_event.set()
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        if self._sapi_voice is not None:
            try:
                self._sapi_voice.Speak("", 3)
            except Exception:
                pass
        try:
            winmm = getattr(ctypes, "windll", None)
            if winmm is not None:
                winmm.winmm.mciSendStringW("stop veil_tts_mp3", None, 0, None)
                winmm.winmm.mciSendStringW("close veil_tts_mp3", None, 0, None)
        except Exception:
            pass
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass
        if notify and self.on_speaking_change:
            self.on_speaking_change(False, "")

    def shutdown(self) -> None:
        self.stop()
        self._queue.put(None)

    def _is_stale(self, seq: int) -> bool:
        return self._cancel_event.is_set() or seq != self._utterance_seq

    def _play_pcm(self, samples, sample_rate: int, seq: int) -> None:
        import sounddevice as sd

        if self._is_stale(seq) or samples is None or len(samples) == 0:
            return
        sd.play(samples, samplerate=sample_rate, blocking=False)
        while not self._is_stale(seq):
            stream = sd.get_stream()
            if stream is None or not stream.active:
                break
            sd.sleep(25)
        if self._is_stale(seq):
            sd.stop()

    def _run_worker(self) -> None:
        try:
            import comtypes
            import comtypes.client

            comtypes.CoInitialize()
            try:
                self._sapi_voice = comtypes.client.CreateObject("SAPI.SpVoice")
            except Exception:
                self._sapi_voice = None
        except Exception:
            self._sapi_voice = None

        while True:
            item = self._queue.get()
            if item is None:
                break
            seq, text = item
            if self._is_stale(seq):
                continue

            if self.on_speaking_change:
                self.on_speaking_change(True, text)
            try:
                if self.engine == "kokoro":
                    if not self._speak_kokoro(text, seq):
                        self._speak_sapi(text, seq)
                elif self.engine == "edge":
                    if not self._speak_edge_with_fallback(text, seq):
                        self._speak_sapi(text, seq)
                else:
                    self._speak_sapi(text, seq)
            finally:
                # Only clear UI speaking state if a newer utterance hasn't already superseded this one.
                if seq == self._utterance_seq and self.on_speaking_change:
                    self.on_speaking_change(False, "")

    def _speak_kokoro(self, text: str, seq: int) -> bool:
        try:
            from kokoro_onnx import Kokoro

            if self._kokoro is None:
                model_path, voices_path = ensure_kokoro_models()
                self._kokoro = Kokoro(str(model_path), str(voices_path))

            k_voice, k_speed = self._resolved_kokoro_params()
            lang = "en-gb" if k_voice.startswith("b") else "en-us"
            clauses = split_speech_clauses(text)
            for clause in clauses:
                if self._is_stale(seq):
                    return True
                samples, sample_rate = self._kokoro.create(
                    clause,
                    voice=k_voice,
                    speed=k_speed,
                    lang=lang,
                )
                self._play_pcm(samples, sample_rate, seq)
            return True
        except Exception:
            return False

    def _speak_sapi(self, text: str, seq: int) -> None:
        if self._sapi_voice is None or self._is_stale(seq):
            return
        try:
            self._sapi_voice.Rate = max(-10, min(10, int(self.rate)))
            voices = self._sapi_voice.GetVoices()
            want_female = self.preset == "female"
            want_male = self.preset in {"male", "jarvis"}
            for i in range(voices.Count):
                v = voices.Item(i)
                desc = v.GetDescription().lower()
                if self.voice and self.voice.lower() in desc:
                    self._sapi_voice.Voice = v
                    break
                if want_female and ("zira" in desc or "hazel" in desc or "susan" in desc):
                    self._sapi_voice.Voice = v
                    break
                if want_male and ("george" in desc or "david" in desc or "mark" in desc):
                    self._sapi_voice.Voice = v
                    break
            self._sapi_voice.Speak(text, 1)
            while not self._is_stale(seq):
                if self._sapi_voice.WaitUntilDone(60):
                    break
            if self._is_stale(seq):
                self._sapi_voice.Speak("", 3)
        except Exception:
            pass

    def _fetch_edge_mp3(self, clause: str, voice: str, rate: str, pitch: str, seq: int) -> bytes:
        import edge_tts

        async def _fetch() -> bytes:
            comm = edge_tts.Communicate(clause, voice, rate=rate, pitch=pitch)
            chunks: list[bytes] = []
            async for msg in comm.stream():
                if self._is_stale(seq):
                    return b""
                if msg.get("type") == "audio":
                    chunks.append(msg["data"])
            return b"".join(chunks)

        return asyncio.run(_fetch())

    def _speak_edge_with_fallback(self, text: str, seq: int) -> bool:
        try:
            voice, rate, pitch = self._resolved_edge_params()
            clauses = split_speech_clauses(text)
            if not clauses:
                return True

            # Prefetch the next clause in parallel while the current clause is playing.
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                pending = pool.submit(self._fetch_edge_mp3, clauses[0], voice, rate, pitch, seq)
                for idx in range(len(clauses)):
                    if self._is_stale(seq):
                        return True
                    mp3_bytes = pending.result()
                    if idx + 1 < len(clauses) and not self._is_stale(seq):
                        pending = pool.submit(self._fetch_edge_mp3, clauses[idx + 1], voice, rate, pitch, seq)
                    if not mp3_bytes or self._is_stale(seq):
                        return False

                    # Fast path: in-memory MP3 decode with PyAV -> sounddevice (zero temp files)
                    played_memory = False
                    try:
                        pcm, sr = _decode_mp3_pcm(mp3_bytes)
                        if pcm is not None and len(pcm) > 0:
                            self._play_pcm(pcm, sr, seq)
                            played_memory = True
                    except Exception:
                        played_memory = False

                    if not played_memory:
                        if not self._play_mp3_mci(mp3_bytes, seq):
                            return False
            return True
        except Exception:
            return False

    def _play_mp3_mci(self, mp3_bytes: bytes, seq: int) -> bool:
        tmp_path: str | None = None
        alias = "veil_tts_mp3"
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="veil_tts_", suffix=".mp3")
            with os.fdopen(fd, "wb") as f:
                f.write(mp3_bytes)
            winmm = ctypes.windll.winmm
            winmm.mciSendStringW(f"close {alias}", None, 0, None)
            err = winmm.mciSendStringW(f'open "{tmp_path}" type mpegvideo alias {alias}', None, 0, None)
            if err != 0:
                return False
            winmm.mciSendStringW(f"play {alias}", None, 0, None)
            buf = ctypes.create_unicode_buffer(64)
            while not self._is_stale(seq):
                winmm.mciSendStringW(f"status {alias} mode", buf, 64, None)
                if buf.value.strip().lower() != "playing":
                    break
                time.sleep(0.04)
            winmm.mciSendStringW(f"stop {alias}", None, 0, None)
            winmm.mciSendStringW(f"close {alias}", None, 0, None)
            return True
        except Exception:
            return False
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
