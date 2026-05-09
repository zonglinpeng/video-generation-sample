from __future__ import annotations

import base64
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from sample.models import AudioSegment, Script

TTS_ENDPOINTS = [
    {"url": "https://tiktok-tts.weilnet.workers.dev/api/generation", "response_key": "data"},
    {"url": "https://gesserit.co/api/tiktok-tts", "response_key": "base64"},
]
DEFAULT_VOICE = "en_male_narration"
MAX_CHARS = 300


def _chunk_text(text: str) -> list[str]:
    text = text.strip()
    if len(text) <= MAX_CHARS:
        return [text] if text else []
    chunks, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        candidate = f"{current} {sentence}".strip() if current else sentence
        if len(candidate) <= MAX_CHARS:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = sentence[:MAX_CHARS]
    if current:
        chunks.append(current)
    return chunks


def _tts_request(text: str, voice: str) -> bytes:
    for ep in TTS_ENDPOINTS:
        resp = httpx.post(ep["url"], json={"text": text, "voice": voice}, timeout=30)
        resp.raise_for_status()
        b64 = resp.json().get(ep["response_key"], "")
        if b64:
            return base64.b64decode(b64)
    raise RuntimeError("All TTS endpoints failed")


def _ffmpeg() -> str:
    from imageio_ffmpeg import get_ffmpeg_exe
    return get_ffmpeg_exe()


def _merge_mp3(parts: list[bytes]) -> bytes:
    if len(parts) == 1:
        return parts[0]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        paths = []
        for i, part in enumerate(parts):
            p = tmp_path / f"{i}.mp3"
            p.write_bytes(part)
            paths.append(p)
        list_file = tmp_path / "list.txt"
        list_file.write_text("\n".join(f"file '{p}'" for p in paths))
        out = tmp_path / "merged.mp3"
        subprocess.run(
            [_ffmpeg(), "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out)],
            capture_output=True, timeout=30, check=True,
        )
        return out.read_bytes()


def _get_duration(path: Path) -> float:
    result = subprocess.run(
        [_ffmpeg(), "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True, timeout=10,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+)\.(\d+)", result.stderr)
    if match:
        h, m, s, cs = match.groups()
        return int(h) * 3600 + int(m) * 60 + int(s) + int(cs) / 100
    return 5.0


def synthesize_script(script: Script, output_dir: Path) -> list[AudioSegment]:
    voice = os.environ.get("TIKTOK_VOICE", DEFAULT_VOICE)
    output_dir.mkdir(parents=True, exist_ok=True)

    texts = [script.hook] + [s.content for s in script.body] + [script.cta]
    results: list[AudioSegment] = []

    for idx, text in enumerate(texts):
        out_path = output_dir / f"seg_{idx:02d}.mp3"
        parts = [_tts_request(chunk, voice) for chunk in _chunk_text(text)]
        if len(parts) > 1:
            time.sleep(0.3)
        out_path.write_bytes(_merge_mp3(parts))

        results.append(AudioSegment(
            segment_index=idx, text=text,
            file_path=str(out_path), duration_seconds=_get_duration(out_path),
        ))

    return results
