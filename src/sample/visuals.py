from __future__ import annotations

import os
import time
from pathlib import Path

import httpx

from sample.models import AudioSegment, Script, VisualClip

PEXELS_VIDEO_URL = "https://api.pexels.com/videos/search"
PEXELS_PHOTO_URL = "https://api.pexels.com/v1/search"


def _headers() -> dict[str, str]:
    return {"Authorization": os.environ["PEXELS_API_KEY"]}


def _search_video(query: str, min_dur: int = 5) -> str | None:
    resp = httpx.get(PEXELS_VIDEO_URL, headers=_headers(), params={"query": query, "orientation": "portrait", "per_page": 3}, timeout=15)
    resp.raise_for_status()
    for v in resp.json().get("videos", []):
        if v.get("duration", 0) >= min_dur:
            files = v.get("video_files", [])
            if files:
                return min(files, key=lambda f: abs(f.get("height", 0) - 1080)).get("link")
    return None


def _search_photo(query: str) -> str | None:
    resp = httpx.get(PEXELS_PHOTO_URL, headers=_headers(), params={"query": query, "orientation": "portrait", "per_page": 3}, timeout=15)
    resp.raise_for_status()
    photos = resp.json().get("photos", [])
    if photos:
        src = photos[0].get("src", {})
        return src.get("large2x") or src.get("original")
    return None


def _download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with open(path, "wb") as f:
                for chunk in resp.iter_bytes(8192):
                    f.write(chunk)


def fetch_visuals(script: Script, audio_segments: list[AudioSegment], output_dir: Path) -> list[VisualClip]:
    output_dir.mkdir(parents=True, exist_ok=True)
    clips: list[VisualClip] = []

    for seg in audio_segments:
        body_idx = seg.segment_index - 1
        query = script.body[body_idx].visual_note if 0 <= body_idx < len(script.body) else ""
        if not query:
            query = " ".join(script.keywords[:3]) if script.keywords else "abstract background"

        url = _search_video(query, min_dur=int(seg.duration_seconds))
        time.sleep(0.5)
        ext = ".mp4"
        if not url:
            url = _search_photo(query)
            ext = ".jpg"
            time.sleep(0.5)
        if not url:
            continue

        path = output_dir / f"seg_{seg.segment_index:02d}{ext}"
        _download(url, path)
        clips.append(VisualClip(segment_index=seg.segment_index, file_path=str(path), duration_seconds=seg.duration_seconds))

    return clips
