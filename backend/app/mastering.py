"""Automatic mastering of a generated song, with ffmpeg only.

ACE-Step only normalizes the peak, so its songs come out quieter and duller than commercial ones. Two passes:
the first measures loudness and the level of eight bands; the second applies a gentle tonal correction towards a
finished-pop balance, light bus compression, a set loudness and a true-peak limiter.

The correction is deliberately small (half of what goes past 1.5 dB, at most 3 dB): mastering improves the finish,
it cannot repair a bad performance.
"""
from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path
from typing import Optional

from .api.routes_yue2_upload import get_ffmpeg_bin

TARGET_LUFS = -13.0
CEILING_DB = -1.0
MAX_GAIN_DB = 14.0
# (low, high, level relative to the mean of the 300-800 and 800-2500 Hz bands, measured on finished pop songs)
BANDS = (
    (20, 60, -1.8), (60, 120, -0.5), (120, 300, -1.0), (300, 800, 0.4),
    (800, 2500, -0.4), (2500, 6000, -6.9), (6000, 12000, -8.5), (12000, 18000, -14.5),
)
TOLERANCE_DB = 1.5
STRENGTH = 0.5
MAX_EQ_DB = 3.0


def eq_gains(levels: list[float]) -> list[float]:
    """The correction of each band in dB, from its measured level."""
    middle = (levels[3] + levels[4]) / 2
    out = []
    for level, (_, _, target) in zip(levels, BANDS):
        if level < -80:  # an empty band is not a dull one: raising it would only raise noise
            out.append(0.0)
            continue
        off = target - (level - middle)
        extra = max(0.0, abs(off) - TOLERANCE_DB) * STRENGTH
        out.append(round(max(-MAX_EQ_DB, min(MAX_EQ_DB, extra if off > 0 else -extra)), 2))
    return out


async def _run(cmd: list[str]) -> tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL,
                                                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
    _, err = await proc.communicate()
    return proc.returncode or 0, err.decode("utf-8", "replace")


async def measure(ffmpeg: str, src: Path) -> Optional[dict]:
    n = len(BANDS)
    parts = [f"[0:a]asplit={n + 1}" + "".join(f"[b{i}]" for i in range(n)) + "[full]"]
    for i, (lo, hi, _) in enumerate(BANDS):
        parts.append(f"[b{i}]highpass=f={lo},highpass=f={lo},lowpass=f={hi},lowpass=f={hi},volumedetect@band{i}=[o{i}]".replace("=[", "["))
    parts.append("[full]ebur128=peak=true[of]")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-filter_complex", ";".join(parts)]
    for i in range(n):
        cmd += ["-map", f"[o{i}]", "-f", "null", "-"]
    cmd += ["-map", "[of]", "-f", "null", "-"]
    code, text = await _run(cmd)
    if code:
        return None
    levels = []
    for i in range(n):
        m = re.search(rf"band{i} @ [^\]]*\] mean_volume: (-?[\d.]+|-inf) dB", text)
        if not m:
            return None
        levels.append(-120.0 if m.group(1) == "-inf" else float(m.group(1)))
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", text)
    if not loud:
        return None
    length = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text)
    seconds = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3]) if length else None
    return {"lufs": float(loud[-1]), "levels": levels, "seconds": seconds}


def _tone(gains: list[float]) -> list[str]:
    chain = ["highpass=f=25"]
    for gain, (lo, hi, _) in zip(gains, BANDS):
        if abs(gain) < 0.2:
            continue
        if lo >= 12000:
            chain.append(f"highshelf=f=11000:g={gain}:t=q:w=0.7")
        else:
            chain.append(f"equalizer=f={round((lo * hi) ** 0.5)}:t=h:w={hi - lo}:g={gain}")
    return chain


async def master(src: Path, dst: Path) -> Optional[dict]:
    """Writes the mastered `src` to `dst` (same format). None when ffmpeg is missing or the song is silent."""
    ffmpeg = get_ffmpeg_bin()
    if not ffmpeg:
        return None
    before = await measure(ffmpeg, src)
    if not before or before["lufs"] < -60:
        return None
    gains = eq_gains(before["levels"])
    glue = "acompressor=threshold=-16dB:ratio=1.6:attack=30:release=200:knee=6:makeup=1"
    tone = _tone(gains)
    ext = dst.suffix.lower()
    # 24 bit where the format has it: the limiter's output is finer than 16 bit
    codec = {".flac": ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"], ".wav": ["-c:a", "pcm_s24le"]}.get(
        ext, ["-c:a", "libmp3lame", "-b:a", "320k"])
    gain = TARGET_LUFS - before["lufs"]
    after = None
    # The equalizer and the compressor move the loudness a little, the limiter too: measure the result and correct once.
    for _ in range(2):
        gain = max(-MAX_GAIN_DB, min(MAX_GAIN_DB, gain))
        limiter = (f"aresample=192000,alimiter=limit={10 ** (CEILING_DB / 20):.4f}:attack=5:release=80:level=false,"
                   "aresample=48000")
        chain = ",".join([*tone, glue, f"volume={gain:.2f}dB", limiter])
        code, _err = await _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-map", "0:a",
                                 "-af", chain, "-ar", "48000", *codec, str(dst)])
        if code or not dst.is_file() or not dst.stat().st_size:
            dst.unlink(missing_ok=True)
            return None
        after = await measure(ffmpeg, dst)
        if not after:
            break
        miss = TARGET_LUFS - after["lufs"]
        if abs(miss) < 0.6:
            break
        gain += miss
    return {"before_lufs": before["lufs"], "after_lufs": after["lufs"] if after else None, "eq": gains, "seconds": before["seconds"]}


async def master_in_place(path: Path) -> Optional[dict]:
    tmp = path.with_name(f"{path.stem}.master{path.suffix}")
    try:
        report = await master(path, tmp)
        if report:
            os.replace(tmp, path)
        return report
    finally:
        tmp.unlink(missing_ok=True)


async def convert(src: Path, dst: Path) -> bool:
    ffmpeg = get_ffmpeg_bin()
    if not ffmpeg:
        return False
    codec = {".mp3": ["-c:a", "libmp3lame", "-b:a", "320k"], ".wav": ["-c:a", "pcm_s24le"], ".flac": ["-c:a", "flac"]}[dst.suffix]
    code, _ = await _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-map", "0:a", *codec, str(dst)])
    return code == 0 and dst.is_file() and dst.stat().st_size > 0
