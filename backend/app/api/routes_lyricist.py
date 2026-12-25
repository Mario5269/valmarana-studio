"""The lyricist: words, style and tempo of a song from an idea, written by a model of the user's own Ollama.

ACE-Step's composer plans music well but writes weak lyrics, most of all outside English and Chinese, and strays from
the idea. When Ollama runs on this computer one of its models writes the text instead. Ollama is optional: without it
the composer writes, as before. The model is unloaded right after (keep_alive 0), so the music gets the video memory.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import db

router = APIRouter(prefix="/api/lyricist", tags=["lyricist"])

OLLAMA = os.getenv("VALMARANA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
SETTING = "lyricist.model"
AUTO_MAX_BYTES = 11e9
# General models that write well, the better first. A user's own personas are offered but never picked by themselves.
PREFERRED = ("gemma4", "qwen4", "gemma3", "mistral-small", "qwen3.5", "qwen3", "mistral-nemo", "llama3", "qwen2.5", "mistral", "phi4")
UNFIT = re.compile(r"embed|bge|minilm|coder|code|vision|ocr|whisper|math|guard|rerank|:cloud|-cloud", re.I)

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"}, "style": {"type": "string"}, "bpm": {"type": "integer"},
        "key": {"type": "string"}, "lyrics": {"type": "string"},
    },
    "required": ["title", "style", "bpm", "key", "lyrics"],
}

RULES = """You are a professional songwriter. From the user's idea you write one complete, singable song.

Return JSON with:
- title: 1 to 5 words, in {language}.
- style: ENGLISH, one line of 25 to 45 words for a music generator: genre and subgenre, lead voice (gender and timbre), 4 or 5 concrete instruments, groove, mood, production, and how the energy moves from verse to chorus. No artist names.
- bpm: an integer that suits the genre. key: like "A minor" or "G major".
- lyrics: in {language}, natural and correct as a native speaker would sing it.

Lyrics rules:
- Stay on the user's idea: keep its people, place, season and events, and show them through concrete things that can be seen or touched.
- Structure, each tag on its own line in English and square brackets: [Intro], [Verse], [Pre-Chorus], [Chorus], [Verse], [Pre-Chorus], [Chorus], [Bridge], [Chorus], [Outro].
- 4 lines per verse, 2 per pre-chorus, 4 per chorus, 2 to 4 for the bridge. Leave [Intro] and [Outro] without words.
- 6 to 11 syllables per line; matching lines of the two verses have about the same length.
- The chorus opens with the hook: short, memorable, easy to sing. Repeat the chorus with the same words every time.
- Rhymes must sound natural. Never bend grammar or word order to rhyme. A near rhyme is better than a false sentence.
- No clichés such as eternal love, melody of the heart, destiny, dancing under the stars.
- Only words to sing: no stage directions, no comments.{extra}"""


class Idea(BaseModel):
    idea: str = Field(min_length=1, max_length=4000)
    language: str = Field("Italian", max_length=40)
    style: str = Field("", max_length=500)
    voice: str = Field("", max_length=20)
    model: Optional[str] = Field(None, max_length=200)


async def _models() -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=3) as client:
        data = (await client.get(f"{OLLAMA}/api/tags")).json()
    return [{"name": m["name"], "bytes": m.get("size") or 0} for m in data.get("models", []) if not UNFIT.search(m["name"])]


def pick(models: list[dict[str, Any]], chosen: str) -> Optional[str]:
    names = [m["name"] for m in models]
    if chosen in names:
        return chosen
    for family in PREFERRED:
        fits = [m for m in models if m["name"].split("/")[-1].lower().startswith(family) and m["bytes"] <= AUTO_MAX_BYTES]
        if fits:
            return max(fits, key=lambda m: m["bytes"])["name"]
    return None


@router.get("")
async def state() -> dict:
    try:
        models = await _models()
    except (httpx.HTTPError, ValueError, KeyError):
        return {"available": False, "models": [], "model": None}
    models.sort(key=lambda m: m["name"])
    model = pick(models, db.get_setting(SETTING, ""))
    return {"available": model is not None, "models": models, "model": model}


@router.put("")
async def choose(body: dict) -> dict:
    db.set_setting(SETTING, str(body.get("model") or "")[:200])
    return await state()


def clean(reply: str) -> dict:
    """The song from the model's reply; ValueError when it is not one."""
    text = re.sub(r"<think>.*?</think>", "", reply, flags=re.S).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON in the reply")
    song = json.loads(text[start:end + 1])
    lyrics = str(song.get("lyrics") or "").replace("\\n", "\n").replace("\r\n", "\n").strip()
    lyrics = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]*(\[[^\]\n]+\])[ \t]*", r"\n\1\n", lyrics)).strip()
    lyrics = re.sub(r"\n{3,}", "\n\n", re.sub(r"\n+(\[)", r"\n\n\1", re.sub(r"(\])\n+(?!\[)", r"\1\n", lyrics)))
    sung = [line for line in lyrics.splitlines() if line.strip() and not line.startswith("[")]
    if len(sung) < 8 or not re.search(r"\[chorus", lyrics, re.I):
        raise ValueError("the lyrics are incomplete")
    try:
        bpm: Optional[int] = int(song.get("bpm") or 0)
    except (TypeError, ValueError):
        bpm = None
    key = str(song.get("key") or "").strip()
    return {
        "title": str(song.get("title") or "").strip().strip('"')[:80],
        "style": " ".join(str(song.get("style") or "").split())[:900],
        "bpm": bpm if bpm and 40 <= bpm <= 220 else None,
        "key": key if re.fullmatch(r"[A-G][#b♯♭]? (major|minor)", key, re.I) else "",
        "lyrics": lyrics,
    }


@router.post("/write")
async def write(body: Idea) -> dict:
    try:
        models = await _models()
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Ollama is not running") from exc
    model = pick(models, body.model or db.get_setting(SETTING, ""))
    if not model:
        raise HTTPException(503, "Ollama has no suitable model")
    extra = ""
    if body.style:
        extra += f"\n- The style must include: {body.style}."
    if body.voice:
        extra += f"\n- The lead voice is {body.voice}."
    request: dict[str, Any] = {
        "model": model, "stream": False, "think": False, "keep_alive": 0, "format": SCHEMA,
        "options": {"temperature": 0.8, "top_p": 0.92, "num_ctx": 6144, "num_predict": 2200},
        "messages": [{"role": "system", "content": RULES.format(language=body.language, extra=extra)},
                     {"role": "user", "content": body.idea}],
    }
    problem = ""
    async with httpx.AsyncClient(timeout=httpx.Timeout(300, connect=5)) as client:
        for _ in range(3):
            try:
                resp = await client.post(f"{OLLAMA}/api/chat", json=request)
            except httpx.HTTPError as exc:
                raise HTTPException(502, f"Ollama: {exc or type(exc).__name__}") from exc
            if resp.status_code == 400 and "think" in resp.text and "think" in request:
                request.pop("think")  # this model has no such switch
                continue
            if resp.status_code != 200:
                raise HTTPException(502, f"Ollama: {resp.text[:300]}")
            try:
                return {**clean(resp.json()["message"]["content"]), "model": model}
            except (ValueError, KeyError, TypeError) as exc:
                problem = str(exc)
    raise HTTPException(502, f"{model}: {problem}")
