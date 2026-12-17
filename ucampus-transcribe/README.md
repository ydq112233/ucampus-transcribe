# ucampus-transcribe

> 把在线英语视听说课程的任务媒体（音频 / 视频）批量下载到本地，调用本机 Whisper 离线转写，输出可直接阅读、可被程序索引的文稿。

---

## 一、项目定位

`ucampus-transcribe` 是一个**纯本地媒体转写编排工具**。它做的事情只有三件：

1. 按清单（manifest）或直链，把任务媒体**下载**到本地；
2. 调用**本机已安装的 Whisper** 把媒体转成带时间戳的文本、纯文本、字幕；
3. 生成结构化索引与汇总稿，方便你自己对照音频做听力精听、逐句核对与学习复盘。

它**不登录**任何账号、**不代填**任何答案、**不提交**任何作业、**不代做**口语录音，也不绕过验证码或统一身份认证。

### 适用场景

- 英语视听说课程：把听力材料转成文本，做精听、查生词、跟读对齐；
- 视频材料：视频里只有一条内嵌音轨、没有独立 mp3 时，直接抽音轨转写；
- 大批量素材：一次配置清单，批量下载 + 批量转写 + 汇总成一份 `transcripts.md`；
- 离线/隐私敏感场景：转写全程在本机完成，音频不出本机，不上传第三方转写服务。

### 不做什么（明确的能力边界）

| 需求 | 是否支持 | 说明 |
|---|---|---|
| 批量下载任务媒体、离线转写 | ✅ | 本工具的主体能力 |
| 生成带时间戳文稿 / 纯文本 / SRT | ✅ | 由 Whisper 后端产出 |
| 视频抽音轨转写 | ✅ | 无需系统 ffmpeg，PyAV 直接解码容器内 AAC |
| 自动登录、自动填答案、自动提交作业 | ❌ | 明确不支持，也不提供任何接口 |
| 代做口语 / 录音 / 语音评测类任务 | ❌ | 必须由本人完成 |
| 绕过验证码、风控、学校统一身份认证 | ❌ | 明确禁止 |

---

## 二、功能特性

- **四种输入模式**：manifest 清单、URL 列表文件、单条/多条直链、任务页 URL 自动提取。
- **媒体形态识别**：自动区分音频 `resource/audio/*.mp3` 与视频 `resource/video/*.mp4`；自动剔除封面截帧（`vframe`、`?image`、封面图）。遇到 `.m3u8` / `.ts` / `.m4s` 等不支持形态会给出中文说明而不是静默当音频下载。
- **视频降档省流量**：同一资源常有 1080P / 720P / 480P / 母版多个变体，默认取 480P；变体是否存在用 `HEAD` 探测，`404` 视为不存在并自动回退。
- **音轨探测**：转写前用 PyAV 探测容器内是否有音频流、编码、采样率、时长；无音轨直接标记 `no_audio_track` 跳过，不浪费时间跑一次空转写。
- **完整性校验**：下载后核对 `Content-Length` 与实际字节数；视频 URL 里的 `#size=` 片段是母版大小，**不参与**校验（否则必然误判）。
- **域名白名单**：默认仅允许 `unipus.cn` / `unipus.com` 域名的媒体，越界需显式 `--allow-any-host`。
- **稳健的批量执行**：并发下载（默认 4 线程）、失败重试 3 次 + 指数退避、单任务失败不中断整批、已存在文件跳过、退出码区分"全成功 / 有失败 / 参数或环境错误"。
- **Whisper 环境自动探测**：支持 `--whisper-home` / `WHISPER_HOME`、脚本同级与上级 `whisper/`、家目录 `tools/whisper`、遍历 A–Z 盘符的 `<盘符>:/<用户名>/tools/whisper`，以及 `D:/tools/whisper`、`C:/tools/whisper` 兜底；全失效时逐个列出尝试过的路径。
- **凭据零落盘**：Cookie 只从环境变量或本地文件读取，日志明确回显"已载入、内容不回显"。

---

## 三、仓库结构

```
ucampus-transcribe/
├─ README.md                       # 本文件：定位、安装、用法、参数、合规
├─ LICENSE                         # MIT
├─ .gitignore                      # 忽略 venv/ models/ audio/ text/ out*/ 日志 凭据 缓存
├─ requirements.txt                # 主脚本零三方依赖；PyAV 可选；Whisper 依赖另装
├─ ucampus_audio_transcribe.py     # 主脚本（下载 + 编排 + 汇总）
├─ examples/
│  └─ manifest.example.json        # 清单示例，任务号与 URL 全部为占位
├─ whisper/
│  ├─ transcribe.py                # 转写后端（faster-whisper）
│  ├─ 转写.bat                     # Windows 拖拽入口，使用相对路径
│  └─ README.md                    # 后端安装与参数说明
└─ docs/
   ├─ technical-manual.md          # 技术手册：媒体 URL 规则、探测链路、坑点与异常处置
   └─ field-notes.md               # 实战经验：环境基线、踩坑速查、效率习惯
```

---

## 四、环境要求

| 项 | 要求 |
|---|---|
| 操作系统 | Windows 10/11 为主（脚本按 Windows 路径习惯编写）；macOS / Linux 可用，需注意路径分隔符 |
| Python | 主脚本 3.8+，仅标准库 |
| Whisper 后端 | 独立虚拟环境 + faster-whisper（模型 `small` 约 460 MB） |
| GPU（推荐） | CUDA 12 可加速；不可用时自动回退 CPU（int8），只是慢 |
| 网络 | 能访问媒体 CDN 域名即可 |
| 可选 | PyAV（`av`）用于音轨探测；不装也能转写 |

> 完整环境基线（Python 版本、faster-whisper 与 ctranslate2 版本组合、显存表现）见 `docs/field-notes.md`。

---

## 五、安装步骤

### 1. 取仓库

```bash
git clone <你的仓库地址> ucampus-transcribe
cd ucampus-transcribe
```

### 2. 装主脚本依赖（可选）

主脚本只用标准库，可直接运行。若希望启用音轨探测：

```powershell
python -m pip install -r requirements.txt
```

只想跑纯音频任务、不想装 PyAV 时，跳过本步，运行时任何视频任务都会提示"跳过音轨探测"。

### 3. 装 Whisper 后端（必须）

```powershell
cd whisper
python -m venv venv
venv\Scripts\python.exe -m pip install -U pip
venv\Scripts\python.exe -m pip install faster-whisper

# GPU（CUDA 12）另装运行库
venv\Scripts\python.exe -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
```

验证：

```powershell
venv\Scripts\python.exe -c "import faster_whisper; print(faster_whisper.__version__)"
venv\Scripts\python.exe transcribe.py --help
```

### 4. 让主脚本找到后端

推荐把 Whisper 目录与仓库放在一起（脚本会优先探测同级/上级 `whisper/`）：

```
任意目录/
├─ ucampus-transcribe/     # 本仓库
└─ whisper/                # 转写后端
```

也可以直接指定：

```powershell
$env:WHISPER_HOME = "$env:USERPROFILE\tools\whisper"
# 或
python ucampus_audio_transcribe.py --whisper-home "D:\tools\whisper" ...
```

### 5. 首次转写（预热模型）

仓库不附带样例音频，请自备一个 `.wav` / `.mp3` / `.mp4` 文件（下文以 `<你的样例音频>` 代替），
并用后端虚拟环境里的 Python 调用 `transcribe.py`：

```powershell
whisper\venv\Scripts\python.exe whisper\transcribe.py "<你的样例音频>" --model small --language en --out .\smoke
```

首次会自动下载模型到 `whisper/models/`，之后离线可用。能产出 `.txt` 即表示链路通。

---

## 六、快速开始

以下示例中的 URL、任务号、节点 ID 均为占位，替换成你自己从浏览器里取到的真实值。

### 模式 1：单条直链（`--url`）

```powershell
python ucampus_audio_transcribe.py --url "https://<CDN域名>/edx/<COURSE_TOKEN>/resource/audio/<SHA1>_96k.mp3" --out .\out
```

可重复使用 `--url` 传入多条，脚本会自动编号为 `url01`、`url02`……

### 模式 2：清单批量（`--manifest`，推荐）

```powershell
copy examples\manifest.example.json tasks.json   # 改成你自己的任务
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --prompt "人名, 地名, 术语"
```

`--prompt` 把题面里已给出的专有名词塞给 Whisper，专有名词准确率提升明显。

### 模式 3：任务页自动提取（`--page`）

```powershell
python ucampus_audio_transcribe.py --page "https://<任务页URL>" --video-quality 480p --out .\out_video
```

脚本会抓取该页 HTML，提取 `resource/audio/*.mp3` 与 `resource/video/*.mp4`，剔除封面与不支持形态。

> **已知限制**：任务页多为单页应用（hash 路由），直接 GET 得到的常是应用外壳，媒体地址由 JS 运行后动态插入。此时脚本会提示"未内联媒体地址"，应改用 `--url` 直链（从浏览器 Network 或 `video.currentSrc` 取）。这是设计上的已知边界，不是故障。

### 模式 4：URL 列表文件（`--urls`）

`urls.txt` 支持两种行格式：

```
https://<CDN域名>/.../a_96k.mp3
U2_EX1	https://<CDN域名>/.../b_96k.mp3
```

```powershell
python ucampus_audio_transcribe.py --urls urls.txt --out .\out
```

### 模式 5：只演练不执行（`--dry-run`）

```powershell
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --dry-run
```

只打印"将下载什么、存到哪里、转写参数是什么"，不发请求、不落盘，适合先确认清单写对没有。

### 只下载不转写

```powershell
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --skip-transcribe
```

适合先攒素材、晚点再统一转写（例如白天只下载、晚上开 GPU 转写）。

---

## 七、CLI 参数表

### 输入（可组合）

| 参数 | 默认 | 说明 |
|---|---|---|
| `--manifest PATH` | 无 | manifest JSON 路径，推荐方式 |
| `--urls PATH` | 无 | URL 列表文件，每行 `URL` 或 `任务号<TAB>URL` |
| `--url URL` | 无 | 单个媒体直链，可重复 |
| `--page URL` | 无 | 任务页 URL，可重复；抓 HTML 自动提取音频/视频地址 |

### 输出

| 参数 | 默认 | 说明 |
|---|---|---|
| `--out DIR` | `ucampus_transcripts` | 输出根目录 |
| `--prompt TEXT` | 空 | Whisper 提示词，塞人名/术语提升准确率 |
| `--vad` | 关 | 开启静音切分，过滤空白段 |

### 视频

| 参数 | 默认 | 说明 |
|---|---|---|
| `--video-quality {1080p,720p,480p,original}` | `480p` | 视频清晰度；`original` 为无后缀母版；变体不存在时按清晰度由高到低逐级回退（如 `1080p → 720p → 480p → original`） |
| `--no-probe` | 关 | 跳过 PyAV 音轨探测 |
| `--probe-python PATH` | 空 | 用于探测的 Python 解释器；默认用 Whisper venv 的解释器，也可用环境变量 `UCT_PROBE_PYTHON` |

### 运行

| 参数 | 默认 | 说明 |
|---|---|---|
| `--workers N` | `4` | 并发下载线程数（须 ≥ 1） |
| `--timeout SEC` | `120` | 单次下载超时（须 ≥ 1） |
| `--retries N` | `3` | 下载重试次数（须 ≥ 1，指数退避） |
| `--transcribe-timeout SEC` | `3600` | 单条转写超时（须 ≥ 1） |
| `--overwrite` | 关 | 强制重下已存在的媒体（默认仅在本地字节数与目标清晰度变体一致时跳过） |
| `--allow-any-host` | 关 | 允许非 `unipus` 域名的媒体 URL |
| `--dry-run` | 关 | 只打印计划，不下载不转写，也不发起任何网络请求 |
| `--skip-transcribe` | 关 | 只下载不转写 |
| `--backend {subprocess,inline}` | `subprocess` | `subprocess` 调用 `WHISPER_HOME/transcribe.py`；`inline` 在当前环境直接调 faster-whisper |

### Whisper（优先级高于同名环境变量）

| 参数 | 覆盖的变量 | 说明 |
|---|---|---|
| `--whisper-home PATH` | `WHISPER_HOME` | Whisper 目录（内含 `transcribe.py`） |
| `--whisper-python PATH` | `WHISPER_PYTHON` | 该环境的 python 可执行文件 |
| `--model NAME` | `WHISPER_MODEL` | 模型名，默认 `small` |
| `--device {cuda,cpu}` | `WHISPER_DEVICE` | 推理设备，默认 `cuda` |
| `--language LANG` | `WHISPER_LANGUAGE` | 语种，默认 `en` |

### 退出码

| 码 | 含义 |
|---|---|
| `0` | 全部成功 |
| `1` | 存在失败项（详见 `run.log` 与 `index.json`） |
| `2` | 参数错误或环境不可用（如找不到 Whisper） |

---

## 八、环境变量表

| 变量 | 必填 | 说明 |
|---|---|---|
| `UCAMPUS_COOKIE` | 否 | 完整 Cookie 串，仅当页面或资源需要鉴权时使用；媒体 CDN 通常不需要。**只在运行时注入，绝不写入代码、仓库或日志** |
| `UCAMPUS_COOKIE_FILE` | 否 | 存放上述 Cookie 串的本地文件路径，优先级低于 `UCAMPUS_COOKIE` |
| `WHISPER_HOME` | 否 | Whisper 目录，含 `transcribe.py` 与 `models/`；未设置时按第五节第 4 步的探测顺序自动查找 |
| `WHISPER_PYTHON` | 否 | Whisper 环境的 Python；缺省按 `<WHISPER_HOME>/venv/Scripts/python.exe` 推断 |
| `WHISPER_MODEL` | 否 | 模型名，默认 `small` |
| `WHISPER_DEVICE` | 否 | `cuda` / `cpu`，默认 `cuda`（不可用时后端内部回退 CPU） |
| `WHISPER_LANGUAGE` | 否 | 转写语种，默认 `en` |
| `UCT_PROBE_PYTHON` | 否 | 音轨探测所用的 Python 解释器，等价于 `--probe-python` |

PowerShell 注入示例（仅当前会话有效）：

```powershell
$env:WHISPER_HOME = "$env:USERPROFILE\tools\whisper"
$env:UCAMPUS_COOKIE = "<从浏览器 DevTools 复制的完整 Cookie 串>"
```

> 任何情况下都不要把 Cookie 写进 `.env` 之外的明文文件并提交仓库；本仓库 `.gitignore` 已屏蔽 `cookie.txt`、`cookies.txt`、`*.cookie`、`.env*`。

---

## 九、manifest 字段说明

```json
{
  "course": "课程名（可选，仅用于汇总稿标题）",
  "tasks": [
    {
      "id": "U2_EX1",
      "unit": "Unit 2",
      "section": "Taking in > Listening > While you listen",
      "name": "Exercise 1",
      "node_id": "<节点ID>",
      "page_url": "https://<任务页URL>",
      "audios": [
        { "url": "https://<CDN域名>/.../main_96k.mp3", "role": "main" }
      ]
    }
  ]
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `tasks[].id` | ✅ | 任务短号，决定输出文件名，建议只用字母数字与下划线 |
| `tasks[].unit` / `section` / `name` | 否 | 仅用于汇总稿小节标题，便于人读 |
| `tasks[].node_id` | 否 | 任务节点 ID，写入 `index.json` 便于回溯 |
| `tasks[].page_url` | 否 | 任务页 URL；若该任务没有 `audios` / `audio_url`，脚本会尝试从该页提取媒体 |
| `tasks[].audios` | 否 | 媒体数组，元素为 `{url, role}`；`role` 用于区分主音频与单词发音 |
| `tasks[].audio_url` | 否 | 单条媒体的简写，等价于 `audios` 只有一个元素 |

> 一个任务页常挂 1 条主音频 + N 条词汇发音音频。务必用 `role` 区分，否则汇总稿里会混入大量单词朗读噪音。

---

## 十、输出目录结构

```
<out>/
├─ audio/
│  ├─ <任务号>.mp3                    # 音频任务
│  ├─ <任务号>/<role>.mp3             # 同任务多音频（含词汇发音）时按 role 分文件
│  └─ <任务号>.mp4                    # 视频任务（已按 --video-quality 降档）
├─ text/
│  ├─ <任务号>.txt                    # 带时间戳逐句文本 + 语种/时长
│  ├─ <任务号>.pure.txt               # 纯文本，阅读与检索主用
│  └─ <任务号>.srt                    # 字幕
├─ index.json                         # 机器可读索引：任务 → 文件 → 状态
├─ transcripts.md                     # 人机共用汇总稿，每个任务一节
└─ run.log                            # 运行日志（含探测、校验、失败原因）
```

`index.json` 中每条媒体记录的主要字段：

| 字段 | 含义 |
|---|---|
| `media_type` | `mp3` / `mp4_audio_track` |
| `video_quality` | 实际采用的清晰度（视频任务） |
| `audio_stream` | 音轨探测结果：`has_audio` / `audio_codec` / `sample_rate` / `duration` |
| `bytes` / `verified` | 实际字节数与长度校验是否通过 |
| `status` | 任务级：`ok` / `downloaded_only` / `no_audio_track` / `failed` / `skipped`（未提取到可用媒体或已被过滤）；每条音频另有自己的 `status` / `error`，多音频任务只要有一条失败，任务级即为 `failed` |

> `audio/`、`text/`、`out*/`、`*.log` 均已在 `.gitignore` 中屏蔽，转写产物不会被误提交。

---

## 十一、常见问题（FAQ）

**Q1：提示"找不到 Whisper 环境"？**
脚本会列出全部尝试过的候选路径。用 `--whisper-home "D:\tools\whisper"` 或设 `WHISPER_HOME` 指定即可；确认该目录下确实有 `transcribe.py`。

**Q2：`--page` 提取到 0 条媒体？**
任务页是单页应用，媒体地址由 JS 动态插入，静态 HTML 里没有。改用 `--url` 直链：浏览器 DevTools → Network → 过滤 `media`，或读 `document.querySelector('video').currentSrc`。

**Q3：下载下来的文件不是媒体，而是 HTML？**
多半是 URL 过期或哈希拼错，CDN 返回了错误页。脚本会做长度校验并在 `run.log` 里记录；重新从页面取一次真实地址，不要凭猜构造哈希。

**Q4：视频转写结果是空的？**
先看 `run.log` 的 `[探测]` 行：若显示"音频流=无"，说明该视频没有音轨（或音轨为静音轨），脚本会标 `no_audio_track` 并跳过，这是预期行为。若显示有音轨但文本为空，尝试去掉 `--vad`，或换 `--model medium`。

**Q5：专有名词总是错（人名、地名）？**
这是 Whisper 小模型的固有短板。用 `--prompt` 把题面已给出的专有名词、术语喂进去，或升级到 `medium`。

**Q6：需要装 ffmpeg 吗？**
不需要。`.mp4` 可以直接交给后端，容器内的 AAC 音轨由 faster-whisper 的解码栈读取；PyAV 仅用于"有没有音轨"的探测，是可选增强。

**Q7：`Errno 22 Invalid argument`？**
路径里出现了重复盘符，例如把绝对路径又拼上了一个盘符（`D:\D:\...`）。检查路径拼接逻辑，用 `pathlib` 或 `os.path.join` 而不是字符串相加。

**Q8：GPU 加载失败？**
保持 `--device cuda` 即可，后端会自动回退 CPU（int8），只是速度慢。想显式用 CPU 就传 `--device cpu`；想修 GPU，补装 `nvidia-cublas-cu12`、`nvidia-cudnn-cu12`。

**Q9：能并发多开吗？**
下载并发用 `--workers` 控制；转写走同一条 GPU，多进程抢显存反而更慢。批量时建议"一次下载全部，再顺序转写"。

**Q10：`index.json` 里 `verified=false` 怎么办？**
说明实际字节数与 `Content-Length` 不一致，重新跑一次该任务；持续失败就回页面重取地址。注意视频 URL 的 `#size=` 是母版大小，不参与校验，脚本已忽略。

---

## 十二、合规与免责声明

### 12.1 用途限定

本工具**仅用于本地媒体转写与学习辅助**：把你自己有权访问的课程媒体下载到本地，转成文本供个人精听、查词、跟读与复盘。它不是作业代做工具，也不提供任何自动化答题能力。

### 12.2 明确不支持的用法（禁止）

以下行为**不在本工具能力范围内，且明确禁止**：

| 禁止项 | 说明 |
|---|---|
| 自动提交作业 / 自动判分 | 工具不访问任何提交接口，不提供提交功能 |
| 代填答案 / 代做选择题与填空题 | 工具只输出转写文本，作答由本人完成 |
| 代做口语、录音、语音评测类任务（如 Role-play、Talk with AI、小组讨论录音） | 需要本人真实发声，工具不生成、不上传任何音频 |
| 绕过验证码、风控、学校统一身份认证 | 登录、验证码、SSO 一律由本人在浏览器内完成 |
| 代他人账号使用 / 共享账号凭据 | 凭据只在本人环境变量中，禁止共享与提交仓库 |
| 高并发抓取、影响服务可用性 | 请保持默认并发与重试参数，勿压测 |

### 12.3 账号与凭据

- 工具不登录、不保存账号密码，不写入任何身份信息；
- 若某资源确需鉴权，Cookie 通过 `UCAMPUS_COOKIE` / `UCAMPUS_COOKIE_FILE` 在运行时注入，日志只记录"已载入（内容不回显）"；
- Cookie 属于个人凭据，泄露等同于账号泄露，请勿提交到任何仓库、截图或共享文档。

### 12.4 版权与内容归属

课程音频、视频、题面文本的著作权归课程提供方与出版方所有。请仅在个人学习范围内使用下载与转写产物，不得二次分发、公开传播或用于商业用途。仓库不包含任何课程媒体文件。

### 12.5 免责

本项目按 MIT 许可"按原样"提供，不附带任何明示或暗示担保。使用者应自行确认其使用行为符合所在学校/机构的学术规范、课程平台的服务条款及当地法律法规。因使用本工具产生的任何后果（包括但不限于学术诚信争议、账号异常、数据丢失）由使用者自行承担。

---

## 十三、文档索引

| 文档 | 内容 |
|---|---|
| `docs/technical-manual.md` | 技术手册：媒体 URL 命名规则、清晰度探测链路、音轨判定方法、参数选择经验、异常处置速查 |
| `docs/field-notes.md` | 实战经验：环境基线、页面结构与遮挡处理、转写准确率调优、低级错误排查顺序 |
| `whisper/README.md` | 转写后端的安装、参数与输出说明 |

---

## 十四、许可

[MIT](LICENSE) © 2026 项目贡献者
