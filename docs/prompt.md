# 项目生成 Prompt：个人语音数字识别 + 音频文本数据库

## 一、角色与目标

你是一位熟悉 Python 音频处理、PyTorch 和 FastAPI 的工程师。
请从零实现一个项目：**训练一个专属于用户的中文数字（0~9）孤立词识别模型，并提供一个 Web 界面来管理音频-文本数据集、录制新音频、训练模型和实时推理。**

用户环境：Linux（Arch 系）、Python 3.13、CUDA GPU（RTX 4050）、使用 `uv` 管理依赖。
用户偏好：模块化、可读性优先、避免引入不必要的依赖；文件命名和目录结构清晰。

## 二、技术栈约束

- **依赖管理**：`uv`。所有依赖通过 `uv add` 声明，必须有 `pyproject.toml` 和 `uv.lock`。
- **训练与推理**：PyTorch + torchaudio，注意 torchaudio 2.9+ 的音频读取已迁移到 TorchCodec，本项目中**所有音频读取一律用 `soundfile`**，不要依赖 torchaudio.load。
- **Web 后端**：FastAPI + SQLAlchemy + SQLite + pydantic-settings。
- **Web 前端**：原生 HTML/CSS/JS，不引入框架；波形显示用 CDN 加载的 wavesurfer.js v7。
- **数据库**：SQLite 单文件，位置 `data/app.db`。
- **音频文件**：全部存放在 `data/raw/`，目录结构为 `data/raw/<label>/<label>_<session>_<序号>.wav`。
- **采样率**：统一 16kHz、单声道、PCM 16-bit WAV。

## 三、目录结构
asr/
pyproject.toml
uv.lock
README.md
record.py # CLI 录音脚本
train.py # 训练脚本
infer.py # 实时麦克风推理
diag.py # 诊断脚本
data/
app.db # SQLite（自动创建）
raw/
0/ 1/ ... 9/
checkpoints/
digit_cnn.pt
webapp/
init.py
settings.py
db.py
models.py
main.py
routers/
init.py
audios.py
annotations.py
imports.py
recordings.py
frontend/
index.html
app.js
style.css
src/asr/init.py



## 四、核心数据模型（SQLite）

- **audio**：id, file_path(相对路径,唯一), duration_sec, sample_rate, channels, peak, rms, sha256, created_at
- **annotation**：id, audio_id(FK,CASCADE), text, language, label, source, confidence, created_at, updated_at
- **tag** 与 **audio_tag**：多对多标签
- **revision**：id, audio_id, old_text, new_text, changed_at, note（文本修改留痕）

`Audio.to_dict()` 返回时把最新一条 annotation 的 text/label/source/confidence 一并展开，前端不额外请求。

## 五、功能模块

### 1. record.py（CLI 录音）

- 参数：`--label`（0~9）、`--count`（默认 30）、`--session`（如 s1）、`--out`（默认 data/raw）
- 用 `sounddevice.rec` 录制固定 1.2 秒，16kHz 单声道，写 WAV 到 `data/raw/<label>/<label>_<session>_<序号:03d>.wav`
- 每条录前有回车确认 + 3 秒倒计时提示

### 2. train.py（训练）

关键要求：

- `DigitDataset` 支持 `classes`（类别列表）、`sessions`（session 列表）、`val_ratio`（每个类别末尾划为验证集的比例）
- **音频读取用 `soundfile.read`**，不用 torchaudio.load。转成 `(channels, samples)` 的 tensor，多声道取均值，必要时用 `torchaudio.functional.resample` 重采样
- 预处理流程（训练与推理必须一致）：
  1. 峰值归一化到 -3dB（`peak * (10**(-3/20)/peak)`）
  2. 能量裁剪去掉首尾静音（阈值 = max(0.01, peak*0.1)）
  3. MelSpectrogram：sample_rate=16000, n_fft=400, hop=160, n_mels=40, power=2.0
  4. 取 log，逐样本均值方差归一化
  5. 定长到 TARGET_FRAMES=120 帧，训练时随机起点，验证/推理时中心裁剪，不足补零
- 模型 `DigitCNN`：3 层 Conv2d(1→16→32→64) + BatchNorm + ReLU + MaxPool，最后 AdaptiveAvgPool2d((1,1)) + Dropout(0.3) + Linear(64, n_classes)
- 训练循环：Adam(lr=1e-3)、CrossEntropyLoss、默认 30~60 epoch
- **保存策略**：`if val_acc >= best_acc` 时保存，checkpoint 里同时保存 `classes` 列表
- 训练结束用最佳模型在验证集上打印混淆矩阵
- 命令行参数：`--classes 0 1 ...`、`--sessions s1 s2`、`--val_ratio 0.2`、`--epochs`、`--batch`、`--lr`、`--data`、`--out`

### 3. infer.py（实时推理）

- 加载 checkpoint 时读出 `classes`，动态构造 `DigitCNN(n_classes=len(classes))`
- 录音 1.2 秒，走与训练完全一致的预处理
- 预测索引映射回真实数字：`pred_digit = classes[pred_idx]`
- 打印峰值、RMS、预测数字、置信度、各类概率
- 支持 `--save_dir` 保存每次录音到 `debug/infer/`，便于对比
- 交互：回车录一次，输入 q 退出

### 4. diag.py（诊断）

- 加载 checkpoint，用 `DigitDataset(train=True, val_ratio=0.0)` 拿到**全部**数据（注意：val_ratio=0.0 时 train 分支拿全部，val 分支为空，这是设计约束）
- 计算准确率和混淆矩阵

### 5. Web 后端

**settings.py**：`PROJECT_ROOT = webapp/ 的上一级`；`audio_root = PROJECT_ROOT/data/raw`；`database_url = sqlite:///PROJECT_ROOT/data/app.db`；`frontend_dir = PROJECT_ROOT/webapp/frontend`；确保目录存在。

**db.py**：SQLAlchemy 模型（上文数据模型）+ `init_db()` + `get_db()` 依赖。

**models.py**：Pydantic schema：`AnnotationUpdate`、`AnnotationOut`、`AudioOut`、`AudioListOut`。

**routers/audios.py**：

- `GET /api/audios`：支持 `q`（文本/路径搜索）、`label`、`session`、`unlabeled`、`limit`、`offset`
- `GET /api/audios/{id}`：单条
- `GET /api/audios/{id}/audio`：FileResponse 返回 WAV
- `PATCH /api/audios/{id}/path`：body `{"new_path": "..."}`，把磁盘文件移动到新相对路径并更新数据库。**校验**：非空、不含 `..`、必须以 `.wav` 结尾、目标不存在、源文件存在。移动用 `Path.rename`，父目录 mkdir。
- `GET /api/audios/_/structure`：返回 `{label: {session: count}}`。**必须放在 `/{audio_id}` 之前**，否则会被路由吞掉。

**routers/annotations.py**：

- `PUT /api/annotations/{audio_id}`：upsert，写入时若 text 变化则记一条 revision
- `GET /api/annotations/{audio_id}/history`：返回修改历史

**routers/imports.py**：

- `POST /api/import/scan`：遍历 `data/raw/**/*.wav`，跳过已入库的，读时长/采样率/峰值/RMS/sha256，写 audio 表；同时按目录名（作为 label）写一条 annotation，text 从 DIGIT_TEXT 映射（0→"零"，1→"一"…）

**routers/recordings.py**：

- `POST /api/recordings/upload`：multipart form，字段 `file`(WAV)、`label`、`session`、`filename`(可空)、`text`(可空)、`overwrite`(bool)
  - label/session/filename 只允许字母数字下划线连字符（`SAFE_CHARS`）
  - filename 为空时自动编号：`<label>_<session>_<N:03d>.wav`，N 从 1 开始找第一个不冲突的
  - 用 `soundfile.read` 解析上传内容，多声道取均值，重采样到 16kHz（优先 torchaudio，失败时 numpy 线性插值兜底）
  - 写文件到 `data/raw/<label>/<filename>`，更新或新建 audio 记录，写 annotation（text 为空时用 DIGIT_TEXT）
  - 同名文件存在且未 overwrite 时返回 409

**main.py**：注册所有 router，`@app.on_event("startup")` 调 `init_db()`，最后 `app.mount("/", StaticFiles(directory=frontend_dir, html=True))`。挂载失败要 `print` 警告。

### 6. Web 前端

**index.html**：
- 顶部工具栏：搜索框、label 过滤、session 过滤、只看未标注、刷新、扫描入库、录制按钮
- 左侧列表：显示文本 + 路径，点击选中
- 右侧详情：meta 信息、**路径编辑行**（输入框 + 移动按钮 + 状态）、waveform、audio 播放器、文本 textarea、保存/上一条/下一条按钮、修改历史折叠面板
- 录制对话框（modal）：label、session、文件名、文本、时长、覆盖勾选、状态提示、开始/停止/试听/保存/保存并录制下一条/关闭

**style.css**：朴素清爽风格，flex 布局，列表和详情分栏，modal 居中遮罩。样式类包括 `.item`、`.path-row`、`.modal`、`.rec-status`（三种状态色：默认灰、recording 红、done 绿）、`button.primary` 蓝底白字。

**app.js**：
- 全局 `items`、`currentIndex`、`current`，`fetchList()` 拉数据渲染列表
- `selectIndex(i)` + `loadDetail(a)` 加载详情，同时把 `file_path` 填入路径输入框
- `save()` 保存文本，`Ctrl+S` 快捷键
- 路径移动：`PATCH /api/audios/{id}/path`，成功后刷新音频流和列表
- 键盘：`←/→` 切条目，空格播放暂停，`Ctrl+S` 保存
- 搜索/过滤输入 300ms 防抖
- 录音模块：
  - `getUserMedia({audio: {channelCount:1, sampleRate:16000, echoCancellation:false, noiseSuppression:false, autoGainControl:false}})`
  - `ScriptProcessorNode` 采集 Float32 PCM 块，合并后手写 WAV 编码（44 字节头 + PCM 16-bit）
  - 录制时长由输入框决定，自动停止
  - 上传用 FormData POST 到 `/api/recordings/upload`
  - `label-suggest` / `session-suggest` 从已有 `items` 里提取
- `refreshSuggestions()` 在打开录制 modal 时调用

## 六、关键约束与已知坑

1. **torchaudio 2.9+ 音频读取需要 TorchCodec，本项目一律用 soundfile.read**，避免环境依赖问题。
2. **训练和推理的预处理必须完全一致**：峰值归一化、能量裁剪、定长裁剪策略都要对齐，否则实时效果会明显变差。
3. **checkpoint 里必须保存 classes**，否则推理时无法确定输出维度。
4. **保存策略用 `>=` 而不是 `>`**，避免验证准确率早早饱和后永远保存早期模型。
5. **val_ratio=0.0 时**：train 分支拿全部数据，val 分支拿空，诊断脚本用这个行为。
6. **路由顺序**：`/_/structure` 这类固定路径必须放在 `/{audio_id}` 之前。
7. **路径修改必须防止越权**：拒绝 `..`，必须 `.wav` 结尾，目标不能已存在。
8. **文件名安全**：label/session/filename 只允许 `[A-Za-z0-9_-]`。
9. **数据库时间戳**用 `datetime.utcnow`（不用带时区的）。
10. **前端静态挂载目录**必须是 `webapp/frontend`（注意拼写，不要写成 fronend）。

## 七、验收标准

1. `uv run python record.py --label 0 --count 30 --session s1` 能在 `data/raw/0/` 生成 30 个 WAV
2. `uv run python train.py --classes 0 1 --sessions s1 --val_ratio 0.2 --epochs 30` 能跑完并保存 `checkpoints/digit_cnn.pt`
3. `uv run python diag.py` 在训练数据上输出准确率和混淆矩阵
4. `uv run python infer.py` 能实时录音并打印预测数字、置信度和各类概率
5. `uv run uvicorn webapp.main:app --reload` 后：
   - `http://127.0.0.1:8000/` 显示前端页面
   - 点「扫描入库」后 `data/app.db` 里出现所有 WAV 记录
   - 左侧列表可点击，右侧能播放、编辑文本、保存
   - 路径编辑：把 `0/0_s1_001.wav` 改成 `1/0_s1_001.wav`，磁盘文件和数据库同步更新
   - 点「录制」能调用麦克风，录完上传保存到 `data/raw/<label>/`，列表刷新后出现新条目
6. `/docs` 显示所有 API 的 OpenAPI 文档

## 八、输出要求

- 一次性给出所有文件的完整代码，按目录结构组织
- 每个文件用 ` ```语言 ` 代码块包裹，开头标注相对路径
- 不要省略任何 import，不要用 `...` 占位
- 给出依赖安装命令（`uv add ...`）和启动命令
- 不要输出测试代码之外的解释性长文，代码为主