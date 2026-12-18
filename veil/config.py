"""Persistent configuration for Veil."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


def default_config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".config"
    return base / "Veil"


@dataclass
class VeilConfig:
    config_version: int = 5
    agent_name: str = "Veil"
    wake_word_enabled: bool = True
    wake_word: str = ""  # Blank = automatically use agent_name
    wake_grace_sec: int = 18  # Seconds Veil stays awake for follow-ups after waking

    provider: str = "auto"  # auto | codex | antigravity | gemini | openai | openrouter | ollama
    model: str = ""
    api_key: str = ""
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5vl:7b"
    antigravity_mode: str = "auto"  # auto | agy_cli | sdk | conversation_service

    # Voice (STT & TTS)
    stt_engine: str = "faster-whisper"  # faster-whisper | openai | gemini
    whisper_model: str = "base"  # tiny | base | base.en | small | medium | distil-large-v3
    whisper_device: str = "auto"  # auto | cpu | cuda
    streaming_stt: bool = True
    dictation_mode: bool = False
    vad_engine: str = "silero"  # silero | rms
    vad_rms_threshold: float = 0.012
    vad_silence_ms: int = 650
    barge_in_enabled: bool = True
    tts_enabled: bool = True
    tts_engine: str = "edge"  # edge | kokoro | sapi | off
    tts_preset: str = "jarvis"  # female | male | jarvis | custom
    tts_voice: str = "en-GB-OliverNeural"
    kokoro_voice: str = "bm_george"
    tts_rate: int = 1  # -10..10 for SAPI

    # Vision, Screenshot Quality, Meeting audio & context
    screenshot_quality: str = "balanced"  # eco (960px/65) | balanced (1280px/80) | sharp (1600px/88)
    use_som_overlay: bool = True
    listen_meeting_audio: bool = False
    history_window: int = 20
    low_token_mode: bool = True
    save_screenshots_in_history: bool = True
    redact_pii_in_history: bool = True

    # Window, display, stealth, safety & updates
    target_monitor: int = 1
    hotkey: str = "Ctrl+Space"
    stealth_capture: bool = True
    start_hidden: bool = False
    permission_mode: str = "auto"  # turbo | auto | request_review
    confirm_risky_actions: bool = True
    max_agent_steps: int = 12
    bar_x: int | None = None
    bar_y: int | None = None
    update_manifest_url: str = ""
    auto_check_updates: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> "VeilConfig":
        target = path or (default_config_dir() / "config.json")
        if not target.exists():
            return cls()
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        if not isinstance(raw, dict):
            return cls()
        valid_fields = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        cfg = cls(**filtered)
        # Upgrade older configs once to fluent Edge neural voice & Silero defaults.
        if raw.get("config_version", 1) < 5:
            if cfg.tts_engine == "sapi":
                cfg.tts_engine = "edge"
            if not cfg.tts_voice:
                cfg.tts_voice = "en-GB-OliverNeural"
            if cfg.whisper_model == "small" and raw.get("config_version", 1) == 2:
                cfg.whisper_model = "base"
            if raw.get("config_version", 1) < 4 and cfg.vad_silence_ms < 700:
                cfg.vad_silence_ms = 900
            cfg.config_version = 5
            try:
                cfg.save(target)
            except OSError:
                pass
        return cfg

    @property
    def effective_wake_word(self) -> str:
        return (self.wake_word or "").strip() or (self.agent_name or "").strip() or "Veil"

    def screenshot_profile(self) -> tuple[int, int]:
        """Return (max_edge, jpeg_quality) based on screenshot_quality & low_token_mode."""
        q = (self.screenshot_quality or "balanced").lower().strip()
        if q == "sharp":
            return (1600, 88)
        if q == "eco":
            return (960, 65)
        # balanced (default) gives sharp text/icons without burning excessive tokens
        return (1280, 78) if self.low_token_mode else (1440, 84)

    def save(self, path: Path | None = None) -> Path:
        target = path or (default_config_dir() / "config.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        return target

    def resolve_api_key(self, provider: str) -> str:
        if self.api_key.strip():
            return self.api_key.strip()
        env_map = {
            "openai": "OPENAI_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
        }
        env_name = env_map.get(provider, "")
        return os.environ.get(env_name, "").strip() if env_name else ""
