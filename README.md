# Shardloom

A step-sequenced video instrument and editor for Linux, Windows, and phones and tablets (in the browser). Shardloom cuts your raw footage and photos into small random **shards**, plays them from a probability step sequencer locked to your song's beats, and lets the music's intensity and beat drive colour, palettes and effects. Add opening and closing titles, play it live, record your moves, and render frame-exact MP4s sized for YouTube or Instagram.

## Install

**Android, iPhone and iPad:** open **https://gutterwall.github.io/shardloom/** and add it to your home screen (Chrome: menu → *Add to home screen*; Safari: Share → *Add to Home Screen*). See [On phones](#on-phones).

**Windows:** download `Shardloom-…-windows-x64.zip` from [Releases](https://github.com/gutterwall/shardloom/releases), unzip it, and double-click `Shardloom.exe`.

**Linux:** download `Shardloom-…-linux-x64.tar.gz` from [Releases](https://github.com/gutterwall/shardloom/releases), then:

```sh
tar xzf Shardloom-*-linux-x64.tar.gz
Shardloom/install.sh        # into ~/.local, with a menu entry and the `shardloom` command
```

Releases after v0.6.1 are built by CI from the tagged commit, and each download carries a GitHub build provenance attestation and a checksum:

```sh
gh attestation verify Shardloom-*-linux-x64.tar.gz --repo gutterwall/shardloom
sha256sum -c Shardloom-*-linux-x64.tar.gz.sha256
```

Built on Ubuntu 22.04, so it runs on that and newer distributions (glibc 2.35+). `Shardloom/install.sh --remove` uninstalls it.

**From source** (Linux, or Windows with Python 3.11+): everything installs with pip. Video goes through FFmpeg (PyAV) and sound through miniaudio, and you need OpenGL 3.3.

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/shardloom          # the editor
```

## The editor

Run `shardloom` with no arguments (or double-click `Shardloom.exe`) and make a new project. The window has two workspaces, switched at the top:

**Edit**
- **Media:** choose the song (WAV, MP3, FLAC, …) and add videos and photos to cut from. For each video, set its share of the cuts and use only part of it (from / to), or press **Trim...** (or double-click its picture) to choose the parts in the trim editor. Each photo becomes one or more shards: still, slow zoom in or out, or a pan. Choose which layers each file plays in. Set the number and length of the shards, the seed and the shard detail, then press **Cut shards**. While it cuts, the button becomes **Cancel**, which stops at once and keeps the shards you had. Shards are cut only when you press the button, never by themselves when a project opens.
- **Trim editor:** watch one video and mark the parts shards are cut from, as many as you like. It plays and scrubs the video (without sound) over a strip of its frames, where the parts in use are outlined and the rest is dimmed. Drag a part's ends on the strip, or move the playhead and press **Set start** (I) or **Set stop** (O): the playhead becomes the start or stop of the part it's in, or of a new part. **Add part** (A) adds one at the playhead, **Delete part** removes the selected one and **Whole video** goes back to using all of it. Each part has its own play button, and Left and Right step a frame (Shift: a second). Each part is cut from as if it were a video of its own, so a longer part gets more of the cuts. A part shorter than the shortest shard is skipped (the editor says so). On phones it's the same, with **Trim…** under each video.
- **Preview:** the finished video, with its titles and fades, in the output's shape.
- **Timeline:** title cards, titles over the picture and the song section. Click to move the playhead. Drag the blue ends of the song strip to use only part of the song.
- **Video settings:**
  - **Format:** YouTube (720p, 1080p, 1440p, 4K, Shorts), Instagram (Reel/Story 9:16, feed 4:5, square, landscape), TikTok or a custom size; frame rate; quality; song section; fade in and out.
  - **Titles:** text and subtitle, at the start or end, over the picture or on their own card before or after the song. Each has a position, size, colour, font, shadow, fade, and a background colour or picture.
  - **Render:** render the current size, or several sizes one after the other into `renders/`.
- **Shard effects** (beside Video settings, and in Perform too): effects that strike now and then across the whole picture, or on single layers. **when** limits one to the parts of the song where the music is above or below a level: only at a fast tempo, only in quiet passages and so on.
  - **Digital glitch:** datamosh, pixel sort, block corruption, slice tear.
  - **Analog:** VHS tracking, CRT, vertical roll, chroma bleed, tape erase (worn, half-erased tape: blocky snow eats in from the edges and fills the dark parts, with white dropouts and faded colour).
  - **Film:** film burn, light leak, film damage (scratches, dust, weave, flicker).
  - **Pyrotechnics:** fireworks, explosion (fireball, shockwave, flash and shake).
  - **Colour**, following the music: hue shift (further round the colour wheel when the song is intense), brightness (brighter when loud, darker when quiet) and saturation (richer when intense, greyer when calm). At full **how often** they're on all the time; lower, they come and go with the pulse setting. **Colour flip** is a strobe: while it strikes it flashes in time with the beat (1, 2 or 4 **flashes** a beat), and each flash turns over one or more of the red, green and blue channels, a new mix each time.
  - **One layer**, on single layers instead of the whole picture:
    - **Colour lens:** a single-colour lens fades in over one of the overlay layers, a new random colour each time, holds, and fades away.
    - **Mirror:** folds one or more layers (**layers**) into a mirror (left and right), a quad mirror (four ways) or a kaleidoscope (3 to 12 **segments**). The fold can **zoom** in from the middle or bring mirrored copies in from the edges, as deep as **zoom depth**. **Leaf colours** gives each leaf of the mirror its own partial turn-over of red, green and blue, so every leaf has a different colour (new colours on each beat when on the beat). **On the beat**, the zoom punches in on every beat and the pattern turns a notch each beat; off, it zooms and turns smoothly through each strike.
    - **Kaleidoscope prism:** splits one or more layers (**layers**) into many images, as a multi-image prism (fractal) filter on a camera does: a **ring** of 3 to 8 faces round a middle face, a **row** of faces side by side, or a **fractal** of images within images. **Images** sets the number of faces, **spread** how far apart the images sit, and **rainbow** how far the glass splits each image into its colours. **On the beat**, the images spring apart on every beat and the glass turns half a face; off, they drift apart and back as the glass turns slowly through each strike.
    - **Diffraction grating:** the lights in one or more layers (**layers**) throw repeating rainbows, as through diffraction (rave) glasses: along one way (**lines**), crossed (**cross**, as most rave glasses) or three ways (**star**). **Rainbows** sets how many repeat on each side of a light, each further out and fainter, with red bent furthest; **spread** how far they reach; **lights from** how bright a part of the picture must be to throw them (high for only the lights). **On the beat**, the rainbows flare out on every beat; off, they stretch out and back through each strike.
  - **Light filters**, light-reactive like the diffraction grating: only the lights in a layer (as bright as **lights from**) set them off, and each adds a soft **glow** round them, like the diffusing film of a real effect filter. On one or more layers (**layers**):
    - **Blast:** rainbow beams and flares shoot out both ways from each light, along 1 to 4 lines (**beams**), as far as **reach**.
    - **Love:** each light becomes a heart with rainbow edges (heart-shaped bokeh), as big as **heart size**.
    - **Vortex:** rainbow spirals (1 to 4 **arms**) wind out from each light and turn, some one way and some the other.
    - **On the beat**, they swell on every beat; off, they grow and shrink once through each strike.

  - **Visuals:** **MilkDrop** draws a MilkDrop-style music visual live and mixes it into the stack of layers. Like the MilkDrop visualiser, each one is a feedback loop: every frame the last picture is zoomed, turned, rippled and dimmed, and a new wave and shapes, moved by the bass, mids, highs and beats, are drawn over it. There are ten of Shardloom's own: Nebula, Tunnel, Scope, Starburst, Ripple, Polygons, Kaleido bloom, Vortex, Aurora and Solar. Each strike picks one at random and picks how it goes in:
    - **Plus** adds its light to the layers under it, **Minus** takes it away.
    - **Occlude** covers them wherever it is drawn, and **Overlay** lightens and darkens them.
    - **Multiply** shows them only where it is lit.
    - **Background** puts it behind the whole picture, where it shows through the dark parts.

    Except for Background, each strike also picks the layer it goes over, so the layers above it still cover it. Tick which visuals and which ways of mixing a strike may pick. A strike lasts 8 seconds and fades in and out, and visuals take turns: a new one starts only when the last has finished. They are Shardloom's own presets, not MilkDrop's, and Shardloom shares no code with MilkDrop.
  - **Colour delay:** the colour delay (see **Colour delay** below) as a shard effect: each strike takes over one layer for 6 seconds, which plays one of its own shards slowly with its red, green and blue from frames apart, under the layer's blend, opacity and effects. **takes over** picks the layer (layer 1, 2, 3 ...) or **a random layer** each strike; **how often** is the chance of a strike, and **when** limits it to the music above or below a level, as for the other effects. Its **speed**, **hold each shard**, **frames apart** and **colour order** are the same settings as the Colour delay takeover's.

  Each has three sliders: **how often** it strikes, **pulse** (left: between the beats, middle: anywhere, right: on the beats and hits) and **strength**. **try** sets one off in the preview now. Strikes follow the project's seed, so a render matches the preview every time.
- **Shard timing:** hold each layer on one shard for beats at a time instead of cutting on every sequencer step. Each layer plays a shard for a length (¼, ½, 1, 2, 4, 6 or 8 beats, picked by your weights), from the same frame **plays of each shard** times over (4 by default), then moves on to a new shard and length. **Speed** leans every length shorter or longer, and **faster when intense** makes the intense parts of the song change shards more often (and the calm parts less). The panel shows each length's chance right now and what each layer is playing.
- **Colour delay** (in the Shard timing panel): in the quiet passages of the song, the layers give way to one shard played slowly (**speed**, a quarter by default) with its red, green and blue channels taken from frames apart: red first, green **frames apart** later (10 by default) and blue the same again after that (or another **colour order**). Whatever moves splits into its colours; whatever holds still lines up in true colour. By default it takes over while the music's energy, averaged over a bar, is under 35%; **takes over when the** and **when it is** choose any other music source and direction instead (a slow or fast tempo, loud passages, heavy bass ...). Each shard is held for **hold each shard** beats, calm ones most often. When the passage ends, the picture crosses back to the layers and their effects over a beat. The same colour delay also works on the layers themselves as the **rgb_delay** effect (below), with the same **frames apart** and **colour order**, and on one layer at a time as the **Colour delay** shard effect (above), which strikes like the other shard effects.

**Perform:** the instrument (sequencer, step editor, pool and music links), described below.

### Projects keep everything

A project is a folder that keeps a copy of every file it uses, so it can be moved, edited again or rebuilt anywhere:

```
My video/
  project.json   the edit: media list, cut settings, sequencer, titles, output
  media/         copies of the song, videos, photos and title pictures
  pool/          the cut shards, as small H.264 videos (cut again from media/ with Cut shards)
  analysis.*     the song's beats and loudness (rebuilt when missing)
  renders/       your rendered videos
```

The **File** menu can save a copy as a new project, or pack a project into one `.zip` with its media. Opening a `.zip` unpacks it and rebuilds the song analysis; press **Cut shards** to cut its shards again. The same seed and settings always cut the same shards.

## On phones

The web app in `web/` is Shardloom ported to the browser, made for touch screens. It does what the editor's Edit workspace does, with the sequencer's layers and steps in a **Layers** tab:

- **Media:** choose the song and add videos and photos from the phone; **Cut shards** cuts them on the phone.
- **Layers:** each layer's blend, opacity, how it picks shards and its effects; the step grid and arrangement; whole-picture effects; which effects the music moves; tempo and palettes.
- **Shard effects**, **Shard timing** and **Titles**, as on the desktop.
- **Video:** the size, frame rate, quality, song section and fades, and **Render video**. **Save** shares the MP4 to Photos, Files or another app.

Everything stays on the device, kept by the browser. It works offline once opened. Nothing is uploaded.

It runs the same sequencer, analysis and shaders as the desktop, so a project looks the same on both (the tests check that the two agree). **Pack** a project (projects list, or tap its name) to get a `.zip` that the desktop opens with *File → Open packed project*; a project packed on the desktop opens on the phone with **Open a packed project**. The shards and the song analysis are rebuilt after moving.

Needs a recent browser: Chrome on Android, Safari on iOS 17 or newer, or any up-to-date desktop browser. Rendering is exact, frame by frame, where the browser has WebCodecs (Chrome, Edge, Safari 26). Elsewhere it records the video as it plays, which takes as long as the video. Keep the app open and the screen on while it renders. Big sizes (1440p, 4K) are slow on a phone; shard detail is 360 by default to save space.

To try it from a checkout: `python -m http.server -d web 8000` and open http://localhost:8000. The shaders in `web/js/shaders.js` are made from `shardloom/shaders.py` by `python web/tools/gen_shaders.py`. It is published to GitHub Pages by `.github/workflows/web.yml`.

## The command line

```sh
# A project from a song, videos and photos (copied in), cut and analysed.
shardloom new myvideo --music song.mp3 --video clip1.mp4 clip2.mov photo.jpg --format instagram-reel

shardloom edit myvideo                       # the editor
shardloom play myvideo                       # just the instrument
shardloom render myvideo                     # into myvideo/renders/, at the project's format
shardloom render myvideo --format youtube-1080 --quality best -o out.mp4

shardloom pack myvideo                       # myvideo.zip: the project and its media
shardloom unpack myvideo.zip                 # unpack it and rebuild the shards
shardloom build myvideo                      # rebuild whatever is missing or out of date
shardloom info myvideo
```

## How it works

**Shards.** Each video is cut at random places into pieces between the shortest and longest length, without overlap, scaled and cropped to the output's shape. If you change the shape afterwards, shards are cropped to fit until you cut them again. Each shard gets an *energy* score (how much moves in it), ranked across the pool from 0 (calmest) to 1 (busiest). Shards are stored as H.264 with every frame a keyframe, 50 to 70 times smaller than raw frames, and still play from any frame and backwards. A pool cut by an older version (raw `.npy` frames) still plays but shows *out of date*: press **Cut shards** to cut it again, the same shards in a fraction of the space.

**The sequencer.** Lanes are layers, blended over each other (normal, add, screen, multiply, difference). Each step has:
- an on/off switch and a *chance* of firing
- a gate (how many steps it holds) and a speed
- reverse, and a random start point within the shard
- an optional fixed shard
- its own effect amounts (parameter locks)

When a step doesn't name a shard, its lane chooses one:
- `random`
- `bag`: every shard once before any repeat
- `no_repeat`
- `intensity`: calm shards in quiet passages, busy shards when the song is intense

Patterns can be chained into a song, or switched live.

**The clock** follows the song's tracked beats (or a fixed BPM grid), so cuts stay on the beat even when a live band drifts. The live view and the export use the same seed and step numbers, so they produce the same picture.

**The music moves the picture.**
- Links send bass, mid, high, level, onset, section intensity (energy), the beat or the song's tempo to any effect, on the master, all lanes or one lane. A link either **moves** the effect with the music or **switches it on** while the music is above or below a level: an effect only at fast (or slow) tempos, only when the energy is high (or low) and so on. The tempo runs from 60 to 180 BPM.
- The colour palette changes when the song moves between quiet, medium and loud sections (or every N bars).

**Effects:**
- On any layer or the master: zoom, shake, mirror, kaleido, pixelate, glitch, rgb_split, hue, saturate, bw, posterize, invert, scanlines, colorize (palette gradient map), rgb_delay (colour delay: red, green and blue from frames a few apart, set by **frames apart** and **colour order** under the master effects; on the master it works on every layer).
- On the master only: trails, flash, strobe.

## Playing live

| Key | |
|---|---|
| Space | play / pause |
| 1–9 | switch pattern at the end of the current one |
| F (hold) | fill: every step fires |
| Z X C V B N M (hold) | invert, rgb split, kaleido, strobe, trails, glitch, mirror |
| R | record pattern switches and held effects into the project |
| ← → | one bar back / forward |
| Tab | hide the controls (output only) |
| Ctrl+S | save (also saved on exit) |

Recorded moves play back, and export, until you clear them. In the editor these keys work in the Perform workspace. In Edit, Space plays the preview, ← → move 5 seconds and Home goes to the start.

## Inspiration

Shardloom was inspired by the description of [ABJEXT Studio](https://github.com/sxrvys/Abjext), a Mac video editor and performance instrument that sequences footage like samples, with probability, per-step effects and music-driven visuals. ABJEXT's source isn't public, so Shardloom is an independent program written from scratch. It shares no code with ABJEXT and isn't affiliated with it.

## Tests

```sh
.venv/bin/python -m pytest
```

The tests make their own media and need OpenGL 3.3 without a window (EGL on Linux); the render tests are skipped without it. `tests/test_web.py` runs the web app's code in Chrome against the desktop's, through Playwright (`pip install playwright`); it is skipped without them. CI runs them on Linux and Windows, builds `Shardloom.exe` and the Linux bundle with PyInstaller (`packaging/shardloom.spec`), and smoke-tests both: it makes a project, renders it, and opens both editor workspaces.

## License

MIT. See [LICENSE](LICENSE).
