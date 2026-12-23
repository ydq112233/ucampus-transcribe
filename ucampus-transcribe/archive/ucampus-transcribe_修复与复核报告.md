---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: a528ac503c00967e152969ddeabddcee_4c513a14fa1911f1aa13525400ffa3eb
    ReservedCode1: l2/Lf1g59NfFu6CrC9nOXCtVqOlt98VcA0Z8q7b5UQPL3eLHooouaT044npbS17jb5zO+10NzJiVa2Nts+hFXG6VBFzAihALoQqs0cJF8vguzBvZShytXu68mcJyQoFycxcbF0Sq9H1dS+br1db75Qrxs/BEM0i1L4qVTVa116cK20u5HYdBYyp/x88=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: a528ac503c00967e152969ddeabddcee_4c513a14fa1911f1aa13525400ffa3eb
    ReservedCode2: l2/Lf1g59NfFu6CrC9nOXCtVqOlt98VcA0Z8q7b5UQPL3eLHooouaT044npbS17jb5zO+10NzJiVa2Nts+hFXG6VBFzAihALoQqs0cJF8vguzBvZShytXu68mcJyQoFycxcbF0Sq9H1dS+br1db75Qrxs/BEM0i1L4qVTVa116cK20u5HYdBYyp/x88=
---

# ucampus-transcribe 修复与复核报告

- 复核日期：2026-12-17
- 仓库：`D:\杨栋钦\Desktop\ucampus-transcribe`
- 依据：`D:\杨栋钦\Desktop\ucampus-transcribe_核查与修改清单.md`
- 约束遵守：未改动 `LICENSE`（MIT License 前 2 行原样）与 `.gitignore`（47 行，未动）；未新增与清单无关的功能。

## 一、本轮实际写入修改

| 文件 | 位置 | 修改内容 |
| --- | --- | --- |
| `docs/technical-manual.md` | 第 24 行（音轨探测失败判定） | 原文「`音频流=无` → 后端不会产出文本（预期行为）」改为「`音频流=无` → 主脚本在音轨探测阶段即标 `no_audio_track` 并跳过，**不会进入转写后端**（预期行为）」，与 README 及实现一致（P2-5） |

除上述一行文档外，清单其余 13 项在仓库工作区现有代码中均已具备正确实现；逐项按代码位置核对并用行为级回归测试确认，未对已正确代码做无意义改写，避免引入回归。

## 二、逐项问题与实现位置

| 编号 | 问题 | 实现位置与方式 | 复核方式 |
| --- | --- | --- | --- |
| P0-1 | requirements.txt 末行中文未注释 | `requirements.txt` 第 45 行为 `# （内容由AI生成，仅供参考）` | pip 语法解析 + 排除 av 的 dry-run |
| P0-2 | 多音频部分失败被覆盖为 ok | 每条 `audio_rec` 携带 `status/error`；L1328 起按 `statuses` 统一汇总：含失败→`failed`，全无音轨→`no_audio_track`，全仅下载→`downloaded_only`，ok+no_audio_track 且有 ok→`ok` | 本地 HTTP 服务构造 404/成功混合任务 |
| P0-3 | 任务 id / 音频 role 撞名写坏文件 | L1056 起 `used_task_keys` 对 `id` 与 `safe_name(id)` 去重（追加 `_2/_3` + 警告日志）；L1153 起 `used_stems` 对同任务输出名去重并写回 `out_stem` | 重复 id 与同任务 mp3/mp4 场景 |
| P0-4 | 后端失败退出码仍为 0 / 旧产物误判 | `whisper/transcribe.py` 中 `failed` 计数并 `sys.exit(1)`；`run_whisper()` 启动前删除旧 `.txt/.pure.txt/.srt`，返回前校验退出码、产物存在与 `mtime` | 假后端 noop/good/fail 三场景 |
| P1-5 | `--dry-run` 仍发页面请求 | 页面抓取循环前判断 `args.dry_run`，仅打印「跳过页面抓取（不发网络请求）」 | 清单命令 3，0.21 s 返回 |
| P1-6 | 未校验 Content-Type / HTML 头 | L620-621 定义 `BAD_CONTENT_TYPES`、`MEDIA_MAGIC_PREFIXES`；L648 响应头命中即抛错，L662 首块魔数命中即抛错 | text/html 与 <html> 伪媒体场景 |
| P1-7 | 无媒体任务残留 pending | 空 `audios` 汇总结论为 `skipped` 并写「未提取到可用媒体或已被过滤」 | 同 P0-2 用例中 NO_MEDIA |
| P1-8 | inline 后端环境冲突/重复加载/产物格式 | `resolve_inline_env()`（L803）仅解析 model/device/language/缓存目录；`_INLINE_MODEL_CACHE` 复用 `WhisperModel`；CPU 直接用 `compute_type="int8"`；输出 `.txt`（首行语种/概率/时长）、`.pure.txt`、`.srt`，时间戳 `HH:MM:SS.ss` | 伪造 faster_whisper 观测构造次数与产物 |
| P1-9 | 直链 `#` 片段未剥离 | `resolve_source()` 用 `clean_url = src.split("#", 1)[0]`，文件名与 `Request` 均用 clean_url | 带 `#duration=...&size=...` URL 落盘命名 |
| P2-1 | 清晰度回退顺序 | L408 `QUALITY_LADDER[start:]`，即 1080p→720p→480p→original | 请求 1080p、仅 720p/480p/母版存在 |
| P2-2 | 已存在文件误跳过 | `download(..., expected_bytes, overwrite)`：本地字节数与目标变体不符则重下并打 `[重下]`；`--overwrite` 无条件重下 | 旧残缺文件 + 切档 720p→480p |
| P2-3 | CLI 数值参数未校验 | L977 `positive_int`，四个数值参数均使用 | 四个参数各传 0 |
| P2-4 | 提前退出无 run.log | L1365 `_flush_run_log()`，`main()` 用 `try/finally` 落盘（dry-run 不写） | 构造 die() 提前退出 |
| P2-5 | 文档与辅助脚本不一致 | README 第 146/150 行改为自备样例音频 + `whisper\venv\Scripts\python.exe`；README 与 whisper/README 无 AIGC frontmatter（命中 0）；`whisper\转写.bat` 仅 `this .bat`/`%~nx0`，无 `transcribe.bat`；`docs/technical-manual.md` 第 24 行已修正 | 文本检索核对 |

## 三、清单验证命令实际输出

1. `python -m pip install --dry-run --no-index -r requirements.txt` → 退出码 1，输出：
   `ERROR: Could not find a version that satisfies the requirement av>=11.0.0 (from versions: none)` / `ERROR: No matching distribution found for av>=11.0.0`
   原因：`--no-index` 离线环境无 `av` 包，**不是** requirements 语法错误。补充验证：`pip._internal.req.req_file.parse_requirements` 解析成功（`parsed: ['av>=11.0.0']`，退出码 0）；剔除 av 行后 `pip install --dry-run --no-index` 退出码 0。原「Invalid requirement: '（内容由AI生成，仅供参考）'」已消除。

2. `python -m py_compile ucampus_audio_transcribe.py whisper\transcribe.py` → 退出码 0，无任何输出。

3. `python ucampus_audio_transcribe.py --manifest examples\manifest.example.json --dry-run` → 退出码 0，耗时 0.21 s，输出含：
   - `[dry-run] 跳过页面抓取（不发网络请求）：TASK_PAGE_ONLY -> https://ucontent.unipus.cn/_explorationpc_default/pc.html?cid=<CID>#/course-v2:<COURSE_TOKEN>/courseware/<NODE_ID_A>/<NODE_ID_B>/<NODE_ID>`
   - `[跳过] 任务 TASK_PAGE_ONLY 没有可用媒体 URL`
   - `[计划] 任务 3 个，媒体 4 条，输出目录 D:\杨栋钦\Desktop\ucampus-transcribe\ucampus_transcripts`
   - 4 条计划（TASK_EX1/main mp3、TASK_EX1_WORDS/word1、word2 mp3、TASK_VIEW1/main mp4）
   - `[dry-run] 结束，未执行任何下载/转写。`

4. `python ucampus_audio_transcribe.py --help` → 退出码 0，usage 含 `--manifest/--urls/--url/--page/--out/--prompt/--vad/--video-quality {1080p,720p,480p,original}/--no-probe/--probe-python/--workers/--timeout/--retries/--transcribe-timeout/--allow-any-host/--overwrite/--dry-run/--skip-transcribe/--backend {subprocess,inline}/--whisper-home/--whisper-python/--model/--device/--language`。

5. `python whisper\transcribe.py --help` → 退出码 0，usage 含 `inputs`、`--language`、`--model`、`--device`、`--vad`、`--out`、`--prompt`、`--tmpdir`。

## 四、行为级回归结果摘要

- 重复任务 id：日志 `[警告] 任务 ID 冲突：DUP -> 自动重命名为 DUP_2`，计划出现 `DUP`/`DUP_2`；同任务 mp3+mp4 输出为 `main.mp3`/`main_2.mp4`。
- 混合成败任务：`PART_FAIL`→`failed`（`b: HTTPError: HTTP Error 404`）、`NO_MEDIA`→`skipped`、`BOTH_OK`→`downloaded_only`，汇总 `[汇总] 成功 0 / 已下载未转写 1 / 跳过 1 / 总计 3，失败或无文本 1`，退出码 1。
- 错误页拦截：`Content-Type=text/html` → `响应类型异常（疑似错误页）`；`<html>` 首块 → `响应内容为 HTML/XML 页面，非媒体文件`，落盘文件为空。
- 数值校验：`--workers/--timeout/--retries/--transcribe-timeout` 传 0 均 `EXIT=2`，提示 `必须 >= 1，收到：0`。
- inline 后端：伪造 faster_whisper 下 `WhisperModel 加载次数=1`、参数 `{'model': 'small', 'device': 'cpu', 'compute_type': 'int8'}`；`.txt` 首行 `# 语言: en (概率 0.97)  时长: 3.5s`、正文 `[00:00:00.00 -> 00:00:01.25] hello world`；`.srt` 首段 `00:00:00,000 --> 00:00:01,250`。
- 后端失败：`transcribe.py` 捕获异常后 `sys.exit(1)`（实测 EXITCODE 1）。
- 旧产物误判：假后端 noop（不产文件）→ `ok=False, err=未生成 txt，转写可能失败`；good → `ok=True`；fail → `ok=False, err=transcribe.py 退出码 1`。
- 清晰度回退：请求 1080p、仅 720p/480p/母版存在 → `QUALITY 720p`、`TRIED ['1080p:404', '720p:200']`（未先试 480p）。
- 变体重下：`--video-quality 1080p` 落到 720p（4104 字节），再改 `480p` 时日志 `[重下] VID.mp4 已有 4104 字节与目标变体 4204 字节不符` 并重下成功。
- `--overwrite`：同名 10 字节陈旧文件默认跳过（保持 10 字节），加 `--overwrite` 后重下为 4100 字节。
- 提前退出日志：`--whisper-home` 指向不存在目录 → 退出码 2，`run.log` 仍落盘 3 行（含计划与 `[错误] 找不到 Whisper 的 python 解释器`）。
*（内容由AI生成，仅供参考）*
