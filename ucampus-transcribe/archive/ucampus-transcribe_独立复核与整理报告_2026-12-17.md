---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: a528ac503c00967e152969ddeabddcee_4d5d91ddfa1911f1b0e9525400dc9a98
    ReservedCode1: rBZE90EkFqnwUYp9XwiZi7q9ECYuMQ+ZyDwnyQF0IhVtL2S0bzjBy7Wto33Xi7/2wtskKZo4f0Sc7D3SRIkdMQruGso60O1kp0uZSLP+JYsgyQ/ZRYQ2T9+0ryPgJ6A1UMoEJC900XH2g0zLiKrH2zVtBgxwuk2lrORuXaAYZ3JB2CmY8JRUZqqE+Bg=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: a528ac503c00967e152969ddeabddcee_4d5d91ddfa1911f1b0e9525400dc9a98
    ReservedCode2: rBZE90EkFqnwUYp9XwiZi7q9ECYuMQ+ZyDwnyQF0IhVtL2S0bzjBy7Wto33Xi7/2wtskKZo4f0Sc7D3SRIkdMQruGso60O1kp0uZSLP+JYsgyQ/ZRYQ2T9+0ryPgJ6A1UMoEJC900XH2g0zLiKrH2zVtBgxwuk2lrORuXaAYZ3JB2CmY8JRUZqqE+Bg=
---

# ucampus-transcribe 独立复核与文件整理报告

> 复核时间：2026-12-17
> 目标仓库：`D:\杨栋钦\Desktop\ucampus-transcribe`
> 复核依据：`D:\杨栋钦\Desktop\ucampus-transcribe_核查与修改清单.md`（14 项：P0 4 / P1 5 / P2 5）
> 复核口径：**不采信此前《修复与复核报告》的任何结论**，全部结论来自本轮对当前代码行的重新阅读 + 真实执行的行为验证与命令输出。

---

## 一、复核方法

1. **静态复核**：逐文件重读 `ucampus_audio_transcribe.py`（1400+ 行）、`whisper/transcribe.py`、`requirements.txt`、`README.md`、`whisper/README.md`、`whisper/转写.bat`、`docs/technical-manual.md`，用行号定位每项清单对应的实现位置。
2. **命令复核**：在仓库根目录重跑清单第五节全部 5 条验证命令，记录真实退出码、耗时、stdout/stderr 原文。
3. **行为复核**：编写独立测试脚本（仓库外 `temp\verify\behavior_test.py`），以本地 HTTP 服务 + 真实子进程 + 桩模块方式驱动**仓库自身代码**，覆盖 38 项断言，最终 **38/38 通过**；另写 `extra_check.py` 补 11 项（inline 环境解析、`--overwrite`、文档一致性、脱敏扫描），**11/11 通过**。
4. **整理复核**：清理验证产生的缓存，重新递归列目录核对文件数与结构，并做脱敏（学号 / Cookie / 本地绝对路径等）扫描。

---

## 二、14 项逐项核实结论

### P0（4 项，全部确认已修复并在当前行为中生效）

| 编号 | 清单要点 | 当前结论 | 代码证据（文件:行） | 行为证据 |
|---|---|---|---|---|
| P0-1 | `requirements.txt` 末尾未注释导致 pip 失败 | **已修复生效** | `requirements.txt:44` = `# （内容由AI生成，仅供参考）`（已带 `#`）；有效依赖仅 `requirements.txt:25` `av>=11.0.0` | packaging 逐行解析：依赖 1 条、非法 0 条；pip 自身 `parse_requirements()` 解析成功 1 条；**对照实验**：把第 44 行恢复为未注释后 pip 退出码 1，报 `ERROR: Invalid requirement: '（内容由AI生成，仅供参考）' (from line 44 ...)` |
| P0-2 | 多音频任务部分失败被成功项覆盖为 `ok` | **已修复生效** | 逐音频状态：`L1266` `download_failed`、`L1294` `no_audio_track`、`L1301` `downloaded_only`、`L1315` `ok`、`L1319` `transcribe_failed`；任务级汇总：`L1328`–`L1345`；退出码 `L1358`/`L1362` | E1 逐音频状态 = `['download_failed','downloaded_only']`；E2 任务级 = `failed`（未被成功项覆盖）；E3 退出码 = 1 |
| P0-3 | 重复 `id` / 重复 `role` 导致覆盖、写坏文件、报告重复 | **已修复生效** | 任务 id 去重 `L1056`–`L1068`（含 `safe_name` 冲突判定与 `[警告] 任务 ID 冲突` 日志）；计划阶段输出名去重 `L1153`–`L1166`（`used_stems` 以小写 stem 为键，同时作用于下载路径与转写输出名） | B1 两个重复 id 变为 `DUP` / `DUP_2`；B2 各自落盘 `DUP.mp3` / `DUP_2.mp3`；C1 同 role 两条同扩展名 → `main.mp3` / `main_2.mp3`；D1 同任务 `main.mp3` + `main.mp4` → `main.mp3` / `main_2.mp4`，互不覆盖 |
| P0-4 | 后端失败退出码仍为 0，掩盖重跑失败；主脚本误判旧产物 | **已修复生效**（双侧都生效） | 后端：`whisper/transcribe.py:159` `failed = 0`、`:165` `failed += 1`、`:170` `sys.exit(1)`；主脚本 `run_whisper()` `L724` 起，启动前清理 `txt/.pure.txt/.srt` 旧产物，子进程非零退出→失败，产物缺失或 mtime 早于本次开始时间→失败 | M[fail] `ok=False err=transcribe.py 退出码 1`（且 `stale_removed=True`）；M[silent] `ok=False err=未生成 txt，转写可能失败`；M[old] `ok=False err=产物早于本次转写开始时间，疑似旧文件，转写未成功`；M[ok] `ok=True`；真实后端 O[fail] 输出 `[失败] ... RuntimeError: stub transcribe boom` + `[汇总] 成功 0 / 失败 1`，退出码 1；O[ok] 退出码 0 |

### P1（5 项，全部确认已修复并在当前行为中生效）

| 编号 | 清单要点 | 当前结论 | 代码证据 | 行为证据 |
|---|---|---|---|---|
| P1-5 | `--dry-run` 仍会抓任务页 / 发 HTTP 请求 | **已修复生效** | `L1081` `if args.dry_run:` 仅打印 `[dry-run] 跳过页面抓取（不发网络请求）`；页面抓取 `extract_page_media()` 只在不满足该分支时执行；`L1135` `if not args.dry_run:` 把视频 HEAD 探测也排除在 dry-run 外；`L1185` dry-run 直接返回 0 | A1 退出码 0；A2 本地服务记录 `requests=[]`（0 条请求）；A3 未创建输出目录；A4 日志含跳过页面抓取 |
| P1-6 | `download()` 不校验 Content-Type / HTML 头，可能把错误页当媒体 | **已修复生效** | `L620` `BAD_CONTENT_TYPES = ("text/html","application/json","text/plain","application/xml")`；`L648` 命中即 `IOError`；`L621` `MEDIA_MAGIC_PREFIXES = (b"<!doctype", b"<html", b"<head", b"<?xml")`；`L662` 首块命中即报错；请求前用 `split_url(url)[0]` 剥离 `#` | G1 `Content-Type=text/html` 被拦截，错误 `响应类型异常（疑似错误页）：Content-Type=text/html; charset=utf-8`；H1 首块 `<!doctype html` 被拦截，错误 `响应内容为 HTML/XML 页面，非媒体文件（可能 URL 过期或需鉴权）`；G2 被拦截文件未落盘 |
| P1-7 | 无媒体/被过滤任务残留 `status: pending` | **已修复生效** | `L1334` `rec["status"] = "skipped"`；`L1335` 填写原因 `未提取到可用媒体或已被过滤` | F1 无媒体任务状态 `skipped`，`index.json` 中无 `pending` 残留；F2 原因字段非空 |
| P1-8 | `--backend inline` 环境校验冲突、产物格式不一致、重复加载模型、CPU 先试 float16 | **已修复生效（四项子问题均核实）** | ① 环境分支：`L1197` inline 走 `resolve_inline_env(args)`，`L1203` 才走 `resolve_whisper(args)`，inline 不再强制 `transcribe.py`/`venv`；② 模型缓存：`L783` `_INLINE_MODEL_CACHE`、`L832` 命中复用、`L851` 写入缓存；③ 产物：`inline_transcribe()` `L855` 起输出 `.txt`（首行含语种/概率/时长）+ `.pure.txt` + `.srt`，时间戳 `HH:MM:SS.ss`；④ CPU 直接 `compute_type="int8"` | 无 `WHISPER_HOME` 时 `resolve_inline_env` 正常返回 `home=仓库\whisper`、`home_source=脚本同级 whisper/`，不要求 `transcribe.py`/`venv`；N1 三件产物齐全；N2 txt 首行 `# 语言: en (概率 0.98)  时长: 12.5s`、时间戳 `[00:00:00.00 -> 00:00:03.50]`；N3 srt `00:00:03,500`；N4 模型实例化序列仅 1 次 `('small','cpu','int8')`；N5 CPU 未先试 float16；N6 cuda 失败后回退 `('small','cpu','int8')` |
| P1-9 | 后端解析直链未剥离 `#` 片段 | **已修复生效** | `whisper/transcribe.py:64` `clean_url = src.split("#", 1)[0]`；`:65` 文件名由 clean_url 生成；`:70` 请求使用 clean_url | 带 `#duration=...&size=...` 的直链落地为 `aaaa..._96k.mp3`，文件名与请求 URL 均不含 `#` |

### P2（5 项，全部确认已落实）

| 编号 | 清单要点 | 当前结论 | 代码证据 | 行为证据 |
|---|---|---|---|---|
| P2-1 | 视频清晰度回退顺序错误（1080p→480p→720p） | **已修正** | `L140` `QUALITY_LADDER = ("1080p","720p","480p","original")`；`resolve_video()` 以请求清晰度为起点按阶梯顺序生成候选，逐个 `head_probe()` 探测 | I1 HEAD 实际序列：`..._1080P.mp4` → `..._720P.mp4`（未先试 480p）；I2 最终 `video_quality=720p` |
| P2-2 | 已存在文件跳过逻辑过粗；缺 `--overwrite` | **已修正** | `download()` `L624` 起：支持 `expected_bytes` 与 `overwrite`；已有文件字节数与目标变体不符时重下（`[重下]` 日志），`--overwrite` 无条件重下 | J1 字节一致时跳过、内容未被改写（`len=4012`）；J2 字节不符时打印 `[重下] J2.mp4 已有 13 字节与目标变体 4012 字节不符`；补充用例：默认打印 `[跳过(已存在)] OW.mp3 (3 bytes)`，`--overwrite` 时即使长度相同也重下（服务端命中 1 次请求、内容被替换为 2006 字节新体） |
| P2-3 | `--workers/--timeout/--retries/--transcribe-timeout` 缺 `>= 1` 校验 | **已修正** | `L977` `def positive_int(text)`；`L1015`–`L1018` 四个参数统一 `type=positive_int` | K：四个参数分别传 `0`，均退出码 2，stderr `argument --workers: 必须 >= 1，收到：0`（其余三项同格式） |
| P2-4 | 提前 `die()` 退出时 `run.log` 不落盘 | **已修正** | `L1365` `def _flush_run_log(out_dir)`；`L1374` `def main(...)`；`L1376`–`L1378` `try ... finally: if not args.dry_run: _flush_run_log(args.out)` | L1：manifest 不存在触发提前退出，退出码 2，`run.log` 仍落盘且含 `manifest 解析失败` |
| P2-5 | 文档与辅助脚本对齐（样例音频、AIGC 标注、`.bat` 名称、手册第 24 行） | **已全部落实** | — | `README.md` 无 `test_sample.wav`，改为“仓库不附带样例音频，请自备…（下文以 `<你的样例音频>` 代替）”，示例命令使用 `whisper\venv\Scripts\python.exe`；`README.md` 与 `whisper/README.md` 均无 `AIGC:` frontmatter、无“内容由AI生成/仅供参考”尾注；`whisper/转写.bat` 内无 `transcribe.bat` 字样（提示改用 `%~nx0`）；`docs/technical-manual.md` 第 24 行写明“无音频流在主脚本音轨探测阶段即标 `no_audio_track` 并跳过，**不会进入转写后端**”；同文件第 147/160 行的 `Content-Type` + 首块 HTML/XML 魔数说明与 `download()` 实现一致 |

**总结：14 项（P0 4 / P1 5 / P2 5）在当前代码与当前行为中全部生效，未发现"报告说已修复但代码未落地"的情况。**

---

## 三、清单第五节验证命令重跑记录（真实输出）

执行环境：`D:\Program Files\Tencent\Marvis\MarvisAgent\1.60.3800.870\runtime\python311\python.exe`，工作目录为仓库根。

### 命令 1
```
python -m pip install --dry-run --no-index -r requirements.txt
```
- 退出码：**1**，耗时 1.09s，stdout 0 字符，stderr 151 字符
- stderr 原文：
```
ERROR: Could not find a version that satisfies the requirement av>=11.0.0 (from versions: none)

ERROR: No matching distribution found for av>=11.0.0
```
- 判定：**不是 P0-1 复发**。报错类型是"本地无可用发行包"（`--no-index` 离线且无本地 wheel 源），而不是原先的 `Invalid requirement`。三重交叉验证：
  1. packaging 逐行解析 `requirements.txt`：依赖行 1 条、非法行 0 条；
  2. pip 自身 `parse_requirements()` 解析当前文件：成功，条目 `['av>=11.0.0']`；
  3. 对照实验（第 44 行恢复未注释）：pip 退出码 1，报 `ERROR: Invalid requirement: '（内容由AI生成，仅供参考）' (from line 44 of ...\requirements_line44_raw.txt)` —— 说明清单描述的原缺陷确实存在过，且当前已消除。

### 命令 2
```
python -m py_compile ucampus_audio_transcribe.py whisper\transcribe.py
```
- 退出码：**0**，耗时 0.11s，stdout/stderr 均为空（语法编译通过；生成的 `__pycache__` 已在整理阶段清除）

### 命令 3
```
python ucampus_audio_transcribe.py --manifest examples\manifest.example.json --dry-run
```
- 退出码：**0**，耗时 **0.18s**（清单所述"卡住 23s 等超时"已不复现）
- stdout 原文（647 字符）：
```
[dry-run] 跳过页面抓取（不发网络请求）：TASK_PAGE_ONLY -> https://ucontent.unipus.cn/_explorationpc_default/pc.html?cid=<CID>#/course-v2:<COURSE_TOKEN>/courseware/<NODE_ID_A>/<NODE_ID_B>/<NODE_ID>
[跳过] 任务 TASK_PAGE_ONLY 没有可用媒体 URL
[计划] 任务 3 个，媒体 4 条，输出目录 D:\杨栋钦\Desktop\ucampus-transcribe\ucampus_transcripts
  - TASK_EX1 :: main -> ucampus_transcripts\audio\TASK_EX1.mp3 [mp3]
  - TASK_EX1_WORDS :: word1 -> ucampus_transcripts\audio\TASK_EX1_WORDS\word1.mp3 [mp3]
  - TASK_EX1_WORDS :: word2 -> ucampus_transcripts\audio\TASK_EX1_WORDS\word2.mp3 [mp3]
  - TASK_VIEW1 :: main -> ucampus_transcripts\audio\TASK_VIEW1.mp4 [video]
[dry-run] 结束，未执行任何下载/转写。
```
- 附加核实：dry-run 结束后仓库内**未生成** `ucampus_transcripts` 目录（不落盘成立）。

### 命令 4
```
python ucampus_audio_transcribe.py --help
```
- 退出码：**0**，耗时 0.19s，stdout 7268 字符，stderr 空
- 关键内容：usage 含 `--video-quality {1080p,720p,480p,original}`、`--no-probe`、`--workers`、`--timeout`、`--retries`、`--transcribe-timeout`、`--allow-any-host`、`--overwrite`、`--dry-run`、`--skip-transcribe`、`--backend {subprocess,inline}`、`--whisper-home`、`--whisper-python`、`--model`、`--device`、`--language`；分组标题为“输入（可组合）/ 输出 / 视频（v1.1.0）/ 运行参数”等

### 命令 5
```
python whisper\transcribe.py --help
```
- 退出码：**0**，耗时 0.15s，stdout 447 字符，stderr 空
- usage 原文：
```
usage: transcribe.py [-h] [--language LANGUAGE] [--model MODEL]
                     [--device DEVICE] [--vad] [--out OUT] [--prompt PROMPT]
                     [--tmpdir TMPDIR]
                     inputs [inputs ...]
```

---

## 四、独立行为验证（38 项断言 + 11 项补充，全部通过）

### 4.1 主行为脚本（`temp\verify\behavior_test.py`）—— 总计 38 项，通过 38，失败 0

| 场景 | 检查内容 | 结果 |
|---|---|---|
| A（P1-5） | dry-run 退出码、是否发请求、是否建目录、日志提示 | A1–A4 PASS（`requests=[]`） |
| B（P0-3） | 重复任务 id 重命名与分别落盘 | B1 `ids=['DUP','DUP_2']`、B2 PASS |
| C（P0-3） | 同任务同 role 输出名去重 | C1 `['main.mp3','main_2.mp3']` PASS |
| D（P0-3） | 同任务 mp3/mp4 同名不互相覆盖 | D1 `['main.mp3','main_2.mp4']` PASS |
| E（P0-2） | 多音频逐条状态、任务级状态、退出码 | E1 `['download_failed','downloaded_only']`、E2 `failed`、E3 `rc=1` PASS |
| F（P1-7） | 无媒体任务 `skipped`、无 `pending` 残留、原因非空 | F1/F2 PASS |
| G/H（P1-6） | `Content-Type=text/html` 拦截、首块 `<!doctype html` 拦截、拦截后不落盘 | G1/G2/H1 PASS |
| I（P2-1） | HEAD 回退顺序与实际落地清晰度 | I1 序列 `1080P → 720P`、I2 `video_quality=720p` PASS |
| J（P2-2） | 字节一致跳过且不改写、字节不符重下 | J1/J2 PASS |
| K（P2-3） | 四个数值参数传 0 均被拒绝 | 4 项 PASS（rc=2，提示 `必须 >= 1，收到：0`） |
| L（P2-4） | 提前退出后 `run.log` 仍落盘 | L1 PASS（rc=2，log=True） |
| M（P0-4 主脚本侧） | `run_whisper` 对失败/静默/旧产物/成功的判定，且旧产物被清理 | M[fail]/M[silent]/M[old]/M[ok] 全 PASS（`stale_removed=True`） |
| N（P1-8） | inline 产物齐全、时间戳格式、模型缓存、CPU int8、cuda 回退 | N1–N6 全 PASS |
| O（P0-4 后端侧） | 真实 `transcribe.py` 失败退出 1 / 成功退出 0 | O[fail] rc=1、O[ok] rc=0 PASS |
| P1-9 | 直链 `#` 片段剥离 | 落地 `aaaa..._96k.mp3` PASS |

### 4.2 补充脚本（`temp\verify\extra_check.py`）—— 总计 11 项，通过 11

| 检查 | 结果 |
|---|---|
| P1-8 inline 在缺少 `venv`/`transcribe.py` 时仍可解析环境（`resolve_inline_env` 不抛异常，`home_source=脚本同级 whisper/`） | PASS |
| P2-2 默认：已存在且长度一致 → `[跳过(已存在)] OW.mp3 (3 bytes)`，无网络请求 | PASS |
| P2-2 `--overwrite`：即使长度一致也强制重下 → `[完成] OW.mp3 (2006 bytes，长度校验通过)`，服务端命中 1 次 | PASS |
| P1-8 subprocess 后端 `--dry-run` 正常返回 0（未被环境校验阻断） | PASS |
| P2-5 README 无 `test_sample.wav`、使用 `whisper\venv\Scripts\python.exe`、无 AIGC 标注 | PASS（4 项） |
| P2-5 `转写.bat` 无 `transcribe.bat` 字样 | PASS |
| P2-5 手册第 24 行口径 | PASS |
| P1-6 手册第 147/160 行描述与代码一致 | PASS |

> 说明：环境未安装真实 `faster-whisper` / `av` 包，转写链路以桩模块（stub）驱动仓库自身代码验证逻辑分支；真实模型推理未在本机执行，属本报告的能力边界。

---

## 五、文件整理与清理记录

### 5.1 已清理（仓库内，均为验证过程中产生，非仓库正式内容）

| 路径 | 内容 | 来源 | 处理 |
|---|---|---|---|
| `D:\杨栋钦\Desktop\ucampus-transcribe\__pycache__` | `ucampus_audio_transcribe.cpython-311.pyc`（96,468 字节） | 本轮 `py_compile` 与模块导入 | 已删除（移入回收站） |
| `D:\杨栋钦\Desktop\ucampus-transcribe\whisper\__pycache__` | `transcribe.cpython-311.pyc`（12,513 字节） | 本轮 `py_compile` | 已删除（移入回收站） |

清理后复检：仓库内 `__pycache__` / `.pyc` / `.part` / `.tmp` / `.log` 残留数 = **0**；dry-run 未生成 `ucampus_transcripts` 输出目录。

### 5.2 仓库外的验证中间产物（未落入仓库，按规则保留）

均位于会话中间产物目录 `...\workspace\conv_e0ae7f4f85f748d6a4ee1a585a5df7ff\temp\verify\`：
`behavior_test.py`、`extra_check.py`、`verify_cmds.py`、`p0_1_check.py`、`run_behavior.txt`、`run_behavior2.txt`、`run_behavior3.txt`、`run_extra.txt`、`run_extra2.txt`、`run_cmds.txt`、`run_p01.txt`、`run_p01b.txt`、`requirements_line44_raw.txt`、`dbg1.txt`、`dbg2.txt`、`outs\`、`stubpkg\`、`stub_dbg\`、`fakewhisper\`、本地 HTTP 服务桩数据等。

---

## 六、最终仓库清单（11 个正式文件 / 3 个目录）

```
D:\杨栋钦\Desktop\ucampus-transcribe\
├─ .gitignore                        620 B
├─ LICENSE                         1,098 B      （MIT，本轮未改动）
├─ README.md                      21,564 B
├─ requirements.txt                2,249 B
├─ ucampus_audio_transcribe.py    64,900 B
├─ docs\
│   ├─ field-notes.md              9,378 B
│   └─ technical-manual.md        14,477 B
├─ examples\
│   └─ manifest.example.json       1,761 B
└─ whisper\
    ├─ README.md                   2,997 B
    ├─ transcribe.py               5,856 B
    └─ 转写.bat                    1,193 B
```

- 文件总数：**11**（与目标一致）；目录总数：**3**（`docs`、`examples`、`whisper`），无空目录、无多余层级。
- 仓库非 git 仓库（无 `.git`），`.gitignore` 与 `LICENSE` 内容未被本轮改动。

---

## 七、脱敏检查（11 个文件全文扫描）

| 模式 | 命中 | 说明 |
|---|---|---|
| 10–14 位纯数字（疑似学号） | **0** | — |
| 中国大陆手机号 | **0** | — |
| `C:\Users\...` 形式真实用户目录路径 | **0** | — |
| 姓名 / 用户名硬编码（含操作者姓名） | **0** | — |
| 邮箱 | **0** | — |
| 24 位以上十六进制（真实课程/资源长哈希） | **0** | 示例统一使用 `<CID>`、`<COURSE_TOKEN>`、`<NODE_ID*>` 占位或等长假串 |
| Cookie / Token 赋值 | 2（均为**占位示例**） | `ucampus_audio_transcribe.py` 文档字符串内 `UCAMPUS_COOKIE 形如 "sessionid=xxx; csrftoken=yyy"`，以及 `UCAMPUS_COOKIE_FILE` 说明；不含真实凭据，且代码明确"内容不回显" |

补充：文档中出现的 `D:\tools\whisper`、`whisper\venv\Scripts\python.exe` 等为通用示例路径，不含真实用户名；清单原描述的真实学号、真实 Cookie、本地绝对路径均**未残留**。

---

## 八、遗留观察与建议（不影响结论，本轮未改动代码）

1. **`requirements.txt` 带 UTF-8 BOM**（首行字节为 `\xef\xbb\xbf# ===`）。pip 与 `parse_requirements()` 均正常解析（首行为注释），**不构成缺陷**；若追求字节级干净，可另存为 UTF-8 无 BOM。
2. **`requirements.txt` 有效依赖仅 `av>=11.0.0` 一行**，`faster-whisper` / `ctranslate2` 按设计默认注释（分层环境，另有注释说明安装方式），与 README"两层环境"叙述一致，非遗漏。
3. **验证命令 1 在离线环境必然退出 1**：`--no-index` + 无本地 wheel 源使 `av>=11.0.0` 无法解析包源。建议在清单中补一句"该命令需联网或有本地源，否则退出码 1 属预期"，避免后续复核误判。
4. **本机未安装 `faster-whisper` / `av` 真实包**，端到端真实转写与真实音轨探测未执行；如需真实验证，需在 `whisper\venv` 内安装依赖后跑一次真实样例音频。
*（内容由AI生成，仅供参考）*
