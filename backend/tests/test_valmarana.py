import importlib.util, json, os, shutil, subprocess, sys, types
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]


def stub_acestep(monkeypatch, vram):
    pkg = types.ModuleType("acestep"); pkg.__path__ = []
    gpu = types.ModuleType("acestep.gpu_config")
    gpu.get_gpu_memory_gb = lambda: vram
    gpu.is_lm_model_supported = lambda m, c: (False, "small tier")
    handler = types.ModuleType("acestep.handler")
    calls = []

    class AceStepHandler:
        def initialize_service(self, project_root=None, config_path=None, compile_model=False, quantization=None, **k):
            calls.append((config_path, quantization, compile_model)); return "ok", True
    handler.AceStepHandler = AceStepHandler
    pkg.gpu_config, pkg.handler = gpu, handler
    for name, mod in (("acestep", pkg), ("acestep.gpu_config", gpu), ("acestep.handler", handler)):
        monkeypatch.setitem(sys.modules, name, mod)
    path = list(sys.path)
    spec = importlib.util.spec_from_file_location("vl", ROOT / "ace" / "valmarana_launcher.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    sys.path[:] = path
    return mod, gpu, handler, calls


def test_a_12_gb_card_keeps_the_picked_composer(monkeypatch):
    mod, gpu, _, _ = stub_acestep(monkeypatch, 11.99)
    mod.fix_gpu_tier()
    assert gpu.get_gpu_memory_gb() == 12.0
    cfg = types.SimpleNamespace(gpu_memory_gb=12.0, available_lm_models=["acestep-5Hz-lm-1.7B"])
    assert gpu.is_lm_model_supported("acestep-5Hz-lm-4B", cfg)[0]


def test_an_8_gb_card_is_left_alone(monkeypatch):
    mod, gpu, _, _ = stub_acestep(monkeypatch, 7.99)
    mod.fix_gpu_tier()
    assert gpu.get_gpu_memory_gb() == 7.99
    cfg = types.SimpleNamespace(gpu_memory_gb=7.99, available_lm_models=["acestep-5Hz-lm-0.6B"])
    assert not gpu.is_lm_model_supported("acestep-5Hz-lm-4B", cfg)[0]
    assert gpu.is_lm_model_supported("acestep-5Hz-lm-0.6B", cfg)[0]


def test_only_xl_is_quantized(monkeypatch):
    mod, _, handler, calls = stub_acestep(monkeypatch, 11.99)
    mod.fix_quantization()
    handler.AceStepHandler().initialize_service(config_path="acestep-v15-xl-turbo", compile_model=False)
    handler.AceStepHandler().initialize_service(config_path="acestep-v15-sft", compile_model=False)
    assert calls == [("acestep-v15-xl-turbo", "int8_weight_only", True), ("acestep-v15-sft", None, False)]


def test_scores_never_break_a_song(monkeypatch):
    mod, _, _, _ = stub_acestep(monkeypatch, 11.99)
    result = types.SimpleNamespace(success=True, audios=[{"path": "/t/a.flac", "params": {"seed": 7}}], extra_outputs={})
    server = types.SimpleNamespace(generate_music=lambda **k: result, app=types.SimpleNamespace(state=types.SimpleNamespace(_config_path="acestep-v15-sft")))
    mod.fix_generation(server)
    p = types.SimpleNamespace(instrumental=False, lyrics="ciao", caption="pop", vocal_language="it", bpm=100, keyscale="", inference_steps=50, thinking=True)
    assert server.generate_music(dit_handler=None, llm_handler=None, params=p, config=types.SimpleNamespace()) is result
    assert mod._infos["a.flac"]["score"] is None and mod._infos["a.flac"]["lyrics"] == "ciao"


def test_xl_is_not_scored_on_a_small_card(monkeypatch):
    mod, _, _, _ = stub_acestep(monkeypatch, 11.99)
    monkeypatch.setattr(mod, "score_takes", lambda *a: pytest.fail("scored"))
    result = types.SimpleNamespace(success=True, audios=[{"path": "/t/b.flac"}], extra_outputs={})
    server = types.SimpleNamespace(generate_music=lambda **k: result, app=types.SimpleNamespace(state=types.SimpleNamespace(_config_path="acestep-v15-xl-turbo")))
    mod.fix_generation(server)
    p = types.SimpleNamespace(instrumental=False, lyrics="ciao", caption="", vocal_language="it", bpm=None, keyscale="", inference_steps=8, thinking=True)
    server.generate_music(dit_handler=None, llm_handler=None, params=p, config=types.SimpleNamespace())
    assert mod._infos["b.flac"]["model"] == "acestep-v15-xl-turbo" and mod._infos["b.flac"]["score"] is None


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg")
def test_save_masters_and_download_converts(tmp_path, monkeypatch):
    monkeypatch.setenv("VALMARANA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("FFMPEG_BIN_DIR", str(tmp_path))
    from fastapi.testclient import TestClient
    from app.main import app
    src = tmp_path / "in.flac"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=6:amplitude=0.4", "-ac", "2", "-ar", "48000", str(src)], check=True)
    with TestClient(app) as c:
        def save(params):
            return c.post("/api/tracks", data={"model": "ace_step", "title": "Prova", "lyrics": "la", "params": json.dumps(params)}, files={"audio": ("t.flac", src.read_bytes())}).json()
        t = save({"master": True, "score": 0.8})
        assert abs(t["params"]["mastering"]["after_lufs"] + 13) < 1 and "master" not in t["params"]
        assert abs(t["duration_ms"] - 6000) < 50
        assert "mastering" not in save({})["params"]
        for fmt in ("mp3", "wav"):
            r = c.get(f"/api/tracks/{t['id']}/download?format={fmt}")
            assert r.status_code == 200 and f".{fmt}" in r.headers["content-disposition"] and len(r.content) > 50_000
        assert c.get(f"/api/tracks/{t['id']}/download?format=exe").status_code == 422
