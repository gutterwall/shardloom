// Shard effects: glitches, analog faults, film burns, fireworks and explosions that strike now and then,
// Colour effects that follow the music, and One layer effects (lens, mirror) that land on layers instead of the
// whole picture, and Colour delay (prism), which takes over one layer with the colour delay (prism.js) while it
// strikes. As events.py on the desktop; settings in project.shard_fx[name]:
//   rate 0..1 how often, sync -1..1 between / any / on the pulses, strength 0..1 how hard, and an effect's options;
//   when: "always", or a music source (fx.SOURCES) it strikes only while it is when_mode ("above" / "below")
//   when_level: fast or slow tempo, high or low energy and so on.

import { rand, pmod, pyround } from "./rand.js";
import { SOURCES, holds } from "./fx.js";
import { DEFAULT_OPTIONS as DEFAULT_VISUALS } from "./visuals.js";

const E = (label, group, about, seconds, envelope, follows = "", bothWays = false, peak = 0.4, layer = false,
  options = {}, stack = false) => ({ label, group, about, seconds, envelope, follows, bothWays, peak, layer, options,
  stack });

export const EVENTS = {
  datamosh: E("Datamosh", "Digital glitch", "Blocks smear the last frame along with the motion", 0.6, "flat"),
  pixel_sort: E("Pixel sort", "Digital glitch", "Bright pixels drag into streaks", 0.5, "swell"),
  corrupt: E("Corruption", "Digital glitch", "Broken blocks: swapped channels, wrong colours, copies", 0.3, "flat"),
  tear: E("Slice tear", "Digital glitch", "Horizontal slices torn sideways", 0.25, "spike"),
  vhs: E("VHS tracking", "Analog", "A rolling tracking band with snow and wobble", 0.8, "swell"),
  crt: E("CRT", "Analog", "Curved glass, scanlines, phosphor mask and glow", 1.0, "swell"),
  roll: E("Vertical roll", "Analog", "The picture loses hold and rolls", 0.5, "spike"),
  bleed: E("Chroma bleed", "Analog", "Colour smears off the picture with a ghost", 0.7, "swell"),
  burn: E("Film burn", "Film", "The frame catches in the gate and burns through", 1.6, "flat"),
  leak: E("Light leak", "Film", "Warm light floods in from the edge", 1.4, "swell"),
  damage: E("Film damage", "Film", "Scratches, dust, weave and flicker", 1.2, "flat"),
  fireworks: E("Fireworks", "Pyrotechnics", "Bursts of sparks that fall and fade", 2.2, "flat"),
  explosion: E("Explosion", "Pyrotechnics", "A fireball, shockwave, flash and shake", 1.4, "flat"),
  hue_shift: E("Hue shift", "Colour", "Turns the colours round the wheel, further when the music is intense",
    0.4, "flat", "intensity", false, 1.0),
  brightness: E("Brightness", "Colour", "Brighter when the music is loud, darker when it is quiet",
    0.4, "flat", "level", true, 1.0),
  saturation: E("Saturation", "Colour", "Richer colour when the music is intense, greyer when it is calm",
    0.4, "flat", "intensity", true, 1.0),
  lens: E("Colour lens", "One layer", "A coloured lens fades in over one of the overlay layers: " +
    "a new random colour each time", 3.0, "fade", "", false, 0.4, true),
  mirror: E("Mirror", "One layer", "Folds layers into mirror images or a kaleidoscope that zooms " +
    "from the middle or the edges, on the beat", 4.0, "flat", "", false, 0.4, true,
    { style: "kaleido", segments: 6, zoom: "middle", depth: 0.5, layers: 1, beat: true, leaves: 0 }),
  // Last, so the effects before it keep their strikes (the index is part of each draw).
  flip: E("Colour flip", "Colour", "A strobe that turns over one or more of the red, green and blue " +
    "channels, a new mix on every flash", 1.5, "flat", "", false, 0.4, false, { flashes: 2 }),
  // After flip for the same reason.
  visuals: E("MilkDrop", "Visuals", "A MilkDrop-style music visual, drawn live and mixed into the layers: " +
    "plus, minus, occlude, overlay, multiply or behind them as a background", 8.0, "fade", "", false, 0.25, false,
    DEFAULT_VISUALS, true),
  // After visuals for the same reason.
  erase: E("Tape erase", "Analog", "Worn, half-erased tape: blocky snow eats in from the edges and the dark " +
    "parts, with dropouts", 1.2, "swell"),
  // After erase for the same reason. Its layer: 1, 2, 3 ... or 0 for a random one each strike (prismLayer()).
  prism: E("Colour delay", "Colour delay", "Takes over a layer with one shard played slowly, its red, green " +
    "and blue from frames apart: what moves splits into its colours", 6.0, "flat", "", false, 0.25, true,
    { layer: 0, strength: 1.0 }),
  // After prism for the same reason.
  facets: E("Kaleidoscope prism", "One layer", "Splits layers into many images, as a multi-image prism " +
    "filter does: a ring of them round the middle, a row, or images within images, with rainbow edges",
    4.0, "flat", "", false, 0.4, true,
    { style: "ring", faces: 6, spread: 0.5, fringe: 0.4, layers: 1, beat: true }),
  // After facets for the same reason.
  grating: E("Diffraction grating", "One layer", "Rainbows spread out from the lights, as through diffraction " +
    "(rave) glasses: repeating rainbows one way, crossed, or in a star", 4.0, "flat", "", false, 0.4, true,
    { style: "cross", orders: 2, spread: 0.5, level: 0.8, layers: 1, beat: true }),
  // After grating for the same reason.
  blast: E("Blast", "Light filters", "Rainbow beams and flares shoot out from the lights", 4.0, "flat", "", false, 0.4,
    true, { rays: 2, size: 0.5, level: 0.85, glow: 0.4, layers: 1, beat: true }),
  love: E("Love", "Light filters", "Each light becomes a glowing heart with rainbow edges", 4.0, "flat", "", false, 0.4,
    true, { size: 0.5, level: 0.85, glow: 0.3, layers: 1, beat: true }),
  vortex: E("Vortex", "Light filters", "Rainbow spirals wind out from the lights and turn", 4.0, "flat", "", false, 0.4,
    true, { arms: 2, size: 0.5, level: 0.85, glow: 0.4, layers: 1, beat: true }),
};
export const NAMES = Object.keys(EVENTS);
// The whole-picture ones, in shaders.EVENTS order.
export const PICTURE = NAMES.filter(n => !EVENTS[n].layer && !EVENTS[n].stack);
export const LAYER = NAMES.filter(n => EVENTS[n].layer);      // the ones that land on layers (One layer, Colour delay)
export const GROUPS = ["Digital glitch", "Analog", "Film", "Pyrotechnics", "Colour", "One layer", "Light filters",
  "Visuals", "Colour delay"];
export const LIGHT_FILTERS = ["blast", "love", "vortex"];

export const MIRROR_STYLES = ["mirror", "quad", "kaleido"];   // shaders.EFFECTS fold_style 0, 1, 2
export const MIRROR_ZOOMS = ["middle", "edges", "none"];
export const FACET_STYLES = ["ring", "row", "fractal"];   // shaders.EFFECTS facet_style 0, 1, 2
export const GRATING_STYLES = ["lines", "cross", "star"];  // shaders.EFFECTS grate_style 0, 1, 2
export const FLASHES = [1, 2, 4];                              // Colour flip flashes per beat

export function defaultSetting() {
  return { rate: 0, sync: 0, strength: 0.7, when: "always", when_mode: "above", when_level: 0.5 };
}

export function setting(project, name) {
  const ev = EVENTS[name];
  const out = { ...defaultSetting(), ...(ev ? ev.options : {}), ...((project.shard_fx || {})[name] || {}) };
  // Lists (the visuals' presets and blends) are copied, so changing them never changes the defaults or the project.
  for (const k of Object.keys(out)) if (Array.isArray(out[k])) out[k] = [...out[k]];
  return out;
}

// 0..1 over a strike's life (age 0..1).
export function envelope(kind, age) {
  if (age < 0 || age >= 1) return 0;
  if (kind === "spike") return (1 - age) ** 2;
  if (kind === "swell") return Math.sin(Math.PI * age);
  if (kind === "fade") return Math.min(1, age / 0.4, (1 - age) / 0.25);
  return Math.min(1, age / 0.04, (1 - age) / 0.15);
}

// As hsv() in the shaders (h 0..1).
export function hsv(h, s, v) {
  const k = n => Math.min(1, Math.max(0, Math.abs(pmod(h * 6 + n, 6) - 3) - 1));
  return [0, 4, 2].map(n => v * (1 + (k(n) - 1) * s));
}

// Which layers a strike of a One layer effect lands on: count of them, from its seed.
// The lens goes on the overlay layers (above the first) when there are any; the mirror on any layer.
export function pickLayers(project, name, seed, count) {
  let lanes = project.lanes.map((lane, li) => [lane, li]).filter(([lane]) => !lane.mute).map(([, li]) => li);
  if (name === "lens" && lanes.length > 1) {
    const over = lanes.filter(li => li > 0);
    if (over.length) lanes = over;
  }
  const key = Math.floor(seed * 1e6);
  const i = NAMES.indexOf(name);
  const order = new Map(lanes.map(li => [li, rand(project.seed, 3571, i, li, key)]));
  lanes.sort((a, b) => order.get(a) - order.get(b) || a - b);
  return lanes.slice(0, Math.max(1, count));
}

// Which of red, green and blue a Colour flip flash with this seed turns over (as shaders.EVENTS).
export function flipChannels(sd) {
  const m = 1 + Math.min(6, Math.trunc(sd * 7));
  return [!!(m & 1), !!(m & 2), !!(m & 4)];
}

// Colour flip at song position beats: [lit now, the seed of this flash], for a strike with seed sd.
export function strobe(project, beats, sd) {
  let f = Math.trunc(Number(setting(project, "flip").flashes));
  if (!FLASHES.includes(f)) f = 2;
  const phase = beats * f;
  const k = Math.floor(phase);
  return [phase - k < 0.5, rand(project.seed, 6007, k, Math.floor(sd * 1e6))];
}

// The layer a Colour delay strike with seed sd takes over: its layer setting (1, 2, 3 ...) when that layer plays, else
// (0, or a muted or missing layer) one of the playing layers picked by the seed; null when none plays.
export function prismLayer(project, sd) {
  const want = pyround(Number(setting(project, "prism").layer ?? 0));
  if (want >= 1 && want <= project.lanes.length && !project.lanes[want - 1].mute) return want - 1;
  if (!project.lanes.some(lane => !lane.mute)) return null;
  return pickLayers(project, "prism", sd, 1)[0];
}

// layer index -> the shader settings of the One layer effects striking it (see shaders.EFFECTS).
// hits: Scheduler.at(t); beats: the song position in beats, for the mirror's beat moves.
export function layerStrikes(project, hits, beats) {
  const out = {};
  const put = (li, values) => { out[li] = { ...(out[li] || {}), ...values }; };
  let hit = hits.lens;
  if (hit) {
    const [amount, , sd] = hit;
    const [r, g, b] = hsv(pmod(sd * 7, 1), 0.85, 1);
    for (const li of pickLayers(project, "lens", sd, 1)) put(li, { lens: amount, lens_r: r, lens_g: g, lens_b: b });
  }
  hit = hits.mirror;
  if (hit) {
    const [amount, age, sd] = hit;
    const s = setting(project, "mirror");
    const style = MIRROR_STYLES.includes(s.style) ? MIRROR_STYLES.indexOf(s.style) : 2;
    const segments = Math.min(12, Math.max(3, pyround(Number(s.segments))));
    const depth = Math.min(1, Math.max(0, Number(s.depth)));
    const frac = beats - Math.floor(beats);
    let zoom, turn;
    if (s.beat) {
      zoom = depth * (1 - frac) ** 2;                     // punches in on each beat and eases off
      const notch = [Math.PI / 2, Math.PI / 4, Math.PI / segments][style];
      turn = Math.floor(beats) * notch;                   // a notch round on each beat
    } else {
      zoom = depth * Math.sin(Math.PI * Math.min(1, Math.max(0, age)));
      turn = age * 1.2;
    }
    zoom *= { middle: 1, edges: -1 }[s.zoom] ?? 0;
    turn += sd * 2 * Math.PI;
    const leaves = Math.min(1, Math.max(0, Number(s.leaves ?? 0)));
    // The leaves' colours: new ones on each beat when on the beat.
    const leafSeed = s.beat ? pmod(sd + 0.6180339887 * Math.floor(beats), 1) : sd;
    for (const li of pickLayers(project, "mirror", sd, Math.trunc(Number(s.layers)))) {
      put(li, { fold: amount, fold_style: style, fold_segments: segments, fold_zoom: zoom,
        fold_turn: pmod(turn, 2 * Math.PI), fold_leaves: leaves, fold_seed: leafSeed });
    }
  }
  hit = hits.facets;
  if (hit) {
    const [amount, age, sd] = hit;
    const s = setting(project, "facets");
    const style = FACET_STYLES.includes(s.style) ? FACET_STYLES.indexOf(s.style) : 0;
    const faces = Math.min(8, Math.max(3, pyround(Number(s.faces))));
    let spread = Math.min(1, Math.max(0, Number(s.spread)));
    let turn;
    if (s.beat) {
      const frac = beats - Math.floor(beats);
      spread *= 1 + 0.35 * (1 - frac) ** 2;              // the images spring apart on each beat
      turn = Math.floor(beats) * Math.PI / faces;          // and the glass turns half a face each beat
    } else {
      spread *= 0.6 + 0.4 * Math.sin(Math.PI * Math.min(1, Math.max(0, age)));   // they drift apart and back
      turn = age * 0.8;
    }
    turn += sd * 2 * Math.PI;
    for (const li of pickLayers(project, "facets", sd, Math.trunc(Number(s.layers)))) {
      put(li, { facet: amount, facet_style: style, facet_count: faces, facet_spread: spread,
        facet_turn: pmod(turn, 2 * Math.PI), facet_fringe: Math.min(1, Math.max(0, Number(s.fringe))) });
    }
  }
  hit = hits.grating;
  if (hit) {
    const [amount, age, sd] = hit;
    const s = setting(project, "grating");
    const style = GRATING_STYLES.includes(s.style) ? GRATING_STYLES.indexOf(s.style) : 1;
    let spread = Math.min(1, Math.max(0, Number(s.spread)));
    if (s.beat) {
      const frac = beats - Math.floor(beats);
      spread *= 1 + 0.4 * (1 - frac) ** 2;               // the rainbows flare out on each beat
    } else {
      spread *= 0.7 + 0.3 * Math.sin(Math.PI * Math.min(1, Math.max(0, age)));   // they stretch out and back
    }
    const turn = sd * 2 * Math.PI + age * 0.3;           // the glasses tilt a little through the strike
    for (const li of pickLayers(project, "grating", sd, Math.trunc(Number(s.layers)))) {
      put(li, { grate: amount, grate_style: style, grate_orders: Math.min(3, Math.max(1, pyround(Number(s.orders)))),
        grate_spread: spread, grate_turn: pmod(turn, 2 * Math.PI),
        grate_level: Math.min(0.95, Math.max(0, Number(s.level))) });
    }
  }
  for (const name of LIGHT_FILTERS) {
    hit = hits[name];
    if (hit) {
      const s = setting(project, name);
      for (const li of pickLayers(project, name, hit[2], Math.trunc(Number(s.layers)))) {
        put(li, lightFilter(name, s, hit, beats));
      }
    }
  }
  return out;
}

// The shader settings of a Light filter (blast, love, vortex) with settings s, for a strike hit [amount, age, seed] at
// song position beats. On the beat they swell on every beat; off it they grow and shrink once.
export function lightFilter(name, s, hit, beats) {
  const [amount, age, sd] = hit;
  const swell = s.beat ? 1 + { love: 0.25, blast: 0.5, vortex: 0.3 }[name] * (1 - (beats - Math.floor(beats))) ** 2
    : 0.7 + 0.3 * Math.sin(Math.PI * Math.min(1, Math.max(0, age)));
  const size = Math.min(1, Math.max(0, Number(s.size))) * swell;
  const out = { [name]: amount, [`${name}_level`]: Math.min(0.95, Math.max(0, Number(s.level))),
    [`${name}_glow`]: Math.min(1, Math.max(0, Number(s.glow))) };
  if (name === "blast") {
    Object.assign(out, { blast_rays: Math.min(4, Math.max(1, pyround(Number(s.rays)))), blast_reach: size,
      blast_turn: pmod(sd * 2 * Math.PI + age * 0.2, 2 * Math.PI) });
  } else if (name === "love") {
    out.love_size = size;
  } else {
    const spin = sd < 0.5 ? 1 : -1;                       // some turn one way, some the other
    Object.assign(out, { vortex_arms: Math.min(4, Math.max(1, pyround(Number(s.arms)))), vortex_size: size,
      vortex_turn: pmod(sd * 2 * Math.PI + spin * age * 2.5, 2 * Math.PI) });
  }
  return out;
}

// The chance of a strike on a step with this pulse (0 between the beats .. 1 on a strong beat).
export function chance(rate, sync, pulse, peak = 0.4) {
  const weight = 1 + sync * (2 * pulse - 1);
  return Math.max(0, Math.min(1, peak * rate ** 1.5 * weight));
}

// Which shard effects are striking at a time, for one engine.
export class Scheduler {
  constructor(engine) {
    this.engine = engine;
    this.steps = new Map();
    this.manual = {};          // name -> time it was set off by hand (not saved)
    // Effects drawn into the stack take turns (turns()): name -> [settings key, last step looked at, start steps].
    this.turnsBy = {};
    this.started = {};         // name -> when the strike at the last at() began (exactly)
    this.sources = new Map();  // "source step" -> its value at the step's start
  }

  reset() {
    this.steps.clear();
    this.turnsBy = {};
    this.sources.clear();
  }

  // Whether an effect with settings s may strike on step g: its when condition holds at the step's start.
  allowed(s, g) {
    const src = s.when ?? "always";
    if (!SOURCES.includes(src)) return true;
    const key = `${src} ${g}`;
    let x = this.sources.get(key);
    if (x === undefined) {
      x = this.engine.source(src, this.step(g)[0]);
      if (this.sources.size > 8192) this.sources.clear();
      this.sources.set(key, x);
    }
    return holds(s.when_mode ?? "above", Number(s.when_level ?? 0.5), x);
  }

  // The steps up to now on which an effect that takes turns (the visuals) starts a strike: as any effect, but a new
  // one only once the last has finished. Worked out from the first step on and kept, as events.Scheduler.turns().
  turns(i, name, s, now) {
    const p = this.engine.project;
    const ev = EVENTS[name];
    const key = JSON.stringify([p.seed, Number(s.rate), Number(s.sync), s.when ?? "always", s.when_mode ?? "above",
      Number(s.when_level ?? 0.5)]);
    let got = this.turnsBy[name];
    if (!got || got[0] !== key) got = [key, -1, []];
    const [, done, starts] = got;
    for (let g = done + 1; g <= now; g++) {
      const [t0, pulse] = this.step(g);
      if (starts.length && t0 < this.step(starts[starts.length - 1])[0] + ev.seconds) continue;
      if (rand(p.seed, 7919, i, g) < chance(Number(s.rate), Number(s.sync), pulse, ev.peak) && this.allowed(s, g)) {
        starts.push(g);
      }
    }
    this.turnsBy[name] = [key, Math.max(done, now), starts];
    return starts;
  }

  // [start time, pulse] of step g; the pulse is the beat itself and how hard the music hits there.
  step(g) {
    let got = this.steps.get(g);
    if (got === undefined) {
      const e = this.engine;
      const t = e.timeOfStep(g);
      const onBeat = pmod(g, Math.max(1, e.project.steps_per_beat)) === 0 ? 1 : 0;
      const onset = e.analysis.at(Math.max(0, t)).onset || 0;
      got = [t, 0.6 * onBeat + 0.4 * Math.min(1, Math.max(0, onset))];
      if (this.steps.size > 4096) this.steps.clear();
      this.steps.set(g, got);
    }
    return got;
  }

  fire(name, t) {
    this.manual[name] = t;
  }

  // name -> [amount, age 0..1, seed 0..1] for each effect striking at t; Colour amounts may run -1..1.
  at(t) {
    const e = this.engine, p = e.project;
    const out = {};
    let music = null;
    const now = e.stepAt(t);
    NAMES.forEach((name, i) => {
      const ev = EVENTS[name];
      const s = setting(p, name);
      const strength = Number(s.strength);
      if (strength <= 0) return;
      let hit = null;
      let held = 0;            // Colour effects: the strongest of the strikes still going, so they join up
      if (s.rate > 0 && ev.stack) {
        const starts = this.turns(i, name, s, now);
        let k = starts.length - 1;
        while (k >= 0 && starts[k] > now) k--;
        if (k >= 0) {
          const t0 = this.step(starts[k])[0];
          if (t0 <= t && t < t0 + ev.seconds) hit = [t0, rand(p.seed, 104729, i, starts[k])];
        }
      } else if (s.rate > 0) {
        for (let g = now; g >= 0; g--) {
          const [t0, pulse] = this.step(g);
          if (t0 < t - ev.seconds) break;
          if (t0 <= t && rand(p.seed, 7919, i, g) < chance(Number(s.rate), Number(s.sync), pulse, ev.peak)
              && this.allowed(s, g)) {
            if (hit === null) hit = [t0, rand(p.seed, 104729, i, g)];
            if (!ev.follows) break;
            held = Math.max(held, envelope(ev.envelope, (t - t0) / ev.seconds));
          }
        }
      }
      const byHand = this.manual[name];
      if (byHand !== undefined && byHand <= t && t < byHand + ev.seconds && (hit === null || byHand > hit[0])) {
        hit = [byHand, (byHand * 7.31) % 1];
      }
      if (hit === null) return;
      this.started[name] = hit[0];
      const age = (t - hit[0]) / ev.seconds;
      let amount = strength * Math.max(held, envelope(ev.envelope, age));
      if (ev.follows) {
        if (music === null) music = e.analysis.at(Math.max(0, t));
        const level = Math.min(1, Math.max(0, music[ev.follows] || 0));
        amount *= ev.bothWays ? 2 * level - 1 : level;
        hit = [hit[0], rand(p.seed, 104729, i)];     // the same direction all through the song
      }
      let sd = hit[1];
      if (name === "flip") {
        let lit;
        [lit, sd] = strobe(p, e.beats(t), sd);
        if (!lit) return;
      }
      if (amount !== 0) out[name] = [amount, age, sd];
    });
    return out;
  }
}
