# 技术手册：媒体抓取与本地转写链路

> 本文说明 `ucampus-transcribe` 在技术层面"怎么把一条课程媒体变成可读文稿"，以及实现过程中踩过的坑。文中所有 URL、ID、哈希均为占位或示例形态，不含任何个人身份信息。
>
> 阅读前提：本文只覆盖**媒体下载与本地转写**。作业作答、提交、口语评测等环节不在本工具能力范围内，相关边界见第 8 节。

---

## 1. 链路总览

```
任务页 URL ──┐
媒体直链 ────┼─→ ① 识别媒体形态 ─→ ② 下载 + 长度校验 ─→ ③ 音轨探测 ─→ ④ Whisper 转写 ─→ ⑤ 汇总索引
URL 列表 ────┤      (audio/video)      (重试/退避)        (PyAV)        (后端 subprocess)
manifest ────┘
```

每一环都可以单独验证，排障时按顺序自上游往下游走，不要跳环：

| 环节 | 成功判据 | 失败表现 |
|---|---|---|
| ① 形态识别 | 日志出现 `[音频]` / `[视频]` 与目标清晰度 | 出现 `[不支持]`（m3u8/ts/m4s）或 `[跳过]`（封面/非白名单域名） |
| ② 下载 | `audio/` 下有文件，字节数与 `Content-Length` 一致 | 文件是 HTML、字节数明显偏小、`verified=false` |
| ③ 音轨探测 | 日志 `[探测] 音频流=有 / 采样率=… / 时长=…` | `音频流=无` → 主脚本在音轨探测阶段即标 `no_audio_track` 并跳过，**不会进入转写后端**（预期行为） |
| ④ 转写 | `text/<任务号>.pure.txt` 非空 | 空文件或 `.txt` 只有头部信息 |
| ⑤ 汇总 | `transcripts.md` 每个任务一节 | 缺节 → 该任务在 ①–④ 中已被跳过，看 `run.log` |

---

## 2. 域名分工

| 域名 | 角色 | 说明 |
|---|---|---|
| `uai.<平台域名>` | 学习门户 | 课程列表、单元树、课程页入口。登录态在此产生 |
| `ucontent.<平台域名>` | 任务页宿主 | 单页应用，任务节点 ID 在 URL 的 hash 末段 |
| `ucontent.cdn.<平台域名>` | 媒体 CDN | 音频/视频直链所在域，实测带 `Access-Control-Allow-Origin: *`，多数资源无需登录态即可取流 |

脚本的白名单默认只放行 `unipus.cn` 与 `unipus.com` 后缀，正是为了把"媒体只能来自 CDN"这条约束固化下来；确需跨域时用 `--allow-any-host` 显式开口。

> 旧入口域名（`u.` / `ucloud.` 子域）在现行账号体系下不适用，脚本不涉及。

---

## 3. 任务页 URL 与节点 ID

任务页典型形态：

```
https://ucontent.<平台域名>/_explorationpc_default/pc.html?cid=<CID>&courseResourceId=<RESOURCE_ID>#/course-v2:<COURSE_TOKEN>/courseware/<A>/<B>/<NODE_ID>
```

两条硬规则：

1. **节点 ID 在 hash 末段，不在 query 里**。从 query 取 `courseResourceId` 当节点 ID 用，必然打开错误页面。
2. **`courseResourceId` 是课程资源标识，不是任务节点标识**。两者是两套 ID，不能混用。

同一小节下常有多个 Exercise，节点 ID 只差几位；抓错节点会拿到别的任务的音频，后续转写与核对全部作废。取到节点后应与页面标题做一次一致性核对。

---

## 4. 媒体 URL 命名规则

| 媒体 | 形态 | 关键点 |
|---|---|---|
| 听力音频 | `…/resource/audio/<SHA1>_<BITRATE>.mp3` | `96k` 为常见码率；同一 SHA1 可能有多个码率变体 |
| 视频 | `…/resource/video/<SHA1>_<QUALITY>.mp4` | `<QUALITY>` 形如 `1080P` / `720P` / `480P`；无后缀者为母版 |
| 封面截帧 | 含 `vframe`、`?image`，或 `.jpg` / `.png` / `.webp` | **必须剔除**，否则会被当成媒体下载 |
| 流式形态 | `.m3u8` / `.ts` / `.m4s` | 本项目**不支持**，遇到会给出中文说明后跳过 |

实测结论：该平台视频为**单文件 MP4 直链 + Range 渐进加载**，不是 HLS / m3u8 / blob / MSE。也就是说，**不需要按流媒体思路去拼接切片**，直接 GET 即可拿到完整文件。

### 4.1 `#size=` 陷阱

视频直链常带片段：

```
…/<SHA1>_720P.mp4#duration=105&size=104857600
```

片段里的 `size` 是**母版大小**，与当前清晰度文件的实际字节数不一致。若拿它做 `Content-Length` 校验，必然误判为"下载不完整"。脚本显式忽略该片段，只以 HTTP 响应头为准。

### 4.2 清晰度阶梯与回退

默认 `480p`：转写只需要音轨，画质对结果无影响，降低清晰度能显著缩短下载时间与带宽占用。变体是否存在用 `HEAD` 探测，`404` 视为不存在并自动回退到相邻档位；`original` 为无后缀母版，体积最大，一般不建议。

---

## 5. 音轨探测

转写前用 PyAV（`av`）读取容器流信息：

| 检查项 | 用途 |
|---|---|
| 是否存在音频流 | 无音轨的视频直接标 `no_audio_track` 跳过，省下一次无效转写 |
| 音频编码 | 确认是 AAC 等常见编码，解码栈可处理 |
| 采样率 | 异常采样率（如 8 kHz）提示转写质量可能下降 |
| 时长 | 与 `index.json` 记录对齐，便于发现截断 |

实现要点：

- 探测在**独立子进程**中执行（默认用 Whisper 环境的解释器，可用 `--probe-python` / `UCT_PROBE_PYTHON` 指定），避免把 `av` 装进主环境；
- 未安装 `av` 时不阻断流程，提示"跳过音轨探测"后照常转写；
- 只要 `--no-probe` 即可完全关闭该环节。

MP4 内嵌 AAC 可直接交给 `transcribe.py`：后端解码栈能自己读出音轨，**本机无需安装系统 ffmpeg**，这是本项目刻意保留的便利点。

---

## 6. 参数选择经验

| 场景 | 建议 |
|---|---|
| 英语听力材料 | `--language en`，不要用 `auto`：短音频的语种识别容易漂移 |
| 人名 / 地名 / 术语多 | 用 `--prompt` 把题面已给出的专有名词喂进去，准确率提升明显（实测 `Raz` → `Ross` 这类同音错误可被纠正） |
| 语速快 / 口音重 | 升到 `--model medium`，代价是速度与显存 |
| 大段静音 | 加 `--vad` 过滤空段；反之若转写全空，先尝试**去掉** `--vad` |
| 无 GPU | 保持 `--device cuda`，后端内部自动回退 CPU（int8），也可显式 `--device cpu` |
| 批量 | 先 `--skip-transcribe` 全量下载，再统一转写；转写串行，避免多进程抢显存 |
| 验证清单 | 先 `--dry-run` 打印计划，确认任务号、URL 数量、输出路径无误再真跑 |

### 6.1 一次典型批量调用

```powershell
$env:WHISPER_HOME = "$env:USERPROFILE\tools\whisper"

# 1) 演练
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --dry-run

# 2) 只下载，确认素材齐全
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --skip-transcribe

# 3) 下载 + 转写
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --prompt "人名, 地名, 术语" --workers 4
```

---

## 7. 已知坑与异常处置

### 7.1 高频坑

| # | 现象 / 坑 | 根因 | 处置 |
|---|---|---|---|
| 1 | 从 query 取节点 ID 打不开任务 | 节点 ID 在 hash 末段 | 解析 `#/course-v2:..../<NODE_ID>` |
| 2 | 拿错同小节其它 Exercise 的音频 | 节点 ID 仅差数位 | 打开后核对页面标题与任务名 |
| 3 | 汇总稿里混入大量单词朗读文本 | 一个任务页挂 1 主音频 + N 条词汇发音 | 用 `role` 区分，只转写 `main` |
| 4 | 下载到的是 HTML | URL 过期 / 哈希拼错 / CDN 返回错误页 | 校验响应 `Content-Type`、首块 HTML/XML 魔数与字节数（脚本已内置，命中即报"响应内容为 HTML/XML 页面"）；回页面重取真实地址，**不要猜哈希** |
| 5 | 视频校验永远不通过 | 用了 `#size=` 母版大小 | 只以 `Content-Length` 为准（脚本已内置） |
| 6 | 视频转写为空 | 该视频无音轨，或静音轨 | 看 `[探测]` 行；`no_audio_track` 属预期 |
| 7 | `--page` 提取到 0 条媒体 | 单页应用，媒体由 JS 动态插入 | 改用 `--url` 直链（Network 面板 / `video.currentSrc`） |
| 8 | `Errno 22 Invalid argument` | 路径拼接出重复盘符（如 `D:\D:\...`） | 用 `pathlib` / `os.path.join`，拼接后校验盘符只出现一次 |
| 9 | GPU 加载失败提示缺 `cublas64_12.dll` | CUDA 运行库缺失 | 在 Whisper 环境装 `nvidia-cublas-cu12`、`nvidia-cudnn-cu12` |
| 10 | 转写语种判错 | `--language auto` 在短音频上不稳 | 显式指定语种 |

### 7.2 异常速查表

| 现象 | 可能原因 | 处置 |
|---|---|---|
| 下载 403 / 404 | URL 过期、哈希错误、需要 Referer | 重取地址；必要时用环境变量注入 Cookie |
| 下载 200 但内容是 HTML | CDN 错误页 | 脚本先看 `Content-Type`（text/html、application/json 等直接报错），再看首块是否为 `<!doctype`/`<html`/`<head`/`<?xml`，命中即放弃该次下载；重取地址后重试 |
| 转写文本全空 | 无语音 / 时长过短 / VAD 过激 | 去掉 `--vad`；检查音频时长与音量 |
| 专有名词错 | 小模型容量有限 | `--prompt` 注入词汇表，或升级 `medium` |
| 报"找不到 Whisper 环境" | 未设 `WHISPER_HOME` 且自动探测未命中 | 按报错列出的候选路径，用 `--whisper-home` 指定 |
| 单任务失败但整批继续 | 设计如此 | 看 `index.json` 的 `status` 与 `run.log`，单独重跑该任务 |
| 输出目录已有同名文件 | 默认跳过已存在文件（仅当本地字节数与目标变体一致） | 需要重跑就删除对应文件、换 `--out`，或用 `--overwrite` 强制重下 |

### 7.3 Whisper 环境自动探测顺序

脚本 v1.1.1 起的探测顺序（命中即停）：

1. `--whisper-home` 参数；
2. 环境变量 `WHISPER_HOME`；
3. 脚本同级 `whisper/`、脚本上级 `whisper/`；
4. 家目录 `tools/whisper`；
5. 遍历 A–Z 盘符的 `<盘符>:/<当前用户名>/tools/whisper`（覆盖"用户目录在 C 盘、工具目录在 D 盘"的常见布局）；
6. 兜底 `D:/tools/whisper`、`C:/tools/whisper`。

命中条件是目录内存在 `transcribe.py`。全部失配时，报错会逐个列出实际尝试过的路径，便于一眼看出是"路径不对"还是"文件名不对"。

---

## 8. 合规边界

本项目的技术边界与合规边界是一致的：**只做媒体搬运与本地转写，不做任何作用到课程平台账号的操作。**

### 8.1 明确支持

- 下载本人有权访问的课程媒体到本地；
- 本地离线转写，生成文本、纯文本与字幕；
- 生成索引与汇总稿，供个人精听、查词、跟读与复盘。

### 8.2 明确不支持、禁止

| 项 | 说明 |
|---|---|
| 自动提交、自动判分 | 工具不访问任何提交类接口，不提供提交能力 |
| 代填答案 | 工具只产出转写文本，作答必须由本人完成 |
| 代做口语 / 录音 / 语音评测类任务 | 需本人真实发声，工具不生成、不上传音频 |
| 绕过验证码、风控、统一身份认证 | 登录、验证码、SSO 全部由本人在浏览器内完成 |
| 凭据落盘或共享 | Cookie 只走环境变量；严禁写入代码、日志、仓库、共享文档 |
| 高频抓取 | 保持默认并发（4 线程）与重试（3 次），不得压测平台 |

### 8.3 数据与版权

- 仓库与工具不包含任何课程媒体、题面文本或个人身份信息；
- 媒体与题面的著作权归课程提供方与出版方，转写产物仅限个人学习使用，不得二次分发或商用；
- `audio/`、`text/`、`out*/`、`*.log` 已在 `.gitignore` 中屏蔽，避免误提交运行产物。

---

## 9. 附录

### 9.1 环境变量清单

| 变量 | 必填 | 说明 |
|---|---|---|
| `UCAMPUS_COOKIE` | 否 | 完整 Cookie 串，仅当页面或资源需鉴权时使用；CDN 媒体通常不需要 |
| `UCAMPUS_COOKIE_FILE` | 否 | Cookie 文件路径，优先级低于上者 |
| `WHISPER_HOME` | 否 | Whisper 目录（含 `transcribe.py`、`models/`）；不设则自动探测 |
| `WHISPER_PYTHON` | 否 | 该环境的 Python；缺省按 `<WHISPER_HOME>/venv/Scripts/python.exe` 推断 |
| `WHISPER_MODEL` | 否 | 默认 `small` |
| `WHISPER_DEVICE` | 否 | 默认 `cuda` |
| `WHISPER_LANGUAGE` | 否 | 默认 `en` |
| `UCT_PROBE_PYTHON` | 否 | 音轨探测所用 Python，等价于 `--probe-python` |

### 9.2 manifest 模板

```json
{
  "course": "<课程名占位>",
  "tasks": [
    {
      "id": "U2_LTC_EX1",
      "unit": "Unit 2",
      "section": "Taking in > Listening > While you listen",
      "name": "Exercise 1",
      "node_id": "<NODE_ID>",
      "page_url": "https://ucontent.<平台域名>/_explorationpc_default/pc.html?cid=<CID>#/course-v2:<COURSE_TOKEN>/courseware/<A>/<B>/<NODE_ID>",
      "audio_url": "https://ucontent.cdn.<平台域名>/edx/<COURSE_TOKEN>/resource/audio/<SHA1>_96k.mp3"
    },
    {
      "id": "U2_LTC_EX1_WORDS",
      "audios": [
        { "url": "https://ucontent.cdn.<平台域名>/edx/<COURSE_TOKEN>/resource/audio/<SHA1_A>_96k.mp3", "role": "word1" },
        { "url": "https://ucontent.cdn.<平台域名>/edx/<COURSE_TOKEN>/resource/audio/<SHA1_B>_96k.mp3", "role": "word2" }
      ]
    }
  ]
}
```

### 9.3 命令速查

```powershell
# 环境
$env:WHISPER_HOME = "$env:USERPROFILE\tools\whisper"

# 批量下载 + 转写
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --prompt "人名, 地名, 术语"

# 只看计划
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --dry-run

# 只下载不转写
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --skip-transcribe

# 单条音频直接转写（绕过批量脚本）
.\whisper\venv\Scripts\python.exe .\whisper\transcribe.py "<媒体URL或本地文件>" --model small --language en --out .\direct

# 媒体可下载性校验（只看响应头）
Invoke-WebRequest -Method Head "<媒体URL>" | Select-Object StatusCode, @{n='KB';e={[math]::Round($_.Headers.'Content-Length'/1KB,1)}}
```

### 9.4 回归基准

新环境部署完成后，建议用一条已知音频验证链路：

| 检查点 | 期望 |
|---|---|
| `--dry-run` | 打印出预期任务数、每条媒体的目标路径 |
| 下载 | `audio/` 下文件字节数与响应头 `Content-Length` 一致 |
| 探测 | 日志显示有音频流、采样率合理、时长与播放器一致 |
| 转写 | `.pure.txt` 内容与音频语义吻合，段落数与停顿大致对应 |
| 汇总 | `transcripts.md` 出现对应小节，`index.json` 中 `status=ok` |

五项全部通过，说明"下载 → 探测 → 转写 → 汇总"整条链路可用，再进入批量。
