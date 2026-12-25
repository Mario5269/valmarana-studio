"""Starts ACE-Step's API server with the fixes Valmarana Studio needs, without editing the engine on disk.

It runs inside ACE-Step's own environment (`uv run python <this file> --host ... --port ...`), so an engine that is
already installed gets the fixes as well. What it changes:

1. Video memory tier. A "12 GB" card reports 11.99 GB and ACE-Step then files it under "8-12 GB", where it replaces
   the composer (language model) the user picked with the smallest one, 0.6B, and only says so in the log. Cards from
   11.5 GB up get the 12-16 GB tier, and the composer that was picked is the one that is loaded.
2. Composer batches. The 4B composer on a card under 16 GB writes at most two takes at a time.
3. Quantization. The XL (4B) audio models are loaded in INT8 on cards under 16 GB; in full precision they do not fit.
4. Lyric score. ACE-Step can measure how well the voice follows the lyrics (cross-attention alignment) but its API
   never returns it. Every take is scored and the details are served at GET /valmarana/info?name=<file name>.

Each fix is guarded: if ACE-Step's internals differ, the server still starts, without that fix.
"""
from __future__ import annotations

import os
import sys
import threading
from collections import OrderedDict

# Python puts this file's folder first on the path; the engine's folder (the working directory) is what must be there.
_here = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or os.getcwd()) != _here]
sys.path.insert(0, os.getcwd())

NEAR_12_GB = 11.5
SMALL_CARD_GB = 16.0
MAX_INFOS = 400

_infos: "OrderedDict[str, dict]" = OrderedDict()
_infos_lock = threading.Lock()


def log(text: str) -> None:
    print(f"[Valmarana] {text}", flush=True)


def fix_gpu_tier() -> None:
    from acestep import gpu_config

    original = gpu_config.get_gpu_memory_gb

    def get_gpu_memory_gb() -> float:
        size = original()
        return 12.0 if NEAR_12_GB <= size < 12.0 else size

    gpu_config.get_gpu_memory_gb = get_gpu_memory_gb

    def is_lm_model_supported(model_path, config):
        size = getattr(config, "gpu_memory_gb", 0) or 0
        if "4B" in str(model_path) and size < NEAR_12_GB:
            return False, f"{model_path} needs a 12 GB card"
        if "1.7B" in str(model_path) and size < 9:
            return False, f"{model_path} needs a 10 GB card"
        return (True, "") if getattr(config, "available_lm_models", None) else (False, "no composer fits this card")

    gpu_config.is_lm_model_supported = is_lm_model_supported
    log(f"card: {get_gpu_memory_gb():.1f} GB, composer: {os.getenv('ACESTEP_LM_MODEL_PATH') or 'from the command line'}")


def small_card() -> bool:
    from acestep import gpu_config

    size = gpu_config.get_gpu_memory_gb()
    return 0 < size < SMALL_CARD_GB


def fix_quantization() -> None:
    from acestep.handler import AceStepHandler

    original = AceStepHandler.initialize_service

    def initialize_service(self, *args, **kwargs):
        config_path = kwargs.get("config_path") or (args[1] if len(args) > 1 else "") or ""
        if "-xl-" in str(config_path) and small_card() and not kwargs.get("quantization"):
            # ACE-Step quantizes only a compiled model; without a compiler on Windows torch falls back to eager.
            first = original(self, *args, **{**kwargs, "quantization": "int8_weight_only", "compile_model": True})
            if first[1]:
                log(f"{config_path}: INT8")
                return first
            log(f"{config_path}: INT8 failed ({str(first[0])[:200]}), full precision")
        return original(self, *args, **kwargs)

    AceStepHandler.initialize_service = initialize_service


def sung_language(params) -> str:
    """The language the engine sang in: the one asked for, else the one the composer found."""
    for value in (params.vocal_language, getattr(params, "cot_vocal_language", "")):
        if value and value != "unknown":
            return value
    return ""


def score_takes(result, params, dit_handler) -> list:
    """The lyric alignment score (0 to 1) of each take; None where it cannot be measured."""
    scores = [None] * len(result.audios)
    if params.instrumental or not (params.lyrics or "").strip():
        return scores
    extra = result.extra_outputs or {}
    need = ("pred_latents", "encoder_hidden_states", "encoder_attention_mask", "context_latents", "lyric_token_idss")
    if any(extra.get(k) is None for k in need):
        return scores
    language = sung_language(params) or "en"
    for i in range(len(result.audios)):
        try:
            out = dit_handler.get_lyric_score(
                pred_latent=extra["pred_latents"][i:i + 1],
                encoder_hidden_states=extra["encoder_hidden_states"][i:i + 1],
                encoder_attention_mask=extra["encoder_attention_mask"][i:i + 1],
                context_latents=extra["context_latents"][i:i + 1],
                lyric_token_ids=extra["lyric_token_idss"][i:i + 1],
                vocal_language=language,
                inference_steps=max(1, int(params.inference_steps)),
                seed=42,
            )
            if out.get("success"):
                scores[i] = round(float(out.get("dit_score") or 0.0), 4)
            else:
                log(f"take {i + 1}: no score ({out.get('error')})")
        except Exception as exc:  # noqa: BLE001 - a score is a bonus, the song must still arrive
            log(f"take {i + 1}: no score ({exc})")
    return scores


def remember(result, params, scores, model: str, composer: str) -> None:
    meta = (result.extra_outputs or {}).get("lm_metadata") or {}
    for i, audio in enumerate(result.audios):
        path = audio.get("path")
        if not path:
            continue
        info = {
            "score": scores[i],
            "take": i + 1,
            "caption": getattr(params, "cot_caption", "") or params.caption or "",
            "lyrics": params.lyrics or "",
            "language": sung_language(params),
            "bpm": getattr(params, "cot_bpm", None) or params.bpm or meta.get("bpm"),
            "keyscale": getattr(params, "cot_keyscale", "") or params.keyscale or meta.get("keyscale") or "",
            "seed": (audio.get("params") or {}).get("seed"),
            "steps": params.inference_steps,
            "thinking": bool(params.thinking),
            "model": model,
            "composer": composer,
        }
        with _infos_lock:
            _infos[os.path.basename(path)] = info
            while len(_infos) > MAX_INFOS:
                _infos.popitem(last=False)


def fix_generation(server) -> None:
    original = server.generate_music

    def generate_music(dit_handler, llm_handler, params, config, save_dir=None, progress=None, **more):
        composer = ""
        try:
            composer = os.path.basename(str(getattr(llm_handler, "_lm_full_model_path", "") or "")) if llm_handler else ""
            if "4B" in composer and small_card():
                config.lm_batch_chunk_size = 2
        except Exception as exc:  # noqa: BLE001
            log(f"composer batch: {exc}")
        result = original(dit_handler=dit_handler, llm_handler=llm_handler, params=params, config=config,
                          save_dir=save_dir, progress=progress, **more)
        if getattr(result, "success", False):
            try:
                model = os.path.basename(str(getattr(server.app.state, "_config_path", "") or ""))
                # Scoring keeps the full attention maps: with an XL model that overflows a 12 GB card and takes minutes.
                if "-xl-" in model and small_card():
                    scores = [None] * len(result.audios)
                else:
                    if progress and params.lyrics:
                        progress(0.97, desc="scoring")
                    scores = score_takes(result, params, dit_handler)
                remember(result, params, scores, model, composer)
                log(f"{len(result.audios)} takes, model {model}, composer {composer or 'none'}, "
                    f"thinking {params.thinking}, steps {params.inference_steps}, scores {scores}")
            except Exception as exc:  # noqa: BLE001
                log(f"scoring: {exc}")
        return result

    server.generate_music = generate_music


def add_route(server) -> None:
    @server.app.get("/valmarana/info")
    async def valmarana_info(name: str = ""):
        with _infos_lock:
            return {"data": _infos.get(os.path.basename(name))}


def attempt(label: str, fix, *args) -> None:
    try:
        fix(*args)
    except Exception as exc:  # noqa: BLE001 - start the engine without this fix
        log(f"{label} skipped: {exc}")


def main() -> None:
    # Before api_server is imported: it copies these functions by name.
    attempt("card tier", fix_gpu_tier)
    from acestep import api_server

    attempt("quantization", fix_quantization)
    attempt("generation", fix_generation, api_server)
    attempt("info route", add_route, api_server)
    api_server.main()


if __name__ == "__main__":
    main()
