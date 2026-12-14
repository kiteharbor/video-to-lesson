"""video-lessons: turn a video into a lesson another AI can read.

A video comes from YouTube, Instagram (any site yt-dlp reads), a file on this computer, or an
Android phone over adb. `fetch` downloads it, transcribes the speech locally (faster-whisper),
and picks candidate frames where the picture changes. An agent then reads the transcript and the
contact sheets, writes `lesson.md`, and `add` files it under the next number, commits and pushes.

The lessons live in a library: a folder (a git repository of its own, or this one) with
`lessons/`, `INDEX.md` and `lessons.json`. By default it is this tool's folder; `--library DIR`
or `VL_LIBRARY` names another, and `init DIR` makes a new one.

Commands:
  fetch SOURCE...   SOURCE is a URL, a video file, `phone` / `phone:N` (the N newest videos), a
                    work folder (done again), or `@list.txt` (one source a line)
  add WORKDIR       file a finished work folder as the next lesson, commit and push
  skip SOURCE...    record a fetched video (work folder or URL) as not worth a lesson, delete its video
  scan CHANNEL      list a channel's videos into channels/NAME.md (YouTube URL, or a file of URLs)
  clean [WORK...]   delete work folders (the downloaded videos) older than a few days, or the ones named
  frame WORKDIR AT  extract one full-size frame (seconds), to read code on screen
  where N           print the folder of lesson N
  index             rebuild INDEX.md, lessons.json and the channel lists
  init DIR          make a new, empty library in DIR
  doctor            check the tools, the model and the graphics card
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

TOOL = Path(__file__).resolve().parent
TEMPLATE = TOOL / "templates" / "lesson.md"
LIST_MARK = "<!-- The list below is rebuilt by vl (scan, add, skip, index). Write notes above this line. -->"
SETTINGS_FILES = ("vl.toml", "vl.local.toml")

# The library in use: set by use_library() from --library, VL_LIBRARY, or the tool's own folder.
LIBRARY = TOOL
WORK = LIBRARY / "work"
LESSONS = LIBRARY / "lessons"
CHANNELS = LIBRARY / "channels"
SKIPPED = LIBRARY / "skipped.json"
SETTINGS: dict = {}


def read_settings(folder: Path) -> dict:
    """`vl.toml` (kept in git) and then `vl.local.toml` (this computer's paths, ignored by git)."""
    merged: dict = {}
    for name in SETTINGS_FILES:
        f = folder / name
        if f.is_file():
            merged.update(tomllib.loads(f.read_text(encoding="utf-8")))
    return merged


def git_top(folder: Path) -> Path | None:
    out = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    return Path(out.stdout.strip()).resolve() if out.returncode == 0 and out.stdout.strip() else None


def use_library(folder: Path) -> None:
    """Point every command at a library folder and read its settings."""
    global LIBRARY, WORK, LESSONS, CHANNELS, SKIPPED, SETTINGS
    LIBRARY = folder.resolve()
    WORK = LIBRARY / "work"
    LESSONS = LIBRARY / "lessons"
    CHANNELS = LIBRARY / "channels"
    SKIPPED = LIBRARY / "skipped.json"
    tool = read_settings(TOOL)
    own = read_settings(LIBRARY) if LIBRARY != TOOL else {}
    SETTINGS = {**tool, **own}
    # The tool's repository is the library's only when the library lives inside the tool's repository.
    if "repository" not in own and LIBRARY != TOOL and git_top(LIBRARY) != git_top(TOOL):
        SETTINGS.pop("repository", None)


def setting(key: str, env: str) -> str:
    return os.environ.get(env) or str(SETTINGS.get(key) or "")


def tool_path(key: str, env: str, name: str, *more: Path) -> str:
    """A program: the setting when that file exists, else on PATH, else in the places given."""
    configured = setting(key, env)
    if configured and Path(configured).is_file():
        return configured
    found = shutil.which(name)
    if found:
        return found
    for p in more:
        if p.is_file():
            return str(p)
    return configured or name


def ytdlp() -> str:
    return tool_path("ytdlp", "VL_YTDLP", "yt-dlp")


def adb_path() -> str:
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or ""
    exe = "adb.exe" if os.name == "nt" else "adb"
    return tool_path("adb", "VL_ADB", "adb", *([Path(sdk) / "platform-tools" / exe] if sdk else []))


def phone_serial() -> str:
    """The phone to pull videos from (`adb devices -l` lists them). Empty: the one device connected."""
    return setting("phone", "VL_PHONE_SERIAL")


def repo_url() -> str:
    return setting("repository", "VL_REPO_URL").rstrip("/")


PHONE_DIRS = [
    "/sdcard/DCIM/Screen recordings",
    "/sdcard/DCIM/Camera",
    "/sdcard/Movies",
    "/sdcard/Download",
    "/sdcard/Pictures",
]
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".3gp", ".m4v")
LANGS = ("en", "uk", "ru")
# A short list of the field's words helps Whisper spell them.
PROMPTS = {
    "en": "Game optimization: draw calls, GPU instancing, shaders, buffers, LOD, culling, Godot, Unity, Unreal.",
    "uk": "Оптимізація ігор: draw call, інстансинг, шейдери, буфер, GPU, CPU, LOD, Godot, Unity, Unreal.",
    "ru": "Оптимизация игр: draw call, инстансинг, шейдеры, буфер, GPU, CPU, LOD, Godot, Unity, Unreal.",
}


# ----------------------------------------------------------------------------- helpers


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    kw.setdefault("check", True)
    kw.setdefault("text", True)
    kw.setdefault("encoding", "utf-8")
    kw.setdefault("errors", "replace")
    return subprocess.run(cmd, **kw)


def say(msg: str) -> None:
    print(msg, flush=True)


def slugify(text: str, limit: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:limit].rstrip("-") or "video"


def mmss(sec: float) -> str:
    sec = max(0.0, sec)
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def probe(path: Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
               "-of", "json", str(path)], capture_output=True).stdout
    data = json.loads(out)
    info = {"duration": float(data["format"].get("duration", 0.0)), "width": 0, "height": 0, "audio": False}
    for st in data.get("streams", []):
        if st.get("codec_type") == "video" and not info["width"]:
            info["width"], info["height"] = int(st["width"]), int(st["height"])
        if st.get("codec_type") == "audio":
            info["audio"] = True
    return info


def toml_str(value) -> str:
    """A TOML value from a Python one (strings as JSON basic strings, which TOML reads)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(toml_str(v) for v in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def split_front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"\A\+\+\+\r?\n(.*?)\r?\n\+\+\+\r?\n?(.*)\Z", text, re.S)
    if not m:
        raise SystemExit("lesson.md must start with a TOML front matter between +++ lines")
    return tomllib.loads(m.group(1)), m.group(2)


def url_key(url: str) -> str:
    """One name for a video whatever the shape of its link: `instagram:ID`, `youtube:ID`, else the URL."""
    m = re.search(r"instagram\.com/(?:[^/?#]+/)?(?:reels?|p|tv)/([A-Za-z0-9_-]+)", url)
    if m:
        return "instagram:" + m.group(1)
    m = re.search(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|live/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})", url)
    if m:
        return "youtube:" + m.group(1)
    return url.strip().rstrip("/")


def source_key(source: dict) -> str:
    if source.get("site") and source.get("id"):
        return f"{str(source['site']).lower()}:{source['id']}"
    return url_key(source.get("url") or "")


def read_skipped() -> list[dict]:
    if SKIPPED.is_file():
        return json.loads(SKIPPED.read_text(encoding="utf-8"))
    return []


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- fetch: sources


def new_workdir(name: str) -> Path:
    WORK.mkdir(exist_ok=True)
    base = WORK / name
    path, n = base, 2
    while path.exists():
        path = WORK / f"{name}-{n}"
        n += 1
    path.mkdir(parents=True)
    return path


def fetch_url(url: str, cookies: str | None) -> Path:
    tmp = new_workdir("download-" + dt.datetime.now().strftime("%H%M%S"))
    cmd = [ytdlp(), "--no-playlist", "--no-progress", "--restrict-filenames", "--sleep-requests", "1",
           # res is the shorter side: 1080x1920 for a reel, 1920x1080 for YouTube
           "-f", "bv*+ba/b", "-S", "res:1080",
           "--merge-output-format", "mp4", "--write-info-json",
           # captions the author uploaded (YouTube); automatic ones are left to Whisper
           "--write-subs", "--sub-langs", "en.*,uk.*,ru.*", "--sub-format", "vtt",
           "-o", str(tmp / "video.%(ext)s"), url]
    cookie_file = cookies or os.environ.get("VL_COOKIES")
    if cookie_file:
        cmd[1:1] = ["--cookies", cookie_file]
    say(f"downloading {url}")
    # A caption that fails (YouTube's 429) must not lose the video: judge by the files left.
    run(cmd, check=False)
    info_files = list(tmp.glob("*.info.json"))
    info = json.loads(info_files[0].read_text(encoding="utf-8")) if info_files else {}
    videos = [p for p in tmp.iterdir() if p.suffix.lower() in VIDEO_EXT and ".part" not in p.name]
    if not videos:
        shutil.rmtree(tmp, ignore_errors=True)
        raise SystemExit(
            "yt-dlp could not download it. Instagram may want a login: see README, 'Instagram'.")
    video = videos[0]
    if video.name != "video.mp4":
        video = video.rename(tmp / ("video" + video.suffix.lower()))
    for f in info_files:
        f.unlink()
    source = {
        "kind": "url",
        "url": info.get("webpage_url") or url,
        "site": info.get("extractor_key") or info.get("extractor") or "",
        "id": info.get("id") or "",
        "title": info.get("title") or "",
        "author": info.get("uploader") or info.get("channel") or "",
        "author_url": info.get("uploader_url") or info.get("channel_url") or "",
        "published": re.sub(r"^(\d{4})(\d{2})(\d{2})$", r"\1-\2-\3", info.get("upload_date") or ""),
        "description": info.get("description") or "",
        "language_hint": info.get("language") or "",
        "views": info.get("view_count"),
        "likes": info.get("like_count"),
    }
    name = slugify(f"{source['site']}-{source['id'] or source['title']}", 50)
    dest = new_workdir(name)
    dest.rmdir()
    tmp.rename(dest)
    (dest / "source.json").write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def fetch_file(path: Path) -> Path:
    if not path.is_file():
        raise SystemExit(f"no such file: {path}")
    dest = new_workdir(slugify("file-" + path.stem, 50))
    shutil.copy2(path, dest / ("video" + path.suffix.lower()))
    source = {"kind": "file", "url": "", "site": "file", "id": "", "title": path.stem, "author": "",
              "author_url": "", "published": "", "description": "", "file": path.name}
    (dest / "source.json").write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def adb_cmd(*args: str) -> list[str]:
    serial = phone_serial()
    return [adb_path(), *(["-s", serial] if serial else []), *args]


def adb(*args: str, check: bool = True) -> str:
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    return run(adb_cmd(*args), capture_output=True, env=env, check=check).stdout


def phone_videos() -> list[tuple[int, int, str]]:
    """(mtime, size, path) of the videos in the phone's usual folders, newest first."""
    # The server a start leaves behind keeps any captured pipe open: never capture this call.
    subprocess.run([adb_path(), "start-server"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state = subprocess.run(adb_cmd("get-state"), capture_output=True, text=True)
    if state.stdout.strip() != "device":
        said = (state.stdout or state.stderr).strip()
        if phone_serial():
            raise SystemExit(f"the phone {phone_serial()} is not connected (adb get-state: {said})")
        raise SystemExit(f"no single phone connected (adb get-state: {said}). With more than one device, "
                         "name the phone: `phone = \"SERIAL\"` in vl.local.toml, or VL_PHONE_SERIAL "
                         "(`adb devices -l` lists the serials)")
    if not phone_serial():
        say(f"phone: {adb('shell', 'getprop', 'ro.product.model', check=False).strip() or 'the one connected'}")
    dirs = " ".join(f'"{d}"' for d in PHONE_DIRS)
    names = " -o ".join(f'-iname "*{e}"' for e in VIDEO_EXT)
    out = adb("shell", f"find {dirs} -maxdepth 1 -type f \\( {names} \\) -exec stat -c '%Y|%s|%n' {{}} + 2>/dev/null",
              check=False)
    found: list[tuple[int, int, str]] = []
    for line in out.splitlines():
        parts = line.strip().split("|", 2)
        if len(parts) == 3 and parts[0].isdigit():
            found.append((int(parts[0]), int(parts[1]), parts[2]))
    found.sort(reverse=True)
    return found


def fetch_phone(count: int) -> list[Path]:
    videos = phone_videos()[:count]
    if not videos:
        raise SystemExit("no videos found on the phone")
    dirs = []
    for mtime, size, remote in videos:
        name = Path(remote).stem
        dest = new_workdir(slugify("phone-" + name, 50))
        local = dest / ("video" + Path(remote).suffix.lower())
        say(f"pulling {remote} ({size / 1e6:.0f} MB)")
        adb("pull", remote, str(local))
        when = dt.datetime.fromtimestamp(mtime).isoformat(timespec="minutes")
        source = {"kind": "phone", "url": "", "site": "phone", "id": "", "title": name, "author": "",
                  "author_url": "", "published": "", "description": "",
                  "file": remote, "recorded": when,
                  "screen_recording_of": "Instagram" if "Instagram" in name else ""}
        (dest / "source.json").write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
        dirs.append(dest)
    return dirs


# ----------------------------------------------------------------------------- fetch: speech


def add_cuda_dll_dirs() -> None:
    """The pip wheels of cuBLAS and cuDNN keep their DLLs where Windows does not look."""
    import site
    for sp in site.getsitepackages():
        for sub in ("nvidia/cublas/bin", "nvidia/cudnn/bin", "nvidia/cuda_nvrtc/bin"):
            p = Path(sp) / sub
            if p.is_dir():
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(str(p))
                os.environ["PATH"] = str(p) + os.pathsep + os.environ.get("PATH", "")


def gpu_free_mb() -> int:
    try:
        out = run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                  capture_output=True).stdout
        return int(out.split()[0])
    except Exception:
        return 0


_MODELS: dict = {}


def load_model(name: str, device: str):
    """The model, loaded once for a whole batch of videos."""
    if (name, device) not in _MODELS:
        _MODELS[(name, device)] = _load_model(name, device)
    return _MODELS[(name, device)]


def _load_model(name: str, device: str):
    from faster_whisper import WhisperModel
    if device == "auto":
        device = "cuda" if gpu_free_mb() >= 3500 else "cpu"
    if device == "cuda":
        add_cuda_dll_dirs()
        try:
            return WhisperModel(name, device="cuda", compute_type="int8_float16"), "cuda"
        except Exception as e:  # no CUDA libraries, no card, no memory
            say(f"the graphics card did not work ({e}); using the processor")
    threads = max(1, (os.cpu_count() or 4) - 2)
    return WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads), "cpu"


def decode_audio(video: Path):
    """16 kHz mono float samples through ffmpeg (faster-whisper's own decoder breaks on new PyAV)."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "pipe:1"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def transcribe(work: Path, video: Path, lang: str | None, model_name: str, device: str) -> dict:
    say(f"loading Whisper {model_name}")
    model, used = load_model(model_name, device)
    audio = decode_audio(video)
    no_speech_guess = False
    if not lang:
        detected, prob, all_probs = model.detect_language(audio, vad_filter=True)
        top = {k: round(v, 3) for k, v in all_probs[:5]}
        say(f"language: {detected} ({prob:.2f}); top {top}")
        lang = detected
        if lang not in LANGS:
            # Music alone gets a random language ("nn" at 0.69 for a reel with no voice): keep to ours.
            ours = {k: v for k, v in all_probs if k in LANGS}
            lang = max(ours, key=ours.get) if ours else "en"
            no_speech_guess = True
            say(f"{detected} is not English, Ukrainian or Russian: probably music without speech; using {lang}")
        # Whisper mixes up Ukrainian and Russian: when both are close, say so in the transcript.
        uk_ru = {k: v for k, v in all_probs if k in ("uk", "ru")}
        ambiguous = (detected in ("uk", "ru") and len(uk_ru) == 2
                     and abs(uk_ru["uk"] - uk_ru["ru"]) < 0.3)
    else:
        prob, top, ambiguous = 1.0, {lang: 1.0}, False
    say(f"transcribing on the {used} ({lang})")

    def go(m):
        segs, _ = m.transcribe(audio, language=lang, beam_size=5, vad_filter=True,
                               condition_on_previous_text=False, initial_prompt=PROMPTS.get(lang))
        return [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
                 "no_speech": round(s.no_speech_prob, 2)} for s in segs]

    try:
        segments = go(model)
    except Exception as e:  # a CUDA library that loads but fails on the first call
        if used != "cuda":
            raise
        say(f"the graphics card failed while transcribing ({e}); again on the processor")
        model, used = load_model(model_name, "cpu")
        segments = go(model)
    return {"language": lang, "language_probability": round(prob, 3), "language_top": top,
            "uk_ru_ambiguous": ambiguous, "no_speech_guess": no_speech_guess,
            "model": model_name, "device": used, "segments": segments}


def vtt_seconds(stamp: str) -> float:
    parts = stamp.replace(",", ".").split(":")
    return sum(float(p) * 60 ** i for i, p in enumerate(reversed(parts)))


def read_vtt(path: Path) -> list[dict]:
    """Cues of a WebVTT file, joined into lines of a sentence or so. YouTube's automatic captions
    repeat the previous line in each cue (rolling captions): a line equal to the last one is dropped."""
    cues: list[dict] = []
    last_line = ""
    for block in re.split(r"\r?\n\s*\r?\n", path.read_text(encoding="utf-8", errors="replace")):
        lines = [ln.strip() for ln in block.strip().splitlines()]
        for i, ln in enumerate(lines):
            m = re.match(r"([\d:.,]+)\s+-->\s+([\d:.,]+)", ln)
            if not m:
                continue
            for t in lines[i + 1:]:
                text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()
                if text and text != last_line:
                    cues.append({"start": vtt_seconds(m.group(1)), "end": vtt_seconds(m.group(2)), "text": text})
                    last_line = text
            break
    joined: list[dict] = []
    for c in cues:
        last = joined[-1] if joined else None
        if (last and not re.search(r"[.!?]$", last["text"]) and len(last["text"]) < 200
                and c["start"] - last["end"] < 1.5):
            last["text"] += " " + c["text"]
            last["end"] = c["end"]
        else:
            joined.append(dict(c))
    return [{"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"]} for s in joined]


def pick_captions(work: Path, source: dict) -> tuple[str, Path] | None:
    """The author's caption file in the video's own language, else English, Ukrainian, Russian."""
    files = {p.name[len("video."):-len(".vtt")]: p for p in work.glob("video.*.vtt")}
    if not files:
        return None
    hint = (source.get("language_hint") or "").split("-")[0]
    for want in [hint, "en", "uk", "ru"]:
        for lang, p in sorted(files.items()):
            if want and lang.split("-")[0] == want:
                return lang.split("-")[0], p
    lang, p = sorted(files.items())[0]
    return lang.split("-")[0], p


def captions_transcript(lang: str, path: Path) -> dict:
    return {"language": lang, "language_probability": 1.0, "language_top": {}, "uk_ru_ambiguous": False,
            "model": "captions by the author", "device": "", "captions_file": path.name,
            "segments": read_vtt(path)}


def write_transcript(work: Path, source: dict, meta: dict, tr: dict) -> None:
    (work / "transcript.json").write_text(json.dumps(tr, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# Transcript: {source.get('title') or work.name}", ""]
    if source.get("url"):
        lines.append(f"- Source: {source['url']}")
    if source.get("author"):
        lines.append(f"- Author: {source['author']}")
    if source.get("kind") == "phone":
        lines.append(f"- A video from a phone: `{source.get('file')}`, {source.get('recorded')}")
    lines.append(f"- Duration: {mmss(meta['duration'])}")
    if tr.get("captions_file"):
        lines += [f"- Speech: the captions the author uploaded ({tr['language']}), not recognised here. "
                  "Usually right; `vl fetch <work folder> --whisper` recognises it again."]
    else:
        lines.append(f"- Language: {tr['language']} (Whisper {tr['model']}, detected with "
                     f"p={tr['language_probability']})")
        if tr.get("uk_ru_ambiguous"):
            lines.append("- Note: Ukrainian and Russian scored close; check the language. "
                         "Run fetch again with `--lang uk` or `--lang ru` if it is wrong.")
        if tr.get("no_speech_guess"):
            lines.append(f"- Note: the sound did not sound like English, Ukrainian or Russian (Whisper guessed "
                         f"{next(iter(tr.get('language_top') or {'?': 0}))}): probably music without a voice. "
                         "Lines below may be Whisper inventing words over music; trust the frames and the "
                         "description.")
        lines.append("- Speech recognised by a machine: names, numbers and code words may be misheard; "
                     "the frames are the better source for code. A line marked (?) is likely not speech.")
    if not tr["segments"]:
        lines += ["", "No speech found. The lesson rests on the frames."]
    desc = (source.get("description") or "").strip()
    if desc:
        lines += ["", "## Description under the video", "", desc]
    lines += ["", "## Speech", ""]
    for s in tr["segments"]:
        doubt = " (?)" if s.get("no_speech", 0) >= 0.5 else ""
        lines.append(f"[{mmss(s['start'])}]{doubt} {s['text']}")
    (work / "transcript.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- fetch: frames


def sample_rate_for(duration: float) -> float:
    if duration <= 600:
        return 2.0
    if duration <= 1800:
        return 1.0
    return 0.5


def pick_frames(work: Path, video: Path, meta: dict, max_gap: float, threshold: float) -> list[float]:
    """Times of candidate frames: the last steady picture before each change, and at least one
    frame every `max_gap` seconds while the picture keeps moving."""
    import numpy as np
    from PIL import Image

    fps = sample_rate_for(meta["duration"])
    # About 128x128 pixels whatever the shape, so a line of code is a few pixels, not a fraction of one.
    w, h = max(meta["width"], 1), max(meta["height"], 1)
    scale = (16384 / (w * h)) ** 0.5
    sw, sh = max(8, int(w * scale) // 2 * 2), max(8, int(h * scale) // 2 * 2)
    tmp = work / "_samples"
    tmp.mkdir(exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
         f"fps={fps},scale={sw}:{sh},format=gray", str(tmp / "%06d.png")])
    files = sorted(tmp.glob("*.png"))
    if not files:
        shutil.rmtree(tmp, ignore_errors=True)
        return []
    imgs = [np.asarray(Image.open(f), dtype=np.float32) / 255.0 for f in files]
    shutil.rmtree(tmp, ignore_errors=True)
    n = len(imgs)

    def changed(a: int, b: int) -> float:
        """The share of pixels that changed visibly: a new line of code is about 0.005."""
        return float(np.mean(np.abs(imgs[a] - imgs[b]) > 0.08))

    step = [changed(i, i + 1) for i in range(n - 1)] + [1.0]
    keep: list[int] = []
    last = -1
    for i in range(n):
        steady = i == 0 or step[i - 1] < threshold
        before_change = step[i] >= threshold
        differs = last < 0 or changed(last, i) >= threshold * 3
        moving_long = last >= 0 and (i - last) / fps >= max_gap and changed(last, i) >= threshold * 3
        if (steady and before_change and differs) or moving_long:
            keep.append(i)
            last = i
    if not keep:
        keep = [n // 2]
    return [round(i / fps + 0.25 / fps, 2) for i in keep]


def extract_frame(video: Path, at: float, out: Path, crop: list[int] | None = None, long_side: int = 1920) -> None:
    filters = []
    if crop:
        x, y, w, h = crop
        filters.append(f"crop={w}:{h}:{x}:{y}")
    filters.append(f"scale='if(gte(iw,ih),min({long_side},iw),-2)':'if(gte(iw,ih),-2,min({long_side},ih))'")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1",
         "-vf", ",".join(filters), "-q:v", "3", str(out)])


def frame_name(at: float) -> str:
    return f"t{at:07.2f}.jpg"


def make_sheets(work: Path, times: list[float], meta: dict) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont

    portrait = meta["height"] > meta["width"]
    cols, thumb_w = (5, 300) if portrait else (3, 520)
    aspect = (meta["height"] / meta["width"]) if meta["width"] else 0.5625
    thumb_h = int(thumb_w * aspect)
    label_h = 30
    rows = max(1, min(4, 1900 // (thumb_h + label_h)))
    per = cols * rows
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    sheets = []
    for start in range(0, len(times), per):
        chunk = times[start:start + per]
        r = (len(chunk) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * 6, r * (thumb_h + label_h) + (r + 1) * 6), "white")
        draw = ImageDraw.Draw(sheet)
        for k, at in enumerate(chunk):
            im = Image.open(work / "frames" / frame_name(at)).convert("RGB")
            im.thumbnail((thumb_w, thumb_h))
            x = 6 + (k % cols) * (thumb_w + 6)
            y = 6 + (k // cols) * (thumb_h + label_h + 6)
            draw.text((x + 2, y + 3), f"{at:.2f}s  ({mmss(at)})", fill="black", font=font)
            sheet.paste(im, (x, y + label_h))
        out = work / "sheets" / f"sheet-{len(sheets) + 1:02d}.jpg"
        sheet.save(out, quality=85)
        sheets.append(out)
    return sheets


# ----------------------------------------------------------------------------- fetch


def find_video(work: Path) -> Path:
    for p in sorted(work.iterdir()):
        if p.name.startswith("video") and p.suffix.lower() in VIDEO_EXT:
            return p
    raise SystemExit(f"no video in {work}")


def lesson_keys() -> dict[str, tuple[int, Path]]:
    """Every filed video's key (and its original's, for a phone recording) to (number, folder)."""
    keys: dict[str, tuple[int, Path]] = {}
    for fm, folder in iter_lessons():
        entry = (int(fm.get("number", 0)), folder)
        for url in (fm.get("source_url"), fm.get("original_url")):
            if url:
                keys[url_key(url)] = entry
        if fm.get("source_file"):
            keys["file:" + fm["source_file"]] = entry
    return keys


def known_lesson_for(source: dict) -> str | None:
    keys = lesson_keys()
    for k in (source_key(source), url_key(source.get("url") or ""), "file:" + (source.get("file") or "")):
        if k and k in keys and k != "file:":
            return keys[k][1].name
    return None


def process(work: Path, args) -> None:
    source = json.loads((work / "source.json").read_text(encoding="utf-8"))
    video = find_video(work)
    meta = probe(video)
    source.update({"duration": round(meta["duration"], 2), "width": meta["width"], "height": meta["height"]})
    (work / "source.json").write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
    dup = known_lesson_for(source)
    if dup:
        say(f"NOTE: this video is already lesson {dup}")

    captions = None if (args.whisper or args.lang) else pick_captions(work, source)
    if args.frames_only and (work / "transcript.json").is_file():
        tr = json.loads((work / "transcript.json").read_text(encoding="utf-8"))
    elif captions:
        say(f"using the author's captions ({captions[1].name}) instead of Whisper")
        tr = captions_transcript(*captions)
    elif meta["audio"]:
        tr = transcribe(work, video, args.lang, args.model, args.device)
    else:
        tr = {"language": "", "language_probability": 0.0, "language_top": {}, "uk_ru_ambiguous": False,
              "model": "", "device": "", "segments": []}
        say("no sound track: frames only")
    write_transcript(work, source, meta, tr)

    say("picking frames")
    for sub in ("frames", "sheets"):
        shutil.rmtree(work / sub, ignore_errors=True)
        (work / sub).mkdir()
    times = pick_frames(work, video, meta, args.max_gap, args.threshold)
    for at in times:
        extract_frame(video, at, work / "frames" / frame_name(at))
    sheets = make_sheets(work, times, meta)

    lesson = work / "lesson.md"
    if not lesson.exists():
        lesson.write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    nxt = work / "NEXT.md"
    nxt.write_text("\n".join([
        f"# Next steps for {work.name}",
        "",
        f"- Video: `{video.name}`, {mmss(meta['duration'])}, {meta['width']}x{meta['height']}",
        f"- Speech: `transcript.md` ({len(tr['segments'])} lines, {tr['language'] or 'none'})",
        f"- {len(times)} candidate frames in `frames/` (named by second), on {len(sheets)} contact "
        "sheets in `sheets/`",
        "",
        "1. Read `transcript.md` and every sheet. Open a frame in full where text or code is on screen;",
        "   `vl frame <this folder> <seconds>` takes any other moment at full size.",
        "2. Fill `lesson.md` (the template is in it): front matter, then the body. Each `[[frames]]`",
        "   entry names a moment (`at`, seconds) that `add` cuts from the video; the body shows it as",
        "   `![caption](frames/<name>.jpg)`. `crop = [x, y, w, h]` in video pixels cuts away an app's",
        "   frame around the picture.",
        "3. `vl add <this folder>` files it as the next lesson, commits and pushes.",
    ]) + "\n", encoding="utf-8")
    say("")
    say(f"ready: {work}")
    say(f"  transcript: {work / 'transcript.md'}")
    for s in sheets:
        say(f"  sheet: {s}")
    say(f"  next: {nxt}")


def expand_sources(sources: list[str]) -> list[str]:
    """`@file` stands for the sources in that file: the first word of each line; `#` lines are notes."""
    out: list[str] = []
    for src in sources:
        if src.startswith("@"):
            for line in Path(src[1:]).read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    out.append(line.split()[0])
        else:
            out.append(src)
    return out


def already_done(url: str) -> str | None:
    """Why a link needs no download: a lesson, a skip, or a work folder that has it."""
    key = url_key(url)
    lesson = lesson_keys().get(key)
    if lesson:
        return f"already lesson {lesson[0]} ({lesson[1].name})"
    for s in read_skipped():
        if s.get("key") == key:
            return f"skipped before ({s.get('date')}): {s.get('reason')}"
    if ":" in key and not key.startswith("http"):
        work = WORK / slugify(key.replace(":", "-"), 50)
        if (work / "transcript.json").is_file():
            return f"already fetched into {work}"
    return None


def cmd_fetch(args) -> None:
    done, failed = [], []
    for src in expand_sources(args.sources):
        try:
            m = re.fullmatch(r"phone(?::(\d+))?", src)
            if m:
                works = fetch_phone(int(m.group(1) or 1))
            elif re.match(r"https?://", src):
                why = None if args.force else already_done(src)
                if why:
                    say(f"\n-- {src}: {why}; not fetched (--force fetches it anyway)")
                    continue
                works = [fetch_url(src, args.cookies)]
            elif (Path(src) / "source.json").is_file():  # a work folder: process it again
                works = [Path(src).resolve()]
            else:
                works = [fetch_file(Path(src))]
            for w in works:
                say(f"\n== {w.name}")
                process(w, args)
                done.append(w.name)
        except (SystemExit, Exception) as e:  # one bad video must not stop a channel's batch
            say(f"FAILED {src}: {e}")
            failed.append(src)
    if len(done) + len(failed) > 1:
        say(f"\nfetched {len(done)}, failed {len(failed)}" + "".join(f"\n  failed: {f}" for f in failed))
    if failed:
        sys.exit(1)


def cmd_phone_list(args) -> None:
    for mtime, size, path in phone_videos()[: args.count]:
        when = dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
        say(f"{when}  {size / 1e6:7.1f} MB  {path}")


def cmd_frame(args) -> None:
    work = Path(args.work)
    out = work / "look" / frame_name(args.at)
    out.parent.mkdir(exist_ok=True)
    crop = [int(v) for v in args.crop.split(",")] if args.crop else None
    extract_frame(find_video(work), args.at, out, crop, long_side=2400)
    say(str(out))


# ----------------------------------------------------------------------------- lessons


def iter_lessons():
    if not LESSONS.is_dir():
        return
    for folder in sorted(LESSONS.iterdir()):
        f = folder / "lesson.md"
        if folder.is_dir() and f.is_file():
            try:
                fm, _ = split_front_matter(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            yield fm, folder


_PREFIX: dict[Path, str] = {}


def library_prefix() -> str:
    """The library's path inside its git repository ("" at the top), for links on the repository's site."""
    if LIBRARY not in _PREFIX:
        out = subprocess.run(["git", "-C", str(LIBRARY), "rev-parse", "--show-prefix"],
                             capture_output=True, text=True)
        _PREFIX[LIBRARY] = out.stdout.strip() if out.returncode == 0 else ""
    return _PREFIX[LIBRARY]


def lesson_url(folder: Path) -> str:
    """The lesson's page on the repository's site, when vl.toml names the repository."""
    base = repo_url()
    if not base:
        return ""
    return f"{base}/blob/main/{library_prefix()}lessons/{folder.name}/lesson.md"


def cmd_index(args=None) -> None:
    rows = []
    items = []
    for fm, folder in iter_lessons():
        num = int(fm.get("number", 0))
        items.append({
            "number": num, "title": fm.get("title", ""), "summary": fm.get("summary", ""),
            "tags": fm.get("tags", []), "path": f"lessons/{folder.name}/lesson.md",
            "url": lesson_url(folder), "source_url": fm.get("source_url", ""),
            "original_url": fm.get("original_url", ""),
            "author": fm.get("author", ""), "language": fm.get("language", ""), "added": fm.get("added", ""),
        })
        tags = ", ".join(fm.get("tags", []))
        link = f"[{fm.get('title', '')}](lessons/{folder.name}/lesson.md)"
        rows.append(f"| {num} | {link} | {fm.get('summary', '')} | {tags} |")
    items.sort(key=lambda x: x["number"])
    (LIBRARY / "lessons.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    text = ["# Lessons", "",
            "Every lesson taken from a video, newest last. `vl where N` prints a lesson's folder;",
            "`lessons.json` holds the same list for scripts. The channels looked at, and which of their",
            "videos are lessons or were skipped, are in `channels/`.", "",
            "| N | Lesson | In one line | Tags |", "| --- | --- | --- | --- |", *rows, ""]
    (LIBRARY / "INDEX.md").write_text("\n".join(text), encoding="utf-8")
    rebuild_channels()


def display_title(item: dict) -> str:
    """A video's title; an Instagram reel has none ("Video by x"), so its caption's first line."""
    title = (item.get("title") or "").strip()
    if not title or title.lower().startswith("video by "):
        first = (item.get("description") or "").strip().splitlines()
        title = re.sub(r"(\s*#\w+)+\s*$", "", first[0]).strip() if first else title
    return title or item.get("id") or item.get("url", "")


def rebuild_channels() -> None:
    """The list part of every channels/NAME.md from NAME.json, the lessons and skipped.json."""
    if not CHANNELS.is_dir():
        return
    keys = lesson_keys()
    skipped = {s["key"]: s for s in read_skipped()}
    for js in sorted(CHANNELS.glob("*.json")):
        ch = json.loads(js.read_text(encoding="utf-8"))
        md = js.with_suffix(".md")
        notes = (md.read_text(encoding="utf-8").split(LIST_MARK)[0].rstrip() if md.is_file()
                 else f"# {ch.get('title') or ch['name']}\n\n- Channel: {ch.get('url', '')}\n\n## Notes\n\n"
                      "What the channel is about, what is worth a lesson and what is not.")
        items = ch.get("items", [])
        counts = {"lesson": 0, "skipped": 0}
        rows = []
        for it in items:
            status = ""
            if it["key"] in keys:
                n, folder = keys[it["key"]]
                status = f"[lesson {n}](../lessons/{folder.name}/lesson.md)"
                counts["lesson"] += 1
            elif it["key"] in skipped:
                status = "skipped: " + skipped[it["key"]].get("reason", "")
                counts["skipped"] += 1
            title = display_title(it).replace("|", "/")[:110]
            views = f"{it['views']:,}" if isinstance(it.get("views"), int) else ""
            length = mmss(it["duration"]) if isinstance(it.get("duration"), (int, float)) else ""
            rows.append(f"| {it.get('published') or ''} | [{title}]({it['url']}) | {length} | {views} | {status} |")
        text = [notes, "", LIST_MARK, "",
                f"Scanned {ch.get('scanned', '')}: {len(items)} videos, {counts['lesson']} lessons, "
                f"{counts['skipped']} skipped. A blank status is a video nobody has looked at yet.", "",
                "| Published | Video | Length | Views | Status |", "| --- | --- | --- | --- | --- |", *rows, ""]
        md.write_text("\n".join(text), encoding="utf-8")


def cmd_where(args) -> None:
    for fm, folder in iter_lessons():
        if int(fm.get("number", -1)) == args.number:
            say(str(folder / "lesson.md"))
            return
    raise SystemExit(f"no lesson {args.number} (git pull first?)")


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return run(["git", "-C", str(LIBRARY), *args], capture_output=True, check=check)


def has_remote() -> bool:
    return bool(git("remote", check=False).stdout.strip())


class Lock:
    def __init__(self, path: Path):
        self.path = path

    def __enter__(self):
        try:
            self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise SystemExit(f"another `add` is running (or left {self.path}); try again in a minute") from None
        return self

    def __exit__(self, *exc):
        os.close(self.fd)
        self.path.unlink(missing_ok=True)


def check_lesson(fm: dict, body: str) -> list[str]:
    problems = []
    for key in ("title", "slug", "summary", "tags"):
        if not fm.get(key):
            problems.append(f"front matter: `{key}` is empty")
    if fm.get("slug") and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fm["slug"]):
        problems.append("front matter: `slug` must be lowercase words joined by hyphens")
    if "{{" in body or "{{" in json.dumps(fm, ensure_ascii=False):
        problems.append("a {{placeholder}} of the template is still there")
    names = set()
    for f in fm.get("frames", []):
        if "at" not in f or "name" not in f:
            problems.append(f"frame {f}: needs `at` and `name`")
            continue
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", f["name"]):
            problems.append(f"frame name `{f['name']}`: lowercase words joined by hyphens")
        if f["name"] in names:
            problems.append(f"frame name `{f['name']}` is used twice")
        names.add(f["name"])
        if f"frames/{f['name']}.jpg" not in body:
            problems.append(f"frame `{f['name']}` is never shown in the body")
    for ref in re.findall(r"\(frames/([a-z0-9-]+)\.jpg\)", body):
        if ref not in names:
            problems.append(f"the body shows frames/{ref}.jpg, which no [[frames]] entry makes")
    return problems


def cmd_add(args) -> None:
    work = Path(args.work).resolve()
    fm, body = split_front_matter((work / "lesson.md").read_text(encoding="utf-8"))
    problems = check_lesson(fm, body)
    if problems:
        raise SystemExit("lesson.md is not ready:\n  - " + "\n  - ".join(problems))
    source = json.loads((work / "source.json").read_text(encoding="utf-8"))
    tr = json.loads((work / "transcript.json").read_text(encoding="utf-8"))
    video = find_video(work)

    with Lock(LIBRARY / ".add.lock"):
        if has_remote():
            git("pull", "--ff-only", "--quiet")
        numbers = [int(f.get("number", 0)) for f, _ in iter_lessons()]
        number = max(numbers, default=0) + 1
        folder = LESSONS / f"{number:04d}-{fm['slug']}"
        (folder / "frames").mkdir(parents=True)

        for f in fm.get("frames", []):
            extract_frame(video, float(f["at"]), folder / "frames" / f"{f['name']}.jpg", f.get("crop"))

        head = {
            "number": number,
            "title": fm["title"],
            "summary": fm["summary"],
            "tags": list(fm["tags"]),
            "author": fm.get("author") or source.get("author", ""),
            "source_url": source.get("url", ""),
            "original_url": fm.get("original_url", ""),
            "source_kind": source.get("kind", ""),
            "source_file": source.get("file", ""),
            "published": source.get("published", ""),
            "duration": mmss(source.get("duration", 0.0)),
            "language": tr.get("language", ""),
            "added": dt.date.today().isoformat(),
        }
        lines = ["+++"] + [f"{k} = {toml_str(v)}" for k, v in head.items()]
        for f in fm.get("frames", []):
            lines += ["", "[[frames]]"] + [f"{k} = {toml_str(v)}" for k, v in f.items()]
        lines.append("+++")
        (folder / "lesson.md").write_text("\n".join(lines) + "\n" + body.lstrip("\n"), encoding="utf-8")
        shutil.copy2(work / "transcript.md", folder / "transcript.md")
        keep = {k: source.get(k) for k in ("kind", "url", "site", "id", "title", "author", "author_url",
                                            "published", "description", "file", "recorded", "duration",
                                            "width", "height") if source.get(k)}
        keep["whisper"] = {k: tr.get(k) for k in ("model", "device", "language", "language_probability")}
        (folder / "source.json").write_text(json.dumps(keep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        cmd_index()

        git("add", "--", str(folder), "INDEX.md", "lessons.json", *channel_paths())
        git("commit", "--quiet", "-m", f"lesson {number}: {fm['title']}")
        pushed = False
        if has_remote() and not args.no_push:
            pushed = git("push", "--quiet", check=False).returncode == 0
    if not args.keep:
        shutil.rmtree(work, ignore_errors=True)
    say(f"lesson {number}: {fm['title']}")
    say(f"  {folder / 'lesson.md'}")
    url = lesson_url(folder)
    if url:
        say(f"  {url}" + ("" if pushed else "  (not pushed yet)"))
    elif has_remote() and not pushed:
        say("  (not pushed yet)")


# ----------------------------------------------------------------------------- channels, skips, cleaning


def channel_paths() -> list[str]:
    return [str(p) for p in CHANNELS.glob("*.md")] + [str(p) for p in CHANNELS.glob("*.json")] \
        if CHANNELS.is_dir() else []


def commit_and_push(message: str, paths: list[str]) -> bool:
    git("add", "--", *paths)
    if not git("diff", "--cached", "--quiet", check=False).returncode:
        return True  # nothing changed
    git("commit", "--quiet", "-m", message)
    return not has_remote() or git("push", "--quiet", check=False).returncode == 0


def cmd_skip(args) -> None:
    entries_new, works = [], []
    for src in args.sources:
        p = Path(src)
        if (p / "source.json").is_file():
            source = json.loads((p / "source.json").read_text(encoding="utf-8"))
            entries_new.append({"key": source_key(source), "url": source.get("url") or source.get("file", ""),
                                "title": display_title(source)[:120]})
            works.append(p)
        else:
            entries_new.append({"key": url_key(src), "url": src, "title": ""})
    today = dt.date.today().isoformat()
    with Lock(LIBRARY / ".add.lock"):
        if has_remote():
            git("pull", "--ff-only", "--quiet")
        new_keys = {e["key"] for e in entries_new}
        entries = [e for e in read_skipped() if e["key"] not in new_keys]
        entries += [dict(e, reason=args.reason, date=today) for e in entries_new]
        write_json(SKIPPED, entries)
        rebuild_channels()
        pushed = commit_and_push(f"skip {len(entries_new)} video(s): {args.reason}"[:100],
                                 [str(SKIPPED), *channel_paths()])
    for w in works:
        shutil.rmtree(w, ignore_errors=True)
    say(f"skipped {len(entries_new)}: {args.reason}" + ("" if pushed else "  (not pushed yet)"))


def scan_youtube(url: str) -> tuple[dict, list[dict]]:
    if re.search(r"youtube\.com/(@[^/?#]+|c/[^/?#]+|channel/[^/?#]+|user/[^/?#]+)/?$", url):
        url = url.rstrip("/") + "/videos"
    say(f"listing {url}")
    data = json.loads(run([ytdlp(), "-J", "--flat-playlist", "--no-warnings", url], capture_output=True).stdout)
    head = {"title": data.get("channel") or data.get("uploader") or data.get("title") or "",
            "handle": data.get("uploader_id") or data.get("channel_id") or "",
            "url": data.get("channel_url") or data.get("uploader_url") or url, "site": "youtube"}
    items = []
    for e in data.get("entries") or []:
        if not e or not e.get("id"):
            continue
        items.append({"key": "youtube:" + e["id"], "id": e["id"],
                      "url": f"https://www.youtube.com/watch?v={e['id']}", "title": e.get("title") or "",
                      "duration": e.get("duration"), "views": e.get("view_count"),
                      "published": re.sub(r"^(\d{4})(\d{2})(\d{2})$", r"\1-\2-\3", e.get("upload_date") or "")})
    return head, items


def scan_urls(urls: list[str], cookies: str | None) -> tuple[dict, list[dict]]:
    """Each link's facts without the video: for Instagram, whose profile listing yt-dlp cannot read."""
    lst = WORK / f"_scan-{dt.datetime.now():%H%M%S}.txt"
    WORK.mkdir(exist_ok=True)
    lst.write_text("\n".join(urls) + "\n", encoding="utf-8")
    cmd = [ytdlp(), "--skip-download", "--ignore-errors", "--no-warnings", "--sleep-requests", "1", "-a", str(lst),
           "--print", "%(.{id,webpage_url,extractor_key,title,description,duration,view_count,like_count,"
                      "upload_date,uploader,uploader_url,channel_url})j"]
    cookie_file = cookies or os.environ.get("VL_COOKIES")
    if cookie_file:
        cmd[1:1] = ["--cookies", cookie_file]
    say(f"reading {len(urls)} links (about {len(urls) * 2} s)")
    out = run(cmd, capture_output=True, check=False).stdout
    lst.unlink(missing_ok=True)
    items, head = [], {}
    for line in out.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        site = (e.get("extractor_key") or "").lower()
        head = head or {"title": e.get("uploader") or "", "handle": e.get("uploader") or "",
                        "url": e.get("uploader_url") or e.get("channel_url") or "", "site": site}
        items.append({"key": f"{site}:{e['id']}", "id": e["id"], "url": e.get("webpage_url") or "",
                      "title": e.get("title") or "", "description": (e.get("description") or "")[:300],
                      "duration": e.get("duration"), "views": e.get("view_count"), "likes": e.get("like_count"),
                      "published": re.sub(r"^(\d{4})(\d{2})(\d{2})$", r"\1-\2-\3", e.get("upload_date") or "")})
    if head.get("site") == "instagram" and head.get("handle") and not head.get("url"):
        head["url"] = f"https://www.instagram.com/{head['handle']}/"
    return head, items


def fetch_triage_captions(name: str, items: list[dict], which: str) -> Path:
    """YouTube's captions (the author's, else automatic) as plain text, to judge videos before any
    download. Automatic ones mishear terms: good enough to choose, not to teach from."""
    out = WORK / "_captions" / name
    out.mkdir(parents=True, exist_ok=True)
    keys = lesson_keys()
    skipped = {s["key"] for s in read_skipped()}
    want = [it for it in items if it["key"].startswith("youtube:") and it["key"] not in keys
            and it["key"] not in skipped and not (out / f"{it['id']}.txt").is_file()]
    if which != "all":
        ids = set(which.split(","))
        want = [it for it in want if it["id"] in ids]
    if not want:
        return out
    lst = out / "_list.txt"
    lst.write_text("\n".join(it["url"] for it in want) + "\n", encoding="utf-8")
    say(f"captions of {len(want)} videos (a few seconds each)")
    run([ytdlp(), "--skip-download", "--ignore-errors", "--no-warnings", "--write-subs", "--write-auto-subs",
         "--sub-langs", "en", "--sub-format", "vtt", "--sleep-subtitles", "2", "--sleep-requests", "1",
         "-o", str(out / "%(id)s.%(ext)s"), "-a", str(lst)], check=False)
    lst.unlink(missing_ok=True)
    for vtt in out.glob("*.vtt"):
        vid = vtt.name.split(".")[0]
        lines = [f"[{mmss(s['start'])}] {s['text']}" for s in read_vtt(vtt)]
        (out / f"{vid}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        vtt.unlink()
    return out


def cmd_scan(args) -> None:
    src = args.channel
    if re.match(r"https?://", src) and "instagram.com" in src and not re.search(r"/(reels?|p)/", src):
        raise SystemExit("yt-dlp cannot list an Instagram profile. Collect the profile's /reel/ links in "
                         "a browser (README, 'Channels'), save them one a line, and scan that file.")
    if re.match(r"https?://", src):
        head, items = scan_youtube(src) if re.search(r"youtube\.com|youtu\.be", src) else scan_urls([src], args.cookies)
    else:
        urls = [u for u in expand_sources(["@" + src]) if re.match(r"https?://", u)]
        head, items = scan_urls(urls, args.cookies)
    name = args.name or slugify(f"{head.get('site', '')}-{(head.get('handle') or '').lstrip('@')}", 60)
    CHANNELS.mkdir(exist_ok=True)
    js = CHANNELS / f"{name}.json"
    old = json.loads(js.read_text(encoding="utf-8")) if js.is_file() else {}
    seen = {it["key"] for it in items}
    items += [it for it in old.get("items", []) if it["key"] not in seen]
    ch = {"name": name, "title": head.get("title") or old.get("title", ""),
          "url": head.get("url") or old.get("url", ""), "site": head.get("site", ""),
          "scanned": dt.date.today().isoformat(), "items": items}
    with Lock(LIBRARY / ".add.lock"):
        if has_remote():
            git("pull", "--ff-only", "--quiet")
        write_json(js, ch)
        rebuild_channels()
        pushed = commit_and_push(f"channel {name}: {len(items)} videos", channel_paths())
    say(f"{len(items)} videos: {js.with_suffix('.md')}" + ("" if pushed else "  (not pushed yet)"))
    if args.captions:
        folder = fetch_triage_captions(name, items, args.captions)
        say(f"captions to read: {folder}")


def folder_age_days(path: Path) -> float:
    newest = max((p.stat().st_mtime for p in path.rglob("*")), default=path.stat().st_mtime)
    return (dt.datetime.now().timestamp() - newest) / 86400


def folder_mb(path: Path) -> float:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) / 1e6


def cmd_clean(args) -> None:
    """Downloaded videos are only working material: `add` and `skip` delete theirs; this deletes the
    rest, a folder untouched for some days (another session may still be writing a fresh one)."""
    if args.works:
        targets = [Path(w) for w in args.works]
    else:
        targets = [d for d in sorted(WORK.iterdir()) if d.is_dir() and folder_age_days(d) >= args.days] \
            if WORK.is_dir() else []
    freed = 0.0
    for d in targets:
        if not d.is_dir():
            continue
        mb = folder_mb(d)
        if args.dry_run:
            say(f"would delete {d.name} ({mb:.0f} MB, untouched {folder_age_days(d):.1f} days)")
            continue
        shutil.rmtree(d, ignore_errors=True)
        freed += mb
        say(f"deleted {d.name} ({mb:.0f} MB)")
    left = [d for d in WORK.iterdir() if d.is_dir()] if WORK.is_dir() else []
    say(f"freed {freed:.0f} MB; work/ still holds {len(left)} folders, "
        f"{sum(folder_mb(d) for d in left):.0f} MB")


def cmd_init(args) -> None:
    """A new, empty library: the folder, a git repository, .gitignore, vl.toml and an empty index."""
    folder = Path(args.dir).resolve()
    if (folder / "INDEX.md").is_file() or (folder / "lessons.json").is_file():
        raise SystemExit(f"{folder} already holds a library")
    folder.mkdir(parents=True, exist_ok=True)
    if git_top(folder) is None:
        run(["git", "init", "--quiet", str(folder)])
    ignore = folder / ".gitignore"
    have = ignore.read_text(encoding="utf-8").splitlines() if ignore.is_file() else []
    need = [line for line in ("work/", "vl.local.toml", ".add.lock") if line not in have]
    if need:
        ignore.write_text("\n".join(have + need) + "\n", encoding="utf-8")
    if not (folder / "vl.toml").is_file():
        (folder / "vl.toml").write_text(
            "# This library's settings. Paths and a phone for one computer go in vl.local.toml, which\n"
            "# git ignores.\n#\n"
            "# The repository's web address, for the lesson links in INDEX.md and lessons.json, like\n"
            '# "https://github.com/you/my-lessons". Empty: no links.\n'
            'repository = ""\n', encoding="utf-8")
    (folder / "lessons").mkdir(exist_ok=True)
    use_library(folder)
    cmd_index()
    say(f"a new library: {folder}")
    say(f"  use it with `vl --library {folder} fetch ...`, or set VL_LIBRARY")


# ----------------------------------------------------------------------------- doctor


def cmd_doctor(args) -> None:
    ok = True
    if WORK.is_dir():
        dirs = [d for d in WORK.iterdir() if d.is_dir()]
        say(f"    work/: {len(dirs)} folders, {sum(folder_mb(d) for d in dirs):.0f} MB "
            "(`vl clean` deletes the stale ones)")
    say(f"    library: {LIBRARY}")
    for name, cmd in (("yt-dlp", [ytdlp(), "--version"]), ("ffmpeg", ["ffmpeg", "-version"]),
                      ("ffprobe", ["ffprobe", "-version"]), ("adb", [adb_path(), "version"])):
        try:
            out = run(cmd, capture_output=True).stdout.splitlines()[0]
            say(f"ok  {name}: {out}")
        except Exception as e:
            ok = False
            say(f"--  {name}: {e}")
    say(f"    graphics card free memory: {gpu_free_mb()} MB (Whisper uses the card from 3500 MB)")
    try:
        add_cuda_dll_dirs()
        import ctranslate2
        say(f"ok  ctranslate2 {ctranslate2.__version__}, CUDA devices: {ctranslate2.get_cuda_device_count()}")
    except Exception as e:
        ok = False
        say(f"--  ctranslate2: {e}")
    sys.exit(0 if ok else 1)


# ----------------------------------------------------------------------------- main


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="vl", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--library", metavar="DIR",
                   help="the library folder (default: VL_LIBRARY, else this tool's own folder)")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="download or pull a video, transcribe it, pick frames")
    f.add_argument("sources", nargs="+", help="URL, video file, `phone` or `phone:N`")
    f.add_argument("--lang", choices=LANGS, help="the spoken language, when detection gets it wrong")
    f.add_argument("--model", default=os.environ.get("VL_WHISPER_MODEL", "large-v3"),
                   help="Whisper model (large-v3, large-v3-turbo, medium); default large-v3")
    f.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    f.add_argument("--cookies", help="a cookies.txt for sites that want a login (Instagram)")
    f.add_argument("--max-gap", type=float, default=12.0, help="at least one frame every N seconds")
    f.add_argument("--threshold", type=float, default=0.003,
                   help="share of pixels that must change to count as a change (0.003)")
    f.add_argument("--frames-only", action="store_true",
                   help="pick the frames again in an existing work folder, keep the transcript")
    f.add_argument("--whisper", action="store_true",
                   help="recognise the speech even when the author uploaded captions")
    f.add_argument("--force", action="store_true",
                   help="download a link that is already a lesson, skipped, or fetched")
    f.set_defaults(func=cmd_fetch)

    a = sub.add_parser("add", help="file a work folder as the next lesson, commit and push")
    a.add_argument("work")
    a.add_argument("--keep", action="store_true", help="keep the work folder")
    a.add_argument("--no-push", action="store_true")
    a.set_defaults(func=cmd_add)

    sk = sub.add_parser("skip", help="record videos as not worth a lesson, delete their work folders")
    sk.add_argument("sources", nargs="+", help="work folders or links")
    sk.add_argument("--reason", required=True, help="one line: why it is not a lesson")
    sk.set_defaults(func=cmd_skip)

    sc = sub.add_parser("scan", help="list a channel's videos into channels/NAME.md and .json")
    sc.add_argument("channel", help="a YouTube channel or playlist URL, or a file of video links")
    sc.add_argument("--name", help="the channel file's name (default: site-handle)")
    sc.add_argument("--captions", metavar="all|ID,ID",
                    help="also fetch YouTube's captions as text into work/_captions/NAME/, to choose videos")
    sc.add_argument("--cookies", help="a cookies.txt for sites that want a login")
    sc.set_defaults(func=cmd_scan)

    cl = sub.add_parser("clean", help="delete work folders: the ones named, or all untouched for --days")
    cl.add_argument("works", nargs="*")
    cl.add_argument("--days", type=float, default=3.0)
    cl.add_argument("--dry-run", action="store_true")
    cl.set_defaults(func=cmd_clean)

    fr = sub.add_parser("frame", help="one frame at full size, to read code or small text")
    fr.add_argument("work")
    fr.add_argument("at", type=float, help="seconds")
    fr.add_argument("--crop", help="x,y,w,h in video pixels")
    fr.set_defaults(func=cmd_frame)

    pl = sub.add_parser("phone", help="list the newest videos on the phone")
    pl.add_argument("count", nargs="?", type=int, default=10)
    pl.set_defaults(func=cmd_phone_list)

    w = sub.add_parser("where", help="the file of lesson N")
    w.add_argument("number", type=int)
    w.set_defaults(func=cmd_where)

    sub.add_parser("index", help="rebuild INDEX.md and lessons.json").set_defaults(func=cmd_index)
    it = sub.add_parser("init", help="make a new, empty library in DIR")
    it.add_argument("dir")
    it.set_defaults(func=cmd_init)
    sub.add_parser("doctor", help="check the tools").set_defaults(func=cmd_doctor)

    args = p.parse_args()
    use_library(Path(args.library or os.environ.get("VL_LIBRARY") or TOOL))
    args.func(args)


if __name__ == "__main__":
    main()
