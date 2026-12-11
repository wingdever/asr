from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import Annotation, Audio, get_db
from ..models import AudioListOut, AudioOut
from ..settings import settings

router = APIRouter(prefix="/api/audios", tags=["audios"])


class PathUpdate(BaseModel):
    new_path: str


@router.get("", response_model=AudioListOut)
def list_audios(
    q: str | None = Query(None, description="按文本或路径搜索"),
    label: str | None = Query(None, description="按目录前缀过滤，如 0"),
    session: str | None = Query(None, description="按 session 过滤，如 s1"),
    unlabeled: bool = Query(False, description="只看未标注"),
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(Audio)

    if label is not None:
        query = query.filter(Audio.file_path.like(f"{label}/%"))

    if session is not None:
        query = query.filter(Audio.file_path.contains(f"_{session}_"))

    if q or unlabeled:
        query = query.outerjoin(Annotation, Annotation.audio_id == Audio.id)

    if q:
        like = f"%{q}%"
        query = query.filter(
            (Annotation.text.ilike(like)) | (Audio.file_path.ilike(like))
        )

    if unlabeled:
        query = query.filter((Annotation.id.is_(None)) | (Annotation.text == ""))

    total = query.count()
    rows = query.order_by(Audio.id).offset(offset).limit(limit).all()

    return AudioListOut(
        items=[AudioOut(**a.to_dict()) for a in rows],
        total=total,
    )


@router.get("/{audio_id}", response_model=AudioOut)
def get_audio(audio_id: int, db: Session = Depends(get_db)):
    a = db.get(Audio, audio_id)
    if not a:
        raise HTTPException(404, "audio not found")
    return AudioOut(**a.to_dict())


@router.get("/{audio_id}/audio")
def stream_audio(audio_id: int, db: Session = Depends(get_db)):
    a = db.get(Audio, audio_id)
    if not a:
        raise HTTPException(404, "audio not found")

    path = Path(settings.audio_root) / a.file_path
    if not path.exists():
        raise HTTPException(404, f"file missing: {path}")

    return FileResponse(path, media_type="audio/wav")


def _validate_new_path(new_path: str) -> str:
    new_path = (new_path or "").strip().replace("\\", "/").lstrip("/")
    if not new_path:
        raise HTTPException(400, "new_path 不能为空")
    if ".." in new_path.split("/"):
        raise HTTPException(400, "new_path 不允许包含 ..")
    if not new_path.endswith(".wav"):
        raise HTTPException(400, "new_path 必须以 .wav 结尾")
    return new_path


@router.patch("/{audio_id}/path", response_model=AudioOut)
def update_path(audio_id: int, payload: PathUpdate, db: Session = Depends(get_db)):
    audio = db.get(Audio, audio_id)
    if not audio:
        raise HTTPException(404, "audio not found")

    old_rel = audio.file_path
    new_rel = _validate_new_path(payload.new_path)

    if new_rel == old_rel:
        return AudioOut(**audio.to_dict())

    if db.query(Audio).filter(Audio.file_path == new_rel).first():
        raise HTTPException(409, f"数据库中已存在路径：{new_rel}")

    old_abs = Path(settings.audio_root) / old_rel
    new_abs = Path(settings.audio_root) / new_rel

    if not old_abs.exists():
        raise HTTPException(404, f"源文件缺失：{old_rel}")
    if new_abs.exists():
        raise HTTPException(409, f"目标文件已存在：{new_rel}")

    new_abs.parent.mkdir(parents=True, exist_ok=True)
    old_abs.rename(new_abs)

    audio.file_path = new_rel
    db.commit()
    db.refresh(audio)

    return AudioOut(**audio.to_dict())


@router.get("/_/structure")
def structure(db: Session = Depends(get_db)):
    """返回 data/raw 下的目录结构和文件计数，供前端下拉提示。"""
    root = Path(settings.audio_root)
    result: dict[str, dict[str, int]] = {}
    if not root.exists():
        return result

    for wav in root.rglob("*.wav"):
        rel = wav.relative_to(root)
        parts = rel.parts
        label = parts[0] if len(parts) > 1 else ""
        session = ""
        name = wav.stem
        seg = name.split("_")
        if len(seg) >= 2:
            session = seg[1]
        bucket = result.setdefault(label, {})
        bucket[session] = bucket.get(session, 0) + 1

    return result