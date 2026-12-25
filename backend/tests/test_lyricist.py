import json
import pytest
from app.api import routes_lyricist as r

SONG = {"title": "Dicembre a Mergellina", "style": "Italian pop", "bpm": 82, "key": "A minor",
        "lyrics": "[Intro]\n[Verse]\nuno\ndue\ntre\nquattro\n[Chorus] cinque\nsei\nsette\notto\n[Outro]"}


def test_clean_accepts_a_song_with_thinking_around_it():
    out = r.clean("<think>{no}</think>" + json.dumps(SONG))
    assert out["bpm"] == 82 and out["key"] == "A minor"
    assert out["lyrics"].startswith("[Intro]\n\n[Verse]\nuno\ndue") and "[Chorus]\ncinque" in out["lyrics"]


@pytest.mark.parametrize("bad", ["ciao", json.dumps({**SONG, "lyrics": "[Verse]\nuno"})])
def test_clean_refuses_what_is_not_a_song(bad):
    with pytest.raises(ValueError):
        r.clean(bad)


def test_pick_prefers_general_models_that_fit():
    models = [{"name": n, "bytes": b} for n, b in (("skynet-eretic:latest", 7e9), ("qwen3:8b", 5e9), ("gemma4:31b", 20e9), ("gemma4:12b", 8e9))]
    assert r.pick(models, "") == "gemma4:12b"
    assert r.pick(models, "skynet-eretic:latest") == "skynet-eretic:latest"
    assert r.pick(models[:1], "") is None
