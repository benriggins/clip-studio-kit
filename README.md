# Clip Studio: your video editor, inside Claude Code

Drop in your clips, say what you want, and get finished videos back. **Gym edits that hit on the beat. Sports, cars, events,
travel, product, before and after. Talking videos, explainers, motion graphics, 3D titles and carousels.** In your style:
it asks what you like, what you can't stand and which videos you wish you had made, then edits like that.

The tools are free and your videos stay on your computer.

## Install
1. Open **Claude Code** (the desktop app or the terminal).
2. Paste this and press Enter:

```
Install Clip Studio from https://github.com/benriggins/clip-studio-kit and set me up. Clone it into a folder called "Clip Studio" in my home folder, then follow its CLAUDE.md step by step.
```

Claude Code downloads everything (5–15 minutes, mostly downloads), then walks you through:
- **What you want to make,** who watches, and two or three videos you love. It measures them and learns their pace.
- **Your look:** colours, type, logo. No brand yet? It suggests a few.
- **Your sound:** it helps you find music you're allowed to use, or makes a beat for you.
- **Your Style Lab:** your own clips cut several ways. Mark each one *Love it*, *It's OK* or *Never*.

Your answers become **your own editing rules** (`my-studio/MY-STYLE.md`). Claude Code follows them on every video and
updates them whenever you change your mind.

## Two ways to edit

**Cut to a beat** (gym, sports, cars, events, travel, product)
```
Your clips ──► finds the best moments (the lockout, the plates landing, the goal)
           ──► maps the song: tempo, build, drop
           ──► cuts, ramps, slow motion, effects and big type, with the impact on the beat
           ──► checks every cut ──► one file with music, one without (to add a song in the app)
```
13 looks to start from, such as `dark-iron`, `phonk-red`, `raw`, `comic`, `game-day`, `night-drive`, `clean-cut` and `soft-film`. Want
something that isn't there? Describe it, or send a reference, and Claude Code builds it.

**Someone talking** (Reels, Shorts, podcasts, LinkedIn, YouTube)
```
You record ──► Claude Code cleans the sound and transcribes (on your computer)
           ──► ChatGPT picks the best moments and the order   (you paste one prompt)
           ──► Claude Code cuts, frames, captions, animates, and checks every cut
```
**Several takes?** Record as many as you like and say which parts went well. They become one clean video.

## Music, the honest way
Clip Studio never rips songs. It gives you three routes: a track you have the right to use (it keeps a record of the source and
licence), an original beat made on your computer, or an edit cut to a song you add yourself inside Instagram or TikTok.

## What you need
- **Claude Code.** Built for Opus 5.6, which looks at its own frames and writes new effects when you ask for them.
- **ChatGPT Plus,** only for talking videos. Gym edits, montages and motion graphics don't use it.
- A Mac, Windows PC or Linux machine with about 3 GB free. No GPU needed. 3D titles are an optional 400 MB extra.

## What's inside
| Folder | What it is |
|---|---|
| `CLAUDE.md` | the operating manual Claude Code follows |
| `PRODUCTION-STANDARDS.md` | the house rules for every brand: footage, voice, music, captions, slides, delivery |
| `styles/` | the looks, the editing craft, the music guide, and how to make each type of video |
| `brand/` | the interview and templates for your profile and style rules |
| `chatgpt-project/` | the ChatGPT Project for talking videos: instructions, reference files, prompts, setup guide |
| `tools/` | beat mapping, effects, moving type, 3D, transcription, rendering, captions, checks, Style Lab |
| `setup/` | installers for Mac, Windows and Linux |
| `my-studio/` | **yours**, created on first run: brand, style rules, music, own effects (its own private git repo) |
| `projects/` | your videos and exports (never uploaded) |

**Updating:** ask Claude Code to "update Clip Studio". It pulls the latest kit; your `my-studio/` and projects
are untouched.

## Built with
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) · [FFmpeg](https://ffmpeg.org) ·
[OpenCV](https://opencv.org) · [MediaPipe Selfie Segmentation](https://github.com/google-ai-edge/mediapipe) (Apache-2.0) ·
[HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0) · [GSAP](https://gsap.com) ·
[Google Fonts](https://fonts.google.com) (OFL) · [uv](https://github.com/astral-sh/uv) · optional [Blender](https://www.blender.org) (GPL).

MIT licensed. See `LICENSE`.
