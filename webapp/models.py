from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class AnnotationUpdate(BaseModel):
    text: str
    label: Optional[str] = None
    language: Optional[str] = "zh"
    source: Optional[str] = "human"
    confidence: Optional[float] = None


class AnnotationOut(BaseModel):
    id: int
    audio_id: int
    text: str
    label: Optional[str] = None
    language: Optional[str] = None
    source: Optional[str] = None
    confidence: Optional[float] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AudioOut(BaseModel):
    id: int
    file_path: str
    duration_sec: Optional[float] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    peak: Optional[float] = None
    rms: Optional[float] = None
    text: Optional[str] = None
    label: Optional[str] = None
    source: Optional[str] = None
    confidence: Optional[float] = None
    tags: List[str] = []
    created_at: Optional[str] = None


class AudioListOut(BaseModel):
    items: List[AudioOut]
    total: int