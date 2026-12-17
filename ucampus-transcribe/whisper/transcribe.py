# -*- coding: utf-8 -*-
"""
本地 Whisper 转写工具（faster-whisper）
用法:
  python transcribe.py <音频文件或URL> [更多文件...] [选项]

常用选项:
  --language en|zh|auto   语言，默认 en（英语听力课推荐 en）
  --model small|base|medium   默认 small
  --device cuda|cpu       默认 cuda（失败自动回退 cpu）
  --vad                   开启静音切分，过滤空白段
  --out DIR               输出目录，默认与音频同目录
  --prompt "..."          提示词，可塞入专有名词提高准确率

输出:
  <name>.txt   带时间戳的转写文本
  <name>.pure.txt  纯文本（不带时间戳，便于做题）
  <name>.srt   字幕文件
"""
import argparse
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(ROOT, "models")


def _setup_nvidia_dll():
    """把 venv 里 pip 装的 CUDA12/cuDNN9 运行库目录加入 DLL 搜索路径。"""
    if os.name != "nt":
        return
    try:
        import site
        roots = []
        for sp in site.getsitepackages() + [site.getusersitepackages()]:
            roots.append(os.path.join(sp, "nvidia"))
        for r in roots:
            if not os.path.isdir(r):
                continue
            for pkg in os.listdir(r):
                binp = os.path.join(r, pkg, "bin")
                if os.path.isdir(binp):
                    try:
                        os.add_dll_directory(binp)
                    except Exception:
                        pass
                    os.environ["PATH"] = binp + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass


_setup_nvidia_dll()


def log(*a):
    print(*a, flush=True)


def resolve_source(src, tmpdir):
    if src.startswith("http://") or src.startswith("https://"):
        os.makedirs(tmpdir, exist_ok=True)
        # 直链可能带 #duration=..&size=.. 等片段：片段不参与请求，也不能残留在文件名里
        clean_url = src.split("#", 1)[0]
        name = clean_url.split("?", 1)[0].rstrip("/").split("/")[-1] or "audio.bin"
        if "." not in name:
            name += ".mp3"
        dst = os.path.join(tmpdir, name)
        log(f"[下载] {clean_url}")
        req = urllib.request.Request(clean_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
            f.write(r.read())
        log(f"[下载完成] {dst}")
        return dst
    return src


def fmt_ts(sec):
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def fmt_srt(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def load_model(model_size, device, prompt_gpu=True):
    from faster_whisper import WhisperModel
    if device == "cuda":
        try:
            m = WhisperModel(model_size, device="cuda", compute_type="float16", download_root=MODEL_DIR)
            log("[模型] 使用 GPU (float16)")
            return m
        except Exception as e:
            log(f"[警告] GPU 加载失败，回退 CPU: {type(e).__name__}: {str(e)[:200]}")
    m = WhisperModel(model_size, device="cpu", compute_type="int8", download_root=MODEL_DIR)
    log("[模型] 使用 CPU (int8)")
    return m


def transcribe_one(model, path, args):
    log(f"\n[转写] {path}")
    segs, info = model.transcribe(
        path,
        language=None if args.language == "auto" else args.language,
        beam_size=5,
        vad_filter=args.vad,
        initial_prompt=args.prompt or None,
        condition_on_previous_text=False,
    )
    rows = []
    for s in segs:
        rows.append((s.start, s.end, s.text.strip()))
        log(f"  [{fmt_ts(s.start)} -> {fmt_ts(s.end)}] {s.text.strip()}")

    base = os.path.splitext(os.path.basename(path))[0]
    outdir = args.out or os.path.dirname(os.path.abspath(path))
    os.makedirs(outdir, exist_ok=True)

    txt = os.path.join(outdir, base + ".txt")
    pure = os.path.join(outdir, base + ".pure.txt")
    srt = os.path.join(outdir, base + ".srt")

    with open(txt, "w", encoding="utf-8") as f:
        f.write(f"# 语言: {info.language} (概率 {info.language_probability:.2f})  时长: {info.duration:.1f}s\n\n")
        for st, en, t in rows:
            f.write(f"[{fmt_ts(st)} -> {fmt_ts(en)}] {t}\n")

    with open(pure, "w", encoding="utf-8") as f:
        f.write("\n".join(t for _, _, t in rows))

    with open(srt, "w", encoding="utf-8") as f:
        for i, (st, en, t) in enumerate(rows, 1):
            f.write(f"{i}\n{fmt_srt(st)} --> {fmt_srt(en)}\n{t}\n\n")

    log(f"[完成] {txt}")
    return txt, pure, srt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--language", default="en")
    ap.add_argument("--model", default="small")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--vad", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--prompt", default=None)
    ap.add_argument("--tmpdir", default=os.path.join(ROOT, "downloads"))
    args = ap.parse_args()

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
        log(f"[汇总] 成功 {len(args.inputs) - failed} / 失败 {failed}")
        # 有失败项即返回非零退出码，避免调用方（如主脚本 run_whisper）把失败误判为成功
        sys.exit(1)


if __name__ == "__main__":
    main()
