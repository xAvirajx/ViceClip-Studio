# Sunehri Edit Kit

Made by **Sahil Sharma**. Free for my community.

Type a prompt, get a finished, professionally edited video. Reels, YouTube edits, SaaS and product films,
explainers and special looks, built by Claude Code with [HyperFrames](https://github.com/heygen-com/hyperframes).
No editing experience needed. Works on Mac and Windows.

**Install:** read `START HERE.txt` (double-click installer, then the self-test).
**Start editing:** `/sunehri-edit` in Claude Code.

## The core kit

| Skill | What it does |
|---|---|
| `/sunehri-edit` | **Start here.** One command: checks your setup, picks the right skill, storyboards, builds, adds sound, runs QA |
| `/sunehri-director` | the full editing pipeline with 11 styles (Creator Explainer, SaaS, Motion Graphics, Vox, Ali Abdaal, Real Estate, Construction, Gadzhi, Bold Impact, Podcast, Finance) |
| `/sunehri-reels` | 9:16 Reels / TikTok / Shorts from talking-head footage |
| `/sunehri-youtube` | 16:9 YouTube edits: kinetic key words, smooth zooms, side cards, charts |
| `/sunehri-saas` | product / SaaS / agency promos built from a prompt, no footage needed |
| `/sunehri-fx` | the build engine: MotionKit + CreatorFX effects, project scaffold, Premiere-safe export |
| `/sunehri-theme` | colours and fonts: the client's brand kit, your own, or designed from the footage |
| `/sunehri-sound` | SFX on the exact frame at -17 dB, a soft music bed under the voice, -14 LUFS mix |
| `/sunehri-qa` | format, loudness, sync and frame checks before delivery |

## Extra skills

| Skill | What it does |
|---|---|
| `/sunehri-product-launch-video`, `/sunehri-pr-to-video` | launch videos from a website or a code change |
| `/sunehri-faceless-explainer`, `/sunehri-vox-director`, `/sunehri-slideshow` | explainers from text, Vox-style docs, slide videos |
| `/sunehri-video-clone` | copy the look of a reference video: `/sunehri-anime-cel`, `/sunehri-pixel-art`, `/sunehri-whiteboard`, `/sunehri-paper-cutout`, `/sunehri-crayon-storybook`, `/sunehri-painted-animation`, `/sunehri-blender-product-film` |
| `/sunehri-embedded-captions`, `/sunehri-captions-overlay`, `/sunehri-talking-head-recut` | captions and talking-head recuts |
| `/sunehri-video-shotcraft`, `/sunehri-cut-the-curve`, `/sunehri-seam-craft`, `/sunehri-motion-doctrine`, `/sunehri-motion-graphics`, `/sunehri-oversized-cursor` | camera moves, transitions and motion rules |
| `/sunehri-threejs-animation`, `/sunehri-particle-system`, `/sunehri-shader-glsl` | 3D, particles and shaders |
| `/sunehri-music-to-video`, `/sunehri-general-video`, `/sunehri-remotion-to-hyperframes`, `/sunehri-figma`, `/sunehri-ffmpeg`, `/sunehri-frontend-design` | music videos, free-form builds, imports and tools |

## House rules built in
Kinetic typography only (no boxed captions), nothing on the face, every visual matches the words, smooth zooms
instead of jump cuts, human typography, client work in the client's brand only, no invented numbers,
free fonts and code-made audio so everything is safe to post.

## Requirements
Claude Code (Pro or Max plan), Node.js 22+, FFmpeg, Python 3.9+ with Pillow and NumPy.
HyperFrames runs through `npx hyperframes` and downloads itself.

## Also works as a Claude Code plugin
```
/plugin marketplace add /path/to/Sunehri-Edit-Kit
/plugin install sunehri-edit
```

## Credits
The core kit is by Sahil Sharma (MIT). The extra skills are open-source work by other creators, renamed and adapted
for this kit. Their authors and licences are listed in `CREDITS.md` and the `licenses` folder.
