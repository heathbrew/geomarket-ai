---
name: infinite-canvas-presentation
description: Build a PowerPoint (.pptx) conference or research deck as an infinite canvas (Prezi-style pan, zoom and tilt) using PowerPoint's Morph transition, with elements that fly in on each slide, number infographics, native charts, app screenshots, and a presenter-script column on every slide. Use when the user asks for an infinite canvas, morph transitions, flying elements, a zooming or Prezi-like deck, or a research/conference presentation with a speaker-notes column. Output is a real .pptx, not a web page.
---

# Infinite-canvas presentation (.pptx, Morph + fly-in)

## What it produces
- One huge canvas; **every slide is a camera view** (position, zoom, rotation) of it. Frames sit on a snake path, each tilted a few degrees. Objects keep the same `!!` name on every slide, so **PowerPoint Morph** pans, zooms and rotates them between slides.
- **Zoom-out overview slides** at section starts and one "whole journey" slide before the end.
- **Fly-in animation** (afterEffect then staggered withEffect, from left, right, top, bottom) for text, tiles and icons of the active frame. Fly-out is the morph carrying elements off-screen.
- **Right-hand presenter column** on every slide (same name on each slide, so its text cross-fades) plus the same text in the slide's speaker notes.
- Native bar charts, number tiles, icons (react-icons), tables, screenshots, GIF.

## Workflow
1. Load the `pptx` skill's gotchas first (layout, hex colors without `#`, no shared option objects). Read `anthropic-skills:pptx` for `scripts/office/validate.py`.
2. `mkdir deck && cd deck && npm init -y && npm install pptxgenjs react react-dom react-icons sharp jszip` (all are needed).
3. Copy `scripts/canvas_deck_template.js` to `build_deck.js`. It has two parts:
   - **ENGINE** (below `// CAMERA / TRANSFORM`): camera maths, culling, drawing, Morph XML, animation XML, archive clean-up. Do not edit unless fixing a bug.
   - **CONTENT** (`buildFrames`, `PLAN`, `SPEAK`): replace with the new deck. Local frame coordinates are 0..8.8 x 0..6.8 inches. Helpers: `R` rect/rounded/ellipse (optional `text`), `T` text paragraphs, `IMG`, `ICON` (circle + glyph), `CHART`, `TABLE`, `head`, `card`, `bigWord`, `say`. Mark an element `a: 1` to make it fly in. Give every element in a frame a unique `name`.
4. Edit `PLAN`: `{kind:"frame", i}` slides and `{kind:"over", set:[...], say:[...]}` overview slides (zoomed out over those frames).
5. `node build_deck.js`, then `python <pptx skill>/scripts/office/validate.py deck.pptx`.
6. **Verify in real PowerPoint** (LibreOffice ignores Morph): `scripts/qa_export.ps1` opens the file via COM, prints each slide's transition and animation count, exports PNGs. Build a contact sheet with PIL and inspect it. `scripts/qa_open.ps1 <file>` only tests that it opens.

## Rules that matter
- **Morph needs names.** Prefix every object `!!` and keep it identical across slides (`!!f{frame}_{name}`). Without it Morph guesses and often fades.
- Charts and tables cannot rotate or scale, so they appear only on the slide where the frame is upright at zoom 1 (they fade in); their card backgrounds still morph.
- Keep `PITCH_X/PITCH_Y` large (about 15 x 11.6 in) or neighbouring frames peek in beside the card.
- Post-processing inserts `<p:transition>` (inside `mc:AlternateContent`, Morph with fade fallback) and `<p:timing>` before `</p:sld>`. Do not reorder other children.
- When rebuilding the zip never call `zip.remove()` on a folder (it deletes its contents and PowerPoint reports "corrupted"). Rebuild a new JSZip from non-directory entries with `createFolders: false`.
- Fonts: Cambria headings, Calibri body. Body text 12-16 pt, titles 32 pt. Speaker column 13 pt.
- Put real numbers on slides (stat tiles, charts) and keep claims consistent with the source paper. State weak results honestly.
- Screenshots of a live app: take them in the browser at real size, save to disk, place with `IMG` (keep aspect ratio).
- Mascot or meme slides: draw an original character (see `scripts/make_dancing_mascot_gif.py`, PIL, animated GIF; PowerPoint animates GIFs in slideshow). Do not copy copyrighted memes.

## Report to the user
Say that Morph needs PowerPoint 2019/365 (older versions fall back to fade), that animations and Morph play in Slide Show mode, and where the .pptx is.
