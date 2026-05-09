from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from sample.models import AssemblyResult, AudioSegment, VisualClip

TARGET_SIZE = (1080, 1920)


def _ffmpeg() -> str:
    from imageio_ffmpeg import get_ffmpeg_exe
    return get_ffmpeg_exe()


def _make_clip(visual: VisualClip, duration: float):
    from moviepy import ColorClip, ImageClip, VideoFileClip, vfx

    path = Path(visual.file_path)
    if not path.exists():
        return ColorClip(size=TARGET_SIZE, color=(30, 30, 30)).with_duration(duration)

    if path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        clip = ImageClip(str(path)).with_duration(duration)
    else:
        clip = VideoFileClip(str(path))
        if clip.duration < duration:
            clip = clip.with_effects([vfx.Loop(n=int(duration / clip.duration) + 1)])
        clip = clip.subclipped(0, duration)

    return clip.resized(TARGET_SIZE)


def _concat_audio(paths: list[str], output: Path) -> bool:
    valid = [p for p in paths if Path(p).exists()]
    if not valid:
        return False
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        for p in valid:
            f.write(f"file '{p}'\n")
        list_file = f.name
    try:
        r = subprocess.run(
            [_ffmpeg(), "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", str(output)],
            capture_output=True, timeout=60,
        )
        return r.returncode == 0
    finally:
        Path(list_file).unlink(missing_ok=True)


def assemble_video(audio_segments: list[AudioSegment], visual_clips: list[VisualClip], output_path: Path) -> AssemblyResult:
    from moviepy import concatenate_videoclips

    visual_map = {c.segment_index: c for c in visual_clips}
    clips = []

    for seg in audio_segments:
        vis = visual_map.get(seg.segment_index) or VisualClip(segment_index=seg.segment_index, file_path="", duration_seconds=seg.duration_seconds)
        clips.append(_make_clip(vis, seg.duration_seconds))

    video = concatenate_videoclips(clips, method="chain")
    silent = output_path.with_suffix(".silent.mp4")
    video.write_videofile(str(silent), fps=30, codec="libx264", audio=False, logger=None)
    for c in clips:
        c.close()

    audio_path = output_path.with_suffix(".audio.mp3")
    if _concat_audio([s.file_path for s in audio_segments], audio_path):
        subprocess.run(
            [_ffmpeg(), "-y", "-i", str(silent), "-i", str(audio_path), "-c:v", "copy", "-c:a", "aac", "-shortest", str(output_path)],
            capture_output=True, timeout=300, check=True,
        )
        audio_path.unlink(missing_ok=True)
    else:
        silent.rename(output_path)

    silent.unlink(missing_ok=True)
    return AssemblyResult(video_path=str(output_path), duration_seconds=sum(s.duration_seconds for s in audio_segments))
