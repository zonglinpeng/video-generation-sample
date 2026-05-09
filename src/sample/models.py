from __future__ import annotations
from pydantic import BaseModel


class ScriptSection(BaseModel):
    heading: str
    content: str
    visual_note: str = ""


class Script(BaseModel):
    title: str
    hook: str
    body: list[ScriptSection]
    cta: str
    keywords: list[str]
    duration_target: int = 60
    format: str = "brief"


class AudioSegment(BaseModel):
    segment_index: int
    text: str
    file_path: str
    duration_seconds: float


class VisualClip(BaseModel):
    segment_index: int
    file_path: str
    duration_seconds: float


class AssemblyResult(BaseModel):
    video_path: str
    duration_seconds: float
