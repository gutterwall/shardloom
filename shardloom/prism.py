"""Colour delay: in the quiet passages of the song, one shard plays slowly with its red, green and blue taken from
frames a little apart, so whatever moves splits into its colours and whatever holds still lines up in true colour.
When the music picks up again, the layers and their effects come back.

Settings, in Project.prism:
  on      bool
  source  the music source (fx.SOURCES) that brings it in: "intensity" (the default), "tempo", "bass" ...
  mode    "below" (quiet passages, slow tempos) or "above" (loud passages, fast tempos)
  level   0..1      the level the source crosses (older projects kept it as "below")
  slow    0.05..1   how fast the shard plays (0.25: a quarter of its speed)
  gap     1..30     output frames between one channel and the next
  hold    beats     how long each shard is held before the next
  order   the channel that leads, then the next, then the last: "rgb" is red, green 10 frames later, blue 10 after that

The quiet beats and the shards are worked out from the beat number alone, so a render is the same from any point,
and Liveshard can use it live. A beat brings it in when the source, averaged over it and the three beats before, is
below (or above) the level; the picture crosses over to (or back from) the colour delay over a beat.

The frames apart and the colour order are also the rgb_delay effect's (fx.FX), which works on the layers, and the
speed, frames apart, hold and colour order are the Colour delay shard effect's (events.EVENTS["prism"]), which strikes
like the other shard effects and takes over one layer: Prism.layer() gives that layer's frames.
"""

from __future__ import annotations

import math

from . import fx as fxlib

ORDERS = ["rgb", "rbg", "grb", "gbr", "brg", "bgr"]
HOLDS = [2, 4, 8, 16, 32]
LOOK = 4                    # the beats the intensity is averaged over


def default_prism() -> dict:
    return {"on": False, "source": "intensity", "mode": "below", "level": 0.35, "slow": 0.25, "gap": 10, "hold": 8,
            "order": "rgb"}


def migrate(saved: dict | None) -> dict:
    """Settings saved by an older version, as this one keeps them (the quiet level was "below")."""
    saved = dict(saved or {})
    if "below" in saved:
        saved.setdefault("level", saved["below"])
        del saved["below"]
    return saved


def settings(project) -> dict:
    out = default_prism()
    out.update(migrate(getattr(project, "prism", None)))
    if out["source"] not in fxlib.SOURCES:
        out["source"] = "intensity"
    if out["mode"] not in ("above", "below"):
        out["mode"] = "below"
    out["level"] = min(1.0, max(0.0, float(out["level"])))
    out["slow"] = min(1.0, max(0.05, float(out["slow"])))
    out["gap"] = min(30, max(1, int(round(float(out["gap"])))))
    out["hold"] = min(64, max(1, int(round(float(out["hold"])))))
    if out["order"] not in ORDERS:
        out["order"] = "rgb"
    return out


def bounce(i: int, length: int) -> int:
    """Frame i of a shard played forwards, then backwards, then forwards again."""
    if length <= 1:
        return 0
    period = 2 * (length - 1)
    m = i % period
    return m if m < length else period - m


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


class Prism:
    """The colour delay for one engine (sequencer.Engine, or the web's port)."""

    def __init__(self, engine):
        self.engine = engine
        self._beats: dict[int, bool] = {}
        self._key: tuple | None = None

    def reset(self) -> None:
        self._beats.clear()

    def holds(self, k: int, s: dict) -> bool:
        """Whether beat k brings the colour delay in (a quiet beat, with the default settings)."""
        key = (s["source"], s["mode"], s["level"])
        if key != self._key:
            self._beats.clear()
            self._key = key
        got = self._beats.get(k)
        if got is None:
            e = self.engine
            spb = e.project.steps_per_beat
            total = 0.0
            for j in range(LOOK):
                t = e.time_of_step((k - j) * spb)
                total += e.source(s["source"], max(0.0, t))
            got = fxlib.holds(s["mode"], s["level"], total / LOOK)
            if len(self._beats) > 4096:
                self._beats.clear()
            self._beats[k] = got
        return got

    def amount(self, t: float, s: dict) -> float:
        """0 (the layers) .. 1 (the colour delay) at time t: crosses over during the first beat of a change."""
        b = self.engine.beats(t)
        k = math.floor(b)
        now = 1.0 if self.holds(k, s) else 0.0
        before = 1.0 if self.holds(k - 1, s) else 0.0
        return before + (now - before) * smooth(b - k)

    def _draw(self, h: int, ids: list[int], salt: int, *more: int) -> int:
        from .sequencer import rand

        e = self.engine
        # Calm shards (little movement) come up most, as the intensity choice does in a quiet part.
        weights = [math.exp(-(getattr(e.shards[i], "energy", 0.5) / 0.35) ** 2) + 0.05 for i in ids]
        pick = rand(e.project.seed, h, salt, *more) * sum(weights)
        for i, w in zip(ids, weights):
            pick -= w
            if pick <= 0:
                return i
        return ids[-1]

    def shard(self, h: int, lane: int | None = None) -> int:
        """The shard held during hold h (beats h * hold to (h + 1) * hold): with three shards or more, never the one
        held just before. lane: for the Colour delay shard effect on that layer, from the layer's own shards."""
        e = self.engine
        if lane is None:
            lanes = [ln for ln in e.project.lanes if not ln.mute] or e.project.lanes
            ids = e._candidates(lanes[0]) if lanes else list(e.shards)
            more: tuple[int, ...] = ()
        else:
            ids = e._candidates(e.project.lanes[lane])
            more = (lane + 1,)
        if h % 2 == 0 or len(ids) == 1:
            return self._draw(h, ids, 131, *more)
        # The odd holds pick from what the even ones on either side don't, so no shard is held twice running.
        either = (self._draw(h - 1, ids, 131, *more), self._draw(h + 1, ids, 131, *more))
        return self._draw(h, [i for i in ids if i not in either] or [i for i in ids if i != either[0]], 137, *more)

    def frame(self, t: float, s: dict, lane: int | None = None) -> tuple[int, int]:
        """(shard, frame) the colour delay shows at time t (on that layer, for the shard effect)."""
        from .sequencer import rand

        e = self.engine
        b = e.beats(t)
        hold = s["hold"]
        h = math.floor(b / hold)
        shard = self.shard(h, lane)
        length = max(1, e.lengths.get(shard, 1))
        t0 = e.time_of_step(h * hold * e.project.steps_per_beat)
        more = () if lane is None else (lane + 1,)
        start = int(rand(e.project.seed, h, 139, *more) * length) % length
        n = int(math.floor(max(0.0, t - t0) * e.pool_fps * s["slow"]))
        return shard, bounce(start + n, length)

    def frames(self, t: float, s: dict, lane: int | None = None) -> list[tuple[int, int]]:
        """The (shard, frame) of red, green and blue at time t."""
        gap = s["gap"] / max(1.0, float(self.engine.project.fps))
        return [self.frame(t - s["order"].index(c) * gap, s, lane) for c in "rgb"]

    def layer(self, t: float, lane: int) -> list[tuple[int, int]] | None:
        """The Colour delay shard effect on layer lane at time t: the (shard, frame) of red, green and blue."""
        if not self.engine.shards:
            return None
        return self.frames(t, settings(self.engine.project), lane)

    def state(self, t: float) -> dict | None:
        """{"amount": 0..1, "frames": the (shard, frame) of red, green and blue} at time t, or None when off."""
        e = self.engine
        s = settings(e.project)
        if not s["on"] or not e.shards:
            return None
        amount = self.amount(t, s)
        if amount <= 0.0:
            return None
        return {"amount": amount, "frames": self.frames(t, s)}
