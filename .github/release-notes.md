## Windows

1. Download `Shardloom-…-windows-x64.zip` below and unzip it anywhere.
2. Open the `Shardloom` folder and double-click `Shardloom.exe`.
3. Make a new project, choose a song, add videos and photos, and press **Cut shards**.

Needs 64-bit Windows 10 or 11 and a graphics driver with OpenGL 3.3, which almost every PC from the last ten years has.

Windows may warn that the app is from an unknown publisher, because it isn't code-signed. Choose **More info → Run anyway**.

`Shardloom.exe` also works from a terminal: `Shardloom.exe new`, `edit`, `render`, `pack` and the rest, the same as on Linux. See the README.

## Fixed in this version

Rendering from a new project works again. A new project had no **renders** folder yet, so **Render as...** opened in a folder that wasn't there and the render failed. Shardloom now makes the folder whenever it needs it, for new projects and old ones.

## Light filters (0.17)

A new **Light filters** group of shard effects, on the desktop and on phones, after **One layer** in Shard effects. Like aura filters on a camera, they work from the bright lights in a layer:

- **Blast:** rainbow beams and flares shoot out from each light. **Beams** sets how many lines they run along (1 to 4), and **reach** how far they go.
- **Love:** each light becomes a glowing heart with rainbow edges. **Heart size** sets how big.
- **Vortex:** rainbow spirals wind out from each light and turn, some one way and some the other. **Arms** sets how many (1 to 4), and **size** how far they reach.

All three have **lights from**, for how bright a spot must be to set them off, **glow** for the soft glow round the lights, and **layers** for how many layers each strike goes on. **On the beat**, they swell on every beat (Love's hearts beat like a heart). Off, they grow and fade once through the strike.

They look best on small lights: lamps, highlights, stage lights. Raise **lights from** if large bright areas turn into blobs.

Existing projects look the same: the new effects are off until you turn them up, and every other effect strikes exactly as before.

## Kaleidoscope prism and Diffraction grating (0.16)

Two new **One layer** shard effects, on the desktop and on phones. You'll find them under **Mirror** in Shard effects.

- **Kaleidoscope prism** splits a layer into many images, like a multi-image prism (fractal) filter on a camera:
  - **Ring:** a ring of 3 to 8 faces round a middle face.
  - **Row:** faces side by side.
  - **Fractal:** images within images.
  - **Spread** sets how far apart the images sit, and **rainbow** how far the glass splits each one into its colours.
  - **On the beat:** the images spring apart and the glass turns half a face on every beat.
- **Diffraction grating** makes the lights in a layer throw repeating rainbows, like diffraction (rave) glasses:
  - **Lines:** one way.
  - **Cross:** two ways, like most rave glasses.
  - **Star:** three ways.
  - **Rainbows** sets how many repeat on each side of a light, each further out and fainter. **Spread** sets how far they reach, and **lights from** how bright a spot must be to throw them.
  - **On the beat:** the rainbows flare out on every beat.

Both have the usual **how often**, **pulse**, **strength**, **only when** and **try**, and **layers** for how many layers each strike goes on.

Existing projects look the same: both effects are off until you turn them up, and every other effect strikes exactly as before.

## Colour delay as a shard effect (0.15)

On the desktop and on phones.

- **Colour delay** is now also a shard effect, in its own section under **MilkDrop** in Shard effects. Each strike takes over one layer for a few seconds: that layer plays one of its own shards slowly, with its red, green and blue from frames apart, under the layer's blend, opacity and effects. What moves splits into its colours.
- **takes over** picks the layer (layer 1, 2, 3 ...) or **a random layer** each strike. It has the usual **how often**, **pulse**, **strength**, **only when** and **try**, so it can strike only when the music is above or below a level.
- **Speed**, **hold each shard**, **frames apart** and **colour order** are shared with the Colour delay takeover in Shard timing. That takeover is unchanged: it still comes in by itself when the music goes above or below its own level.

Existing projects look the same: it's off until you turn it up, and every other effect strikes exactly as before.

## rgb delay, and effects the music switches on (0.14)

On the desktop and on phones.

- **rgb delay** is now a regular effect, next to rgb split: put it on a step, a layer, every layer or the whole picture, or let the music move it. Each layer's red, green and blue come from frames a few apart, so whatever moves splits into its colours and whatever holds still stays in true colour. **Frames apart** (1 to 30) and **colour order** are under the whole-picture effects, shared with the Colour delay in Shard timing.
- **Links can switch effects on.** Besides **moves**, a link can now **switch on when high / low**: the effect comes in while the music is above or below a level you set. **Tempo** is a new source (60 to 180 BPM), so an effect can come in only at fast tempos, or only at slow ones, as well as only at high or low energy, heavy bass and so on.
- **Shard effects: only when.** Each shard effect can be kept to the parts of the song where the music is above or below a level: tape erase only in the slow songs, fireworks only when the energy is high.
- **The Colour delay takeover** (Shard timing) can now be brought in by any source in either direction, not just quiet passages.

Existing projects look the same: nothing new is on until you turn it on, and an older project's **quiet below** setting carries over.

## Colour delay (0.13)

For the slow and quiet parts of a song, on the desktop and on phones: **Colour delay**, in the **Shard timing** panel.

- When the music goes quiet, the layers give way to one shard played slowly, with its red, green and blue channels taken from frames apart: red first, green 10 frames later and blue 10 frames after that. Whatever moves splits into its colours; whatever holds still lines up in true colour.
- When the music picks up again, the picture crosses back to the layers and their effects over a beat.
- **Quiet below** sets how quiet a passage must be, and **speed**, **frames apart**, **hold each shard** and **colour order** shape the look. It's off unless you tick it, so existing projects look the same, and renders match the preview from any point.

## Tape erase (0.12)

A new **Analog** shard effect, on the desktop and on phones: **Tape erase**, the look of worn, half-erased videotape.

- Chunky, pixelated tape snow eats in from the edges of the picture along a ragged front that wanders as it plays, and fills the dark parts.
- Blocks of snow scatter just inside the front, white dropouts streak across, and the colour fades with the blacks lifted.
- **Strength** sets how far in it reaches, with the usual **how often** and **pulse** sliders and the **try** button. It's off unless you turn it up, so existing projects look the same.

## The trim editor (0.11)

Choose exactly which parts of each video shards are cut from, by watching it, on the desktop and on phones.

- **Open it** from Media: **Trim...** under a video (on the desktop, double-clicking its picture works too). The video plays and scrubs (without sound) over a strip of its frames, where the parts in use are outlined and the rest is dimmed.
- **Mark as many parts as you like.** Drag a part's ends on the strip, or move the playhead and press **Set start** (I) or **Set stop** (O). **Add part** (A), **Delete part** and **Whole video** do what they say. Each part has a play button, Left and Right step a frame (Shift: a second), and the table of parts takes exact times.
- **Shards are cut only from the parts.** Each part is cut from as if it were a video of its own, so a longer part gets more of the cuts. The editor warns about a part shorter than the shortest shard, which gets none.
- **Existing projects cut the same shards as before.** A video with one part keeps it as its from/to, as in earlier versions, and projects with several parts still open in older versions, which use the first part.

## MilkDrop-style visuals (0.10)

A **Visuals** group on the Shard effects page, on the desktop and on phones, with a **MilkDrop** effect: music visualisations drawn live and mixed into your layers.

- **Ten visuals:** Nebula, Tunnel, Scope, Starburst, Ripple, Polygons, Kaleido bloom, Vortex, Aurora and Solar. Like the MilkDrop visualiser, each is a feedback loop: every frame the last picture is zoomed, turned, rippled and dimmed, and a new wave and shapes, moved by the bass, mids, highs and beats, are drawn over it. They are Shardloom's own presets, not MilkDrop's.
- **Six ways into the picture**, one picked at random each strike from the ones you tick: **Plus** adds its light, **Minus** takes light away, **Occlude** covers the layers where it is drawn, **Overlay** lightens and darkens them, **Multiply** shows them only where it is lit, and **Background** puts it behind everything, showing through the dark parts.
- Except for Background, each strike goes over a random playing layer, so the layers above still cover it.
- Visuals take turns: each lasts 8 seconds and fades in and out, with the usual **how often**, **pulse** and **strength** sliders and the **try** button. It is off unless you turn it up, so existing projects look the same.
- The preview, the render and the phone app draw the same visual at the same moment, at any frame rate and from any starting point.

## Big projects open without filling memory (0.9.2)

- **Opening a big project uses far less memory.** The Media list made a thumbnail for every video and photo all at once, and decoded each photo at full size to do it. A project of 52 videos and 91 12-megapixel photos took about 7 GB just to open, enough to crash a 14 GB machine. Thumbnails are now made four at a time, and photos are decoded at a fraction of their size for them: the same project opens in 1.1 GB.

## Cut shards when you ask, and cancel it (0.9.1)

- **Opening a project no longer cuts shards by itself.** A project without shards (a new one, a packed one, or one whose `pool` folder was removed) opens straight away and waits for you to press **Cut shards**. A big project used to go straight into a long cut every time it opened.
- **Cut shards can be cancelled.** While it cuts, the button becomes **Cancel**: it stops at once, removes the half-cut shards and keeps the ones you had. Closing the project also stops its cut.
- The size shown beside the button now allows for the compressed shards from 0.9.0 (it was about 60 times too high).

## Shards take a fraction of the space (0.9.0)

- **Shards are stored as small videos.** The pool used to keep every frame of every shard raw, about 2.7 MB a frame at 720p, so a big pool could fill tens of gigabytes. Each shard is now a short H.264 video (`pool/0000.mp4`, …) with every frame a keyframe: 50 to 70 times smaller, and shards still play from any frame, at any speed and backwards. 40 shards of 720p phone footage take 53 MB instead of 2.9 GB.
- **Cutting shards uses far less memory.** Shards are cut a frame at a time, with one video open at a time, so a project with dozens of 1080p videos cut at 60 fps no longer runs out of memory (one long 1080p shard went from 3.3 GB to 0.2 GB).

Pools cut by an older version still play, but show **out of date**: press **Cut shards** to cut them again. You get the same shards, the same seed and the same edit, in a fraction of the space.

## Colour flip and leaf colours (0.8)

- **Colour flip** (Shard effects → Colour): a strobe that flashes in time with the beat (1, 2 or 4 **flashes** a beat), and each flash turns over one or more of the red, green and blue channels, a new mix each time.
- **Leaf colours** on the **Mirror**: each leaf of the mirror, quad mirror or kaleidoscope turns over its own share of red, green and blue, so every leaf has a different colour, with new colours on each beat when **on the beat** is ticked. It is off unless you turn it up, so existing projects look the same.

## Effects on single layers (0.7)

A **One layer** group on the Shard effects page, on the desktop and on phones:

- **Colour lens:** a single-colour lens fades in over one of the overlay layers, a new random colour each time, holds, and fades away.
- **Mirror:** folds one or more layers into a mirror, a quad mirror or a kaleidoscope (3 to 12 segments). It can zoom in from the middle or bring mirrored copies in from the edges. **On the beat**, the zoom punches in on every beat and the pattern turns a notch each beat; off, it zooms and turns smoothly through each strike.

They have the usual **how often**, **pulse** and **strength** sliders and the **try** button, and strike the same way in every play and render.

## Shardloom on phones (0.6)

Shardloom now runs on Android phones, iPhones and tablets, in the browser: open **https://gutterwall.github.io/shardloom/** and add it to your home screen. It is the same Shardloom, ported to the web: songs, videos and photos from your phone, shards cut on the phone, the sequencer, layers, shard effects, shard timing and titles, and MP4s rendered on the phone for YouTube, Instagram or TikTok. Nothing is uploaded. **Pack** a project to move it between your phone and a computer, either way.

## Shard timing and Colour (0.5)

### Shard timing

A **Shard timing** panel holds each layer on one shard for beats at a time instead of cutting on every step: it plays the shard over and over (4 times by default) for a length of ¼, ½, 1, 2, 4, 6 or 8 beats, then moves on. Weight the lengths, lean the overall speed faster or slower, and let intense parts of the song change shards more often.

### Colour that follows the music

Three more shard effects, in a **Colour** group: **hue shift** turns the colours round the wheel as the music gets more intense, **brightness** goes up when it's loud and down when it's quiet, and **saturation** gets richer when it's intense and greyer when it's calm. They have the same sliders (how often, pulse, strength), the **try** button, and **Surprise me** can pick them. At full rate they're on all the time.

## Shard effects (0.4)

A **Shard effects** panel with 13 effects that strike across the picture: datamosh, pixel sort, corruption and slice tears; VHS tracking, CRT, vertical roll and chroma bleed; film burns, light leaks and film damage; fireworks and explosions. Each has a slider for how often it strikes, whether it lands on the pulse (the beats and hits) or between, and its strength. **try** sets one off in the preview.

## The editor (0.3)

- **Media:** queue up videos and photos, and choose the song (WAV, MP3, …). For each video, set its share of the cuts, a from/to range and which layers it plays in. Photos become shards: still, zooming or panning.
- **Formats:** YouTube 720p, 1080p, 1440p, 4K and Shorts; Instagram Reel/Story, feed portrait, square and landscape; TikTok; or a custom size. Frame rate and quality. Render several sizes in one go.
- **Titles** at the start or end, over the picture or on their own card, with font, colour, size, position, shadow, fade and a background colour or picture.
- **Song section and fades:** use part of the song, trimmed on the timeline, with fades in and out.
- **Self-contained projects:** each project folder keeps copies of its song, videos and photos. Save a copy as a new project, or pack it into one `.zip`; opening a `.zip` rebuilds the shards and analysis.
- **The instrument is now a workspace in the same window**, docked, and fits smaller screens.

Projects from 0.2 open in the editor. Their media is copied into the project the first time they're saved.

## Linux

1. Download `Shardloom-…-linux-x64.tar.gz` below.
2. Unpack it and run the installer:
   ```sh
   tar xzf Shardloom-*-linux-x64.tar.gz
   Shardloom/install.sh
   ```
3. Start **Shardloom** from the applications menu, or type `shardloom`.

It installs into `~/.local` for your user only (`install.sh --remove` uninstalls it). Needs a 64-bit distribution from 2022 or later (glibc 2.35, e.g. Ubuntu 22.04, Fedora 36, Debian 12) and OpenGL 3.3.

Or from source: `pip install git+https://github.com/gutterwall/shardloom`

## Checking a download (0.6.2)

From 0.6.2 on, CI builds each download from the tagged commit and publishes a GitHub build provenance attestation and a `.sha256` checksum with it. With the [GitHub CLI](https://cli.github.com/):

```sh
gh attestation verify Shardloom-*-linux-x64.tar.gz --repo gutterwall/shardloom
sha256sum -c Shardloom-*-linux-x64.tar.gz.sha256
```

Nothing else changed in the app since 0.6.1.
