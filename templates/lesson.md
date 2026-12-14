+++
# Fill every {{...}}; `vl add` refuses the lesson while one is left. Write in English.
title = "{{What the technique does, in plain words, under 70 characters}}"
slug = "{{lowercase-words-with-hyphens}}"
summary = "{{One line: the trick and its gain, with the video's own number if it has one}}"
tags = ["{{rendering}}", "{{instancing}}"]
# The author's name or handle, when the source does not give it (a phone recording).
author = ""
# The original post when the video is a recording of it (a phone screen recording of a reel).
original_url = ""

# One entry per picture the body shows. `at` is seconds into the video; `crop = [x, y, w, h]`
# in video pixels cuts away an app's frame. Take the moment the picture is complete.
[[frames]]
at = 0.0
name = "{{overview}}"
+++

# {{Title}}

> Lesson from a video, written for an AI that will apply it to a game. What the video says and
> shows is kept apart from what the writer of this lesson adds (the "Notes" sections). The
> transcript (`transcript.md`) and the source (`source.json`) are beside this file.

## In short

{{Three to five sentences: the problem, the trick, what it costs, what it gains. Numbers from the
video, marked as the video's claims.}}

## What the video teaches

{{The mechanism step by step, in the video's order, with its timestamps like (1:23). Show each
key picture where it explains something:}}

![{{caption}}](frames/{{overview}}.jpg)

{{Code shown on screen, copied exactly from the frames into fenced blocks with the language
named. Say where a line was cut off or unreadable instead of guessing it.}}

## Numbers and claims

{{A list: each number or claim from the video (instance counts, memory, frame times, draw
calls), with its timestamp, and whether the video shows it measured or only states it.}}

## When to use it, and when not

{{Conditions where it pays and where it does not, as the video gives them. Then, marked as the
writer's, what else limits it (platforms, mobile GPUs, engine support).}}

## Notes for applying it

{{The writer's notes, not the video's: how this maps to Godot 4 (and other engines if named),
the closest built-in features, what to measure before and after, a first small experiment.
Mark guesses as guesses.}}

## Open questions

{{What the video leaves out or what is unclear, so the reader checks it before building.}}

## Timeline

{{A short list of the video's parts: (0:00) topic, (0:35) topic, ...}}
