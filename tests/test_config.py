from pathlib import Path

from veil.config import VeilConfig


def test_config_roundtrip(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg = VeilConfig(provider="antigravity", stealth_capture=True, tts_engine="edge", whisper_model="small")
    cfg.save(cfg_path)

    loaded = VeilConfig.load(cfg_path)
    assert loaded.provider == "antigravity"
    assert loaded.stealth_capture is True
    assert loaded.tts_engine == "edge"
    assert loaded.whisper_model == "small"


def test_config_ignores_unknown_keys(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text('{"provider": "ollama", "unknown_key": 123}', encoding="utf-8")
    loaded = VeilConfig.load(cfg_path)
    assert loaded.provider == "ollama"


def test_api_key_env_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gem-key")
    cfg = VeilConfig(api_key="")
    assert cfg.resolve_api_key("gemini") == "test-gem-key"
    cfg.api_key = "explicit-key"
    assert cfg.resolve_api_key("gemini") == "explicit-key"
