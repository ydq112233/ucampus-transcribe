# Whisper 本地转写后端

`whisper/` 目录是主脚本 `ucampus_audio_transcribe.py` 调用的转写后端，与主脚本解耦：主脚本只负责下载与编排，真正把媒体变成文字的是这里的 `transcribe.py`。

## 文件说明

| 文件 | 作用 |
|---|---|
| `transcribe.py` | 转写入口。基于 faster-whisper，支持本地文件与 http/https 直链，输出 `.txt` / `.pure.txt` / `.srt` 三件套 |
| `转写.bat` | Windows 快捷入口。用本目录 `venv` 调 `transcribe.py`，支持把媒体文件直接拖到该文件上 |
| `venv/`（需自建，不入库） | 独立虚拟环境，避免污染系统 Python |
| `models/`（运行时生成，不入库） | 模型权重缓存目录，由 faster-whisper 自动下载 |

## 安装

```powershell
cd whisper
python -m venv venv
venv\Scripts\python.exe -m pip install -U pip
venv\Scripts\python.exe -m pip install faster-whisper
```

GPU（CUDA 12）推理另装运行库：

```powershell
venv\Scripts\python.exe -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
```

`transcribe.py` 启动时会把上述包内的 `bin` 目录加入 DLL 搜索路径，因此无需手工配置 `PATH`；GPU 不可用时会自动回退 CPU（int8）。

## 用法

```powershell
# 命令行
venv\Scripts\python.exe transcribe.py "<音频或视频文件/URL>" --language en --model small --out .\out

# 快捷方式：把文件拖到 转写.bat 上，或在命令行追加参数
转写.bat "<文件或URL>" --model small --prompt "专有名词, 人名, 地名"
```

### 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `inputs` | 必填 | 一个或多个媒体文件路径或 http/https URL，可重复 |
| `--language` | `en` | 语种，可选 `en` / `zh` / `auto`。短音频建议指定具体语种，`auto` 易漂移 |
| `--model` | `small` | `tiny` / `base` / `small` / `medium` / `large-v3`，越大越准越慢 |
| `--device` | `cuda` | `cuda` / `cpu`，GPU 加载失败自动回退 `cpu` |
| `--vad` | 关 | 开启静音切分，过滤空白段 |
| `--out` | 与媒体同目录 | 输出目录 |
| `--prompt` | 无 | 提示词，塞入人名/术语/课本题面词汇可明显提升专有名词准确率 |
| `--tmpdir` | `whisper/downloads` | URL 输入的临时下载目录 |

## 输出

| 文件 | 内容 |
|---|---|
| `<name>.txt` | 带时间戳逐句文本，首行标注语种、置信度与总时长 |
| `<name>.pure.txt` | 纯文本，无时间戳，便于阅读与检索 |
| `<name>.srt` | 标准字幕，可配合播放器定位 |

## 说明

- 支持直接把 `.mp4` 交给 `transcribe.py`：容器内的 AAC 音轨由 faster-whisper 的解码栈直接读取，**无需系统安装 ffmpeg**。
- 模型首次使用会联网下载到 `models/`，之后离线可用；模型权重不要提交到仓库（见 `.gitignore`）。
- 本后端只做"媒体 → 文本"，不访问任何账号体系，也不上传任何数据到第三方服务。
