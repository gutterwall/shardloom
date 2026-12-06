// Colour delay: in the quiet passages of the song, one shard plays slowly with its red, green and blue taken from
// frames a little apart, so whatever moves splits into its colours and whatever holds still lines up in true colour.
// When the music picks up again, the layers and their effects come back. As prism.py on the desktop; the settings
// live in project.prism:
//   on, source (fx.SOURCES: what brings it in, "intensity" by default), mode ("below": quiet passages, slow tempos;
//   "above": loud passages, fast tempos), level (older projects kept it as "below"), slow (playback speed),
//   gap (output frames between channels), hold (beats each shard is held), order (the channel that leads, then the
//   next, then the last). The gap and the order are also the rgb_delay effect's, which works on the layers, and the
//   speed, gap, hold and order are the Colour delay shard effect's (events.EVENTS.prism), which takes over one layer.

import { rand, pmod, pyround } from "./rand.js";
import { SOURCES, holds } from "./fx.js";

export const ORDERS = ["rgb", "rbg", "grb", "gbr", "brg", "bgr"];
export const HOLDS = [2, 4, 8, 16, 32];
const LOOK = 4;                 // the beats the intensity is averaged over

export function defaultPrism() {
  return { on: false, source: "intensity", mode: "below", level: 0.35, slow: 0.25, gap: 10, hold: 8, order: "rgb" };
}

// Settings saved by an older version, as this one keeps them (the quiet level was "below").
export function migrate(saved) {
  const out = { ...(saved || {}) };
  if ("below" in out) {
    if (!("level" in out)) out.level = out.below;
    delete out.below;
  }
  return out;
}

export function settings(project) {
  const out = { ...defaultPrism(), ...migrate(project.prism) };
  if (!SOURCES.includes(out.source)) out.source = "intensity";
  if (out.mode !== "above" && out.mode !== "below") out.mode = "below";
  out.level = Math.min(1, Math.max(0, Number(out.level)));
  out.slow = Math.min(1, Math.max(0.05, Number(out.slow)));
  out.gap = Math.min(30, Math.max(1, pyround(Number(out.gap))));
  out.hold = Math.min(64, Math.max(1, pyround(Number(out.hold))));
  if (!ORDERS.includes(out.order)) out.order = "rgb";
  return out;
}

// Frame i of a shard played forwards, then backwards, then forwards again.
export function bounce(i, length) {
  if (length <= 1) return 0;
  const period = 2 * (length - 1);
  const m = pmod(i, period);
  return m < length ? m : period - m;
}

function smooth(x) {
  x = Math.min(1, Math.max(0, x));
  return x * x * (3 - 2 * x);
}

// The colour delay for one engine.
export class Prism {
  constructor(engine) {
    this.engine = engine;
    this._beats = new Map();
    this._key = null;
  }

  reset() {
    this._beats.clear();
  }

  // Whether beat k brings the colour delay in (a quiet beat, with the default settings).
  holds(k, s) {
    const key = `${s.source} ${s.mode} ${s.level}`;
    if (key !== this._key) {
      this._beats.clear();
      this._key = key;
    }
    let got = this._beats.get(k);
    if (got === undefined) {
      const e = this.engine;
      const spb = e.project.steps_per_beat;
      let total = 0;
      for (let j = 0; j < LOOK; j++) {
        const t = e.timeOfStep((k - j) * spb);
        total += e.source(s.source, Math.max(0, t));
      }
      got = holds(s.mode, s.level, total / LOOK);
      if (this._beats.size > 4096) this._beats.clear();
      this._beats.set(k, got);
    }
    return got;
  }

  // 0 (the layers) .. 1 (the colour delay) at time t: crosses over during the first beat of a change.
  amount(t, s) {
    const b = this.engine.beats(t);
    const k = Math.floor(b);
    const now = this.holds(k, s) ? 1 : 0;
    const before = this.holds(k - 1, s) ? 1 : 0;
    return before + (now - before) * smooth(b - k);
  }

  _draw(h, ids, salt, ...more) {
    const e = this.engine;
    // Calm shards (little movement) come up most, as the intensity choice does in a quiet part.
    const weights = ids.map(i => Math.exp(-(((e.shards.get(i).energy ?? 0.5) / 0.35) ** 2)) + 0.05);
    let pick = rand(e.project.seed, h, salt, ...more) * weights.reduce((a, w) => a + w, 0);
    for (let k = 0; k < ids.length; k++) {
      pick -= weights[k];
      if (pick <= 0) return ids[k];
    }
    return ids[ids.length - 1];
  }

  // The shard held during hold h (beats h * hold to (h + 1) * hold): with three shards or more, never the one held
  // just before. lane: for the Colour delay shard effect on that layer, from the layer's own shards.
  shard(h, lane = null) {
    const e = this.engine;
    let ids, more;
    if (lane === null) {
      const playing = e.project.lanes.filter(ln => !ln.mute);
      const lanes = playing.length ? playing : e.project.lanes;
      ids = lanes.length ? e._candidates(lanes[0]) : [...e.shards.keys()];
      more = [];
    } else {
      ids = e._candidates(e.project.lanes[lane]);
      more = [lane + 1];
    }
    if (pmod(h, 2) === 0 || ids.length === 1) return this._draw(h, ids, 131, ...more);
    // The odd holds pick from what the even ones on either side don't, so no shard is held twice running.
    const either = [this._draw(h - 1, ids, 131, ...more), this._draw(h + 1, ids, 131, ...more)];
    const rest = ids.filter(i => !either.includes(i));
    return this._draw(h, rest.length ? rest : ids.filter(i => i !== either[0]), 137, ...more);
  }

  // [shard, frame] the colour delay shows at time t (on that layer, for the shard effect).
  frame(t, s, lane = null) {
    const e = this.engine;
    const b = e.beats(t);
    const hold = s.hold;
    const h = Math.floor(b / hold);
    const shard = this.shard(h, lane);
    const length = Math.max(1, e.lengths.get(shard) || 1);
    const t0 = e.timeOfStep(h * hold * e.project.steps_per_beat);
    const more = lane === null ? [] : [lane + 1];
    const start = Math.trunc(rand(e.project.seed, h, 139, ...more) * length) % length;
    const n = Math.floor(Math.max(0, t - t0) * e.poolFps * s.slow);
    return [shard, bounce(start + n, length)];
  }

  // The [shard, frame] of red, green and blue at time t.
  frames(t, s, lane = null) {
    const gap = s.gap / Math.max(1, Number(this.engine.project.fps));
    return ["r", "g", "b"].map(c => this.frame(t - s.order.indexOf(c) * gap, s, lane));
  }

  // The Colour delay shard effect on layer lane at time t: the [shard, frame] of red, green and blue.
  layer(t, lane) {
    if (!this.engine.shards.size) return null;
    return this.frames(t, settings(this.engine.project), lane);
  }

  // {amount: 0..1, frames: the [shard, frame] of red, green and blue} at time t, or null when off.
  state(t) {
    const e = this.engine;
    const s = settings(e.project);
    if (!s.on || !e.shards.size) return null;
    const amount = this.amount(t, s);
    if (amount <= 0) return null;
    return { amount, frames: this.frames(t, s) };
  }
}
