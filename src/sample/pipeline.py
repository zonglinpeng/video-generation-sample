from __future__ import annotations

import json
import re
from pathlib import Path

from sample.assembly import assemble_video
from sample.audio import synthesize_script
from sample.models import AssemblyResult, Script
from sample.visuals import fetch_visuals


def run_pipeline(script_path: str, output_dir: str = "output") -> AssemblyResult:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    script = Script(**json.loads(Path(script_path).read_text()))
    slug = re.sub(r"[^a-z0-9]+", "_", script.title.lower()).strip("_")[:40]

    audio_segments = synthesize_script(script, out / "audio")
    visual_clips = fetch_visuals(script, audio_segments, out / "visuals")
    return assemble_video(audio_segments, visual_clips, out / f"{slug}.mp4")
