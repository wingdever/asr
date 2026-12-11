# ASR：个人中文数字语音识别与音频文本数据库

面向个人使用的中文数字（0~9）孤立词识别项目：录制样本、训练小型 CNN 模型、实时麦克风推理，并通过 Web 界面管理音频与文本标注。

## 技术栈

- Python 3.13，使用 `uv` 管理依赖（`pyproject.toml` + `uv.lock`）
- PyTorch / torchaudio：训练与推理；音频读取统一用 `soundfile`
- FastAPI + SQLAlchemy + SQLite：后端 API 与元数据存储
- 原生 HTML / CSS / JS + wavesurfer.js：前端界面

## 快速开始

```bash
uv sync
```

以下脚本也可用统一入口调用：`uv run asr <子命令>`，子命令为 `record` / `train` / `infer` / `diag` / `web`（`uv run asr --help` 查看）。

### 1. 录制样本

```bash
uv run python record.py --label 0 --count 30 --session s1
```

生成 `data/raw/0/0_s1_001.wav` 等文件，每条 1.2 秒、16 kHz 单声道。

### 2. 训练

```bash
uv run python train.py --classes 0 1 --sessions s1 --val_ratio 0.2 --epochs 30
```

按验证准确率保存最佳模型到 `checkpoints/digit_cnn.pt`，并在结束时打印混淆矩阵。

### 3. 诊断与实时推理

```bash
uv run python diag.py   # 全量数据上的准确率与混淆矩阵
uv run python infer.py  # 回车录音识别，输入 q 退出
```

### 4. Web 管理界面

```bash
uv run uvicorn webapp.main:app --reload
```

打开 `http://127.0.0.1:8000/`，可扫描入库、播放与编辑标注、修改音频路径、在浏览器里录音上传；API 文档见 `/docs`。

## 数据与产物约定

- `data/raw/<label>/<label>_<session>_<序号>.wav`：音频样本
- `data/app.db`：SQLite 数据库，首次启动自动创建
- `checkpoints/digit_cnn.pt`：训练产物，含 `model` 与 `classes`

`data/`、`checkpoints/` 已加入 `.gitignore`，不进入版本库；换机器后需按上述流程本地生成。

## 关键约束

- 训练与推理的预处理必须一致：峰值归一化到 -3 dB、能量裁剪去首尾静音、40 维 Mel（16 kHz / n_fft 400 / hop 160）、逐样本标准化、定长 120 帧（训练随机起点，验证与推理中心裁剪）。
- checkpoint 必须保存 `classes`，推理时据此映射真实数字并确定输出维度。
- torchaudio 2.9+ 的音频读取依赖 TorchCodec，本项目统一用 `soundfile.read`，避免环境差异。

## 目录结构

- `record.py` / `train.py` / `infer.py` / `diag.py`：录音、训练、推理、诊断脚本
- `webapp/`：FastAPI 后端（routers、models、db、settings）与 `frontend/` 静态页面
- `docs/`：设计说明与项目生成 prompt
