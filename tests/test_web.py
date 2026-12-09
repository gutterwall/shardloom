"""The phone app's JavaScript against the desktop's Python: the same random numbers, cuts, analysis, sequencer
and timeline, so a project plays the same on both. Runs in Chrome through Playwright; skipped without them.
"""

from __future__ import annotations

import base64
import functools
import http.server
import json
import random
import shutil
import threading
from pathlib import Path

import numpy as np
import pytest

playwright = pytest.importorskip("playwright.sync_api")

from shardloom import pace as pacelib  # noqa: E402
from shardloom.analysis import RATE, Analysis, analyse_samples  # noqa: E402
from shardloom.compose import Program  # noqa: E402
from shardloom.sequencer import Engine, Project, Title, rand, starter_project  # noqa: E402
from shardloom.slicer import Shard, plan_cuts  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def page():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with playwright.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
        except Exception:
            if not shutil.which("chromium"):
                pytest.skip("no Chrome for the web tests")
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        pg = browser.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{server.server_address[1]}/tests/web_harness.html")
        pg.wait_for_function("window.ready === true")
        yield pg
        browser.close()
    server.shutdown()
    assert not errors, errors


def js(page, body: str, arg=None):
    """Runs body (an async function body with `m` holding the modules and `arg`) in the page."""
    return page.evaluate(f"async (arg) => {{ const m = window.mods; {body} }}", arg)


def test_rand_matches(page):
    keys = [[1, 2, 3], [99, -4, 0, 7], [123456, 7919, 3, 88], [5], [2**40, 3, -1]]
    got = js(page, "return arg.map(k => m.rand.rand(...k));", keys)
    assert got == [rand(*k) for k in keys]


def test_python_random_matches(page):
    for seed in (1, 42, 99999, 2**40 + 5):
        r = random.Random(seed)
        want = [r.random(), r.uniform(2, 5), r.choices([0, 1, 2], weights=[3.0, 1.0, 0.5])[0],
                r.choice(["a", "b", "c", "d"]), r.choice([-1, 1]), r.random()]
        got = js(page, """const r = new m.rand.PyRandom(arg);
            return [r.random(), r.uniform(2, 5), r.choices([0, 1, 2], [3, 1, 0.5]), r.choice(["a", "b", "c", "d"]),
                    r.choice([-1, 1]), r.random()];""", seed)
        assert got == want


def test_cuts_match(page):
    want = plan_cuts([30.0, 12.5, 0.1, 60.0], 40, 0.25, 1.5, random.Random(7), weights=[1.0, 2.0, 1.0, 0.5])
    got = js(page, "return m.pool.planCuts([30, 12.5, 0.1, 60], 40, 0.25, 1.5, new m.rand.PyRandom(7), [1, 2, 1, 0.5]);")
    assert [tuple(c) for c in got] == want


def song(seconds=12.0, bpm=124.0):
    """Kicks on the beat, hats between, a pad that gets louder: something with beats and sections."""
    t = np.arange(int(seconds * RATE)) / RATE
    rng = np.random.default_rng(3)
    x = 0.05 * np.sin(2 * np.pi * 220 * t) * (0.3 + 0.7 * t / seconds)
    period = 60.0 / bpm
    for b in np.arange(0.4, seconds, period):
        i = int(b * RATE)
        n = min(len(t) - i, int(0.12 * RATE))
        x[i:i + n] += np.sin(2 * np.pi * 60 * t[:n]) * np.exp(-t[:n] * 30)
        j = int((b + period / 2) * RATE)
        n = min(len(t) - j, int(0.03 * RATE))
        if n > 0:
            x[j:j + n] += 0.3 * rng.standard_normal(n) * np.exp(-t[:n] * 120)
    return x.astype(np.float32)


@pytest.fixture(scope="module")
def analysed(page):
    samples = song()
    want = analyse_samples(samples)
    data = base64.b64encode(samples.tobytes()).decode()
    got = js(page, """const bytes = Uint8Array.from(atob(arg), c => c.charCodeAt(0));
        const a = m.analysis.analyseSamples(new Float32Array(bytes.buffer));
        return {tempo: a.tempo, beats: Array.from(a.beats), duration: a.duration,
                curves: Object.fromEntries(Object.entries(a.curves).map(([k, v]) => [k, Array.from(v)]))};""", data)
    return want, got


def test_analysis_matches(analysed):
    want, got = analysed
    assert got["tempo"] == pytest.approx(want.tempo, rel=1e-6)
    assert got["beats"] == pytest.approx(list(want.beats), abs=1e-6)
    for name, curve in want.curves.items():
        assert np.max(np.abs(np.array(got["curves"][name]) - curve)) < 1e-4, name


def to_js_analysis(a: Analysis) -> dict:
    return {"duration": a.duration, "fps": a.fps, "tempo": a.tempo, "beats": [float(b) for b in a.beats],
            "curves": {k: [float(x) for x in v] for k, v in a.curves.items()}}


def shards(n=9) -> list[Shard]:
    return [Shard(i, f"{i:04d}.npy", "src", 0.0, 1.0, 10 + 3 * i, 0.0, 0.0, i / (n - 1), f"s{1 + i % 2}")
            for i in range(n)]


def states(engine, times):
    out = []
    for t in times:
        st = engine.state(t)
        out.append({"step": st.step, "pattern": st.pattern,
                    "lanes": [[l.voice.shard if l.voice else None, l.frame, sorted(l.fx.items()), sorted(l.strike.items())]
                              for l in st.lanes],
                    "master": sorted(st.master.items()), "palette": st.palette,
                    "events": sorted((k, [round(x, 9) for x in v]) for k, v in st.events.items()),
                    "visual": visual_of(st.visual),
                    "delayed": [l.delayed and {"frames": [list(f) for f in l.delayed["frames"]],
                                               "order": l.delayed["order"]} for l in st.lanes],
                    "prism": st.prism and {"amount": round(st.prism["amount"], 9),
                                           "frames": [list(f) for f in st.prism["frames"]]}})
    return out


def visual_of(v):
    """A frame's visual without its music (compared on its own), its numbers as plain floats."""
    if v is None:
        return None
    return {k: (float(x) if isinstance(x, float) else x) for k, x in v.items() if k != "music"} | {
        "heard": len(v["music"]), "last": [float(x) for x in v["music"][-1]]}


JS_STATES = """
const a = m.analysis.Analysis.from({...arg.analysis, beats: arg.analysis.beats,
    curves: Object.fromEntries(Object.entries(arg.analysis.curves).map(([k, v]) => [k, Float32Array.from(v)]))});
const e = new m.engine.Engine(m.project.fromDict(arg.project), arg.shards, a, 30);
const sorted = o => Object.entries(o).sort(([x], [y]) => (x < y ? -1 : 1));
return arg.times.map(t => {
  const st = e.state(t);
  return {step: st.step, pattern: st.pattern,
          lanes: st.lanes.map(l => [l.voice ? l.voice.shard : null, l.frame, sorted(l.fx), sorted(l.strike)]),
          master: sorted(st.master), palette: st.palette,
          events: sorted(st.events).map(([k, v]) => [k, v.map(x => Math.round(x * 1e9) / 1e9)]),
          visual: st.visual ? {...Object.fromEntries(Object.entries(st.visual).filter(([k]) => k !== "music")),
                               heard: st.visual.music.length, last: st.visual.music[st.visual.music.length - 1]}
                            : null,
          delayed: st.lanes.map(l => l.delayed),
          prism: st.prism ? {amount: Math.round(st.prism.amount * 1e9) / 1e9, frames: st.prism.frames} : null};
});
"""


def compare_engine(page, analysed, project: Project, times, tol: float | None = None):
    """tol: an absolute tolerance on effect amounts, for switches whose soft edge magnifies the web's float32 curves."""
    near = (lambda v: pytest.approx(v, abs=tol)) if tol else pytest.approx
    want_a, _ = analysed
    sh = shards()
    want = states(Engine(project, sh, want_a), times)
    arg = {"analysis": to_js_analysis(want_a), "project": project.to_dict(), "times": times,
           "shards": [{"id": s.id, "frames": s.frames, "energy": s.energy, "source_id": s.source_id} for s in sh]}
    got = js(page, JS_STATES, arg)
    for w, g, t in zip(want, got, times):
        g["lanes"] = [[a, b, [tuple(x) for x in c], [tuple(x) for x in d]] for a, b, c, d in g["lanes"]]
        g["master"] = [tuple(x) for x in g["master"]]
        g["events"] = [tuple(x) for x in g["events"]]
        w["lanes"] = [[a, b, [(k, near(v)) for k, v in c], [(k, pytest.approx(v, abs=1e-9)) for k, v in d]]
                      for a, b, c, d in w["lanes"]]
        w["master"] = [(k, near(v)) for k, v in w["master"]]
        w["events"] = [(k, pytest.approx(v, abs=1e-6)) for k, v in w["events"]]
        if w["prism"]:
            w["prism"]["amount"] = pytest.approx(w["prism"]["amount"], abs=1e-6)
        if w["visual"]:
            w["visual"] = {k: pytest.approx(v, abs=1e-6) if isinstance(v, (float, list)) else v
                           for k, v in w["visual"].items()}
        assert g == w, f"at {t}"


def test_sequencer_matches(page, analysed):
    p = starter_project("", "pool", 3, seed=11)
    p.lanes[1].sources = ["s2"]
    p.lanes[2].choice = "no_repeat"
    p.lanes[0].fx = {"zoom": 0.2}
    compare_engine(page, analysed, p, [i * 0.05 for i in range(220)])


def test_shard_effects_and_timing_match(page, analysed):
    p = starter_project("", "pool", 3, seed=5)
    p.shard_fx = {"fireworks": {"rate": 0.8, "sync": 1.0, "strength": 0.9}, "tear": {"rate": 0.6, "sync": -1.0},
                  "hue_shift": {"rate": 0.7}, "brightness": {"rate": 0.9, "strength": 0.5},
                  "flip": {"rate": 0.7, "sync": 1.0, "flashes": 4}}
    p.pace = {**pacelib.default_pace(), "on": True, "weights": [0, 1, 1, 1, 1, 1, 1], "tilt": 0.3, "repeats": 3}
    p.palette_mode = "bars"
    p.palette_bars = 1
    compare_engine(page, analysed, p, [i * 0.04 for i in range(280)])


def test_colour_delay_matches(page, analysed):
    from shardloom import prism as prismlib

    p = starter_project("", "pool", 3, seed=13)
    p.prism = {**prismlib.default_prism(), "on": True, "level": 0.5, "hold": 2, "gap": 7, "order": "gbr"}
    times = [i * 0.05 for i in range(500)]
    compare_engine(page, analysed, p, times)
    seen = [st.prism for t in times if (st := Engine(p, shards(), analysed[0]).state(t)).prism]
    assert seen and any(s["amount"] >= 1 for s in seen)
    compare_engine(page, analysed, p, [13.3, 4.1, 22.0, 9.95])


def test_triggers_and_the_colour_delay_effect_match(page, analysed):
    from shardloom import fx as fxlib
    from shardloom import prism as prismlib
    from shardloom.sequencer import Modulation

    p = starter_project("", "pool", 3, seed=17)
    p.lanes[1].fx = {"rgb_delay": 0.6}
    p.prism = {**prismlib.default_prism(), "gap": 9, "order": "grb"}
    p.modulations += [Modulation("intensity", "master.rgb_delay", 0.8, "above", 0.45),
                      Modulation("tempo", "all.hue", 0.5, "above", fxlib.tempo_value(100)),
                      Modulation("level", "lane2.bw", 0.7, "below", 0.3)]
    p.shard_fx = {"tear": {"rate": 0.9, "when": "intensity", "when_mode": "above", "when_level": 0.5},
                  "visuals": {"rate": 1.0, "when": "level", "when_mode": "below", "when_level": 0.4},
                  "fireworks": {"rate": 0.8, "when": "tempo", "when_mode": "below", "when_level": 0.9}}
    times = [i * 0.05 for i in range(500)]
    compare_engine(page, analysed, p, times, tol=1e-4)
    sts = [Engine(p, shards(), analysed[0]).state(t) for t in times[::7]]
    assert any(l.delayed for st in sts for l in st.lanes)
    compare_engine(page, analysed, p, [13.3, 4.1, 22.0, 9.95], tol=1e-4)
    # The takeover brought in by something else than a quiet passage.
    p.prism = {**p.prism, "on": True, "source": "tempo", "mode": "above", "level": fxlib.tempo_value(90)}
    compare_engine(page, analysed, p, times[::3], tol=1e-4)


def test_colour_delay_shard_effect_matches(page, analysed):
    """The Colour delay shard effect takes over the same layer with the same frames on the phone."""
    from shardloom import prism as prismlib

    p = starter_project("", "pool", 3, seed=19)
    p.lanes[1].sources = ["s2"]
    p.prism = {**prismlib.default_prism(), "gap": 5, "order": "brg", "hold": 2, "slow": 0.4}
    p.shard_fx = {"prism": {"rate": 0.9, "sync": 1.0, "layer": 2}, "mirror": {"rate": 0.5, "layers": 2}}
    times = [i * 0.05 for i in range(500)]
    compare_engine(page, analysed, p, times)
    sts = [Engine(p, shards(), analysed[0]).state(t) for t in times[::5]]
    assert any("prism" in st.events and st.lanes[1].delayed for st in sts)
    # A random layer each strike, with one muted, and the takeover of the whole picture on as well.
    p.shard_fx["prism"]["layer"] = 0
    p.lanes[0].mute = True
    p.prism = {**p.prism, "on": True, "level": 0.5}
    compare_engine(page, analysed, p, times[::2])
    compare_engine(page, analysed, p, [13.3, 4.1, 22.0, 9.95])


def test_colour_delay_effect_draws_the_same_picture(page):
    """A layer's colour delay effect on the phone takes each colour from its own frame, as on the desktop."""
    from shardloom import fx as fxlib
    from shardloom.renderer import Renderer, headless_context
    from shardloom.sequencer import FrameState, LaneState, Voice

    try:
        ctx = headless_context()
    except Exception as e:
        pytest.skip(f"no headless OpenGL: {e}")

    class Frames:
        width, height = 64, 36

        def frame(self, shard, index):
            img = np.zeros((36, 64, 3), np.uint8)
            img[:, : 8 + 4 * index] = (200, 120 + shard * 40, 60 + shard * 50)
            return img

    for amount, order in ((1.0, "rgb"), (0.5, "bgr"), (1.0, "gbr")):
        delayed = {"frames": [[1, 3], [2, 9]], "order": order}
        r = Renderer(ctx, 64, 36, Frames())
        st = FrameState(1.0, 0, 0, [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 5, {"rgb_delay": amount},
                                              1.0, "normal", {}, delayed)],
                        {"rgb_delay": 0.3}, fxlib.PALETTES[0], {"beat_phase": 0.2}, {}, None, None)
        r.render(st)
        want = r.read().astype(int)
        got = js(page, """
            const c = document.createElement("canvas");
            const frames = {get: (shard, index) => { const k = document.createElement("canvas"); k.width = 64;
                k.height = 36; const g = k.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, 64, 36);
                g.fillStyle = `rgb(200,${120 + shard * 40},${60 + shard * 50})`; g.fillRect(0, 0, 8 + 4 * index, 36);
                return k; }};
            const r = new m.renderer.Renderer(c, 64, 36, frames);
            const state = {t: 1, step: 0, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
                lanes: [{voice: {shard: 0, step: 0}, frame: 5, fx: {rgb_delay: arg.amount}, opacity: 1, blend: "normal",
                         strike: {}, delayed: arg.delayed}],
                master: {rgb_delay: 0.3}, events: {}, visual: null, prism: null};
            r.render(state);
            const gl = r.gl, px = new Uint8Array(64 * 36 * 4);
            gl.bindFramebuffer(gl.FRAMEBUFFER, r.out[r._out].fbo);
            gl.readPixels(0, 0, 64, 36, gl.RGBA, gl.UNSIGNED_BYTE, px);
            return {error: gl.getError(), px: Array.from(px)};""", {"amount": amount, "delayed": delayed})
        assert got["error"] == 0
        web = np.flipud(np.array(got["px"], np.int64).reshape(36, 64, 4)[..., :3])
        assert len({tuple(x) for x in want[18]}) >= 3, order
        assert np.abs(web - want).mean() < 3, (order, np.abs(web - want).mean())
    ctx.release()


def test_colour_delay_draws_the_same_picture(page):
    """The phone takes each colour from its own frame and crosses over as the desktop does."""
    from shardloom import fx as fxlib
    from shardloom.renderer import Renderer, headless_context
    from shardloom.sequencer import FrameState, LaneState, Voice

    try:
        ctx = headless_context()
    except Exception as e:
        pytest.skip(f"no headless OpenGL: {e}")

    class Frames:
        width, height = 64, 36

        def frame(self, shard, index):
            img = np.zeros((36, 64, 3), np.uint8)
            img[:, : 8 + 4 * index] = (200, 120 + shard * 40, 60)
            return img

    for amount in (1.0, 0.4):
        prism = {"amount": amount, "frames": [[1, 3], [0, 7], [2, 1]]}
        r = Renderer(ctx, 64, 36, Frames())
        st = FrameState(1.0, 0, 0, [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 5, {}, 1.0, "normal")],
                        {}, fxlib.PALETTES[0], {"beat_phase": 0.2}, {}, None, prism)
        r.render(st)
        want = r.read().astype(int)
        got = js(page, """
            const c = document.createElement("canvas");
            const frames = {get: (shard, index) => { const k = document.createElement("canvas"); k.width = 64;
                k.height = 36; const g = k.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, 64, 36);
                g.fillStyle = `rgb(200,${120 + shard * 40},60)`; g.fillRect(0, 0, 8 + 4 * index, 36); return k; }};
            const r = new m.renderer.Renderer(c, 64, 36, frames);
            const state = {t: 1, step: 0, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
                lanes: [{voice: {shard: 0, step: 0}, frame: 5, fx: {}, opacity: 1, blend: "normal", strike: {}}],
                master: {}, events: {}, visual: null, prism: arg};
            r.render(state);
            const gl = r.gl, px = new Uint8Array(64 * 36 * 4);
            gl.bindFramebuffer(gl.FRAMEBUFFER, r.out[r._out].fbo);
            gl.readPixels(0, 0, 64, 36, gl.RGBA, gl.UNSIGNED_BYTE, px);
            return {error: gl.getError(), px: Array.from(px)};""", prism)
        assert got["error"] == 0
        web = np.flipud(np.array(got["px"], np.int64).reshape(36, 64, 4)[..., :3])
        assert len({tuple(x) for x in want[18]}) >= 3, amount
        assert np.abs(web - want).mean() < 3, (amount, np.abs(web - want).mean())
    ctx.release()


def test_kaleidoscope_prism_draws_the_same_picture(page):
    """A layer through the kaleidoscope prism on the phone looks as it does on the desktop, in every style."""
    from shardloom import fx as fxlib
    from shardloom.renderer import Renderer, headless_context
    from shardloom.sequencer import FrameState, LaneState, Voice

    try:
        ctx = headless_context()
    except Exception as e:
        pytest.skip(f"no headless OpenGL: {e}")

    class Frames:
        width, height = 64, 36

        def frame(self, shard, index):
            img = np.zeros((36, 64, 3), np.uint8)
            img[:, :32] = (220, 60, 40)
            img[12:24, 24:40] = (40, 200, 240)
            return img

    plain = None
    for style, faces, spread in ((None, 6, 0.5), (0, 6, 0.5), (1, 4, 0.8), (2, 5, 0.3)):
        strike = {} if style is None else {"facet": 1.0, "facet_style": float(style), "facet_count": float(faces),
                                           "facet_spread": spread, "facet_turn": 0.7, "facet_fringe": 0.6}
        r = Renderer(ctx, 64, 36, Frames())
        st = FrameState(1.0, 0, 0, [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 0, {}, 1.0, "normal",
                                              strike, None)],
                        {}, fxlib.PALETTES[0], {"beat_phase": 0.2}, {}, None, None)
        r.render(st)
        want = r.read().astype(int)
        got = js(page, """
            const c = document.createElement("canvas");
            const frames = {get: () => { const k = document.createElement("canvas"); k.width = 64; k.height = 36;
                const g = k.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, 64, 36);
                g.fillStyle = "rgb(220,60,40)"; g.fillRect(0, 0, 32, 36);
                g.fillStyle = "rgb(40,200,240)"; g.fillRect(24, 12, 16, 12); return k; }};
            const r = new m.renderer.Renderer(c, 64, 36, frames);
            const state = {t: 1, step: 0, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
                lanes: [{voice: {shard: 0, step: 0}, frame: 0, fx: {}, opacity: 1, blend: "normal", strike: arg}],
                master: {}, events: {}, visual: null, prism: null};
            r.render(state);
            const gl = r.gl, px = new Uint8Array(64 * 36 * 4);
            gl.bindFramebuffer(gl.FRAMEBUFFER, r.out[r._out].fbo);
            gl.readPixels(0, 0, 64, 36, gl.RGBA, gl.UNSIGNED_BYTE, px);
            return {error: gl.getError(), px: Array.from(px)};""", strike)
        assert got["error"] == 0
        web = np.flipud(np.array(got["px"], np.int64).reshape(36, 64, 4)[..., :3])
        if plain is None:
            plain = want
        else:
            assert np.abs(want - plain).mean() > 10, style        # the prism changes the picture
        assert np.abs(web - want).mean() < 3, (style, np.abs(web - want).mean())
    ctx.release()


def test_diffraction_grating_draws_the_same_picture(page):
    """The lights' rainbows on the phone look as they do on the desktop, in every style."""
    from shardloom import fx as fxlib
    from shardloom.renderer import Renderer, headless_context
    from shardloom.sequencer import FrameState, LaneState, Voice

    try:
        ctx = headless_context()
    except Exception as e:
        pytest.skip(f"no headless OpenGL: {e}")

    class Frames:
        width, height = 64, 36

        def frame(self, shard, index):
            img = np.full((36, 64, 3), 10, np.uint8)
            img[16:20, 30:34] = 255                    # a light
            img[4:8, 6:10] = (255, 200, 120)           # a warm one
            img[24:30, 44:60] = 150                    # grey: too dark to throw rainbows
            return img

    plain = None
    for style, orders in ((None, 1), (0, 3), (1, 2), (2, 1)):
        strike = {} if style is None else {"grate": 1.0, "grate_style": float(style), "grate_orders": float(orders),
                                           "grate_spread": 0.6, "grate_level": 0.7, "grate_turn": 0.3}
        r = Renderer(ctx, 64, 36, Frames())
        st = FrameState(1.0, 0, 0, [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 0, {}, 1.0, "normal",
                                              strike, None)],
                        {}, fxlib.PALETTES[0], {"beat_phase": 0.2}, {}, None, None)
        r.render(st)
        want = r.read().astype(int)
        got = js(page, """
            const c = document.createElement("canvas");
            const frames = {get: () => { const k = document.createElement("canvas"); k.width = 64; k.height = 36;
                const g = k.getContext("2d"); g.fillStyle = "rgb(10,10,10)"; g.fillRect(0, 0, 64, 36);
                g.fillStyle = "#fff"; g.fillRect(30, 16, 4, 4); g.fillStyle = "rgb(255,200,120)"; g.fillRect(6, 4, 4, 4);
                g.fillStyle = "rgb(150,150,150)"; g.fillRect(44, 24, 16, 6); return k; }};
            const r = new m.renderer.Renderer(c, 64, 36, frames);
            const state = {t: 1, step: 0, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
                lanes: [{voice: {shard: 0, step: 0}, frame: 0, fx: {}, opacity: 1, blend: "normal", strike: arg}],
                master: {}, events: {}, visual: null, prism: null};
            r.render(state);
            const gl = r.gl, px = new Uint8Array(64 * 36 * 4);
            gl.bindFramebuffer(gl.FRAMEBUFFER, r.out[r._out].fbo);
            gl.readPixels(0, 0, 64, 36, gl.RGBA, gl.UNSIGNED_BYTE, px);
            return {error: gl.getError(), px: Array.from(px)};""", strike)
        assert got["error"] == 0
        web = np.flipud(np.array(got["px"], np.int64).reshape(36, 64, 4)[..., :3])
        if plain is None:
            plain = want
        else:
            assert np.abs(want - plain).mean() > 2, style                   # rainbows appear
            lit = np.abs(want - plain).sum(axis=2) > 30
            assert len({tuple(np.sign(x - x.mean())) for x in want[lit]}) >= 3, style   # in more than one colour
            assert (want[25:29, 46:58] == plain[25:29, 46:58]).all(), style     # the grey throws none
        assert np.abs(web - want).mean() < 3, (style, np.abs(web - want).mean())
    ctx.release()


@pytest.mark.parametrize("strike", [
    {"blast": 1.0, "blast_rays": 3.0, "blast_reach": 0.6, "blast_level": 0.7, "blast_glow": 0.5, "blast_turn": 0.4},
    {"love": 1.0, "love_size": 0.7, "love_level": 0.7, "love_glow": 0.4},
    {"vortex": 1.0, "vortex_arms": 3.0, "vortex_size": 0.7, "vortex_level": 0.7, "vortex_glow": 0.3, "vortex_turn": 2.0},
], ids=["blast", "love", "vortex"])
def test_light_filters_draw_the_same_picture(page, strike):
    """Blast, Love and Vortex on the phone look as they do on the desktop, and only the lights set them off."""
    from shardloom import fx as fxlib
    from shardloom.renderer import Renderer, headless_context
    from shardloom.sequencer import FrameState, LaneState, Voice

    try:
        ctx = headless_context()
    except Exception as e:
        pytest.skip(f"no headless OpenGL: {e}")

    class Frames:
        width, height = 64, 36

        def frame(self, shard, index):
            img = np.full((36, 64, 3), 10, np.uint8)
            img[16:20, 30:34] = 255                    # a light
            img[4:8, 6:10] = (255, 200, 120)           # a warm one
            img[26:32, 46:62] = 150                    # grey: too dark to set them off
            return img

    pictures = []
    for s in ({}, strike):
        r = Renderer(ctx, 64, 36, Frames())
        st = FrameState(1.0, 0, 0, [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 0, {}, 1.0, "normal",
                                              s, None)],
                        {}, fxlib.PALETTES[0], {"beat_phase": 0.2}, {}, None, None)
        r.render(st)
        pictures.append(r.read().astype(int))
    plain, want = pictures
    got = js(page, """
        const c = document.createElement("canvas");
        const frames = {get: () => { const k = document.createElement("canvas"); k.width = 64; k.height = 36;
            const g = k.getContext("2d"); g.fillStyle = "rgb(10,10,10)"; g.fillRect(0, 0, 64, 36);
            g.fillStyle = "#fff"; g.fillRect(30, 16, 4, 4); g.fillStyle = "rgb(255,200,120)"; g.fillRect(6, 4, 4, 4);
            g.fillStyle = "rgb(150,150,150)"; g.fillRect(46, 26, 16, 6); return k; }};
        const r = new m.renderer.Renderer(c, 64, 36, frames);
        const state = {t: 1, step: 0, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
            lanes: [{voice: {shard: 0, step: 0}, frame: 0, fx: {}, opacity: 1, blend: "normal", strike: arg}],
            master: {}, events: {}, visual: null, prism: null};
        r.render(state);
        const gl = r.gl, px = new Uint8Array(64 * 36 * 4);
        gl.bindFramebuffer(gl.FRAMEBUFFER, r.out[r._out].fbo);
        gl.readPixels(0, 0, 64, 36, gl.RGBA, gl.UNSIGNED_BYTE, px);
        return {error: gl.getError(), px: Array.from(px)};""", strike)
    ctx.release()
    assert got["error"] == 0
    web = np.flipud(np.array(got["px"], np.int64).reshape(36, 64, 4)[..., :3])
    assert np.abs(want - plain).mean() > 2                                  # the lights throw something
    lit = np.abs(want - plain).sum(axis=2) > 30
    assert len({tuple(np.sign(x - x.mean())) for x in want[lit]}) >= 3     # in more than one colour
    assert np.abs(web - want).mean() < 3, np.abs(web - want).mean()


def test_lens_and_mirror_match(page, analysed):
    p = starter_project("", "pool", 4, seed=7)
    p.lanes[2].mute = True
    p.shard_fx = {"lens": {"rate": 0.9, "sync": 1.0, "strength": 0.8},
                  "mirror": {"rate": 0.8, "style": "quad", "zoom": "edges", "depth": 0.7, "layers": 2, "beat": True,
                             "leaves": 0.6},
                  "facets": {"rate": 0.8, "style": "row", "faces": 5, "spread": 0.3, "fringe": 0.7, "layers": 2},
                  "grating": {"rate": 0.8, "style": "star", "orders": 3, "spread": 0.7, "level": 0.6, "layers": 2},
                  "blast": {"rate": 0.7, "rays": 3, "size": 0.8, "glow": 0.2, "layers": 2},
                  "love": {"rate": 0.7, "size": 0.3, "level": 0.5, "layers": 3},
                  "vortex": {"rate": 0.7, "arms": 4, "size": 0.6, "glow": 0.0, "layers": 1}}
    times = [i * 0.04 for i in range(280)]
    compare_engine(page, analysed, p, times)
    p.shard_fx["mirror"].update({"style": "kaleido", "segments": 7, "zoom": "middle", "beat": False, "layers": 9})
    p.shard_fx["facets"].update({"style": "fractal", "faces": 4, "beat": False, "layers": 9})
    p.shard_fx["grating"].update({"style": "lines", "orders": 1, "beat": False, "layers": 9})
    for name in ("blast", "love", "vortex"):
        p.shard_fx[name].update({"beat": False, "layers": 9})
    compare_engine(page, analysed, p, times)
    assert any(l.strike for t in times for l in Engine(p, shards(), analysed[0]).state(t).lanes)


def test_visuals_match(page, analysed):
    p = starter_project("", "pool", 4, seed=9)
    p.lanes[1].mute = True
    p.shard_fx = {"visuals": {"rate": 1.0, "sync": 1.0, "strength": 0.9, "presets": ["tunnel", "scope", "solar"],
                              "blends": ["subtract", "occlude", "behind", "multiply"]},
                  "fireworks": {"rate": 0.5}}
    times = [i * 0.05 for i in range(560)]
    compare_engine(page, analysed, p, times)
    seen = {(st.visual["preset"], st.visual["blend"]) for t in times
            if (st := Engine(p, shards(), analysed[0]).state(t)).visual}
    assert len(seen) >= 2
    # From any start, as the desktop.
    compare_engine(page, analysed, p, [13.3, 4.1, 22.0, 9.95])


def test_visuals_draw_the_same_picture(page):
    """The phone draws a visual as the desktop does (to within the GPUs' rounding)."""
    from shardloom import fx as fxlib
    from shardloom.renderer import Renderer, headless_context
    from shardloom.sequencer import FrameState, LaneState, Voice

    try:
        ctx = headless_context()
    except Exception as e:
        pytest.skip(f"no headless OpenGL: {e}")
    import math

    music = [[0.5 + 0.5 * math.sin(k / 7), 0.5 + 0.4 * math.sin(k / 11), 0.5 + 0.5 * math.sin(k / 5),
              1.0 if k % 15 == 0 else 0.1, math.exp(-(k % 15) / 3)] for k in range(61)]
    for preset, blend in (("nebula", "add"), ("scope", "occlude"), ("bloom", "behind"), ("solar", "multiply")):
        v = {"preset": preset, "blend": blend, "after": 0, "amount": 0.9, "seed": 0.42, "t0": 0.0, "steps": 60,
             "music": music}

        class Grey:
            width, height = 160, 90

            def frame(self, shard, index):
                img = np.zeros((90, 160, 3), np.uint8)
                img[:, :80] = (90, 90, 90)
                return img

        r = Renderer(ctx, 160, 90, Grey())
        st = FrameState(2.0, 0, 0, [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 0, {}, 1.0, "normal")],
                        {}, fxlib.PALETTES[0], {"beat_phase": 0.2}, {}, v)
        r.render(st)
        want = r.read().astype(int)
        got = js(page, """
            const c = document.createElement("canvas");
            const frames = {get: () => { const k = document.createElement("canvas"); k.width = 160; k.height = 90;
                const g = k.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, 160, 90);
                g.fillStyle = "rgb(90,90,90)"; g.fillRect(0, 0, 80, 90); return k; }};
            const r = new m.renderer.Renderer(c, 160, 90, frames);
            const state = {t: 2, step: 0, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
                lanes: [{voice: {shard: 0, step: 0}, frame: 0, fx: {}, opacity: 1, blend: "normal", strike: {}}],
                master: {}, events: {}, visual: arg};
            r.render(state);
            const gl = r.gl, px = new Uint8Array(160 * 90 * 4);
            gl.bindFramebuffer(gl.FRAMEBUFFER, r.out[r._out].fbo);
            gl.readPixels(0, 0, 160, 90, gl.RGBA, gl.UNSIGNED_BYTE, px);
            return {error: gl.getError(), px: Array.from(px)};""", v)
        assert got["error"] == 0
        web = np.flipud(np.array(got["px"], np.int64).reshape(90, 160, 4)[..., :3])
        assert want.mean() > 10, preset
        assert np.abs(web - want).mean() < 4, (preset, blend, np.abs(web - want).mean())
    ctx.release()


def test_program_matches(page):
    p = Project()
    p.output.update({"start": 3.0, "end": 40.0, "fade_in": 1.0, "fade_out": 2.0})
    p.titles = [Title("Hello", at="start", extra=True, duration=2.0), Title("Over", at="start", duration=3.0),
                Title("Bye", at="end", duration=5.0), Title("Card", at="end", extra=True, duration=1.5)]
    prog = Program(p, 60.0)
    got = js(page, """const pr = new m.program.Program(m.project.fromDict(arg), 60);
        return {duration: pr.duration, pre: pr.pre, placed: pr.placed.map(x => [x.index, x.t0, x.t1, x.card]),
                fades: [0.5, 10, 41, 43.4].map(T => pr.fade(T)), song: [1, 2.5, 20].map(T => pr.songTime(T))};""",
             p.to_dict())
    assert got["duration"] == pytest.approx(prog.duration)
    assert got["pre"] == pytest.approx(prog.pre)
    assert [tuple(x) for x in got["placed"]] == [pytest.approx((x.index, x.t0, x.t1, x.card)) for x in prog.placed]
    assert got["fades"] == pytest.approx([prog.fade(T) for T in (0.5, 10, 41, 43.4)])
    assert got["song"] == [prog.song_time(T) for T in (1, 2.5, 20)]


def test_shaders_compile_and_draw(page):
    """Every shader compiles in WebGL2 and a frame with all the effects draws."""
    got = js(page, """
        const c = document.createElement("canvas");
        const frames = {get: () => { const k = document.createElement("canvas"); k.width = 64; k.height = 36;
            const g = k.getContext("2d"); g.fillStyle = "#c33"; g.fillRect(0, 0, 64, 36); g.fillStyle = "#3c3";
            g.fillRect(0, 0, 32, 18); return k; }};
        const r = new m.renderer.Renderer(c, 160, 90, frames);
        const all = Object.fromEntries(m.events.NAMES.map(n => [n, [0.8, 0.4, 0.3]]));
        const fx = Object.fromEntries(Object.keys(m.fx.FX).map(n => [n, 0.3]));
        const state = {t: 1, step: 4, pattern: 0, palette: m.fx.PALETTES[0], music: {beat_phase: 0.2},
            lanes: [{voice: {shard: 0, step: 4}, frame: 0, fx, opacity: 1, blend: "screen",
                     strike: {lens: 0.7, lens_r: 1, lens_g: 0.2, lens_b: 0.1, fold: 0.8, fold_style: 2,
                              fold_segments: 6, fold_zoom: -0.4, fold_turn: 1.1, fold_leaves: 0.5,
                              fold_seed: 0.3, facet: 0.6, facet_style: 2, facet_count: 5, facet_spread: 0.7,
                              facet_turn: 0.4, facet_fringe: 0.5, grate: 0.7, grate_style: 2, grate_orders: 3,
                              grate_spread: 0.6, grate_level: 0.5, grate_turn: 0.2, blast: 0.6, blast_rays: 3,
                              blast_reach: 0.7, blast_level: 0.5, blast_glow: 0.4, blast_turn: 0.3, love: 0.6,
                              love_size: 0.5, love_level: 0.5, love_glow: 0.3, vortex: 0.6, vortex_arms: 2,
                              vortex_size: 0.5, vortex_level: 0.5, vortex_glow: 0.4, vortex_turn: 1.2}}],
            master: {...fx, trails: 0.4, flash: 0.1}, events: all};
        r.render(state);
        const gl = r.gl, px = new Uint8Array(4);
        gl.readPixels(80, 45, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
        return {error: gl.getError(), px: Array.from(px)};""")
    assert got["error"] == 0
    assert got["px"][3] == 255


def test_packed_projects_move_both_ways(page, tmp_path):
    """A project packed on the desktop opens in the web app, and one packed there opens on the desktop."""
    from shardloom import library
    from shardloom.sequencer import Source

    folder = tmp_path / "desk"
    (folder / "media").mkdir(parents=True)
    (folder / "media" / "song.wav").write_bytes(b"RIFF fake song")
    (folder / "media" / "clip.mp4").write_bytes(bytes(range(256)) * 40)
    p = starter_project("media/song.wav", "pool", 3, seed=9)
    p.sources = [Source(path="media/clip.mp4", kind="video", id="s1")]
    p.shard_fx = {"burn": {"rate": 0.5, "sync": 1.0, "strength": 0.6}}
    library.pack(p, folder, tmp_path / "desk.zip")
    data = base64.b64encode((tmp_path / "desk.zip").read_bytes()).decode()
    got = js(page, """const bytes = Uint8Array.from(atob(arg), c => c.charCodeAt(0));
        const {project, files} = await m.pack.unpack(new Blob([bytes]));
        const sizes = {};
        for (const [k, v] of files) sizes[k] = v.size;
        const again = await m.pack.pack(m.project.fromDict(project), [...files]);
        const out = new Uint8Array(await again.arrayBuffer());
        let s = ""; for (let i = 0; i < out.length; i += 0x8000) s += String.fromCharCode(...out.subarray(i, i + 0x8000));
        return {project, sizes, zip: btoa(s)};""", data)
    assert got["sizes"] == {"media/song.wav": 14, "media/clip.mp4": 256 * 40}
    assert got["project"]["shard_fx"] == p.shard_fx
    (tmp_path / "web.zip").write_bytes(base64.b64decode(got["zip"]))
    back = library.unpack(tmp_path / "web.zip", tmp_path / "back")
    q = Project.load(back)
    assert q.to_dict() == p.to_dict()
    assert (back / "media" / "clip.mp4").read_bytes() == (folder / "media" / "clip.mp4").read_bytes()


def test_video_parts_match(page):
    from shardloom.sequencer import Source

    cases = [({}, 10.0), ({"start": 1.0, "end": 4.0}, 10.0), ({"start": 12.0}, 10.0),
             ({"ranges": [[6.0, 8.0], [1.0, 2.0], [7.5, 9.0], [-1.0, 0.5], [11.0, 12.0], [3.0, 3.0]]}, 10.0)]
    want = [[list(x) for x in Source(**c).spans(d)] for c, d in cases]
    got = js(page, "return arg.map(([c, d]) => m.project.sourceSpans(m.project.Source(c), d));", cases)
    assert got == want
    sets = [([[2.0, 5.0]], 10.0), ([[2.0, 10.0]], 10.0), ([[6.0, 7.0], [1.0, 2.5]], 10.0), ([], 10.0),
            ([[1.0, 1.02], [3.0, 4.0]], 10.0)]
    want = []
    for spans, d in sets:
        s = Source()
        s.set_spans(spans, d)
        want.append([s.start, s.end, s.ranges])
    got = js(page, """return arg.map(([spans, d]) => { const s = m.project.Source();
        m.project.setSourceSpans(s, spans, d); return [s.start, s.end, s.ranges]; });""", sets)
    assert got == want


def test_trim_edits_match(page):
    from shardloom import trim

    rng = random.Random(11)
    ops = []
    for _ in range(300):
        ops.append([rng.choice(["in", "out", "add", "drag"]), round(rng.uniform(-1, 31), 2), rng.randint(0, 1)])
    duration = 30.0

    def run_python():
        spans, sel, seen = [[0.0, duration]], 0, []
        for op, t, side in ops:
            if op == "in":
                sel = trim.mark_in(spans, sel, t, duration)
            elif op == "out":
                sel = trim.mark_out(spans, sel, t, duration)
            elif op == "add":
                sel = trim.add_part(spans, t, duration)
            elif sel is not None:
                trim.drag_end(spans, sel, side, t, duration)
            seen.append([[list(x) for x in spans], sel])
        return seen

    got = js(page, """const d = 30; let spans = [[0, d]], sel = 0; const seen = [];
        for (const [op, t, side] of arg) {
          if (op === "in") sel = m.trim.markIn(spans, sel, t, d);
          else if (op === "out") sel = m.trim.markOut(spans, sel, t, d);
          else if (op === "add") sel = m.trim.addPart(spans, t, d);
          else if (sel !== null) m.trim.dragEnd(spans, sel, side, t, d);
          seen.push([spans.map(s => [...s]), sel]);
        }
        return seen;""", ops)
    want = run_python()
    assert got == want
    assert len(want[-1][0]) > 3          # the run made several parts


def test_trim_editor_in_the_page(page, tmp_path):
    """The trim editor plays a video and keeps the parts marked on it in the source."""
    import av

    path = tmp_path / "clip.webm"
    with av.open(str(path), "w") as c:
        st = c.add_stream("libvpx", rate=30)
        st.width, st.height, st.pix_fmt = 160, 96, "yuv420p"
        for i in range(90):
            img = np.zeros((96, 160, 3), np.uint8)
            img[:, (i * 2) % 160:(i * 2) % 160 + 20] = 255
            for pkt in st.encode(av.VideoFrame.from_ndarray(img, format="rgb24")):
                c.mux(pkt)
        for pkt in st.encode():
            c.mux(pkt)
    data = base64.b64encode(path.read_bytes()).decode()
    got = js(page, """const { html, render } = await import("/web/vendor/standalone.module.js");
        const bytes = Uint8Array.from(atob(arg), c => c.charCodeAt(0));
        const blob = new Blob([bytes], { type: "video/webm" });
        const src = m.project.Source({ path: "media/clip.webm", id: "s1" });
        const host = document.createElement("div");
        document.body.appendChild(host);
        let changes = 0, closed = false;
        render(html`<${m.trim.TrimEditor} src=${src} blob=${blob} shortest=${0.25}
          onChange=${() => { changes++; }} onClose=${() => { closed = true; }} />`, host);
        const until = async (f, ms = 8000) => { const end = Date.now() + ms;
          while (Date.now() < end) { if (f()) return true; await new Promise(r => setTimeout(r, 20)); } return false; };
        const button = text => [...host.querySelectorAll("button")].find(b => b.textContent.trim() === text);
        const video = host.querySelector("video");
        if (!await until(() => video.readyState >= 1 && host.textContent.includes("long"))) return { error: "no video" };
        const seekTo = async t => { video.currentTime = t; video.dispatchEvent(new Event("pause"));
          await new Promise(r => setTimeout(r, 50)); };
        // Mark 0.5-1.0 by the playhead, then add a part at 2.0.
        const strip = host.querySelector(".trim-strip");
        const r = strip.getBoundingClientRect();
        const at = t => ({ clientX: r.left + t / 3 * r.width, clientY: r.top + 10, pointerId: 1, bubbles: true });
        const tap = t => { strip.dispatchEvent(new PointerEvent("pointerdown", at(t))); strip.dispatchEvent(new PointerEvent("pointerup", at(t))); };
        tap(0.5); await new Promise(r => setTimeout(r, 30));
        button("Set start").click(); await new Promise(r => setTimeout(r, 30));
        tap(1.0); await new Promise(r => setTimeout(r, 30));
        button("Set stop").click(); await new Promise(r => setTimeout(r, 30));
        const one = [src.start, src.end, src.ranges.length];
        tap(2.0); await new Promise(r => setTimeout(r, 30));
        button("Add part").click(); await new Promise(r => setTimeout(r, 30));
        const two = src.ranges.map(x => [...x]);
        const parts = host.querySelectorAll(".trim-part").length;
        // Drag the stop of part 2 back to 2.5.
        strip.dispatchEvent(new PointerEvent("pointerdown", at(3.0)));
        strip.dispatchEvent(new PointerEvent("pointermove", at(2.5)));
        strip.dispatchEvent(new PointerEvent("pointerup", at(2.5)));
        await new Promise(r => setTimeout(r, 30));
        const dragged = src.ranges.map(x => [...x]);
        button("play").click();
        const played = await until(() => !video.paused, 3000);
        button("Done").click();
        render(null, host);
        host.remove();
        return { one, two, parts, dragged, played, changes, closed };""", data)
    if got.get("error"):
        pytest.skip("this browser can't play the test video")
    assert got["one"] == [0.5, 1.0, 0]
    assert got["two"] == [[0.5, 1.0], [2.0, pytest.approx(3.0, abs=0.05)]]
    assert got["parts"] == 2
    assert got["dragged"] == [[0.5, 1.0], [2.0, 2.5]]
    assert got["played"] and got["closed"] and got["changes"] >= 4
