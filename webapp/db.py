from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from .settings import settings

connect_args = (
    {"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Audio(Base):
    __tablename__ = "audio"

    id = Column(Integer, primary_key=True)
    file_path = Column(String, unique=True, nullable=False, index=True)
    duration_sec = Column(Float)
    sample_rate = Column(Integer)
    channels = Column(Integer)
    peak = Column(Float)
    rms = Column(Float)
    sha256 = Column(String, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    annotations = relationship(
        "Annotation", back_populates="audio", cascade="all, delete-orphan"
    )
    tags = relationship("Tag", secondary="audio_tag", back_populates="audios")

    def latest_annotation(self):
        if not self.annotations:
            return None
        return max(
            self.annotations,
            key=lambda a: a.updated_at or a.created_at or datetime.min,
        )

    def to_dict(self):
        ann = self.latest_annotation()
        return {
            "id": self.id,
            "file_path": self.file_path,
            "duration_sec": self.duration_sec,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "peak": self.peak,
            "rms": self.rms,
            "sha256": self.sha256,
            "text": ann.text if ann else None,
            "label": ann.label if ann else None,
            "source": ann.source if ann else None,
            "confidence": ann.confidence if ann else None,
            "tags": [t.name for t in self.tags],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Annotation(Base):
    __tablename__ = "annotation"

    id = Column(Integer, primary_key=True)
    audio_id = Column(
        Integer, ForeignKey("audio.id", ondelete="CASCADE"), nullable=False
    )
    text = Column(Text, nullable=False, default="")
    language = Column(String, default="zh")
    label = Column(String, nullable=True)
    source = Column(String, default="human")
    confidence = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    audio = relationship("Audio", back_populates="annotations")


class Tag(Base):
    __tablename__ = "tag"

    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)

    audios = relationship("Audio", secondary="audio_tag", back_populates="tags")


class AudioTag(Base):
    __tablename__ = "audio_tag"

    audio_id = Column(
        Integer, ForeignKey("audio.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id = Column(
        Integer, ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True
    )


class Revision(Base):
    __tablename__ = "revision"

    id = Column(Integer, primary_key=True)
    audio_id = Column(Integer, ForeignKey("audio.id"), nullable=False)
    old_text = Column(Text)
    new_text = Column(Text)
    changed_at = Column(DateTime, default=datetime.utcnow)
    note = Column(Text)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()