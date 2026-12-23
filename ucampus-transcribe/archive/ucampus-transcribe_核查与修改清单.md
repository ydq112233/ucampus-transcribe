# ucampus-transcribe 核查与修改清单

> 核查日期：2026-12-17  
> 目标仓库：`D:\杨栋钦\Desktop\ucampus-transcribe`  
> 说明：本文件只整理问题定位、精确修改方案与验收命令，**尚未改动原仓库任何文件**。

---

## 一、项目定位核查（前置说明）

1. **当前代码并不是“U校园自动答题/提交脚本”**，而是纯本地媒体下载与离线转写编排工具：
   - 主脚本 `ucampus_audio_transcribe.py`：解析清单/URL/页面 -> 下载 `.mp3`/`.mp4` -> 可选 PyAV 音轨探测 -> 调用 `whisper/transcribe.py` -> 生成 `.txt` / `.pure.txt` / `.srt`、`index.json`、`transcripts.md`、`run.log`。
   - 后端 `whisper/transcribe.py`：基于 `faster-whisper` 做本地离线转写。
2. 仓库与文档均**不包含**账号登录、题干抓取、自动填答案、提交作业或口语录音等功能，且 `README.md` 明确将这些行为列为不支持与禁止项。
3. 如确实只将其作为“下载音视频并转写供后续核对/作答参考”的工具，可按下面清单逐项修复代码与文档缺陷。

---

## 二、P0 阻断性问题（必须修复）

### 1. `requirements.txt` 末尾未注释导致 `pip install` 直接失败

- **目标文件**：`requirements.txt`（第 44 行）
- **问题现象**：第 44 行为无 `#` 前缀的中文文本 `（内容由AI生成，仅供参考）`。
- **实测报错**：执行 `python -m pip install --dry-run --no-index -r requirements.txt` 返回退出码 `1`：
  `ERROR: Invalid requirement: '（内容由AI生成，仅供参考）': Expected package name at the start of dependency specifier (from line 44 of requirements.txt)`
- **修改方案**：删除第 44 行，或加上 `#` 注释：

```diff
- （内容由AI生成，仅供参考）
+ # （内容由AI生成，仅供参考）
```

---

### 2. 多音频任务部分失败时，状态会被后续成功项覆盖为 `ok`

- **目标文件**：`ucampus_audio_transcribe.py`（第 1071–1141 行）
- **问题现象**：当一个任务有多个音频（`len(t["_audios"]) > 1`）时，每条音频都会直接覆盖 `rec["status"]`。若第 1 条下载或转写失败、第 2 条成功，`rec["status"]` 会被覆写成 `"ok"`，`index.json` 计入成功数，程序退出码也会错误地返回 `0`。
- **修改方案**：在循环内把状态记录到每条 `audio_rec["status"]` 和 `audio_rec["error"]`，全部音频处理完毕后统一汇总到任务级 `rec["status"]`：

```python
# 在循环外为每条 audio_rec 初始化 status / error：
audio_rec = {
    ...,
    "status": "pending",
    "error": "",
}

# 替换原来的 rec["status"] = ... 逻辑，改为写入 audio_rec["status"] / audio_rec["error"]
# 全部 plan 遍历结束后，按任务汇总 rec["status"]：
for rec in results_map.values():
    statuses = [a.get("status", "") for a in rec["audios"]]
    errs = [f"{a.get('role') or 'main'}: {a['error']}" for a in rec["audios"] if a.get("error")]
    if errs:
        rec["error"] = " | ".join(errs)
    if not statuses:
        rec["status"] = "skipped"
        rec["error"] = rec["error"] or "无可用媒体"
    elif any(s in ("download_failed", "transcribe_failed") for s in statuses):
        rec["status"] = "failed"
    elif all(s == "no_audio_track" for s in statuses):
        rec["status"] = "no_audio_track"
    elif all(s == "downloaded_only" for s in statuses):
        rec["status"] = "downloaded_only"
    elif all(s in ("ok", "no_audio_track") for s in statuses) and "ok" in statuses:
        rec["status"] = "ok"
    else:
        rec["status"] = "failed"
```

---

### 3. 任务 `id` 与音频 `role` 冲突导致并发写坏文件 & 报告重复

- **目标文件**：`ucampus_audio_transcribe.py`（`load_urls` 第 291–293 行、页面提取第 945 行、计划生成第 993–1005 行、`results_map` 第 1062–1069 行、`ordered` 第 1144 行）
- **问题现象**：
  1. `manifest` 中存在重复 `id`（或经 `safe_name()` 后同名），或 `--urls` 中多行使用相同标签时，`results_map[t["id"]]` 会互相覆盖，最终 `ordered` 会导出两条重复任务，且多线程下载会同时写同一个 `.part` 临时文件造成文件损坏。
  2. 多音频任务里如果两条音频的 `role` 相同（如都为空回退到 `main`，或文件名截断 `stem[:24]` 撞名），会覆写彼此的音频文件及 `text/<任务号>/<role>.txt`。
  3. 若同任务两条音频分别是 `main.mp3` 和 `main.mp4`，虽然下载文件扩展名不同，但 `run_whisper` 都会输出 `text/<任务号>/main.txt` 并互相覆盖。
- **修改方案**：
  - 在任务收集完成（第 915 行后）统一做任务 `id` 与 `safe_name(id)` 去重：若重复则追加 `_2`、`_3` 并打日志提示。
  - 在生成 `plan` 时（第 993–1005 行）按任务内已占用的输出文件名（`stem`）去重：若 `safe_name(a["role"] or "main")` 在同任务内已出现，自动追加 `_2`、`_3`（同时作用于音频路径和转写输出命名，避免 `.mp3`/`.mp4` 同名转写覆盖）。

```python
# 示例：任务 ID 去重（在任务收集完之后）
used_task_keys = set()
for t in tasks:
    base_id = str(t["id"])
    cand = base_id
    seq = 2
    while cand in used_task_keys or safe_name(cand) in used_task_keys:
        cand = f"{base_id}_{seq}"
        seq += 1
    if cand != base_id:
        log(f"[警告] 任务 ID 冲突：{base_id} -> 自动重命名为 {cand}")
        t["id"] = cand
    used_task_keys.add(cand)
    used_task_keys.add(safe_name(cand))
```

---

### 4. `whisper/transcribe.py` 失败时退出码仍为 0，可能掩盖重跑失败

- **目标文件**：`whisper/transcribe.py`（第 144–163 行）、`ucampus_audio_transcribe.py`（第 720–741 行）
- **问题现象**：`transcribe.py` 捕获异常后只打印 `[失败]`，函数正常结束导致进程退出码恒为 `0`。主脚本 `run_whisper()` 若在输出目录遇到上次运行遗留的 `.txt`，会误判本次转写成功。
- **修改方案**：
  1. 在 `whisper/transcribe.py` 中统计失败数，存在失败时以非零退出码结束：

```python
def main():
    ...
    model = load_model(args.model, args.device)
    failed = 0
    for src in args.inputs:
        try:
            p = resolve_source(src, args.tmpdir)
            transcribe_one(model, p, args)
        except Exception as e:
            failed += 1
            log(f"[失败] {src}: {type(e).__name__}: {e}")
    if failed:
        sys.exit(1)
```

  2. 在 `ucampus_audio_transcribe.py` 的 `run_whisper()` 中，启动子进程前先检查/清理旧输出或用修改时间校验产物确为本次生成。

---

## 三、P1 功能缺陷与文档不一致项

### 5. `--dry-run` 仍然会发起 HTTP 请求抓取任务页

- **目标文件**：`ucampus_audio_transcribe.py`（第 928–950 行）
- **问题现象**：`README.md` 写明 `--dry-run`“不发请求、不落盘”，但第 929–950 行的 `extract_page_media()` 未检查 `args.dry_run`。
- **实测结果**：运行 `python ucampus_audio_transcribe.py --manifest examples\manifest.example.json --dry-run` 时，实际对 `TASK_PAGE_ONLY` 发出了请求并卡住等待超时（耗时 23s）。
- **修改方案**：在页面抓取循环前加判断：

```python
if args.dry_run:
    for t in tasks:
        if t.get("page_url") and not t.get("_audios"):
            log(f"[dry-run] 跳过页面抓取（不发网络请求）：{t['id']} -> {t['page_url']}")
else:
    for t in tasks:
        ...
```

---

### 6. `download()` 未检查 `Content-Type` 与 HTML 文件头，可能把错误页保存成音频/视频

- **目标文件**：`ucampus_audio_transcribe.py`（第 618–660 行）
- **问题现象**：`docs/technical-manual.md` 第 147、160 行声称会通过“校验字节数与前几个字节”拦截 CDN 返回的 HTML 错误页，但代码实际只检查 `total > 0` 和 `Content-Length == total`。如果 CDN 返回 `200 OK` + `text/html` 且带有合法 `Content-Length`，脚本会标记 `verified=True` 并保存错误 HTML。
- **修改方案**：在 `download()` 中加入响应头与首块魔数检测：

```python
ctype = (resp.headers.get("Content-Type") or "").lower()
if any(x in ctype for x in ("text/html", "application/json", "text/plain", "application/xml")):
    raise IOError(f"响应类型异常（疑似错误页）：Content-Type={ctype}")

first_chunk = True
while True:
    chunk = resp.read(1024 * 128)
    if not chunk:
        break
    if first_chunk:
        first_chunk = False
        head = chunk.lstrip()[:64].lower()
        if head.startswith((b"<!doctype", b"<html", b"<head", b"<?xml")):
            raise IOError("响应内容为 HTML/XML 页面，非媒体文件（可能 URL 过期或需鉴权）")
    fh.write(chunk)
    total += len(chunk)
```

---

### 7. 无媒体/被过滤的任务在报告中残留 `"status": "pending"`

- **目标文件**：`ucampus_audio_transcribe.py`（第 1062–1071 行、第 788–790 行、第 1149–1155 行）
- **问题现象**：若批量中有部分任务因无媒体或域名/扩展名被过滤而未进入 `plan`，它在 `results_map` 中一直保持初始化的 `"pending"` 状态和空 `error`。
- **修改方案**：结合第 2 条状态汇总逻辑，对 `audios` 为空的任务标记为 `"skipped"`（或 `"no_media"`）并填写原因（例如 `"未提取到可用媒体或已被过滤"`）。

---

### 8. `--backend inline` 存在环境校验冲突、产物格式不一致及重复加载模型问题

- **目标文件**：`ucampus_audio_transcribe.py`（`inline_transcribe` 第 744–775 行、`main` 第 1024–1025 行）
- **问题现象**：
  1. `inline_transcribe` 注释写“不依赖 `transcribe.py`”，但 `main()` 在 `args.backend == "inline"` 时依然调用 `resolve_whisper(args)`，若无 `WHISPER_HOME/transcribe.py` 与 `venv` 会直接退出。
  2. `inline_transcribe` 每条音频都重新实例化 `WhisperModel(...)`，耗时长；且未生成 `.srt`，`.txt` 缺少首行语种/时长注释，时间戳格式为秒数（`0000.00`）而不是 `HH:MM:SS.ss`。
  3. 指定 `--device cpu` 时仍先以 `compute_type="float16"` 尝试加载，抛异常后再回退 `int8`。
- **修改方案**：
  - 当 `args.backend == "inline"` 时，跳过 `transcribe.py` / `venv` 路径强制检查，仅解析 `model` / `device` / `language` 及缓存目录。
  - 将 `WhisperModel` 加载提前到循环外缓存复用；在 `inline_transcribe` 中统一使用与 `transcribe.py` 一致的 `fmt_ts`、`fmt_srt`、头部注释与 `.srt` 输出；`device == "cpu"` 时直接使用 `compute_type="int8"`。

---

### 9. `whisper/transcribe.py` 解析直链时未剥离 `#` 片段

- **目标文件**：`whisper/transcribe.py`（第 60–73 行）
- **问题现象**：`resolve_source()` 只做了 `src.split("?")[0]`，若直接传入带 `#duration=...&size=...` 的视频直链，`#` 片段会残留在文件名中。
- **修改方案**：

```python
clean_url = src.split("#", 1)[0]
name = clean_url.split("?", 1)[0].rstrip("/").split("/")[-1] or "audio.bin"
```
同时 `urllib.request.Request(clean_url, ...)` 使用剥离 `#` 后的 URL。

---

## 四、P2 细节优化与文档修正

1. **视频清晰度回退顺序**：`ucampus_audio_transcribe.py`（第 406 行）当指定 `--video-quality 1080p` 且 `1080p` 不存在时，当前先试 `480p` 再试 `720p`。建议改为按清晰度由高到低逐级回退：`1080p -> 720p -> 480p -> original`。
2. **已存在文件跳过逻辑**：`download()`（第 621–623 行）只判断 `dst.exists() and dst.stat().st_size > 0`。若先跑 `480p` 后改跑 `720p`，或旧文件下载残缺（且被中断前已有非零内容），会错误跳过。可对比 `declared_variant_bytes`（若已通过 `HEAD` 拿到）或在需要覆盖时提供 `--overwrite` 开关。
3. **CLI 数值参数校验**：`parse_args()` / `main()` 中对 `--workers`、`--timeout`、`--retries`、`--transcribe-timeout` 增加 `>= 1` 检查（防止 `--retries 0` 直接跳过下载且返回空错误信息）。
4. **提前退出时的日志留存**：`main()` 仅在最后第 1154 行写 `run.log`，若中途调用 `die()` 退出则无日志落盘，建议通过 `try ... finally` 尽量保存 `run.log`。
5. **文档与辅助脚本对齐**：
   - `README.md` 第 158 行：仓库内不存在 `whisper\test_sample.wav`，且示例用了系统 `python` 而非 `whisper\venv\Scripts\python.exe`，建议改为提醒用户使用自备样例音频及虚拟环境 Python。
   - `README.md` 与 `whisper/README.md` 第 1–10 行：如非平台强要求，可移除顶部的 `AIGC:` YAML frontmatter 与文末 AI 提示语。
   - `whisper/转写.bat` 第 5、25 行：提示里的 `transcribe.bat` 建议统一为 `转写.bat`。
   - `docs/technical-manual.md` 第 24 行：说明“无音频流在音轨探测阶段即被主脚本标 `no_audio_track` 并跳过，不会进入转写后端”，与 `README.md` 保持一致。

---

## 五、修改完成后的验证清单

按上述方案改完后，建议在项目根目录依次执行以下命令回归验证：

```powershell
# 1. 验证依赖文件语法合法（不再报错 Invalid requirement）
python -m pip install --dry-run --no-index -r requirements.txt

# 2. 验证主脚本与后端语法编译
python -m py_compile ucampus_audio_transcribe.py whisper\transcribe.py

# 3. 验证 --dry-run 不发任何网络请求（应秒级返回，不再等待页面抓取超时）
python ucampus_audio_transcribe.py --manifest examples\manifest.example.json --dry-run

# 4. 验证帮助信息
python ucampus_audio_transcribe.py --help
python whisper\transcribe.py --help
```
