from pathlib import Path

from pydantic_settings import BaseSettings

# 项目根目录 = webapp/ 的上一级
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    audio_root: Path = PROJECT_ROOT / "data" / "raw"
    database_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'app.db'}"
    host: str = "127.0.0.1"
    port: int = 8000

    class Config:
        env_prefix = "ASR_"
        env_file = ".env"


settings = Settings()

# 确保目录存在
(PROJECT_ROOT / "data").mkdir(parents=True, exist_ok=True)
settings.audio_root.mkdir(parents=True, exist_ok=True)