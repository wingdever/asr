from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import Annotation, Audio, Revision, get_db
from ..models import AnnotationOut, AnnotationUpdate

router = APIRouter(prefix="/api/annotations", tags=["annotations"])


@router.put("/{audio_id}", response_model=AnnotationOut)
def upsert_annotation(
    audio_id: int,
    payload: AnnotationUpdate,
    db: Session = Depends(get_db),
):
    audio = db.get(Audio, audio_id)
    if not audio:
        raise HTTPException(404, "audio not found")

    ann = db.query(Annotation).filter(Annotation.audio_id == audio_id).first()
    old_text = ann.text if ann else None

    if ann is None:
        ann = Annotation(audio_id=audio_id)
        db.add(ann)

    ann.text = payload.text
    if payload.label is not None:
        ann.label = payload.label
    if payload.language is not None:
        ann.language = payload.language
    if payload.source is not None:
        ann.source = payload.source
    if payload.confidence is not None:
        ann.confidence = payload.confidence
    ann.updated_at = datetime.utcnow()

    if old_text != payload.text:
        db.add(
            Revision(
                audio_id=audio_id,
                old_text=old_text,
                new_text=payload.text,
            )
        )

    db.commit()
    db.refresh(ann)
    return AnnotationOut.model_validate(ann)


@router.get("/{audio_id}/history")
def get_history(audio_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(Revision)
        .filter(Revision.audio_id == audio_id)
        .order_by(Revision.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "old_text": r.old_text,
            "new_text": r.new_text,
            "changed_at": r.changed_at.isoformat() if r.changed_at else None,
            "note": r.note,
        }
        for r in rows
    ]