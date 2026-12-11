# data struct
./data/raw
./data/app.db

-- 音频条目
CREATE TABLE audio (
    id            INTEGER PRIMARY KEY,
    file_path     TEXT NOT NULL UNIQUE,   -- 相对路径，如 "0/0_s1_001.wav"
    duration_sec  REAL,                   -- 秒
    sample_rate   INTEGER,
    channels      INTEGER,
    peak          REAL,                   -- 峰值，便于发现过轻/削波
    rms           REAL,
    sha256        TEXT,                   -- 去重
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 文本/标注
CREATE TABLE annotation (
    id            INTEGER PRIMARY KEY,
    audio_id      INTEGER NOT NULL REFERENCES audio(id) ON DELETE CASCADE,
    text          TEXT NOT NULL,           -- "零" / "一" / "幺三八零零"
    language      TEXT DEFAULT 'zh',
    label         TEXT,                    -- 可选：数字类别
    source        TEXT,                    -- human / auto / import
    confidence    REAL,                    -- 自动标注的置信度
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 标签（多对多，方便以后扩展）
CREATE TABLE tag (
    id   INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE audio_tag (
    audio_id INTEGER REFERENCES audio(id) ON DELETE CASCADE,
    tag_id   INTEGER REFERENCES tag(id)   ON DELETE CASCADE,
    PRIMARY KEY (audio_id, tag_id)
);

-- 每次修改留痕，方便回溯
CREATE TABLE revision (
    id            INTEGER PRIMARY KEY,
    audio_id      INTEGER REFERENCES audio(id),
    old_text      TEXT,
    new_text      TEXT,
    changed_at    TEXT DEFAULT CURRENT_TIMESTAMP,
    note          TEXT
);

# architect
┌─────────────────────────────────────────────┐
│  前端 (浏览器)                                │
│  - 列表 + 音频播放器 + 文本编辑               │
│  - 搜索/筛选/分页                             │
│  - 波形显示 (wavesurfer.js)                   │
└───────────────┬─────────────────────────────┘
                │ HTTP / JSON
┌───────────────▼─────────────────────────────┐
│  后端 API (FastAPI)                          │
│  - /api/audios        列表、搜索、分页        │
│  - /api/audios/{id}   单条详情                │
│  - /api/audios/{id}/audio   返回 WAV 流       │
│  - /api/audios/{id}/annotation  增删改        │
│  - /api/import        批量扫描目录入库        │
│  - /api/export        导出 manifest           │
└───────────────┬─────────────────────────────┘
                │
     ┌──────────┴──────────┐
     │                     │
┌────▼─────┐        ┌──────▼──────┐
│ SQLite   │        │ 音频文件目录  │
│ metadata │        │ data/raw/... │
└──────────┘        └─────────────┘

# code file dir
asr/
	webapp/
	__init__.py
	main.py          # FastAPI 入口
	db.py            # SQLAlchemy 模型 + session
	models.py        # Pydantic schema
	routers/
		audios.py
		annotations.py
		imports.py
	settings.py
	frontend/          # 静态页面，由 FastAPI 挂载
		index.html
		app.js
		style.css
	data/
	raw/
	app.db           # SQLite 文件