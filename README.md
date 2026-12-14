# video-to-lesson

Turns a video about making games (YouTube, Instagram, any site yt-dlp reads, a file, or a video on
an Android phone) into a **lesson**: a Markdown file an AI coding agent can read and act on, with
the key frames, the code shown on screen, the numbers and claims, and notes on applying it to your
game. The lessons live in a library, numbered, so any project's session can open "lesson 7".

The speech is recognised on your computer (faster-whisper, Whisper large-v3, English, Ukrainian
and Russian), on the graphics card when it has room, else on the processor. Nothing is sent to a
paid service; no account is needed for YouTube or a public Instagram reel. The lesson itself is
written by the agent you already use (it reads the transcript and the frames), so there is no API
key in any script.

## An example

[`examples/library/`](examples/library/INDEX.md) is a library with one lesson, made with this
tool from our own short video about the seven kinds of layers in Godot: the
[lesson](examples/library/lessons/0001-godot-seven-kinds-of-layers/lesson.md), its frames, the
transcript and the source. That is what `add` files for every video.

<img src="examples/library/lessons/0001-godot-seven-kinds-of-layers/frames/room-layer-code.jpg" width="300" alt="A frame of the example lesson: two lines of GDScript that keep the moonlight out of one room">

## How it works

1. `vl fetch <link>` downloads the video into `work/<name>/`, writes `transcript.md` (the speech
   with timestamps, plus the text under the video), picks candidate frames (the last steady
   picture before each change, at least one every 12 s) and lays them out on contact sheets.
2. Your agent reads the transcript and the sheets, opens frames in full where code is on screen,
   and fills `lesson.md` from `templates/lesson.md`: what the video teaches step by step, the
   code copied from the frames, the numbers, when it pays, and its own notes, marked as its own.
   [`AGENTS.md`](AGENTS.md) tells it how; most agents read that file by themselves.
3. `vl add work/<name>` checks the lesson, takes the next number, cuts the frames the lesson
   names from the video, writes `lessons/NNNN-<slug>/` (`lesson.md`, `transcript.md`,
   `source.json`, `frames/`), rebuilds `INDEX.md` and `lessons.json`, commits and pushes, and
   deletes the work folder with the video.

## Setup

Python 3.12 through [uv](https://docs.astral.sh/uv/), [ffmpeg](https://ffmpeg.org/) and
[yt-dlp](https://github.com/yt-dlp/yt-dlp) on PATH, and for phone videos the Android SDK's adb.
On Windows (PowerShell):

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
pwsh vl.ps1 doctor
```

On macOS or Linux:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
./vl doctor
```

The Whisper model (about 3 GB) is downloaded on the first run into the Hugging Face cache
(`~/.cache/huggingface`). Whisper uses an NVIDIA card with 3.5 GB free, else the processor.

## Use

`vl` below is `./vl` (macOS, Linux, Git Bash) or `pwsh vl.ps1` (PowerShell).

```sh
vl fetch https://www.youtube.com/watch?v=...     # or an Instagram reel link
vl fetch phone:2                                 # the two newest videos on the phone
vl fetch ~/clips/talk.mp4                        # a file
vl phone                                         # list the phone's newest videos
```

`fetch` makes `work/<name>/` with `video.mp4`, `transcript.md`, candidate frames in `frames/`
(named by second), contact sheets in `sheets/`, a `lesson.md` copied from the template, and
`NEXT.md` with the steps. Then the agent:

1. reads `transcript.md` and the sheets, opens frames in full where code or text is on screen
   (`vl frame work/<name> 41.5` cuts any moment at full size, `--crop x,y,w,h` to zoom);
2. fills `lesson.md`: the front matter (title, slug, summary, tags, `[[frames]]` with `at` in
   seconds and an optional `crop`) and the body, keeping what the video says apart from its own
   notes;
3. runs `vl add work/<name>` (`--keep` keeps the work folder, `--no-push` does not push).

Options of `fetch`: `--lang en|uk|ru` when the language is detected wrong (Whisper confuses
Ukrainian and Russian; the transcript says when they scored close), `--model large-v3-turbo`
for speed, `--device cpu`, `--cookies file.txt` for a site that wants a login, `--whisper` to
recognise the speech even when the author uploaded captions, `--force` to fetch a link again.

`fetch` takes many sources at once, or `@list.txt` (a link a line; `#` lines are notes). It
loads Whisper once for the batch, goes on past a video that fails, and passes over a link that
is already a lesson, was skipped, or is already in a work folder.

**Speech from YouTube.** When the author uploaded captions (in English, Ukrainian or Russian),
`fetch` uses them instead of Whisper: a person wrote them, and it saves the minutes of
recognition. YouTube's automatic captions are not used for a lesson: Whisper large-v3 hears
technical words better. They serve one purpose, choosing videos from a channel (below).

`vl where 12` prints lesson 12's file; `vl index` rebuilds the index.

## Your library

The lessons, `INDEX.md`, `lessons.json`, `channels/`, `skipped.json` and `work/` belong to a
library. By default the library is this folder. To keep your lessons apart from the tool (a
private repository of their own, say), make one and name it:

```sh
vl init ~/my-lessons                       # a git repository with .gitignore, vl.toml, an empty index
vl --library ~/my-lessons fetch <link>     # or set VL_LIBRARY=~/my-lessons once
```

`add`, `skip` and `scan` commit in the library's repository and push when it has a remote.

### Settings

`vl.toml` in the library (kept in git) and `vl.local.toml` beside it (this computer only, ignored
by git) hold the settings; an environment variable overrides both.

| Setting | Variable | What |
| --- | --- | --- |
| `repository` | `VL_REPO_URL` | the library repository's web address, for the links in `INDEX.md` and `lessons.json` |
| `ytdlp` | `VL_YTDLP` | the yt-dlp program, when it is not on PATH |
| `adb` | `VL_ADB` | the adb program, when it is not on PATH or in `ANDROID_HOME` |
| `phone` | `VL_PHONE_SERIAL` | the phone's serial (`adb devices -l`), needed when more than one device is connected |
| | `VL_LIBRARY` | the library folder, like `--library` |
| | `VL_COOKIES` | a cookies file, like `--cookies` |
| | `VL_WHISPER_MODEL` | the Whisper model, like `--model` |

## Channels

Sometimes a whole channel is worth a look. Not every video is worth a lesson, so a channel goes
through a funnel, cheapest step first. Everything up to the lesson runs on your computer for
free; writing a lesson is the one step that costs the agent's tokens.

1. **List it.** `vl scan https://www.youtube.com/@handle` writes `channels/youtube-handle.json`
   (every video: title, length, views, date when YouTube gives it) and
   `channels/youtube-handle.md`: notes written by hand at the top, then the list with each
   video's status (lesson N, skipped and why, or blank). `scan` again adds new videos and keeps
   the notes. Instagram: yt-dlp cannot list a profile, so open `instagram.com/<handle>/reels/`
   in a browser, scroll, collect the `/reel/` links (`a[href*="/reel/"]`), save them a line each,
   and run `vl scan <file> --name instagram-<handle>` (each reel's date and caption, a couple of
   seconds a reel).
2. **Choose by title.** Most videos are judged by their title and length against what your games
   need. Write the reasons in the notes at the top of the channel's file.
3. **Choose by captions,** for the unclear ones on YouTube: `vl scan <url> --captions ID,ID` (or
   `all`) saves YouTube's captions as text in `work/_captions/<name>/`, a few seconds a video,
   with pauses so YouTube does not refuse.
4. **Fetch the chosen ones** (`vl fetch @list.txt`), write their lessons, `add` each.
5. **Skip** a fetched video that turned out not worth a lesson:
   `vl skip work/<name> --reason "a devlog clip, no technique"`. It goes into `skipped.json` and
   the channel's list, and its work folder (the video) is deleted.

## Cleaning up

A downloaded video is working material, never kept: `add` and `skip` delete their work folder,
and `vl clean` deletes every work folder untouched for 3 days (`--days N`, `--dry-run`;
`clean work/<name>` deletes one now). `doctor` shows how much `work/` holds.

## Instagram

A public reel downloads without a login. When Instagram starts asking for one, use a separate
account made for this, never your own browser's cookies: export its cookies to a file once and
pass `--cookies` (or set `VL_COOKIES`). The file is a login: keep it out of git and out of chat.

A screen recording from the phone has Instagram's buttons over the picture. When the lesson
names the original reel (`original_url`), fetching the reel itself gives clean frames.

## What is kept, and copyright

A lesson keeps the transcript, a few frames and the link, never the video itself, and credits
its author and source. Lessons about other people's videos are study notes: keep that library
private (a private repository, `vl init`), and do not publish their transcripts or frames.
Nothing from a lesson goes into a game or a store page as is; the code shown on screen is the
author's, so a game rewrites the idea in its own code. Downloading must be allowed by the site's
terms and the author; this tool is for videos you may watch and study.

The example lesson is made from our own video, which is why it can be public.

## Files

| Path | What |
| --- | --- |
| `vl.py`, `vl`, `vl.ps1` | the tool and its launchers |
| `vl.toml` | the settings of this folder's library |
| `templates/lesson.md` | the shape of a lesson |
| `AGENTS.md` | how an agent reads and makes lessons |
| `examples/library/` | a library with one lesson, made from our own video |
| `lessons/NNNN-slug/` | one lesson: `lesson.md`, `transcript.md`, `source.json`, `frames/` |
| `INDEX.md`, `lessons.json` | the list of lessons, rebuilt by `add` |
| `channels/NAME.md`, `.json` | a channel's videos and their status; notes by hand at the top of the `.md` |
| `skipped.json` | videos looked at and judged not worth a lesson, with the reason |
| `docs/TOOLING.md` | the tools under it, versions, licences, what was learned |
| `tests/` | `python -m unittest discover -s tests` (ffmpeg, NumPy and Pillow; no Whisper) |

## Licence

MIT, see [`LICENSE`](LICENSE). The tools it runs have their own licences (`docs/TOOLING.md`).
