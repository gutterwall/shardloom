"""The project and the sequencer engine.

Time runs on the music's beats: step g starts at beat g / steps_per_beat of
the analysis (tracked beats or a fixed grid). Every random decision is drawn
from the seed and the step number, so the live view and an export of the same
project show exactly the same picture.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import fx as fxlib
from . import pace as pacelib
from . import prism as prismlib
from . import visuals as visuallib
from .events import EVENTS, LAYER, Scheduler, layer_strikes, prism_layer

CHOICES = ["random", "bag", "no_repeat", "intensity"]
PROJECT_FILE = "project.json"


# ---- project model -------------------------------------------------------

@dataclass
class Step:
    on: bool = False
    prob: float = 1.0
    # A fixed shard id, or None to let the lane choose.
    shard: int | None = None
    gate: float = 1.0          # length in steps
    speed: float = 1.0
    reverse: bool = False
    jitter: float = 1.0        # 0: start at the shard's first frame; 1: anywhere in it
    fx: dict[str, float] = field(default_factory=dict)


@dataclass
class Lane:
    name: str = "Lane"
    blend: str = "normal"
    opacity: float = 1.0
    choice: str = "bag"
    # Shards this lane draws from: None for the whole pool.
    shards: list[int] | None = None
    fx: dict[str, float] = field(default_factory=dict)
    mute: bool = False
    # Only shards cut from these sources (Source.id): None for any.
    sources: list[str] | None = None


@dataclass
class Pattern:
    name: str = "A"
    length: int = 16
    steps: list[list[Step]] = field(default_factory=list)   # [lane][step]


@dataclass
class Modulation:
    source: str = "bass"
    target: str = "master.zoom"    # master.<fx>, lane<N>.<fx>, or all.<fx>
    amount: float = 0.3
    mode: str = "follow"           # fx.MODES: follow the source, or switch on while it is above / below level
    level: float = 0.5


@dataclass
class Source:
    """A video or photo the pool is cut from. path is relative to the project folder once it is copied in."""
    path: str = ""
    kind: str = "video"            # video | photo
    id: str = ""
    enabled: bool = True
    weight: float = 1.0            # videos: share of the cuts
    start: float = 0.0             # videos: use only from here...
    end: float | None = None       # ...to here (None: the end)
    motion: str = "random"         # photos: still, zoom_in, zoom_out, pan, random
    shards: int = 2                # photos: how many shards to make
    # Videos: several parts to cut from, [[from, to], ...] (the trim editor); empty: start/end above. With several,
    # start/end hold the first, so an older Shardloom still opens the project.
    ranges: list[list[float]] = field(default_factory=list)

    def spans(self, duration: float) -> list[tuple[float, float]]:
        """The parts of the video shards are cut from: (from, to) seconds within duration, in order."""
        if not self.ranges:
            start = min(max(0.0, self.start), duration)
            end = duration if self.end is None else min(max(self.end, start), duration)
            return [(start, end)]
        out: list[tuple[float, float]] = []
        for a, b in sorted((float(a), float(b)) for a, b in self.ranges):
            a = min(max(0.0, a), duration)
            b = min(max(b, a), duration)
            if b <= a:
                continue
            if out and a <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], b))
            else:
                out.append((a, b))
        return out

    def set_spans(self, spans, duration: float) -> None:
        """Keeps the parts the trim editor gives: one in start/end (as before ranges), several in ranges.
        None or no parts: the whole video."""
        self.ranges = []
        self.start, self.end = 0.0, None
        if spans:
            self.ranges = [[a, b] for a, b in spans]
            clean = [(round(a, 3), round(b, 3)) for a, b in self.spans(duration) if b - a >= 0.05]
            self.ranges = []
            if len(clean) == 1:
                a, b = clean[0]
                self.start, self.end = a, (None if b >= duration - 0.05 else b)
            elif clean:
                self.ranges = [[a, b] for a, b in clean]
                self.start, self.end = clean[0]


@dataclass
class Title:
    """A title at the start or end of the video."""
    text: str = "Title"
    subtitle: str = ""
    at: str = "start"              # start | end
    duration: float = 4.0
    # Its own time before (or after) the song, in silence, instead of over the picture.
    extra: bool = False
    background: str = "none"       # none | colour | image
    colour: str = "#000000"
    image: str = ""
    text_colour: str = "#ffffff"
    font: str = ""                 # a font file name; empty for the built-in one
    size: float = 0.1              # text height, as a share of the frame's short side
    position: str = "center"       # upper | center | lower
    fade: float = 0.6
    shadow: bool = True


def default_cut() -> dict:
    return {"count": 48, "min": 0.25, "max": 1.5, "seed": 1, "detail": 540}


def default_output() -> dict:
    return {"format": "youtube-1080", "quality": "good", "start": 0.0, "end": None, "fade_in": 0.0, "fade_out": 1.0,
            "queue": []}


@dataclass
class Project:
    music: str = ""
    pool: str = "pool"
    seed: int = 1
    steps_per_beat: int = 4
    width: int = 640
    height: int = 360
    fps: float = 30.0
    # Fixed tempo instead of the tracked beats: {"bpm": 120, "offset": 0.0}, or None.
    grid: dict | None = None
    tempo_scale: float = 1.0       # 2 for double time, 0.5 for half time
    lanes: list[Lane] = field(default_factory=list)
    patterns: list[Pattern] = field(default_factory=list)
    # Arrangement: [{"pattern": 0, "repeats": 2}, ...]; empty plays the live pattern.
    song: list[dict] = field(default_factory=list)
    master_fx: dict[str, float] = field(default_factory=dict)
    modulations: list[Modulation] = field(default_factory=list)
    palettes: list[list[str]] = field(default_factory=lambda: [list(p) for p in fxlib.PALETTES])
    # "intensity": change palette when the section gets louder or quieter; "bars": every palette_bars bars.
    palette_mode: str = "intensity"
    palette_bars: int = 8
    # Recorded live moves: [{"step": g, "type": "pattern", "value": 1}, {"t": s, "type": "punch", "fx": "invert", "on": true}, ...]
    performance: list[dict] = field(default_factory=list)
    # The editor: what the pool is cut from and how, the titles and the output.
    sources: list[Source] = field(default_factory=list)
    cut: dict = field(default_factory=default_cut)
    titles: list[Title] = field(default_factory=list)
    output: dict = field(default_factory=default_output)
    # Shard effects (events.EVENTS): {"fireworks": {"rate": 0.3, "sync": 1.0, "strength": 0.8}, ...}
    shard_fx: dict[str, dict] = field(default_factory=dict)
    # Shard timing (pace.py): hold each layer on a shard for beats at a time instead of the sequencer's cuts.
    pace: dict = field(default_factory=pacelib.default_pace)
    # Colour delay (prism.py): in quiet passages, one slow shard with its red, green and blue a few frames apart.
    prism: dict = field(default_factory=prismlib.default_prism)

    # ---- files ---------------------------------------------------------

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        d = dict(d)
        lanes = [Lane(**_known(Lane, l)) for l in d.pop("lanes", [])]
        patterns = []
        for p in d.pop("patterns", []):
            p = dict(p)
            steps = [[Step(**s) for s in lane] for lane in p.pop("steps", [])]
            patterns.append(Pattern(steps=steps, **p))
        mods = [Modulation(**_known(Modulation, m)) for m in d.pop("modulations", [])]
        sources = [Source(**_known(Source, s)) for s in d.pop("sources", [])]
        titles = [Title(**_known(Title, t)) for t in d.pop("titles", [])]
        cut = {**default_cut(), **d.pop("cut", {})}
        output = {**default_output(), **d.pop("output", {})}
        proj = cls(lanes=lanes, patterns=patterns, modulations=mods, sources=sources, titles=titles, cut=cut,
                   output=output, **_known(cls, d))
        proj.prism = {**prismlib.default_prism(), **prismlib.migrate(proj.prism)}
        proj.normalise()
        return proj

    def save(self, directory: str | os.PathLike) -> None:
        path = Path(directory) / PROJECT_FILE
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=1))
        tmp.replace(path)

    @classmethod
    def load(cls, directory: str | os.PathLike) -> "Project":
        return cls.from_dict(json.loads((Path(directory) / PROJECT_FILE).read_text()))

    def normalise(self) -> None:
        """Every pattern has a step row of its length for every lane."""
        for p in self.patterns:
            while len(p.steps) < len(self.lanes):
                p.steps.append([])
            del p.steps[len(self.lanes):]
            for row in p.steps:
                while len(row) < p.length:
                    row.append(Step())
                del row[p.length:]


def _known(cls, d: dict) -> dict:
    """The keys of d that cls has, so files from newer or older versions still load."""
    return {k: v for k, v in d.items() if k in cls.__dataclass_fields__}


def project_path(directory: str | os.PathLike, path: str) -> Path:
    """A path stored in a project, relative to its folder unless absolute."""
    p = Path(path)
    return p if p.is_absolute() else Path(directory) / p


def starter_project(music: str, pool: str, lanes: int = 3, seed: int = 1) -> Project:
    """A project that does something on first play: a busy base lane, sparse overlays, beat-reactive master."""
    names = ["Base", "Hits", "Texture", "Accents"]
    blends = ["normal", "screen", "difference", "add"]
    proj = Project(music=music, pool=pool, seed=seed)
    proj.lanes = [Lane(names[i % 4], blends[i % 4], 1.0 if i == 0 else 0.8, "bag" if i == 0 else "intensity")
                  for i in range(lanes)]
    a = Pattern("A", 16)
    b = Pattern("B", 16)
    for pat, dense in ((a, False), (b, True)):
        for li in range(lanes):
            row = []
            for s in range(16):
                if li == 0:
                    # Base: a cut on every beat, a chance of an extra cut between.
                    step = Step(on=s % 4 == 0 or (dense and s % 2 == 0), prob=1.0 if s % 4 == 0 else 0.5, gate=4 if s % 4 == 0 else 2)
                elif li == 1:
                    step = Step(on=s in (4, 12) or (dense and s in (6, 14, 15)), prob=0.8, gate=1.5,
                                fx={"rgb_split": 0.4} if s == 12 else {})
                else:
                    step = Step(on=s % 8 == 2 or (dense and s % 4 == 2), prob=0.6, gate=3, speed=0.5,
                                fx={"kaleido": 0.5} if s == 10 else {"glitch": 0.3})
                row.append(step)
            pat.steps.append(row)
    proj.patterns = [a, b]
    proj.song = [{"pattern": 0, "repeats": 4}, {"pattern": 1, "repeats": 4}]
    proj.master_fx = {"colorize": 0.25}
    proj.modulations = [
        Modulation("bass", "master.zoom", 0.25),
        Modulation("beat", "master.flash", 0.35),
        Modulation("intensity", "master.colorize", 0.5),
        Modulation("high", "all.rgb_split", 0.2),
        Modulation("onset", "master.shake", 0.15),
    ]
    proj.normalise()
    return proj


# ---- deterministic randomness -------------------------------------------

_MASK = (1 << 64) - 1


def _mix(x: int) -> int:
    """splitmix64 finaliser."""
    x = (x + 0x9E3779B97F4A7C15) & _MASK
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & _MASK
    return x ^ (x >> 31)


def rand(*keys: int) -> float:
    """A uniform number in [0, 1) that depends only on the keys."""
    h = 0
    for k in keys:
        h = _mix(h ^ (int(k) & _MASK))
    return (h >> 11) / float(1 << 53)


# ---- engine --------------------------------------------------------------

@dataclass
class Voice:
    lane: int
    step: int          # global step it started on
    shard: int
    t0: float
    t1: float
    speed: float
    reverse: bool
    start: int         # first frame
    fx: dict[str, float]


@dataclass
class LaneState:
    voice: Voice | None
    frame: int
    fx: dict[str, float]
    opacity: float
    blend: str
    # One layer shard effects striking this layer now (events.layer_strikes): shader setting -> value.
    strike: dict[str, float] = field(default_factory=dict)
    # The colour delay effect (rgb_delay) on this layer: {"frames": [(shard, frame) one gap and two gaps ago],
    # "order": the channel that leads, then the next, then the last}, or None.
    delayed: dict | None = None


@dataclass
class FrameState:
    t: float
    step: int
    pattern: int
    lanes: list[LaneState]
    master: dict[str, float]
    palette: list[str]
    music: dict[str, float]
    # Shard effects striking now: name -> (amount, age 0..1, seed), see events.Scheduler.
    events: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    # The MilkDrop-style visual striking now (visuals.strike), with "music": what each of its steps so far heard
    # (visuals.music_at), or None.
    visual: dict | None = None
    # The colour delay (prism.Prism.state): {"amount": 0..1, "frames": [(shard, frame) of red, green, blue]}, or None.
    prism: dict | None = None


# Voices are kept this long after they end, for the colour delay's earlier frames (up to two gaps of 30 frames).
KEEP_SECONDS = 4.0


def prune(voices: list[Voice], t: float) -> None:
    """Drops the voices that can no longer be seen: all but the newest four that ended KEEP_SECONDS before t."""
    old = len(voices) - 4
    k = 0
    while k < old and voices[k].t1 < t - KEEP_SECONDS:
        k += 1
    del voices[:k]


class Engine:
    def __init__(self, project: Project, shards: list, analysis, shard_lengths: dict[int, int] | None = None,
                 pool_fps: float = 30.0):
        self.project = project
        self.shards = {s.id: s for s in shards}
        self.lengths = shard_lengths or {s.id: s.frames for s in shards}
        self.pool_fps = pool_fps
        self.base_analysis = analysis
        self.live_pattern = 0
        self.queued_pattern: int | None = None
        # Play the song arrangement (if there is one) rather than the live pattern.
        self.song_mode = bool(project.song)
        self.fill = False
        self.punch: dict[str, float] = {}
        self.recording = False
        self.events = Scheduler(self)
        self.prism = prismlib.Prism(self)
        self._visual_music: tuple[float, float, list] | None = None   # (seed, start, what its steps heard)
        self.retime()

    # ---- clock ---------------------------------------------------------

    def retime(self) -> None:
        """Rebuilds the clock and the palette schedule after the grid or tempo changed."""
        a = self.base_analysis
        if self.project.grid:
            a = a.with_grid(float(self.project.grid["bpm"]), float(self.project.grid.get("offset", 0.0)))
        self.analysis = a
        # (palette index, intensity level) of each bar from the start.
        self._palettes: list[tuple[int, int]] = []
        self.events.reset()
        self.prism.reset()
        self._visual_music = None
        self.reset()

    def reset(self) -> None:
        self._done = -1               # last processed global step
        self._voices: list[list[Voice]] = [[] for _ in self.project.lanes]
        self._bags: dict[int, list[int]] = {}
        self._bag_round: dict[int, int] = {}
        self._last: dict[int, int] = {}
        self._pattern_at: dict[int, int] = {}
        # Shard timing: per lane, the phrases so far as (first step, steps per play, plays, shard, beats).
        self._phrases: dict[int, list[tuple[int, int, int, int, float]]] = {}
        self._pace_key = None
        self._live_pattern_run = self.live_pattern

    def beats(self, t: float) -> float:
        return self.analysis.beat_position(t) * self.project.tempo_scale

    def time_of_step(self, g: float) -> float:
        return self.analysis.time_at_beat(g / self.project.steps_per_beat / self.project.tempo_scale)

    def step_at(self, t: float) -> int:
        return int(math.floor(self.beats(t) * self.project.steps_per_beat + 1e-9))

    # ---- arrangement ---------------------------------------------------

    def _recorded_pattern(self, g: int) -> int | None:
        value = None
        for ev in self.project.performance:
            if ev.get("type") == "pattern" and ev.get("step", 0) <= g:
                value = int(ev["value"])
        return value

    def pattern_for_step(self, g: int) -> tuple[int, int]:
        """(pattern index, step within the pattern) for global step g."""
        p = self.project
        if not p.patterns:
            return 0, 0
        if p.song and not self._live():
            total = sum(p.patterns[e["pattern"]].length * max(1, int(e.get("repeats", 1))) for e in p.song)
            pos = g % total if total else 0
            for e in p.song:
                span = p.patterns[e["pattern"]].length * max(1, int(e.get("repeats", 1)))
                if pos < span:
                    return e["pattern"], pos % p.patterns[e["pattern"]].length
                pos -= span
        idx = self._pattern_at.get(g)
        if idx is None:
            idx = self._recorded_pattern(g) if self.project.performance and not self.recording else None
            idx = self._live_pattern_run if idx is None else idx
        idx = min(idx, len(p.patterns) - 1)
        return idx, g % p.patterns[idx].length

    def _live(self) -> bool:
        """Whether the live (or recorded) pattern plays instead of the song."""
        return not self.song_mode or any(e.get("type") == "pattern" for e in self.project.performance)

    def queue_pattern(self, index: int) -> None:
        """Switches pattern at the end of the current one (recorded when recording); leaves song mode."""
        if self.song_mode:
            g = max(self._done, 0)
            self._live_pattern_run = self.live_pattern = self.pattern_for_step(g)[0]
            self.song_mode = False
        self.queued_pattern = index

    # ---- triggering ----------------------------------------------------

    def _candidates(self, lane: Lane) -> list[int]:
        ids = [i for i in (lane.shards if lane.shards is not None else self.shards) if i in self.shards]
        if lane.sources is not None:
            ids = [i for i in ids if getattr(self.shards[i], "source_id", "") in lane.sources]
        return ids or list(self.shards)

    def _choose(self, li: int, lane: Lane, step: Step, g: int, t: float) -> int:
        seed = self.project.seed
        if step.shard is not None and step.shard in self.shards:
            return step.shard
        ids = self._candidates(lane)
        if len(ids) == 1:
            return ids[0]
        r = rand(seed, g, li, 7)
        if lane.choice == "bag":
            bag = self._bags.get(li)
            if not bag:
                rnd = self._bag_round.get(li, 0)
                self._bag_round[li] = rnd + 1
                bag = sorted(ids, key=lambda i: rand(seed, li, rnd, i, 11))
                # A new round never starts with the shard that ended the last one.
                if len(bag) > 1 and bag[-1] == self._last.get(li):
                    bag[0], bag[-1] = bag[-1], bag[0]
                self._bags[li] = bag
            return bag.pop()
        if lane.choice == "no_repeat":
            last = self._last.get(li)
            pool = [i for i in ids if i != last] or ids
            return pool[int(r * len(pool))]
        if lane.choice == "intensity":
            target = self.analysis.at(t).get("intensity", 0.5)
            weights = [math.exp(-((getattr(self.shards[i], "energy", 0.5) - target) / 0.2) ** 2) + 1e-6 for i in ids]
            pick = r * sum(weights)
            for i, w in zip(ids, weights):
                pick -= w
                if pick <= 0:
                    return i
            return ids[-1]
        return ids[int(r * len(ids))]

    def _trigger(self, g: int) -> None:
        p = self.project
        if self.queued_pattern is not None:
            pat_now, pos = self.pattern_for_step(g)
            if pos == 0:
                self._live_pattern_run = self.queued_pattern
                self.live_pattern = self.queued_pattern
                if self.recording:
                    p.performance = [e for e in p.performance if not (e.get("type") == "pattern" and e.get("step", 0) >= g)]
                    p.performance.append({"step": g, "type": "pattern", "value": self.queued_pattern})
                self.queued_pattern = None
        pi, si = self.pattern_for_step(g)
        self._pattern_at[g] = pi
        pace = pacelib.settings(p)
        if pace["on"]:
            self._paced(g, pace)
            return
        if not p.patterns:
            return
        pattern = p.patterns[pi]
        t = self.time_of_step(g)
        for li, lane in enumerate(p.lanes):
            if li >= len(pattern.steps):
                continue
            step = pattern.steps[li][si]
            if not step.on:
                continue
            prob = 1.0 if self.fill else step.prob
            if rand(p.seed, g, li, 3) >= prob:
                continue
            shard = self._choose(li, lane, step, g, t)
            self._last[li] = shard
            length = self.lengths.get(shard, 1)
            start = int(rand(p.seed, g, li, 5) * step.jitter * length) % max(1, length)
            if step.reverse and step.jitter == 0:
                start = length - 1
            voice = Voice(li, g, shard, t, self.time_of_step(g + max(0.05, step.gate)), step.speed, step.reverse,
                          start, dict(step.fx))
            voices = self._voices[li]
            voices.append(voice)
            prune(voices, t)

    # ---- shard timing ----------------------------------------------------

    def phrase(self, li: int, g: int, pace: dict | None = None) -> tuple[int, int, int, int, float] | None:
        """The phrase lane li is playing at step g: (first step, steps per play, plays, shard, beats)."""
        p = self.project
        pace = pace or pacelib.settings(p)
        if li >= len(p.lanes) or not self.shards or g < 0:
            return None
        key = (repr(pace), p.steps_per_beat, p.seed)
        if key != self._pace_key:
            # Changed while playing: carry on from here with the new timing.
            self._phrases = {}
            self._pace_key = key
        phrases = self._phrases.setdefault(li, [])
        if phrases and g < phrases[0][0]:
            return None             # long gone (advance() starts again from the top when time goes back)
        # Phrases count from the start of the song, so a render from any point lands on the same ones.
        start = phrases[-1][0] + phrases[-1][1] * phrases[-1][2] if phrases else 0
        while not phrases or g >= phrases[-1][0] + phrases[-1][1] * phrases[-1][2]:
            t = self.time_of_step(start)
            intensity = self.analysis.at(max(0.0, t)).get("intensity", 0.5)
            beats = pacelib.pick(pace, intensity, rand(p.seed, start, li, 61))
            every = max(1, int(round(beats * p.steps_per_beat)))
            plays = max(1, int(pace["repeats"]))
            shard = self._choose(li, p.lanes[li], Step(), start, t)
            self._last[li] = shard
            phrases.append((start, every, plays, shard, beats))
            del phrases[:-64]
            start += every * plays
        for ph in reversed(phrases):
            if ph[0] <= g:
                return ph
        return phrases[0]

    def _paced(self, g: int, pace: dict) -> None:
        p = self.project
        t = self.time_of_step(g)
        for li, lane in enumerate(p.lanes):
            ph = self.phrase(li, g, pace)
            if ph is None:
                continue
            first, every, _, shard, _ = ph
            if (g - first) % every:
                continue
            length = self.lengths.get(shard, 1)
            # Every play of a phrase starts on the same frame, so it repeats.
            start = int(rand(p.seed, first, li, 5) * length) % max(1, length)
            voices = self._voices[li]
            voices.append(Voice(li, g, shard, t, self.time_of_step(g + every), 1.0, False, start, {}))
            prune(voices, t)

    def advance(self, t: float) -> int:
        g = self.step_at(t)
        if g < self._done:
            # Went back in time: replay from the start so choices stay identical.
            self.reset()
        start = max(self._done + 1, min(g, self.step_at(0.0)) if self._done < 0 else self._done + 1)
        for s in range(start, g + 1):
            self._trigger(s)
        self._done = max(self._done, g)
        return g

    # ---- the picture at time t -----------------------------------------

    def palette_index(self, bar: int) -> int:
        p = self.project
        count = max(1, len(p.palettes))
        if p.palette_mode == "bars":
            return (bar // max(1, p.palette_bars)) % count
        if p.palette_mode != "intensity":
            return 0
        # Advance one palette each time the section's intensity level (low / mid / high) changes.
        seq = self._palettes
        while len(seq) <= bar:
            b = len(seq)
            level = self._palette_level(b)
            idx = 0 if b == 0 else (seq[-1][0] + (level != seq[-1][1])) % count
            seq.append((idx, level))
        return seq[max(0, bar)][0]

    def _palette_level(self, bar: int) -> int:
        t = self.time_of_step(bar * 4 * self.project.steps_per_beat)
        v = self.analysis.at(max(0.0, t)).get("intensity", 0.0)
        return 0 if v < 0.33 else 1 if v < 0.66 else 2

    def punch_at(self, t: float) -> dict[str, float]:
        """Live punch-ins, or recorded ones when playing back a performance."""
        if self.recording or not any(e.get("type") == "punch" for e in self.project.performance):
            return dict(self.punch)
        held: dict[str, float] = {}
        for ev in self.project.performance:
            if ev.get("type") == "punch" and ev.get("t", 0.0) <= t:
                if ev.get("on"):
                    held[ev["fx"]] = float(ev.get("amount", 1.0))
                else:
                    held.pop(ev["fx"], None)
        return held

    def record_punch(self, t: float, name: str, on: bool, amount: float = 1.0) -> None:
        if on:
            self.punch[name] = amount
        else:
            self.punch.pop(name, None)
        if self.recording:
            self.project.performance.append({"t": round(t, 4), "type": "punch", "fx": name, "on": on, "amount": amount})

    def tempo(self, t: float) -> float:
        """The song's tempo (BPM) around t: its beats over the four seconds before (the first four at the start)."""
        t0 = max(0.0, t - 4.0)
        return (self.analysis.beat_position(t0 + 4.0) - self.analysis.beat_position(t0)) * 15.0

    def source(self, name: str, t: float, music: dict | None = None) -> float:
        """A modulation source (fx.SOURCES) at t, 0..1."""
        if name == "tempo":
            return fxlib.tempo_value(self.tempo(t))
        if music is None:
            music = self.analysis.at(max(0.0, t))
        return float(music.get(name, 0.0))

    def lane_frame(self, li: int, t: float) -> tuple[Voice | None, int]:
        """The voice lane li plays at t, and its frame: the newest sounding of the four started last by then."""
        seen = 0
        for v in reversed(self._voices[li]):
            if v.t0 > t:
                continue
            seen += 1
            if seen > 4:
                break
            if t < v.t1:
                length = self.lengths.get(v.shard, 1)
                n = int((t - v.t0) * self.pool_fps * v.speed)
                return v, (v.start - n if v.reverse else v.start + n) % max(1, length)
        return None, 0

    def state(self, t: float) -> FrameState:
        g = self.advance(t)
        p = self.project
        music = self.analysis.at(t)
        mods: dict[str, dict[str, float]] = {}
        for m in p.modulations:
            scope, _, name = m.target.partition(".")
            mods.setdefault(scope, {})
            x = fxlib.drive(m.mode, float(m.level), self.source(m.source, t, music))
            mods[scope][name] = mods[scope].get(name, 0.0) + m.amount * x
        punch = self.punch_at(t)
        hits = self.events.at(t)
        strikes = layer_strikes(p, hits, self.beats(t)) if any(n in hits for n in LAYER) else {}
        master = fxlib.add(p.master_fx, mods.get("master"), punch)
        # The colour delay on the whole picture is drawn on every layer.
        everywhere = {"rgb_delay": master["rgb_delay"]} if master.get("rgb_delay") else {}
        delay = prismlib.settings(p)
        taken, took = None, None
        if "prism" in hits:
            taken = prism_layer(p, hits["prism"][2])
            took = self.prism.layer(t, taken) if taken is not None else None
            if not took:
                taken = None
        lanes = []
        for li, lane in enumerate(p.lanes):
            voice, frame = self.lane_frame(li, t)
            lane_fx = fxlib.add(lane.fx, voice.fx if voice else {}, mods.get("all"), mods.get(f"lane{li}"), everywhere)
            delayed = None
            if voice and not lane.mute and lane_fx.get("rgb_delay", 0.0) > 0.0:
                gap = delay["gap"] / max(1.0, float(p.fps))
                frames = []
                for k in (1, 2):
                    v, f = self.lane_frame(li, t - k * gap)
                    frames.append((v.shard, f) if v else (voice.shard, frame))
                delayed = {"frames": frames, "order": delay["order"]}
            if li == taken and not lane.mute:
                # The Colour delay shard effect takes this layer over: red from the layer's input, green and blue
                # from its colour delay frames.
                (shard, frame), rest = took[0], took[1:]
                voice = Voice(li, voice.step if voice else g, shard, t, t, 1.0, False, frame, {})
                lane_fx = {**lane_fx, "rgb_delay": fxlib.clamp01(hits["prism"][0])}
                delayed = {"frames": rest, "order": "rgb"}
            lanes.append(LaneState(None if lane.mute else voice, frame, lane_fx, lane.opacity, lane.blend,
                                   strikes.get(li, {}), delayed))
        bar = int(math.floor(max(0.0, self.beats(t)) / 4))
        palette = p.palettes[self.palette_index(bar) % len(p.palettes)] if p.palettes else fxlib.PALETTES[0]
        pi, _ = self.pattern_for_step(g)
        return FrameState(t, g, pi, lanes, master, palette, music, hits, self.visual(hits, t), self.prism.state(t))

    def visual(self, hits: dict, t: float) -> dict | None:
        """The visual striking at t (visuals.strike) and what each of its steps heard, or None."""
        hit = hits.get("visuals")
        if not hit:
            return None
        t0 = self.events.started["visuals"]
        v = visuallib.strike(self.project, hit, t0, EVENTS["visuals"].seconds)
        if self._visual_music is None or self._visual_music[:2] != (v["seed"], t0):
            self._visual_music = (v["seed"], t0, [])
        heard = self._visual_music[2]
        while len(heard) <= v["steps"]:
            heard.append(visuallib.music_at(self.analysis, t0 + len(heard) / visuallib.RATE))
        v["music"] = heard[:v["steps"] + 1]
        return v
