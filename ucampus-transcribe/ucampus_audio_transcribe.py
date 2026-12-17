#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ucampus_audio_transcribe.py  (v1.1.1)
=====================================
U 校园（Unipus）任务媒体：批量下载音频/视频 -> 调用本机 Whisper 转写 -> 输出可读文稿。

v1.1.1 新增（Whisper 环境自动探测修复）
--------------------------------------
1. 探测优先级重排：--whisper-home / WHISPER_HOME 优先，其次脚本同级与上级 whisper/、家目录 tools/whisper、
   遍历 A–Z 盘符探测 <盘符>:/<当前用户名>/tools/whisper，最后兜底 D:/tools/whisper、C:/tools/whisper。
2. 覆盖"用户目录与工具目录分处不同盘"的布局（本机即 D:/<用户名>/tools/whisper），不设环境变量也能命中。
3. 全部失配时逐个列出实际尝试过的候选路径，并提示 --whisper-home / WHISPER_HOME。
4. 命中后打印最终环境目录与判定来源（来自 WHISPER_HOME / 来自 --whisper-home / 自动探测）。

v1.1.0 新增（视频类任务适配）
----------------------------
1. --page 输入模式：给任务页 URL，抓 HTML 自动提取 resource/audio/*.mp3 与 resource/video/*.mp4
   （含 <video src> / <source src> / preload 元数据 / poster 引用）。
2. 媒体 URL 过滤：剔除封面截帧（vframe / ?image / .jpg/.png/.webp），拒绝 .m3u8 / .ts / .m4s，
   命中时给出中文"不支持的媒体形态"说明，不再静默当 mp3 下载。
3. 视频降档：同一 sha1 多清晰度时默认取 480P 省流量，--video-quality 可控；变体是否存在用 HEAD 探测，404 视为不存在。
4. 音轨校验：转写前用 PyAV（av 模块）探测媒体流，输出有无音频流 / 采样率 / 时长；无音频流标记 no_audio_track 并跳过转写。
5. 完整性校验：核对 Content-Length 与实际字节数；mp4 URL 的 #size= 片段是母版大小，**不参与校验**。
6. mp4 直接交 transcribe.py 转写（实测可行），**本机无需安装系统 ffmpeg**。

设计原则
--------
1. 本脚本不登录、不写死任何账号/密码/学号。U 校园的媒体 CDN（ucontent.cdn.unipus.cn）无需登录态即可取流
   （实测 Access-Control-Allow-Origin: *，无 Cookie 依赖）；若某资源需要鉴权，通过环境变量注入 Cookie（不落盘、不进代码）。
2. 转写交给本机已安装的 Whisper 环境（默认调用 WHISPER_HOME/transcribe.py），不重复造轮子。
3. 输入用 manifest（JSON）描述任务与媒体，输出结构化索引，便于下游 AI 按任务号取文稿作答。

凭据与配置：全部来自环境变量。
   UCAMPUS_COOKIE       可选。形如 "sessionid=xxx; csrftoken=yyy"，仅当媒体/页面需要鉴权时使用。
   UCAMPUS_COOKIE_FILE  可选。存放上述 Cookie 串的文件路径（优先级低于 UCAMPUS_COOKIE）。
   WHISPER_HOME         本机 Whisper 目录（内含 transcribe.py 与 models/）。未设置时按以下优先级自动探测：
                        ①--whisper-home / WHISPER_HOME；②脚本同级/whisper、脚本上级/whisper；
                        ③家目录 tools/whisper；④遍历 A–Z 盘符探测 "<盘符>:/<当前用户名>/tools/whisper"
                        （覆盖家目录与工具目录分处不同盘的情况，如 D:/<用户名>/tools/whisper）；
                        ⑤兜底常见位置 D:/tools/whisper、C:/tools/whisper。均未命中则报错并逐个列出已尝试的路径。
                        本机实际安装路径为 D:/<用户名>/tools/whisper（内含 transcribe.py 与 venv），可被第 ④ 步自动探测到；
                        若报找不到，用 --whisper-home 指定即可。
   WHISPER_PYTHON       该 Whisper 环境的 python 可执行文件；缺省时按 <WHISPER_HOME>/venv/Scripts/python.exe 猜测。
   WHISPER_MODEL        模型名，默认 small。
   WHISPER_DEVICE       推理设备 cuda/cpu，默认 cuda（不可用时 transcribe.py 内部回退 cpu）。
   WHISPER_LANGUAGE     转写语种，默认 en。

用法示例
--------
# 1) 单条音频直接转写
python ucampus_audio_transcribe.py --url "https://ucontent.cdn.unipus.cn/.../xxx_96k.mp3" --out .\\out

# 2) 批量（推荐）：manifest 里写清任务号、任务页 URL、媒体 URL
python ucampus_audio_transcribe.py --manifest tasks.json --out .\\out --prompt "Matthew, Wang Yiwei, Raz"

# 3) 视频任务一行搞定：给任务页 URL，自动提取 mp4、降档 480P、抽音轨转写
python ucampus_audio_transcribe.py --page "https://ucontent.unipus.cn/_explorationpc_default/pc.html?...#/course-v2:.../72755efdb052ccd" --video-quality 480p --out .\\out_video

# 4) 直接给视频直链（无需 ffmpeg，脚本用 venv 里的 PyAV 探测音轨后交 Whisper）
python ucampus_audio_transcribe.py --url "https://ucontent.cdn.unipus.cn/edx/.../resource/video/<sha1>_720P.mp4" --out .\\out

# 5) 只有 URL 列表（每行一个 URL，或 "任务号<TAB>URL"）
python ucampus_audio_transcribe.py --urls urls.txt --out .\\out

# 6) 只看计划不执行
python ucampus_audio_transcribe.py --manifest tasks.json --out .\\out --dry-run

manifest 格式
-------------
{
  "course": "<课程名，仅用于汇总稿标题>",
  "tasks": [
    {
      "id": "U2_VC_EX1",                        // 必填，任务短号，用于文件命名
      "unit": "Unit 2",
      "section": "Taking in > Viewing China > While you view",
      "name": "Exercise 1",
      "page_url": "https://ucontent.unipus.cn/_explorationpc_default/pc.html?...",
      "node_id": "72755efdb052ccd",
      "audios": [                                // 也可写成 "audio_url": "..." 单个字符串
        {"url": "https://ucontent.cdn.unipus.cn/.../main_96k.mp3", "role": "main"}
      ]
    }
  ]
}
注：任务若有 page_url 但未给 audios/audio_url，脚本会自动抓该页提取媒体（等同 --page）。

输出
----
<out>/
  audio/<任务号>[/<role>].mp3|.mp4     下载的原始媒体（视频为降档后的 mp4）
  text/<任务号>[/<role>].txt           带时间戳转写（transcribe.py 产出）
  text/<任务号>[/<role>].pure.txt      纯文本（作答主要看这个）
  text/<任务号>[/<role>].srt           字幕
  index.json                           机器可读索引（含 media_type / video_quality / audio_stream）
  transcripts.md                       人机共用汇总稿（每个任务一节）
  run.log                              运行日志

退出码：0 全部成功；1 存在失败项；2 参数/环境错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

__version__ = "1.1.1"

# ----------------------------------------------------------------------------
# 常量
# ----------------------------------------------------------------------------
DEFAULT_ALLOWED_SUFFIXES = ("unipus.cn", "unipus.com")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
REFERER = "https://ucontent.unipus.cn/"
CDN_ORIGIN = "https://ucontent.cdn.unipus.cn"

AUDIO_EXT_HINTS = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg"}
VIDEO_EXT_HINTS = {".mp4", ".mkv", ".mov", ".webm"}
COVER_EXT_HINTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".svg", ".ico"}
UNSUPPORTED_HINTS = {
    ".m3u8": "HLS 播放列表（m3u8）",
    ".ts": "MPEG-TS 分片（ts）",
    ".m4s": "DASH/fMP4 分片（m4s）",
}

QUALITY_LADDER = ("1080p", "720p", "480p", "original")
DEFAULT_VIDEO_QUALITY = "480p"

VIDEO_VARIANT_RE = re.compile(
    r"^(?P<prefix>.*/resource/video/)"
    r"(?P<sha>[0-9a-fA-F]{16,64})"
    r"(?:_(?P<q>2160P|1440P|1080P|720P|480P|360P|240P))?"
    r"\.(?P<ext>mp4|mkv|mov|webm)$",
    re.I,
)
URL_IN_HTML_RE = re.compile(r"""(?:https?:)?//[^"'\\\s<>()]+|/edx/[^"'\\\s<>()]+""")
LOG_LINES: List[str] = []


# ----------------------------------------------------------------------------
# 基础设施
# ----------------------------------------------------------------------------
def log(msg: str = "") -> None:
    """同时打印与缓存日志。"""
    print(msg, flush=True)
    LOG_LINES.append(msg)


def die(msg: str, code: int = 2) -> "None":
    log("[错误] " + msg)
    sys.exit(code)


def safe_name(raw: str, fallback: str = "audio") -> str:
    """把任意字符串变成安全的文件名片段。"""
    name = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", str(raw or "")).strip(" ._")
    return name[:80] or fallback


def host_allowed(url: str, suffixes: Iterable[str], allow_any: bool) -> bool:
    if allow_any:
        return True
    m = re.match(r"https?://([^/?#]+)", url, re.I)
    if not m:
        return False
    host = m.group(1).split(":")[0].lower()
    return any(host == s or host.endswith("." + s) for s in suffixes)


def split_url(url: str) -> Tuple[str, str, str, str]:
    """拆成 (无片段完整URL, 路径, query, 片段)。

    片段（#duration=..&size=..）不参与请求，**也不参与长度校验**——
    实测 mp4 的 #size= 是母版大小，与实际清晰度文件字节数不一致。
    """
    base, _, frag = str(url or "").partition("#")
    path, sep, query = base.partition("?")
    return base, path, (query if sep else ""), frag


def classify_url(url: str) -> Dict[str, str]:
    """判定 URL 的媒体形态。返回 kind: audio / video / cover / unsupported / unknown。"""
    base, path, query, _frag = split_url(url)
    ext = os.path.splitext(path)[1].lower()
    low_all = base.lower()
    if ext in UNSUPPORTED_HINTS:
        return {
            "kind": "unsupported",
            "ext": ext,
            "reason": "不支持的媒体形态：" + UNSUPPORTED_HINTS[ext]
                      + "，本脚本只处理完整单文件（mp3/mp4），不做 HLS/DASH 分片拉流与合并",
        }
    if ext in COVER_EXT_HINTS:
        return {"kind": "cover", "ext": ext, "reason": "封面/截帧图片，非媒体文件"}
    if "vframe" in low_all or "image" in query.lower():
        return {"kind": "cover", "ext": ext, "reason": "COS 截帧/封面（vframe 或 image 参数），非媒体文件"}
    if ext in VIDEO_EXT_HINTS:
        return {"kind": "video", "ext": ext, "reason": ""}
    if ext in AUDIO_EXT_HINTS:
        return {"kind": "audio", "ext": ext, "reason": ""}
    return {"kind": "unknown", "ext": ext, "reason": "无法识别的媒体扩展名"}


def guess_ext(url: str) -> str:
    """兼容旧行为：按 URL 猜一个下载后缀（仅用于命名，实际以 classify_url 为准）。"""
    _base, path, _q, _f = split_url(url)
    ext = os.path.splitext(path)[1].lower()
    if ext in AUDIO_EXT_HINTS or ext in VIDEO_EXT_HINTS:
        return ext
    return ".mp3"


def media_type_label(kind: str, ext: str, quality: str = "") -> str:
    """index.json / transcripts.md 里的 media_type 字段值。"""
    if kind == "video":
        return "mp4_audio_track" if quality else "video"
    if kind == "audio":
        return "mp3" if ext == ".mp3" else (ext.lstrip(".") or "audio")
    return ""


# ----------------------------------------------------------------------------
# 输入解析
# ----------------------------------------------------------------------------
def _normalize_audios(task: Dict[str, Any]) -> List[Dict[str, str]]:
    """把任务里的媒体字段统一成 [{'role','url'}] 列表。"""
    items: List[Dict[str, str]] = []
    raws = task.get("audios")
    if raws is None and task.get("audio_url"):
        raws = [task.get("audio_url")]
    if isinstance(raws, str):
        raws = [raws]
    for i, item in enumerate(raws or []):
        if isinstance(item, str):
            items.append({"role": "", "url": item.strip()})
        elif isinstance(item, dict) and item.get("url"):
            items.append({"role": str(item.get("role") or ""), "url": str(item["url"]).strip()})
    return [x for x in items if x["url"]]


def load_manifest(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        die(f"manifest 解析失败：{path} -> {type(exc).__name__}: {exc}")
    if isinstance(data, list):
        data = {"tasks": data}
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        die("manifest 中缺少非空的 tasks 数组")
    for idx, t in enumerate(tasks):
        if not isinstance(t, dict):
            die(f"tasks[{idx}] 不是对象")
        if not t.get("id"):
            t["id"] = f"task{idx + 1:02d}"
        name_parts = [t.get("unit"), t.get("section"), t.get("name")]
        t["label"] = " / ".join(str(p) for p in name_parts if p) or str(t["id"])
        t["_audios"] = _normalize_audios(t)
    return data


def load_urls(path: Path) -> Dict[str, Any]:
    tasks: List[Dict[str, Any]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        label, url = "", line
        if "\t" in line:
            label, url = line.split("\t", 1)
        elif " " in line and not line.lower().startswith(("http://", "https://")):
            label, url = line.split(None, 1)
        url = url.strip()
        if not url.lower().startswith(("http://", "https://")):
            log(f"[跳过] 第 {lineno} 行不是 URL：{line[:80]}")
            continue
        task_id = safe_name(label, f"url{lineno:02d}")
        tasks.append({"id": task_id, "label": label or task_id,
                      "_audios": [{"role": "", "url": url}]})
    if not tasks:
        die(f"--urls 文件中没有可用 URL：{path}")
    return {"tasks": tasks}


# ----------------------------------------------------------------------------
# 页面抓取（v1.1.0）
# ----------------------------------------------------------------------------
def http_get_text(url: str, headers: Dict[str, str], timeout: int) -> Tuple[str, str]:
    """GET 一个页面，返回 (正文, 最终URL)。请求前剥离 # 片段（hash 路由不能发给服务器）。"""
    base, _path, _query, _frag = split_url(url)
    req = urllib.request.Request(base, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, "replace"), resp.geturl()


def absolutize(u: str) -> str:
    u = u.strip().rstrip("\\")
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("/"):
        return CDN_ORIGIN + u
    return u


def extract_page_media(page_url: str, headers: Dict[str, str], timeout: int) -> Dict[str, Any]:
    """抓任务页 HTML，提取可用媒体候选；同时回报被剔除的封面与不支持的形态。"""
    info: Dict[str, Any] = {"page_url": page_url, "final_url": "", "media": [],
                            "covers": 0, "unsupported": [], "unknown": 0, "error": ""}
    try:
        html, final_url = http_get_text(page_url, headers, timeout)
        info["final_url"] = final_url
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"页面抓取失败：{type(exc).__name__}: {exc}"
        return info

    seen = set()
    for raw in URL_IN_HTML_RE.findall(html):
        url = absolutize(raw)
        if not url.lower().startswith("http"):
            continue
        if url in seen:
            continue
        seen.add(url)
        cls = classify_url(url)
        kind = cls["kind"]
        if kind == "cover":
            info["covers"] += 1
            continue
        if kind == "unsupported":
            info["unsupported"].append({"url": url, "reason": cls["reason"]})
            continue
        if kind == "unknown":
            info["unknown"] += 1
            continue
        info["media"].append({"url": url, "kind": kind, "ext": cls["ext"]})

    # 同 sha1 的视频只留一条（HTML 里常有 mp4 + mkv 兜底与多个 source）
    dedup: Dict[str, Dict[str, str]] = {}
    for m in info["media"]:
        if m["kind"] == "video":
            vm = VIDEO_VARIANT_RE.match(split_url(m["url"])[1])
            key = "v:" + (vm.group("sha").lower() if vm else m["url"])
        else:
            key = "a:" + split_url(m["url"])[0].lower()
        dedup.setdefault(key, m)
    info["media"] = list(dedup.values())
    return info


# ----------------------------------------------------------------------------
# 视频清晰度探测与降档（v1.1.0）
# ----------------------------------------------------------------------------
def head_probe(url: str, headers: Dict[str, str], timeout: int) -> Dict[str, Any]:
    """HEAD 探测；404 视为不存在。返回 status / length / type / ok。"""
    req = urllib.request.Request(split_url(url)[0], headers=headers, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            declared = resp.headers.get("Content-Length") or "0"
            return {"ok": True, "status": getattr(resp, "status", 200),
                    "length": int(declared) if str(declared).isdigit() else 0,
                    "type": resp.headers.get("Content-Type") or "", "error": ""}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "length": 0, "type": "",
                "error": f"HTTP {exc.code}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": 0, "length": 0, "type": "",
                "error": f"{type(exc).__name__}: {exc}"}


def build_variant_url(prefix: str, sha: str, quality: str, ext: str) -> str:
    q = "" if quality == "original" else "_" + quality.upper()
    if prefix.startswith("/"):
        return f"{CDN_ORIGIN}{prefix}{sha}{q}.{ext}"
    return f"{prefix}{sha}{q}.{ext}"


def resolve_video(url: str, want_quality: str, headers: Dict[str, str], timeout: int) -> Dict[str, Any]:
    """把任意清晰度视频 URL 归一为指定清晰度的直链（404 视为不存在，逐级回退）。"""
    base, path, _q, _f = split_url(url)
    m = VIDEO_VARIANT_RE.match(path)
    if not m:
        return {"url": base, "quality": "", "length": 0, "note": "非标准视频路径，按原样使用"}

    prefix, sha = m.group("prefix"), m.group("sha")
    cur_q, ext = (m.group("q") or "").lower(), m.group("ext")
    order: List[str] = []
    if want_quality == "original":
        order = ["original"]
    else:
        # 按清晰度由高到低逐级回退：如请求 1080p -> 1080p -> 720p -> 480p -> original
        start = QUALITY_LADDER.index(want_quality) if want_quality in QUALITY_LADDER else 0
        for q in QUALITY_LADDER[start:]:
            if q not in order:
                order.append(q)
    tried: List[str] = []
    for q in order:
        cand = build_variant_url(prefix, sha, q, ext)
        pr = head_probe(cand, headers, timeout)
        tried.append(f"{q}:{pr['status'] or pr['error']}")
        if pr["ok"] and pr["length"] > 0:
            note = "" if q == want_quality else f"请求 {want_quality} 不存在，已回退到 {q}"
            return {"url": cand, "quality": q, "length": pr["length"],
                    "note": note, "tried": tried, "content_type": pr["type"]}
    return {"url": base, "quality": cur_q or "unknown", "length": 0,
            "note": "所有清晰度 HEAD 均失败，按原 URL 尝试下载", "tried": tried}


# ----------------------------------------------------------------------------
# 音轨探测（PyAV，v1.1.0）
# ----------------------------------------------------------------------------
PROBE_CODE = r'''
import json, sys
path = sys.argv[1]
out = {"ok": False, "has_audio": False, "has_video": False, "error": ""}
try:
    import av
except Exception as exc:
    out["error"] = "本环境缺少 av 模块（PyAV）：%s" % exc
    print(json.dumps(out, ensure_ascii=False)); sys.exit(0)
try:
    with av.open(path) as c:
        auds = [s for s in c.streams if s.type == "audio"]
        vids = [s for s in c.streams if s.type == "video"]
        out["ok"] = True
        out["format"] = (c.format.name if c.format else "") or ""
        try:
            out["duration"] = round(float(c.duration) / 1000000.0, 3) if c.duration else 0.0
        except Exception:
            out["duration"] = 0.0
        out["has_audio"] = bool(auds)
        out["has_video"] = bool(vids)
        out["audio_stream_count"] = len(auds)
        if auds:
            a = auds[0]
            out["audio_codec"] = getattr(a.codec_context, "name", "") or ""
            try:
                out["sample_rate"] = int(a.codec_context.sample_rate or getattr(a, "rate", 0) or 0)
            except Exception:
                out["sample_rate"] = 0
            try:
                out["channels"] = int(a.codec_context.channels or 0)
            except Exception:
                out["channels"] = 0
        if vids:
            v = vids[0]
            out["video_codec"] = getattr(v.codec_context, "name", "") or ""
            out["width"] = int(getattr(v.codec_context, "width", 0) or 0)
            out["height"] = int(getattr(v.codec_context, "height", 0) or 0)
except Exception as exc:
    out["error"] = "%s: %s" % (type(exc).__name__, exc)
print(json.dumps(out, ensure_ascii=False))
'''


def whisper_current_user() -> str:
    """取当前登录用户名（用于拼 <盘符>:/<用户名>/tools/whisper），取不到返回空串。"""
    for key in ("USERNAME", "USER", "LOGNAME"):
        val = os.environ.get(key, "")
        if val:
            return val.strip()
    try:
        return Path.home().name
    except (OSError, RuntimeError):
        return ""


def whisper_home_candidates(args: argparse.Namespace) -> List[Tuple[Path, str]]:
    """按优先级生成 (候选目录, 判定来源) 清单，探测与报错展示共用同一份清单。"""
    cands: List[Tuple[Path, str]] = []
    explicit = getattr(args, "whisper_home", "") or ""
    if explicit:
        cands.append((Path(explicit), "--whisper-home"))
    env_home = os.environ.get("WHISPER_HOME", "")
    if env_home:
        cands.append((Path(env_home), "环境变量 WHISPER_HOME"))

    try:
        here = Path(__file__).resolve().parent
    except (OSError, RuntimeError):
        here = Path.cwd()
    cands.append((here / "whisper", "脚本同级 whisper/"))
    cands.append((here.parent / "whisper", "脚本上级 whisper/"))

    cands.append((Path(os.path.expanduser("~/tools/whisper")), "家目录 tools/whisper"))

    user = whisper_current_user()
    if user:
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            root = Path(f"{letter}:/")
            try:
                if not root.is_dir():
                    continue
            except OSError:
                continue
            cands.append((root / user / "tools" / "whisper",
                          f"{letter} 盘 <用户名>/tools/whisper"))

    cands.append((Path("D:/tools/whisper"), "常见位置 D:/tools/whisper"))
    cands.append((Path("C:/tools/whisper"), "常见位置 C:/tools/whisper"))

    seen = set()
    uniq: List[Tuple[Path, str]] = []
    for path, source in cands:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        uniq.append((path, source))
    return uniq


def is_whisper_home(path: Path) -> bool:
    try:
        return path.is_dir() and (path / "transcribe.py").is_file()
    except OSError:
        return False


def find_whisper_home_ex(args: argparse.Namespace) -> Tuple[str, str]:
    """返回 (Whisper 目录, 判定来源)；未命中返回 ("", "")。"""
    for path, source in whisper_home_candidates(args):
        if is_whisper_home(path):
            return str(path), source
    return "", ""


def find_whisper_home(args: argparse.Namespace) -> str:
    return find_whisper_home_ex(args)[0]


def probe_python_candidates(args: argparse.Namespace, env_info: Dict[str, str]) -> List[str]:
    cands: List[str] = []
    explicit = getattr(args, "probe_python", "") or os.environ.get("UCT_PROBE_PYTHON", "")
    if explicit:
        cands.append(explicit)
    if env_info.get("python"):
        cands.append(env_info["python"])
    home = env_info.get("home") or find_whisper_home(args)
    if home:
        for rel in (("venv", "Scripts", "python.exe"), ("venv", "bin", "python"), ("python.exe",)):
            p = Path(home).joinpath(*rel)
            try:
                if p.is_file():
                    cands.append(str(p))
            except OSError:
                continue
    cands.append(sys.executable)
    seen, out = set(), []
    for c in cands:
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def probe_media_streams(path: Path, pythons: List[str], timeout: int = 180) -> Dict[str, Any]:
    """用 PyAV 探测媒体流：有无音频流 / 采样率 / 时长。失败时返回 ok=False 与中文原因。"""
    last: Dict[str, Any] = {"ok": False, "has_audio": False, "has_video": False,
                            "error": "没有可用的 python 解释器用于 PyAV 探测"}
    for py in pythons:
        try:
            if not Path(py).is_file():
                continue
        except OSError:
            continue
        try:
            proc = subprocess.run(
                [py, "-c", PROBE_CODE, str(path)], capture_output=True, timeout=timeout,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
            )
        except Exception as exc:  # noqa: BLE001
            last = {"ok": False, "has_audio": False, "has_video": False,
                    "error": f"PyAV 探测进程异常：{type(exc).__name__}: {exc}"}
            continue
        text = (proc.stdout or b"").decode("utf-8", "replace").strip()
        if not text:
            err = (proc.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-3:]
            last = {"ok": False, "has_audio": False, "has_video": False,
                    "error": "PyAV 探测无输出：" + " | ".join(err)}
            continue
        try:
            out = json.loads(text.splitlines()[-1])
        except Exception:  # noqa: BLE001
            last = {"ok": False, "has_audio": False, "has_video": False,
                    "error": "PyAV 探测输出无法解析"}
            continue
        out["probe_python"] = py
        if out.get("ok"):
            return out
        last = out
    return last


# ----------------------------------------------------------------------------
# 下载（含完整性校验，v1.1.0 强化）
# ----------------------------------------------------------------------------
def build_headers(cookie: str) -> Dict[str, str]:
    headers = {"User-Agent": USER_AGENT, "Referer": REFERER, "Accept": "*/*"}
    if cookie:
        headers["Cookie"] = cookie
    return headers


BAD_CONTENT_TYPES = ("text/html", "application/json", "text/plain", "application/xml")
MEDIA_MAGIC_PREFIXES = (b"<!doctype", b"<html", b"<head", b"<?xml")


def download(url: str, dst: Path, headers: Dict[str, str], timeout: int, retries: int,
             expected_bytes: int = 0, overwrite: bool = False) -> Dict[str, Any]:
    """下载单个 URL 到 dst；支持已存在跳过、失败重试、Content-Length 校验、错误页拦截。

    expected_bytes：视频降档阶段 HEAD 探测到的目标变体字节数；与本地已有文件不一致时判定
    为旧清晰度或残缺文件，自动重下。overwrite=True 时无条件重下。
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 0 and not overwrite:
        local = dst.stat().st_size
        if not expected_bytes or local == expected_bytes:
            return {"ok": True, "path": str(dst), "bytes": local,
                    "skipped": True, "declared": 0, "verified": False}
        log(f"  [重下] {dst.name} 已有 {local} 字节与目标变体 {expected_bytes} 字节不符")

    req_url = split_url(url)[0]  # 剥离 #duration/size 片段：片段是母版元数据，不参与请求与校验
    last_err = ""
    for attempt in range(1, retries + 1):
        tmp = dst.with_suffix(dst.suffix + ".part")
        try:
            req = urllib.request.Request(req_url, headers=headers)
            declared = 0
            with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as fh:
                ctype = (resp.headers.get("Content-Type") or "").lower()
                if any(x in ctype for x in BAD_CONTENT_TYPES):
                    raise IOError(f"响应类型异常（疑似错误页）：Content-Type={ctype}")
                raw_len = resp.headers.get("Content-Length") or ""
                if str(raw_len).isdigit():
                    declared = int(raw_len)
                total = 0
                first_chunk = True
                while True:
                    chunk = resp.read(1024 * 128)
                    if not chunk:
                        break
                    if first_chunk:
                        first_chunk = False
                        head = chunk.lstrip()[:64].lower()
                        if head.startswith(MEDIA_MAGIC_PREFIXES):
                            raise IOError("响应内容为 HTML/XML 页面，非媒体文件"
                                          "（可能 URL 过期或需鉴权）")
                    fh.write(chunk)
                    total += len(chunk)
            if total <= 0:
                raise IOError("响应内容为空")
            if declared and total != declared:
                raise IOError(f"完整性校验失败：Content-Length={declared}，实收 {total} 字节")
            tmp.replace(dst)
            return {"ok": True, "path": str(dst), "bytes": total, "skipped": False,
                    "declared": declared, "verified": bool(declared and total == declared)}
        except Exception as exc:  # noqa: BLE001
            last_err = f"{type(exc).__name__}: {exc}"
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
            if attempt < retries:
                time.sleep(min(2 ** attempt, 8))
    return {"ok": False, "path": "", "bytes": 0, "skipped": False,
            "declared": 0, "verified": False, "error": last_err}


# ----------------------------------------------------------------------------
# Whisper 调用
# ----------------------------------------------------------------------------
def resolve_whisper(args: argparse.Namespace) -> Dict[str, str]:
    home, home_source = find_whisper_home_ex(args)
    if not home or not Path(home).is_dir():
        log("[错误] 找不到本机 Whisper 环境（命中条件：目录内存在 transcribe.py）。")
        log("       已实际尝试以下候选路径：")
        for idx, (path, source) in enumerate(whisper_home_candidates(args), 1):
            mark = "（不存在）" if not is_whisper_home(path) else "（存在）"
            log(f"         {idx:>2}. {path}  [{source}]{mark}")
        log("       处理办法：用 --whisper-home 指定 Whisper 目录，或设置环境变量 WHISPER_HOME 指向该目录"
            "（目录内需有 transcribe.py，其 python 解释器默认取 <目录>/venv/Scripts/python.exe）。")
        die("请按上述办法用 --whisper-home 或 WHISPER_HOME 指定可用目录后重试。")
    script = Path(home) / "transcribe.py"
    if not script.is_file():
        die(f"WHISPER_HOME 下缺少 transcribe.py：{script}")
    py = args.whisper_python or os.environ.get("WHISPER_PYTHON", "")
    if not py:
        for cand in (Path(home) / "venv" / "Scripts" / "python.exe",
                     Path(home) / "venv" / "bin" / "python"):
            if cand.is_file():
                py = str(cand)
                break
    if not py or not Path(py).is_file():
        die("找不到 Whisper 的 python 解释器，请设置环境变量 WHISPER_PYTHON")
    return {
        "home": str(home),
        "home_source": home_source,
        "script": str(script),
        "python": str(py),
        "model": args.model or os.environ.get("WHISPER_MODEL", "small"),
        "device": args.device or os.environ.get("WHISPER_DEVICE", "cuda"),
        "language": args.language or os.environ.get("WHISPER_LANGUAGE", "en"),
    }


def run_whisper(audio: Path, outdir: Path, prompt: Optional[str], vad: bool,
                env_info: Dict[str, str], timeout: int) -> Dict[str, Any]:
    """调用 transcribe.py 转写，返回产出文件路径。

    mp4 也走这条路径：transcribe.py 基于 faster-whisper/PyAV 解码，直接吃 mp4 容器，
    **不需要系统 ffmpeg**（实测 480P mp4 转写正常）。
    """
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        env_info["python"], env_info["script"], str(audio),
        "--model", env_info["model"],
        "--device", env_info["device"],
        "--language", env_info["language"],
        "--out", str(outdir),
    ]
    if prompt:
        cmd += ["--prompt", prompt]
    if vad:
        cmd.append("--vad")

    stem = audio.stem
    produced = {
        "txt": str(outdir / (stem + ".txt")),
        "pure": str(outdir / (stem + ".pure.txt")),
        "srt": str(outdir / (stem + ".srt")),
    }
    # 清掉上次运行遗留的同名产物：否则 transcribe.py 失败时会被旧 .txt 误判为成功
    for old in produced.values():
        try:
            if Path(old).is_file():
                Path(old).unlink()
        except OSError as exc:
            log(f"  [警告] 无法清理旧产物 {old}：{exc}")
    started_at = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    except subprocess.TimeoutExpired:
        return {"ok": False, "files": produced, "error": f"转写超时（>{timeout}s）"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "files": produced, "error": f"{type(exc).__name__}: {exc}"}

    stderr = proc.stderr.decode("utf-8", "replace") if proc.stderr else ""
    if proc.returncode != 0:
        tail = (stderr or "").strip().splitlines()[-5:]
        return {"ok": False, "files": produced,
                "error": "transcribe.py 退出码 " + f"{proc.returncode}: " + " | ".join(tail)}
    txt_path = Path(produced["txt"])
    if not txt_path.is_file():
        return {"ok": False, "files": produced, "error": "未生成 txt，转写可能失败"}
    try:
        if txt_path.stat().st_mtime < started_at - 2:
            return {"ok": False, "files": produced,
                    "error": "产物早于本次转写开始时间，疑似旧文件，转写未成功"}
    except OSError as exc:
        return {"ok": False, "files": produced, "error": f"产物时间戳读取失败：{exc}"}
    return {"ok": True, "files": produced, "error": ""}


_INLINE_MODEL_CACHE: Dict[Tuple[str, str, str], Any] = {}


def _fmt_ts(sec: float) -> str:
    """时间戳格式化，与 whisper/transcribe.py 的 fmt_ts 完全一致（HH:MM:SS.ss）。"""
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def _fmt_srt(sec: float) -> str:
    """SRT 时间戳格式化，与 whisper/transcribe.py 的 fmt_srt 完全一致。"""
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def resolve_inline_env(args: argparse.Namespace) -> Dict[str, str]:
    """--backend inline 的环境解析。

    inline 后端不调用 transcribe.py，因此不强制要求 whisper 目录 / transcribe.py / venv 存在，
    只解析模型、设备、语种与模型缓存目录（能探测到 whisper 目录就用其 models/，否则走默认缓存）。
    """
    home, home_source = find_whisper_home_ex(args)
    if home and Path(home).is_dir():
        home = str(home)
    else:
        home, home_source = "", ""
    return {
        "home": home,
        "home_source": home_source,
        "script": "",
        "python": sys.executable,
        "model": args.model or os.environ.get("WHISPER_MODEL", "small"),
        "device": args.device or os.environ.get("WHISPER_DEVICE", "cuda"),
        "language": args.language or os.environ.get("WHISPER_LANGUAGE", "en"),
    }


def _load_inline_model(env_info: Dict[str, str]) -> Any:
    """加载并缓存 inline 模型：同一 (模型, 设备, 缓存目录) 只实例化一次。"""
    from faster_whisper import WhisperModel  # type: ignore

    device = (env_info.get("device") or "cuda").lower()
    model_dir = str(Path(env_info["home"]) / "models") if env_info.get("home") else ""
    key = (env_info["model"], device, model_dir)
    cached = _INLINE_MODEL_CACHE.get(key)
    if cached is not None:
        return cached

    download_root = model_dir or None
    if device == "cpu":
        # 显式指定 cpu 时直接用 int8，不再先拿 float16 撞一次异常
        model = WhisperModel(env_info["model"], device="cpu", compute_type="int8",
                             download_root=download_root)
        log("[inline] 模型加载完成：CPU (int8)")
    else:
        try:
            model = WhisperModel(env_info["model"], device=device, compute_type="float16",
                                 download_root=download_root)
            log(f"[inline] 模型加载完成：{device} (float16)")
        except Exception as exc:  # noqa: BLE001
            log(f"[inline] {device} 加载失败，回退 CPU (int8)：{type(exc).__name__}: {str(exc)[:160]}")
            model = WhisperModel(env_info["model"], device="cpu", compute_type="int8",
                                 download_root=download_root)
    _INLINE_MODEL_CACHE[key] = model
    return model


def inline_transcribe(audio: Path, outdir: Path, prompt: Optional[str], vad: bool,
                      env_info: Dict[str, str]) -> Dict[str, Any]:
    """不依赖 transcribe.py，直接调用 faster-whisper（需在本环境安装；mp4 解码靠 PyAV，无需系统 ffmpeg）。

    产物格式与 transcribe.py 后端保持一致：.txt 首行标注语种/概率/时长，时间戳为 HH:MM:SS.ss，
    并同时输出 .pure.txt 与 .srt。
    """
    outdir.mkdir(parents=True, exist_ok=True)
    try:
        model = _load_inline_model(env_info)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "files": {}, "error": f"本环境无法加载 faster-whisper 模型：{exc}"}

    base = audio.stem
    txt = outdir / (base + ".txt")
    pure_p = outdir / (base + ".pure.txt")
    srt_p = outdir / (base + ".srt")
    lang = None if env_info["language"] == "auto" else env_info["language"]
    try:
        segments, info = model.transcribe(
            str(audio), language=lang, beam_size=5, vad_filter=vad,
            initial_prompt=prompt or None, condition_on_previous_text=False,
        )
        rows: List[Tuple[float, float, str]] = []
        for seg in segments:
            text = seg.text.strip()
            rows.append((seg.start, seg.end, text))
            log(f"  [{_fmt_ts(seg.start)} -> {_fmt_ts(seg.end)}] {text}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "files": {}, "error": f"转写失败：{type(exc).__name__}: {exc}"}

    info_lang = getattr(info, "language", "") or "-"
    info_prob = getattr(info, "language_probability", 0.0) or 0.0
    info_dur = getattr(info, "duration", 0.0) or 0.0

    with open(txt, "w", encoding="utf-8") as f:
        f.write(f"# 语言: {info_lang} (概率 {info_prob:.2f})  时长: {info_dur:.1f}s\n\n")
        for st, en, text in rows:
            f.write(f"[{_fmt_ts(st)} -> {_fmt_ts(en)}] {text}\n")
    pure_p.write_text("\n".join(t for _, _, t in rows), encoding="utf-8")
    with open(srt_p, "w", encoding="utf-8") as f:
        for i, (st, en, text) in enumerate(rows, 1):
            f.write(f"{i}\n{_fmt_srt(st)} --> {_fmt_srt(en)}\n{text}\n\n")
    return {"ok": True,
            "files": {"txt": str(txt), "pure": str(pure_p), "srt": str(srt_p)},
            "error": ""}


# ----------------------------------------------------------------------------
# 汇总
# ----------------------------------------------------------------------------
def write_reports(out_dir: Path, course: str, results: List[Dict[str, Any]]) -> None:
    index = {
        "course": course,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "script_version": __version__,
        "whisper": {k: v for k, v in (results[0].get("whisper_env") or {}).items()} if results else {},
        "task_count": len(results),
        "ok_count": sum(1 for r in results if r.get("status") == "ok"),
        "failed_count": sum(1 for r in results
                            if r.get("status") not in ("ok", "downloaded_only", "skipped")),
        "tasks": results,
    }
    (out_dir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    md: List[str] = ["# U 校园任务媒体转写汇总", ""]
    md.append(f"- 课程：{course or '（未指定）'}")
    md.append(f"- 生成时间：{index['generated_at']}")
    md.append(f"- 脚本版本：{__version__}")
    md.append(f"- 任务数：{index['task_count']}（成功 {index['ok_count']} / 失败 {index['failed_count']}）")
    md.append("")
    md.append("> 用途：本文件是听力原文（机器转写），供作答 AI 对齐题干空格与答案要点。")
    md.append("> 注意：转写存在同音词/专有名词误差，最终答案需结合题干与上下文复核。")
    md.append("> 视频任务（media_type=mp4_audio_track）的文本来自 MP4 内嵌音轨，转写质量与独立 mp3 一致。")
    md.append("")

    for r in results:
        md.append(f"## {r['id']} — {r.get('label', '')}")
        md.append("")
        if r.get("page_url"):
            md.append(f"- 任务页：{r['page_url']}")
        if r.get("node_id"):
            md.append(f"- 节点 ID：`{r['node_id']}`")
        md.append(f"- 状态：{r['status']}")
        if r.get("error"):
            md.append(f"- 错误：{r['error']}")
        for a in r.get("audios", []):
            role = ('（' + a['role'] + '）') if a.get("role") else ""
            md.append(f"- 媒体{role}：{a['url']}")
            meta = [f"media_type={a.get('media_type', '') or '-'}"]
            if a.get("video_quality"):
                meta.append(f"video_quality={a['video_quality']}")
            st = a.get("audio_stream") or {}
            if st.get("ok"):
                meta.append(
                    "audio_stream=" + ("有" if st.get("has_audio") else "无")
                    + f"（{st.get('audio_codec') or '-'} / {st.get('sample_rate', 0)} Hz"
                    + f" / {st.get('duration', 0)} s）")
            elif st.get("error"):
                meta.append(f"audio_stream=探测失败（{st['error'][:80]}）")
            if a.get("bytes"):
                meta.append(f"bytes={a['bytes']}"
                            + ("（长度校验通过）" if a.get("verified") else ""))
            md.append("  - " + "；".join(meta))
        md.append("")
        text = ""
        audios = r.get("audios", [])
        for a in audios:
            pure = a.get("pure")
            if pure and Path(pure).is_file():
                body = Path(pure).read_text(encoding="utf-8").strip()
                if body:
                    text += (f"\n<!-- {a['role'] or 'main'} -->\n" if len(audios) > 1 else "") + body + "\n"
        md.append(text.strip() or "（无转写文本）")
        md.append("")
    (out_dir / "transcripts.md").write_text("\n".join(md), encoding="utf-8")


# ----------------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------------
def positive_int(text: str) -> int:
    """argparse 类型：必须是 >= 1 的整数（防止 --retries 0 / --workers 0 静默跳过下载）。"""
    try:
        value = int(str(text).strip())
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f"需要整数，收到：{text!r}")
    if value < 1:
        raise argparse.ArgumentTypeError(f"必须 >= 1，收到：{value}")
    return value


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="U 校园任务媒体（mp3/mp4）批量下载 + 本机 Whisper 转写（凭据一律走环境变量）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    src = ap.add_argument_group("输入（可组合）")
    src.add_argument("--manifest", type=Path, help="manifest JSON 路径（推荐）")
    src.add_argument("--urls", type=Path, help="URL 列表文件，每行一个 URL 或 任务号<TAB>URL")
    src.add_argument("--url", action="append", default=[], help="单个音频/视频 URL，可重复")
    src.add_argument("--page", action="append", default=[],
                     help="任务页 URL（可重复）：抓 HTML 自动提取 resource/audio/*.mp3 与 resource/video/*.mp4")

    out = ap.add_argument_group("输出")
    out.add_argument("--out", type=Path, default=Path("ucampus_transcripts"), help="输出根目录")
    out.add_argument("--prompt", default="", help="Whisper 提示词，塞入人名/术语可提升准确率")
    out.add_argument("--vad", action="store_true", help="开启静音切分")

    vid = ap.add_argument_group("视频（v1.1.0）")
    vid.add_argument("--video-quality", choices=list(QUALITY_LADDER), default=DEFAULT_VIDEO_QUALITY,
                     help=f"视频清晰度，默认 {DEFAULT_VIDEO_QUALITY}（省流量）；original=无后缀母版；变体不存在时自动回退")
    vid.add_argument("--no-probe", action="store_true",
                     help="跳过 PyAV 音轨探测（默认探测：报告有无音频流/采样率/时长，无音轨不转写）")
    vid.add_argument("--probe-python", default="",
                     help="用于 PyAV 探测的 python（默认用 Whisper venv 的解释器；也可设环境变量 UCT_PROBE_PYTHON）")

    run = ap.add_argument_group("运行参数")
    run.add_argument("--workers", type=positive_int, default=4, help="并发下载线程数，默认 4")
    run.add_argument("--timeout", type=positive_int, default=120, help="单次下载超时秒数，默认 120")
    run.add_argument("--retries", type=positive_int, default=3, help="下载重试次数，默认 3（>=1）")
    run.add_argument("--transcribe-timeout", type=positive_int, default=3600, help="单条转写超时秒数")
    run.add_argument("--allow-any-host", action="store_true", help="允许非 unipus 域名的媒体 URL")
    run.add_argument("--overwrite", action="store_true",
                     help="已存在的本地媒体一律重下（默认：已存在且字节数与目标变体一致时跳过）")
    run.add_argument("--dry-run", action="store_true", help="只打印计划，不下载不转写")
    run.add_argument("--skip-transcribe", action="store_true", help="只下载不转写")
    run.add_argument("--backend", choices=["subprocess", "inline"], default="subprocess",
                     help="subprocess=调用 WHISPER_HOME/transcribe.py（默认）；inline=本环境直接调用 faster-whisper")

    wh = ap.add_argument_group("Whisper（也可用环境变量，此处优先级更高）")
    wh.add_argument("--whisper-home", default="", help="覆盖 WHISPER_HOME")
    wh.add_argument("--whisper-python", default="", help="覆盖 WHISPER_PYTHON")
    wh.add_argument("--model", default="", help="覆盖 WHISPER_MODEL，默认 small")
    wh.add_argument("--device", default="", help="覆盖 WHISPER_DEVICE，cuda/cpu")
    wh.add_argument("--language", default="", help="覆盖 WHISPER_LANGUAGE，默认 en")

    return ap.parse_args(argv)


def _run(args: argparse.Namespace) -> int:
    # 1) 收集任务
    course = ""
    tasks: List[Dict[str, Any]] = []
    if args.manifest:
        data = load_manifest(args.manifest)
        course = str(data.get("course") or "")
        tasks.extend(data["tasks"])
    if args.urls:
        tasks.extend(load_urls(args.urls)["tasks"])
    for i, u in enumerate(args.url, 1):
        tasks.append({"id": f"url{i:02d}", "label": u, "_audios": [{"role": "", "url": u}]})
    for i, p in enumerate(args.page, 1):
        tasks.append({"id": f"page{i:02d}", "label": p, "page_url": p, "_audios": []})
    if not tasks:
        die("没有输入：请用 --manifest / --urls / --url / --page 指定来源")

    # 1.1) 任务 ID 去重：manifest 重复 id、--urls 同名标签或 safe_name 撞名都会导致
    #      results_map 互相覆盖 / 并发写同一个 .part 文件，这里统一追加 _2、_3 消歧。
    used_task_keys: set = set()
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

    # 2) 凭据（页面抓取与受保护 CDN 都可能需要）
    cookie = os.environ.get("UCAMPUS_COOKIE", "").strip()
    if not cookie:
        cookie_file = os.environ.get("UCAMPUS_COOKIE_FILE", "").strip()
        if cookie_file and Path(cookie_file).is_file():
            cookie = Path(cookie_file).read_text(encoding="utf-8-sig").strip()
    if cookie:
        log("[Cookie] 已从环境变量载入（内容不回显）")
    headers = build_headers(cookie)

    # 3) 页面抓取补音源（--page 或 manifest 里只有 page_url 的任务）
    if args.dry_run:
        for t in tasks:
            if t.get("page_url") and not t.get("_audios"):
                log(f"[dry-run] 跳过页面抓取（不发网络请求）：{t['id']} -> {t['page_url']}")
    else:
        for t in tasks:
            need_page = t.get("page_url") and not t.get("_audios")
            if not need_page:
                continue
            info = extract_page_media(str(t["page_url"]), headers, args.timeout)
            if info.get("error"):
                log(f"[页面] {t['id']} {info['error']}")
                continue
            log(f"[页面] {t['id']} 提取媒体 {len(info['media'])} 条"
                + f"（剔除封面 {info['covers']}，不支持形态 {len(info['unsupported'])}）")
            for u in info["unsupported"]:
                log(f"  [不支持] {u['reason']}：{u['url'][:90]}")
            for m in info["media"]:
                if m["kind"] == "video":
                    role = "main"
                else:
                    role = safe_name(Path(split_url(m["url"])[1]).stem[:24], "audio")
                t["_audios"].append({"role": role, "url": m["url"], "kind": m["kind"]})
            if not info["media"]:
                log("  [提示] 页面 HTML 未内联媒体地址（该页为 SPA，媒体由 JS 动态插入）。"
                    "请改用 --url 直接给直链，或在浏览器 Network 面板取 media 请求 URL。")

    for t in tasks:
        if not t.get("_audios"):
            log(f"[跳过] 任务 {t['id']} 没有可用媒体 URL")

    # 4) 过滤域名与媒体形态
    for t in tasks:
        kept = []
        for a in t["_audios"]:
            if not host_allowed(a["url"], DEFAULT_ALLOWED_SUFFIXES, args.allow_any_host):
                log(f"[跳过] 非 unipus 域名（如确需下载请加 --allow-any-host）：{a['url'][:90]}")
                continue
            cls = classify_url(a["url"])
            if cls["kind"] == "unsupported":
                log(f"[不支持] {cls['reason']}：{a['url'][:90]}")
                continue
            if cls["kind"] in ("cover", "unknown"):
                log(f"[跳过] {cls['reason']}：{a['url'][:90]}")
                continue
            a.update({"kind": cls["kind"], "ext": cls["ext"]})
            kept.append(a)
        t["_audios"] = kept

    out_dir: Path = args.out
    audio_dir = out_dir / "audio"
    text_dir = out_dir / "text"

    # 5) 视频降档（HEAD 探测在非 dry-run 时进行）
    if not args.dry_run:
        for t in tasks:
            for a in t["_audios"]:
                if a.get("kind") != "video":
                    continue
                rv = resolve_video(a["url"], args.video_quality, headers, args.timeout)
                if rv.get("note"):
                    log(f"[视频] {t['id']}/{a.get('role') or 'main'}：{rv['note']}")
                if rv.get("tried"):
                    log(f"  清晰度探测：{' '.join(rv['tried'])}")
                a["url"] = rv["url"]
                a["video_quality"] = rv.get("quality", "")
                a["declared_variant_bytes"] = rv.get("length", 0)

    # 6) 下载计划
    plan: List[Dict[str, Any]] = []
    for t in tasks:
        single = len(t["_audios"]) == 1
        used_stems: Dict[str, str] = {}
        for a in t["_audios"]:
            ext = a.get("ext") or guess_ext(a["url"])
            base_stem = safe_name(t["id"]) if single else safe_name(a["role"] or "main")
            stem = base_stem
            seq = 2
            # 同一任务内按输出文件名(stem)去重：避免两条音频（含 main.mp3 / main.mp4）互相覆盖
            # 下载文件与 text/<任务号>/<stem>.txt
            while stem.lower() in used_stems:
                stem = f"{base_stem}_{seq}"
                seq += 1
            if stem != base_stem:
                log(f"[警告] 任务 {t['id']} 内媒体输出名冲突：{base_stem}{ext} -> 自动重命名为 {stem}{ext}")
            used_stems[stem.lower()] = a["url"]
            a["out_stem"] = stem
            if single:
                dst = audio_dir / f"{stem}{ext}"
            else:
                dst = audio_dir / safe_name(t["id"]) / f"{stem}{ext}"
            plan.append({"task": t, "audio": a, "dst": dst,
                         "media_type": media_type_label(a.get("kind", ""), ext,
                                                        a.get("video_quality", ""))})

    log(f"[计划] 任务 {len([t for t in tasks if t['_audios']])} 个，媒体 {len(plan)} 条，"
        + f"输出目录 {out_dir.resolve()}")
    for p in plan:
        extra = f" [{p['media_type']}"
        if p["audio"].get("video_quality"):
            extra += f" {p['audio']['video_quality']}"
        extra += "]"
        log(f"  - {p['task']['id']} :: {p['audio'].get('role') or 'main'} -> {p['dst']}{extra}")

    if args.dry_run:
        log("[dry-run] 结束，未执行任何下载/转写。")
        return 0

    if not plan:
        die("所有媒体都被过滤掉了，无实际工作任务", 1)

    # 7) 转写环境
    env_info: Dict[str, str] = {}
    if not args.skip_transcribe:
        if args.backend == "inline":
            # inline 后端不调用 transcribe.py，因此不校验 whisper 目录 / transcribe.py / venv
            env_info = resolve_inline_env(args)
            log("[Whisper] backend=inline：本环境直接调用 faster-whisper，"
                "不要求 WHISPER_HOME / transcribe.py / venv 存在")
            log(f"[Whisper] 模型缓存目录={env_info['home'] or '默认（HuggingFace 缓存）'}")
            log(f"[Whisper] {env_info['model']} / {env_info['device']} / lang={env_info['language']}")
        else:
            env_info = resolve_whisper(args)
            _src = env_info.get("home_source", "")
            if _src == "--whisper-home":
                _src_label = "来自 --whisper-home"
            elif _src == "环境变量 WHISPER_HOME":
                _src_label = "来自 WHISPER_HOME"
            else:
                _src_label = f"自动探测：{_src}" if _src else "自动探测"
            log(f"[Whisper] 环境目录={env_info['home']}（{_src_label}）")
            log(f"[Whisper] {env_info['model']} / {env_info['device']} / lang={env_info['language']}")
            log(f"[Whisper] python={env_info['python']}（mp4 直接用该环境解码，无需系统 ffmpeg）")

    probe_pythons = probe_python_candidates(args, env_info)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 8) 下载
    log("\n[阶段 1/2] 下载媒体（音频 mp3 / 视频 mp4）")
    dl_result: Dict[int, Dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(download, p["audio"]["url"], p["dst"], headers,
                               args.timeout, args.retries,
                               int(p["audio"].get("declared_variant_bytes") or 0),
                               bool(args.overwrite)): idx
                   for idx, p in enumerate(plan)}
        for fut in as_completed(futures):
            idx = futures[fut]
            res = fut.result()
            dl_result[idx] = res
            p = plan[idx]
            tag = "跳过(已存在)" if res.get("skipped") else "完成"
            if res["ok"]:
                verify = "，长度校验通过" if res.get("verified") else ""
                log(f"  [{tag}] {p['dst'].name} ({res['bytes']} bytes{verify})")
            else:
                log(f"  [失败] {p['audio']['url'][:90]} -> {res.get('error')}")

    # 9) 音轨探测 + 转写
    log("\n[阶段 2/2] 音轨探测 + 调用本机 Whisper 转写")
    results_map: Dict[str, Dict[str, Any]] = {}
    for t in tasks:
        results_map[t["id"]] = {
            "id": t["id"], "label": t.get("label", ""),
            "unit": t.get("unit", ""), "section": t.get("section", ""),
            "name": t.get("name", ""), "node_id": t.get("node_id", ""),
            "page_url": t.get("page_url", ""), "status": "pending",
            "audios": [], "error": "",
        }

    for idx, p in enumerate(plan):
        t = p["task"]
        rec = results_map[t["id"]]
        dl = dl_result.get(idx, {"ok": False, "error": "未执行"})
        audio_rec = {
            "role": p["audio"].get("role", ""), "url": p["audio"]["url"],
            "kind": p["audio"].get("kind", ""), "media_type": p["media_type"],
            "video_quality": p["audio"].get("video_quality", ""),
            "local": dl.get("path", ""), "bytes": dl.get("bytes", 0),
            "declared": dl.get("declared", 0), "verified": dl.get("verified", False),
            "audio_stream": {}, "pure": "", "txt": "", "srt": "",
            "status": "pending", "error": "",
        }
        rec["audios"].append(audio_rec)
        if not dl["ok"]:
            audio_rec["status"] = "download_failed"
            audio_rec["error"] = dl.get("error", "") or "下载失败（未返回具体原因）"
            continue

        local_path = Path(dl["path"])
        if not args.no_probe:
            st = probe_media_streams(local_path, probe_pythons)
            audio_rec["audio_stream"] = st
            if st.get("ok"):
                size_mb = audio_rec["bytes"] / 1048576.0
                line = (f"  [探测] {local_path.name} {size_mb:.1f} MB | "
                        + f"音频流={'有' if st.get('has_audio') else '无'}"
                        + f" | {st.get('audio_codec') or '-'} {st.get('sample_rate') or 0} Hz"
                        + f" | {st.get('duration') or 0} s")
                if st.get("has_video"):
                    line += f" | {st.get('width')}x{st.get('height')}"
                log(line)
            else:
                err = str(st.get("error", ""))
                if "缺少 av" in err:
                    log(f"  [探测] {local_path.name} 本机未装 PyAV（av 模块），跳过音轨探测"
                        + "；mp3/mp4 仍可直接交 transcribe.py 转写，不影响结果")
                else:
                    log(f"  [探测] {local_path.name} PyAV 探测失败：{err}")

        if p["audio"].get("kind") == "video" \
                and audio_rec["audio_stream"].get("ok") \
                and not audio_rec["audio_stream"].get("has_audio"):
            audio_rec["status"] = "no_audio_track"
            audio_rec["error"] = ("该视频容器内没有音频流（纯视频/静帧，或音轨编码不受支持），"
                                  "已跳过转写；需人工确认该任务是否本就不含音频")
            log(f"  [跳过转写] {local_path.name} 无音频流")
            continue

        if args.skip_transcribe:
            audio_rec["status"] = "downloaded_only"
            continue

        single = len(t["_audios"]) == 1
        tdir = text_dir if single else text_dir / safe_name(t["id"])
        if args.backend == "subprocess":
            tr = run_whisper(local_path, tdir, args.prompt or None, args.vad,
                             env_info, args.transcribe_timeout)
        else:
            tr = inline_transcribe(local_path, tdir, args.prompt or None, args.vad, env_info)
        files = tr.get("files", {}) or {}
        audio_rec.update({"txt": files.get("txt", ""), "pure": files.get("pure", ""),
                          "srt": files.get("srt", "")})
        if tr["ok"]:
            audio_rec["status"] = "ok"
            log(f"  [转写完成] {t['id']}/{audio_rec['role'] or 'main'} "
                f"-> {files.get('pure') or files.get('txt')}")
        else:
            audio_rec["status"] = "transcribe_failed"
            err = tr.get("error", "") or "转写失败（未返回具体原因）"
            if p["audio"].get("kind") == "video":
                err += "（视频转写依赖 PyAV 解码，本机无需安装系统 ffmpeg）"
            audio_rec["error"] = err
            log(f"  [转写失败] {t['id']}/{audio_rec['role'] or 'main'} -> {tr.get('error')}")

    # 9.1) 任务级状态汇总：逐音频写入，最后统一聚合，避免"第 1 条失败被第 2 条成功覆盖成 ok"
    for rec in results_map.values():
        statuses = [str(a.get("status") or "") for a in rec["audios"]]
        errs = [f"{a.get('role') or 'main'}: {a['error']}"
                for a in rec["audios"] if a.get("error")]
        if errs:
            rec["error"] = " | ".join(errs)
        if not statuses:
            rec["status"] = "skipped"
            rec["error"] = rec["error"] or "未提取到可用媒体或已被过滤"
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
            rec["error"] = rec["error"] or ("存在未完成状态：" + ", ".join(
                s or "unknown" for s in statuses))

    # 10) 汇总
    ordered = [results_map[t["id"]] for t in tasks]
    if ordered and env_info:
        ordered[0]["whisper_env"] = env_info
    write_reports(out_dir, course, ordered)

    ok = sum(1 for r in ordered if r["status"] == "ok")
    only_dl = sum(1 for r in ordered if r["status"] == "downloaded_only")
    skipped = sum(1 for r in ordered if r["status"] == "skipped")
    bad = len(ordered) - ok - only_dl - skipped
    log(f"\n[汇总] 成功 {ok} / 已下载未转写 {only_dl} / 跳过 {skipped} / 总计 {len(ordered)}，"
        + f"失败或无文本 {bad}")
    log(f"[输出] {out_dir.resolve()}")
    return 0 if bad == 0 else 1


def _flush_run_log(out_dir: Path) -> None:
    """把累积日志落盘（含中途 die() 提前退出的场景）。"""
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "run.log").write_text("\n".join(LOG_LINES), encoding="utf-8")
    except OSError as exc:
        log(f"[警告] run.log 写入失败：{exc}")


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        return _run(args)
    finally:
        # P2-4：正常结束、异常或 die() 提前退出都尽量把 run.log 落盘；
        # --dry-run 承诺"不发请求、不落盘"，因此不写日志文件。
        if not args.dry_run:
            _flush_run_log(args.out)


if __name__ == "__main__":
    sys.exit(main())
