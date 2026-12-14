"""Tests of vl: the pure parts, and a whole lesson from a made-up silent video (needs ffmpeg,
NumPy and Pillow, not Whisper). Run: python -m unittest discover -s tests"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL))
import vl  # noqa: E402

HAVE_MEDIA = bool(shutil.which("ffmpeg") and shutil.which("ffprobe")
                  and importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"))

GOOD_LESSON = """+++
title = "Colour cards"
slug = "colour-cards"
summary = "Three colour cards, one after another"
tags = ["test"]
author = "Test"

[[frames]]
at = 1.5
name = "red-card"
+++

# Colour cards

![The red card](frames/red-card.jpg)
"""


def git_env() -> dict:
    return dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.com",
                GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.com", PYTHONUTF8="1")


def vl_run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in git_env().items() if not k.startswith("VL_")}
    out = subprocess.run([sys.executable, str(TOOL / "vl.py"), *args], cwd=cwd, env=env,
                         capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        raise AssertionError(f"vl {' '.join(args)} failed:\n{out.stdout}\n{out.stderr}")
    return out


class Helpers(unittest.TestCase):
    def test_url_key_names_a_video_whatever_its_link(self):
        self.assertEqual(vl.url_key("https://www.youtube.com/watch?v=MScP3F0S3NQ&t=10"), "youtube:MScP3F0S3NQ")
        self.assertEqual(vl.url_key("https://youtu.be/MScP3F0S3NQ"), "youtube:MScP3F0S3NQ")
        self.assertEqual(vl.url_key("https://www.youtube.com/shorts/0-V2s3Kt92Q"), "youtube:0-V2s3Kt92Q")
        self.assertEqual(vl.url_key("https://www.instagram.com/reel/Dgx-Un9Nuhy/?igsh=x"), "instagram:Dgx-Un9Nuhy")
        self.assertEqual(vl.url_key("https://www.instagram.com/someone/p/Abc_123/"), "instagram:Abc_123")
        self.assertEqual(vl.url_key("https://example.com/talk/"), "https://example.com/talk")

    def test_slugify_and_mmss(self):
        self.assertEqual(vl.slugify("Godot 4: Fog & Water!"), "godot-4-fog-water")
        self.assertEqual(vl.slugify("!!!"), "video")
        self.assertEqual(vl.mmss(83.9), "1:23")
        self.assertEqual(vl.mmss(3725), "1:02:05")

    def test_toml_values_read_back(self):
        import tomllib
        text = "\n".join(f"{k} = {vl.toml_str(v)}" for k, v in
                         {"a": 'say "hi"\\', "b": 3, "c": 1.5, "d": True, "e": ["x", 2]}.items())
        self.assertEqual(tomllib.loads(text), {"a": 'say "hi"\\', "b": 3, "c": 1.5, "d": True, "e": ["x", 2]})

    def test_rolling_captions_become_sentences(self):
        vtt = ("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nthe fog is a\n\n"
               "00:00:02.000 --> 00:00:03.000\nthe fog is a\nshader on a quad.\n\n"
               "00:00:03.500 --> 00:00:05.000\nshader on a quad.\nIt costs <c>little</c>.\n")
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "video.en.vtt"
            f.write_text(vtt, encoding="utf-8")
            lines = vl.read_vtt(f)
        self.assertEqual([line["text"] for line in lines], ["the fog is a shader on a quad.", "It costs little."])
        self.assertEqual(lines[0]["start"], 0.0)

    def test_check_lesson(self):
        fm, body = vl.split_front_matter(GOOD_LESSON)
        self.assertEqual(vl.check_lesson(fm, body), [])
        template = (TOOL / "templates" / "lesson.md").read_text(encoding="utf-8")
        fm, body = vl.split_front_matter(template)
        self.assertTrue(any("placeholder" in p for p in vl.check_lesson(fm, body)))
        fm, body = vl.split_front_matter(GOOD_LESSON.replace("frames/red-card.jpg", "frames/blue-card.jpg"))
        problems = vl.check_lesson(fm, body)
        self.assertIn("frame `red-card` is never shown in the body", problems)
        self.assertIn("the body shows frames/blue-card.jpg, which no [[frames]] entry makes", problems)


class Settings(unittest.TestCase):
    def test_local_settings_and_environment_win(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp)
            subprocess.run(["git", "init", "--quiet", str(lib)], check=True)
            (lib / "vl.toml").write_text('repository = "https://example.com/me/lessons/"\nphone = "A"\n',
                                         encoding="utf-8")
            (lib / "vl.local.toml").write_text('phone = "B"\n', encoding="utf-8")
            vl.use_library(lib)
            try:
                self.assertEqual(vl.repo_url(), "https://example.com/me/lessons")
                self.assertEqual(vl.phone_serial(), "B")
                os.environ["VL_PHONE_SERIAL"] = "C"
                self.assertEqual(vl.phone_serial(), "C")
                self.assertEqual(vl.lesson_url(lib / "lessons" / "0001-x"),
                                 "https://example.com/me/lessons/blob/main/lessons/0001-x/lesson.md")
            finally:
                os.environ.pop("VL_PHONE_SERIAL", None)
                vl.use_library(vl.TOOL)

    def test_a_library_outside_the_tool_does_not_borrow_its_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "--quiet", tmp], check=True)
            vl.use_library(Path(tmp))
            try:
                self.assertEqual(vl.repo_url(), "")
                self.assertEqual(vl.lesson_url(Path(tmp) / "lessons" / "0001-x"), "")
            finally:
                vl.use_library(vl.TOOL)


@unittest.skipUnless(HAVE_MEDIA, "needs ffmpeg, NumPy and Pillow")
class WholeLesson(unittest.TestCase):
    """init, fetch a file, write the lesson, add, where: the steps a person or an agent takes."""

    def test_from_video_to_filed_lesson(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            lib = tmp / "library"
            vl_run("init", str(lib), cwd=tmp)
            self.assertTrue((lib / "INDEX.md").is_file())
            self.assertIn("work/", (lib / ".gitignore").read_text(encoding="utf-8"))

            # Three steady colour cards of 3 s each, no sound: the frame picker must find each.
            video = tmp / "Colour Cards.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=red:s=320x180:d=3,format=yuv420p", "-f", "lavfi", "-i",
                            "color=blue:s=320x180:d=3,format=yuv420p", "-f", "lavfi", "-i",
                            "color=green:s=320x180:d=3,format=yuv420p", "-filter_complex",
                            "[0][1][2]concat=n=3:v=1", "-r", "10", str(video)], check=True)
            out = vl_run("--library", str(lib), "fetch", str(video), cwd=tmp).stdout
            self.assertIn("no sound track: frames only", out)
            work = lib / "work" / "file-colour-cards"
            frames = sorted(p.name for p in (work / "frames").glob("*.jpg"))
            self.assertGreaterEqual(len(frames), 3, frames)
            self.assertTrue(list((work / "sheets").glob("sheet-*.jpg")))
            self.assertIn("{{", (work / "lesson.md").read_text(encoding="utf-8"))

            (work / "lesson.md").write_text(GOOD_LESSON, encoding="utf-8")
            vl_run("--library", str(lib), "add", str(work), cwd=tmp)
            folder = lib / "lessons" / "0001-colour-cards"
            self.assertTrue((folder / "frames" / "red-card.jpg").is_file())
            self.assertFalse(work.exists(), "add deletes the work folder")
            fm, _ = vl.split_front_matter((folder / "lesson.md").read_text(encoding="utf-8"))
            self.assertEqual((fm["number"], fm["source_kind"], fm["source_file"]),
                             (1, "file", "Colour Cards.mp4"))
            items = json.loads((lib / "lessons.json").read_text(encoding="utf-8"))
            self.assertEqual([(i["number"], i["url"]) for i in items], [(1, "")])
            self.assertIn("[Colour cards](lessons/0001-colour-cards/lesson.md)",
                          (lib / "INDEX.md").read_text(encoding="utf-8"))
            log = subprocess.run(["git", "-C", str(lib), "log", "--format=%s"], capture_output=True,
                                 text=True, check=True).stdout
            self.assertEqual(log.strip(), "lesson 1: Colour cards")
            where = vl_run("--library", str(lib), "where", "1", cwd=tmp).stdout.strip()
            self.assertEqual(Path(where), folder / "lesson.md")


class Example(unittest.TestCase):
    """The example library in this repository is a lesson as `add` writes it."""

    def test_example_lessons_are_complete(self):
        lessons = sorted((TOOL / "examples" / "library" / "lessons").glob("*/lesson.md"))
        if not lessons:
            self.skipTest("no example lesson yet")
        for f in lessons:
            fm, body = vl.split_front_matter(f.read_text(encoding="utf-8"))
            # `add` keeps the slug in the folder's name (0001-<slug>), not in the front matter.
            fm.setdefault("slug", f.parent.name.split("-", 1)[1])
            self.assertEqual(vl.check_lesson(fm, body), [], f)
            for frame in fm["frames"]:
                self.assertTrue((f.parent / "frames" / f"{frame['name']}.jpg").is_file(), frame)
            for name in ("transcript.md", "source.json"):
                self.assertTrue((f.parent / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
