# Tooling

What the tool stands on, at which version and licence, and what was learned setting it up.
All of it is free, open or freely redistributable, needs no account, and runs on your computer.

| Tool | Version | Licence | Use |
| --- | --- | --- | --- |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 2026.10.26 | Unlicense | downloads from YouTube, Instagram and other sites |
| [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) | 8.1.2 full build (winget) | GPL | audio for Whisper, frame sampling, frame cuts |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | 1.2.1 | MIT | speech recognition |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2) | 4.8.5 | MIT | runs Whisper on the graphics card or the processor |
| Whisper large-v3, CTranslate2 conversion `Systran/faster-whisper-large-v3` | | MIT | the model, about 3 GB, in the Hugging Face cache |
| NVIDIA cuBLAS 12.9 and cuDNN 9.28 wheels | see `requirements.txt` | NVIDIA's licence, free | the graphics card for CTranslate2 |
| Pillow, NumPy | 13.0.0, 2.5.5 | MIT-CMU, BSD | frame differences, contact sheets |
| adb (Android SDK platform-tools) | 1.0.41 | Apache 2.0 | videos from an Android phone |

Pinned in `requirements.txt`. Update one only after reading what changed in it.

## Choices (prior art, 2026-11-29)

- **Speech: faster-whisper, or the captions the author uploaded.** Instagram has no captions;
  YouTube's automatic ones have no punctuation and mishear terms ("ace rolla" for Acerola), so
  they only help choose videos from a channel. Captions an author uploaded are read instead of
  Whisper: faster, and a person wrote them. WhisperX adds word timing
  and speakers, which a lesson does not need. large-v3 by default for Ukrainian and Russian
  quality; `--model large-v3-turbo` is faster and weaker outside English.
- **Frames: a frame-difference pick of our own**, not PySceneDetect. Tutorial videos build a
  slide up piece by piece; the useful frame is the last steady one before the next change, plus
  one every 12 s while the camera moves. That is 30 lines over ffmpeg's samples.
- **No OCR.** The lesson writer (a multimodal model) reads code and diagrams from the frames
  better than an OCR engine reads small code fonts, and checks it against the speech.
- **The lesson is written by the agent's session, not a script calling a model's API.** No API
  key in any script, and the agent can look again at a frame when it is unsure.

## Lessons

- PyAV 19 dropped `metadata_errors`, which faster-whisper 1.2.1's `decode_audio` passes: the
  audio is decoded with ffmpeg into a NumPy array instead.
- `adb start-server` leaves a server that holds a captured pipe open, so a Python
  `capture_output` call on it never returns: start it with the output sent nowhere.
- On the phone, `find /sdcard ...` does not descend (`/sdcard` is a symlink); name the folders
  under it. One `find ... -exec stat {} +` lists the videos in seconds, a shell loop over the
  camera folder took minutes.
- yt-dlp's Instagram profile listing is broken (2026-11), but a single public reel downloads
  without a login, 1080x1920 with sound.
- A format filter `height<=1080` drops a portrait reel's 1080x1920 stream and leaves 540x960,
  too small for code on screen; `-S res:1080` sorts by the shorter side and takes 1080x1920 for a
  reel and 1920x1080 for YouTube.
- Whisper on the graphics card needs about 3.5 GB free; on a 6 GB laptop card other jobs often
  hold part of it, so the tool checks the free memory and falls back to the processor.
- An Instagram profile's reels list is read in a browser: scroll
  `instagram.com/<handle>/reels/` and collect `a[href*="/reel/"]`. 77 reels came in one pass of
  about 20 scrolls (2026-11-29). yt-dlp then reads each reel's date and caption without a login.
- YouTube's automatic captions roll: each cue repeats the line before it. Dropping a line equal
  to the last one gives clean text.
- A YouTube ID is case sensitive, and a work folder's name is lowercased: take the ID from the
  folder's `source.json`, not its name.
- A caption that YouTube refuses (429) fails yt-dlp's exit code while the video is fine, so
  `fetch` judges by the files it left.
- A reel with music and no voice gets a random language from Whisper ("nn", Norwegian Nynorsk, at
  0.69 on a reel with music only), and then whole lines invented over the music. Detection now keeps
  to English, Ukrainian and Russian; when the top guess is another language the transcript says
  it is probably music, and each line Whisper itself rates as likely not speech
  (`no_speech_prob` 0.5 or more) is marked `(?)`.
