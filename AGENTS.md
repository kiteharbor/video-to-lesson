# Instructions for an AI coding agent

This repository turns a video about making games into a lesson: a Markdown file that you, or
another agent later, can read and act on. `README.md` has the commands and the setup; this file
is the short way to do the two jobs a person will ask of you. Run the commands as `./vl ...`
(macOS, Linux, Git Bash) or `pwsh vl.ps1 ...` (PowerShell); `vl` below means either.

## Reading a lesson

The person says "look at lesson 12" or gives a link to one.

1. If the library is a git repository with a remote, `git pull --ff-only --quiet` first: other
   sessions add lessons.
2. Find it: `vl where 12`, or the folder `lessons/0012-*/`. A link to
   `.../lessons/0012-.../lesson.md` on the repository's site is the same lesson.
3. Read `lesson.md` and look at the frames it shows. Open `transcript.md` only to check a detail.
   The lesson keeps what the video says apart from its writer's notes; trust the first more.
4. Answer for the project you are in: what of it applies, the engine's closest feature, what it
   would cost and gain on the target devices, and a first small measured experiment. The code
   on screen is the video author's: rewrite the idea in the project's own code, never paste it.

Before rendering, draw-call, memory or frame-time work in a game, grep the library's `INDEX.md`
for a lesson on it; it is one small file.

## Making a lesson

The person sends a link (YouTube, an Instagram reel, anything yt-dlp reads), a file, or says to
take the newest video from their phone (`phone`, or `phone:2` for the two newest).

1. `vl fetch <url | file | phone | phone:N>`, in the background for anything over a few minutes.
   It downloads or pulls the video, recognises the speech on this computer (Whisper large-v3:
   English, Ukrainian, Russian) or takes the captions the author uploaded, and picks candidate
   frames, into `work/<name>/`. Its `NEXT.md` lists what it made.
2. Read `transcript.md` and every contact sheet in `sheets/`. Open a candidate frame in full
   where code or small text is on screen; `vl frame work/<name> <seconds> [--crop x,y,w,h]` cuts
   any other moment. Copy code exactly, and say where it is cut off rather than guess.
3. Fill `work/<name>/lesson.md`. It starts as the template, and every `{{...}}` must go: front
   matter with `title`, `slug`, `summary`, `tags`, `author` and `original_url` when the source
   does not give them (a phone recording of a reel: find the reel), and one `[[frames]]` entry
   per picture the body shows (`at` in seconds, the moment the picture is complete; `crop` to
   cut an app's buttons away). Write in English, for an AI reader: the mechanism step by step
   with timestamps, the code, the numbers and whether they were shown or only said, when it
   pays, then your own notes for the engine, marked as yours.
4. `vl add work/<name>`: it checks the lesson, takes the next number, cuts the frames, writes
   the index, commits and pushes, deletes the work folder, and prints where the lesson is.
5. Answer the person short: the number, the title, the link, and two or three lines on what it
   teaches.

A video already filed: `fetch` says "already lesson N" and passes it over. Two sessions may
fetch at once (each video has its own work folder); `add` takes a lock.

YouTube's automatic captions are never a lesson's speech (they mishear technical words); they
only help choose videos from a channel.

## A whole channel

A channel goes through a funnel, cheapest step first; the README's "Channels" has the commands.
List it with `vl scan`, choose by title and length against what the person's games need, read
the captions of the unclear ones (`scan --captions`), then fetch the chosen ones and write a
lesson for each. A fetched video that is not worth a lesson: `vl skip work/<name> --reason "..."`.
Write the choice and its reasons in the notes at the top of the channel's `.md`. Fetching runs
on this computer for free; writing a lesson costs tokens, so show a big channel's shortlist to
the person before writing its lessons.

## Rules

- A downloaded video is working material: never commit it. `add` and `skip` delete their work
  folder; `vl clean` deletes the stale ones.
- A lesson is a study note on someone else's work. It credits the author and links the source.
  Keep a library of other people's videos private, and never put a transcript, a frame or the
  author's code into a game, a store page or a public post.
- A cookies file for a site that wants a login is a login: keep it out of git and out of chat.
