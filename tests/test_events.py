import math

import numpy as np
import pytest

from shardloom import events
from shardloom.analysis import analyse_samples
from shardloom.slicer import Shard
from shardloom.sequencer import Engine, FrameState, LaneState, Lane, Pattern, Project, Step, Voice

from conftest import click_track
from test_render import Frames, H, W, ctx  # noqa: F401  (the fixture)


def engine(shard_fx, seed=3):
    p = Project(seed=seed)
    p.lanes = [Lane("L")]
    p.patterns = [Pattern("A", 16, [[Step(on=True) for _ in range(16)]])]
    p.shard_fx = shard_fx
    shards = [Shard(i, "", "", 0, 1, 10) for i in range(4)]
    return Engine(p, shards, analyse_samples(click_track(120, 20.0)).with_grid(120.0, 0.37))


def strikes(e, name, seconds=16.0, fps=30):
    """Start times of the strikes of one effect."""
    starts, last = [], None
    for i in range(int(seconds * fps)):
        hit = e.state(i / fps).events.get(name)
        if hit and (last is None or hit[1] < last):
            starts.append(i / fps - hit[1] * events.EVENTS[name].seconds)
        last = hit[1] if hit else None
    return starts


def test_off_by_default_and_when_strength_is_zero():
    assert engine({}).state(3.0).events == {}
    assert engine({"tear": {"rate": 1.0, "strength": 0.0}}).state(3.0).events == {}


def test_rate_sets_how_often():
    few = strikes(engine({"tear": {"rate": 0.2}}), "tear")
    many = strikes(engine({"tear": {"rate": 0.9}}), "tear")
    assert len(many) > 2 * max(1, len(few)) and len(many) > 8


def test_the_same_every_time_and_from_any_start():
    fx = {"fireworks": {"rate": 0.6}, "tear": {"rate": 0.6, "sync": 1.0}}
    times = [7.3, 2.0, 11.9, 0.4, 7.3, 9.95]
    jumping = engine(fx)
    fresh = [engine(fx).state(t).events for t in times]        # each from a new engine, like a render from t
    assert [jumping.state(t).events for t in times] == fresh
    assert any(fresh)
    assert [engine(fx, seed=4).state(t).events for t in times] != fresh


def test_pulse_sync_puts_strikes_on_or_between_the_beats():
    def on_beat_share(sync):
        e = engine({"corrupt": {"rate": 0.8, "sync": sync}})
        starts = strikes(e, "corrupt", 20.0)
        beats = [abs((t - 0.37) * 2 - round((t - 0.37) * 2)) < 0.02 for t in starts]   # a beat every 0.5 s from 0.37
        return sum(beats) / max(1, len(beats)), len(starts)
    on, n_on = on_beat_share(1.0)
    off, n_off = on_beat_share(-1.0)
    assert n_on > 5 and n_off > 5
    assert on > 0.8 and off < 0.2


def test_chance_and_envelopes():
    assert events.chance(0.0, 0.0, 1.0) == 0.0
    assert events.chance(1.0, 1.0, 0.0) == 0.0 and events.chance(1.0, -1.0, 1.0) == 0.0
    assert events.chance(1.0, 1.0, 1.0) == pytest.approx(2 * events.chance(1.0, 0.0, 1.0))
    for kind in ("spike", "swell", "flat"):
        assert events.envelope(kind, 1.0) == 0.0 and 0.0 < events.envelope(kind, 0.3) <= 1.0


def test_try_sets_one_off_now():
    e = engine({})
    e.events.fire("explosion", 5.0)
    assert "explosion" in e.state(5.5).events and e.state(4.9).events == {}
    assert e.state(5.0 + events.EVENTS["explosion"].seconds + 0.01).events == {}


def test_every_effect_changes_the_picture(ctx):  # noqa: F811
    from shardloom.renderer import Renderer

    r = Renderer(ctx, W, H, Frames())
    voice = Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {})

    def picture(hits, t=0.5):
        st = FrameState(t, 0, 0, [LaneState(voice, 0, {}, 1.0, "normal")], {}, ["#000000", "#808080", "#ffffff"], {}, hits)
        r.render(st)
        r.render(st)
        return r.read().astype(int)

    plain = picture({})
    for name in events.PICTURE:
        img = picture({name: (1.0, 0.4, 0.37)})
        assert np.abs(img - plain).mean() > 2.0, name
    assert np.array_equal(picture({"tear": (0.0, 0.4, 0.37)}), plain)   # struck with no strength: untouched


def test_colour_effects_follow_the_music_and_join_up():
    e = engine({"hue_shift": {"rate": 1.0, "strength": 1.0}, "brightness": {"rate": 1.0, "strength": 1.0}})
    amounts, levels = [], []
    for i in range(1, 300):
        t = i / 30
        ev = e.state(t).events
        if e.analysis.at(t)["intensity"] > 0.02:
            assert "hue_shift" in ev                               # at full rate, on all the time
        amounts.append(ev.get("brightness", (0.0,))[0])
        levels.append(e.analysis.at(t)["level"])
        assert 0.0 <= ev.get("hue_shift", (0.0,))[0] <= 1.0
    amounts, levels = np.array(amounts), np.array(levels)
    assert np.corrcoef(amounts, levels)[0, 1] > 0.9                # louder: brighter
    assert amounts.min() < 0.0 < amounts.max()                     # quiet parts go darker
    seeds = {hit[2] for t in np.arange(0.5, 10.0, 0.5) if (hit := e.state(t).events.get("hue_shift"))}
    assert len(seeds) == 1                                         # one direction round the wheel all song


def test_negative_brightness_darkens(ctx):  # noqa: F811
    from shardloom.renderer import Renderer

    r = Renderer(ctx, W, H, Frames())
    voice = Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {})

    def mean(hits):
        st = FrameState(0.5, 0, 0, [LaneState(voice, 0, {}, 1.0, "normal")], {}, ["#000000", "#808080", "#ffffff"], {}, hits)
        r.render(st)
        return r.read().mean()

    plain = mean({})
    assert mean({"brightness": (-0.8, 0.1, 0.5)}) < plain * 0.6 < plain < mean({"brightness": (0.8, 0.1, 0.5)})


# ---- One layer effects: the colour lens and the mirror ------------------------------------------------------

def layered(shard_fx, lanes=3, seed=3):
    e = engine(shard_fx, seed)
    e.project.lanes = [Lane(f"L{i}") for i in range(lanes)]
    e.project.patterns = [Pattern("A", 16, [[Step(on=True) for _ in range(16)] for _ in range(lanes)])]
    e.reset()
    return e


def struck(e, name, t):
    """The layers a One layer effect is on at t, and their shader settings."""
    key = {"lens": "lens", "mirror": "fold", "facets": "facet", "grating": "grate"}.get(name, name)
    return {li: lane.strike for li, lane in enumerate(e.state(t).lanes) if key in lane.strike}


def test_layer_effects_are_not_drawn_on_the_whole_picture():
    assert set(events.LAYER) == {"lens", "mirror", "prism", "facets", "grating", "blast", "love", "vortex"}
    assert events.PICTURE == events.NAMES[:16] + ["flip", "erase"]   # the whole-picture shader's indices are unchanged
    assert all(events.EVENTS[n].group == ("Light filters" if n in events.LIGHT_FILTERS else "One layer")
               for n in events.LAYER if n != "prism")
    assert events.GROUPS.index("Light filters") == events.GROUPS.index("One layer") + 1
    # The Colour delay effect has its own section, after the visuals; the kaleidoscope prism and the diffraction
    # grating come last (keeping the others' draws).
    assert events.GROUPS[-2:] == ["Visuals", "Colour delay"]
    assert events.NAMES[-6:] == ["prism", "facets", "grating", "blast", "love", "vortex"]


def test_the_lens_lands_on_one_overlay_layer_in_a_new_colour_each_time():
    e = layered({"lens": {"rate": 1.0, "strength": 0.9}})
    colours, layers = set(), set()
    for i in range(1, 600):
        on = struck(e, "lens", i / 30)
        if not on:
            continue
        assert len(on) == 1
        (li, s), = on.items()
        assert li > 0                                       # an overlay, not the base layer
        assert 0.0 < s["lens"] <= 0.9
        colours.add((round(s["lens_r"], 3), round(s["lens_g"], 3), round(s["lens_b"], 3)))
        layers.add(li)
    assert len(colours) > 3 and layers == {1, 2}
    for r, g, b in colours:
        assert max(r, g, b) == pytest.approx(1.0) and min(r, g, b) < 0.5     # a strong, single colour


def test_the_lens_fades_in():
    e = engine({})
    e.events.fire("lens", 2.0)
    amounts = [e.state(2.0 + k * 0.1).events["lens"][0] for k in range(1, 12)]
    assert amounts == sorted(amounts) and amounts[0] < 0.25 * amounts[-1]   # rises over the first 1.2 s
    assert struck(e, "lens", 2.5) == {0: struck(e, "lens", 2.5)[0]}          # one layer only: it goes on that


def test_a_lone_layer_still_gets_the_lens():
    e = layered({}, lanes=1)
    e.events.fire("lens", 1.0)
    assert list(struck(e, "lens", 1.5)) == [0]


def test_the_mirror_folds_as_many_layers_as_asked():
    for n in (1, 2, 3, 5):
        e = layered({"mirror": {"rate": 1.0, "layers": n}}, lanes=4)
        counts = {len(struck(e, "mirror", i / 10)) for i in range(5, 200)} - {0}
        assert counts == {min(n, 4)}, n


def test_the_kaleidoscope_prism_splits_as_many_layers_as_asked():
    for n in (1, 2, 5):
        e = layered({"facets": {"rate": 1.0, "layers": n}}, lanes=4)
        counts = {len(struck(e, "facets", i / 10)) for i in range(5, 200)} - {0}
        assert counts == {min(n, 4)}, n


def test_the_kaleidoscope_prism_settings_reach_the_shader():
    e = layered({}, lanes=1)
    for style, want in (("ring", 0.0), ("row", 1.0), ("fractal", 2.0), ("nonsense", 0.0)):
        e.project.shard_fx = {"facets": {"style": style, "faces": 11, "fringe": 1.7, "strength": 0.6}}
        e.events.fire("facets", 1.0)
        s = struck(e, "facets", 1.5)[0]
        assert s["facet_style"] == want and s["facet_count"] == 8 and s["facet_fringe"] == 1.0   # kept in range
        assert 0.0 < s["facet"] <= 0.6 and 0.0 <= s["facet_turn"] < math.tau


def test_the_kaleidoscope_prism_moves_on_the_beat():
    # A beat every 0.5 s from 0.37 s. On the beat: the spread is widest right after each beat and the glass turns
    # half a face across each beat only. Off it: the spread swells and falls once and the glass turns smoothly.
    def run(beat):
        e = layered({}, lanes=1)
        e.project.shard_fx = {"facets": {"faces": 6, "spread": 0.6, "beat": beat}}
        e.events.fire("facets", 1.0)
        return [(t, struck(e, "facets", t)[0]) for t in np.arange(1.02, 4.9, 0.02)]

    beat_of = lambda t: math.floor((t - 0.37) * 2 + 1e-6)   # noqa: E731
    on = run(True)
    for (t0, a), (t1, b) in zip(on, on[1:]):
        if beat_of(t0) == beat_of(t1):
            assert a["facet_turn"] == pytest.approx(b["facet_turn"]) and b["facet_spread"] <= a["facet_spread"] + 1e-9
        else:
            step = (b["facet_turn"] - a["facet_turn"]) % math.tau
            assert step == pytest.approx(math.pi / 6) and b["facet_spread"] > a["facet_spread"]
    assert max(s["facet_spread"] for _, s in on) > 0.6        # springs out past its setting
    off = run(False)
    spreads = [s["facet_spread"] for _, s in off]
    top = spreads.index(max(spreads))
    assert spreads[:top + 1] == sorted(spreads[:top + 1]) and spreads[top:] == sorted(spreads[top:], reverse=True)
    assert max(spreads) <= 0.6 + 1e-9
    turns = [s["facet_turn"] for _, s in off]
    assert all(0 < (b - a) % math.tau < 0.05 for a, b in zip(turns, turns[1:]))


def test_the_diffraction_grating_goes_on_as_many_layers_as_asked():
    for n in (1, 2, 5):
        e = layered({"grating": {"rate": 1.0, "layers": n}}, lanes=4)
        counts = {len(struck(e, "grating", i / 10)) for i in range(5, 200)} - {0}
        assert counts == {min(n, 4)}, n


def test_the_diffraction_grating_settings_reach_the_shader():
    e = layered({}, lanes=1)
    for style, want in (("lines", 0.0), ("cross", 1.0), ("star", 2.0), ("nonsense", 1.0)):
        e.project.shard_fx = {"grating": {"style": style, "orders": 7, "level": 1.4, "strength": 0.5}}
        e.events.fire("grating", 1.0)
        s = struck(e, "grating", 1.5)[0]
        assert s["grate_style"] == want and s["grate_orders"] == 3 and s["grate_level"] == 0.95   # kept in range
        assert 0.0 < s["grate"] <= 0.5 and 0.0 <= s["grate_turn"] < math.tau


def test_the_diffraction_grating_flares_on_the_beat():
    # A beat every 0.5 s from 0.37 s. On the beat: the rainbows reach furthest right after each beat. Off it: they
    # stretch out and back once. Either way the glasses tilt smoothly.
    def run(beat):
        e = layered({}, lanes=1)
        e.project.shard_fx = {"grating": {"spread": 0.6, "beat": beat}}
        e.events.fire("grating", 1.0)
        return [(t, struck(e, "grating", t)[0]) for t in np.arange(1.02, 4.9, 0.02)]

    beat_of = lambda t: math.floor((t - 0.37) * 2 + 1e-6)   # noqa: E731
    on = run(True)
    for (t0, a), (t1, b) in zip(on, on[1:]):
        if beat_of(t0) == beat_of(t1):
            assert b["grate_spread"] <= a["grate_spread"] + 1e-9
        else:
            assert b["grate_spread"] > a["grate_spread"]
    assert max(s["grate_spread"] for _, s in on) > 0.6
    off = [s["grate_spread"] for _, s in run(False)]
    top = off.index(max(off))
    assert off[:top + 1] == sorted(off[:top + 1]) and off[top:] == sorted(off[top:], reverse=True) and max(off) <= 0.6
    turns = [s["grate_turn"] for _, s in on]
    assert all(0 < (b - a) % math.tau < 0.02 for a, b in zip(turns, turns[1:]))


@pytest.mark.parametrize("name", ["blast", "love", "vortex"])
def test_the_light_filters_go_on_as_many_layers_as_asked(name):
    for n in (1, 2, 5):
        e = layered({name: {"rate": 1.0, "layers": n}}, lanes=4)
        counts = {len(struck(e, name, i / 10)) for i in range(5, 200)} - {0}
        assert counts == {min(n, 4)}, n


def test_the_light_filter_settings_reach_the_shader():
    e = layered({}, lanes=1)
    e.project.shard_fx = {"blast": {"rays": 9, "level": 2.0, "glow": -1, "strength": 0.5},
                          "love": {"size": 0.4, "level": 0.3, "glow": 0.6},
                          "vortex": {"arms": 0, "size": 3.0, "glow": 0.2}}
    for name in ("blast", "love", "vortex"):
        e.events.fire(name, 1.0)
    on = e.state(1.5).lanes[0].strike
    assert on["blast_rays"] == 4 and on["blast_level"] == 0.95 and on["blast_glow"] == 0.0     # kept in range
    assert 0.0 < on["blast"] <= 0.5 and 0.0 <= on["blast_turn"] < math.tau
    assert on["love_level"] == 0.3 and on["love_glow"] == 0.6 and 0.0 < on["love_size"] <= 0.4 * 1.25
    assert on["vortex_arms"] == 1 and on["vortex_size"] <= 1.3 and 0.0 <= on["vortex_turn"] < math.tau


@pytest.mark.parametrize("name, key", [("blast", "blast_reach"), ("love", "love_size"), ("vortex", "vortex_size")])
def test_the_light_filters_swell_on_the_beat(name, key):
    # A beat every 0.5 s from 0.37 s. On the beat: biggest right after each beat. Off it: they grow and shrink once.
    def run(beat):
        e = layered({}, lanes=1)
        e.project.shard_fx = {name: {"size": 0.6, "beat": beat}}
        e.events.fire(name, 1.0)
        return [(t, struck(e, name, t)[0][key]) for t in np.arange(1.02, 4.9, 0.02)]

    beat_of = lambda t: math.floor((t - 0.37) * 2 + 1e-6)   # noqa: E731
    on = run(True)
    for (t0, a), (t1, b) in zip(on, on[1:]):
        assert (b <= a + 1e-9) if beat_of(t0) == beat_of(t1) else (b > a)
    assert max(v for _, v in on) > 0.6
    off = [v for _, v in run(False)]
    top = off.index(max(off))
    assert off[:top + 1] == sorted(off[:top + 1]) and off[top:] == sorted(off[top:], reverse=True) and max(off) <= 0.6


def test_vortexes_turn_one_way_or_the_other():
    ways = set()
    for seed in range(12):
        e = layered({"vortex": {"rate": 1.0}}, seed=seed)
        turns = [s["vortex_turn"] for t in np.arange(0.5, 12, 0.02) for s in struck(e, "vortex", t).values()][:20]
        if len(turns) > 2:
            step = (turns[1] - turns[0] + math.pi) % math.tau - math.pi
            ways.add(step > 0)
    assert ways == {True, False}


def test_muted_layers_are_left_alone():
    e = layered({"mirror": {"rate": 1.0, "layers": 3}, "lens": {"rate": 1.0}, "facets": {"rate": 1.0, "layers": 3},
                 "grating": {"rate": 1.0, "layers": 3}, "blast": {"rate": 1.0, "layers": 3},
                 "love": {"rate": 1.0, "layers": 3}, "vortex": {"rate": 1.0, "layers": 3}})
    e.project.lanes[1].mute = True
    for i in range(5, 200):
        assert all(1 not in struck(e, name, i / 10) for name in ("mirror", "lens", "facets", "grating", "blast", "love", "vortex"))


def test_the_mirror_moves_on_the_beat():
    # A beat every 0.5 s from 0.37 s. On the beat: zoom is deepest right after each beat and the turn
    # only changes across a beat. Off it: both glide.
    def run(beat, zoom="middle"):
        e = layered({}, lanes=1)
        e.project.shard_fx = {"mirror": {"style": "kaleido", "segments": 8, "zoom": zoom, "depth": 0.8, "beat": beat}}
        e.events.fire("mirror", 1.0)
        return [(t, struck(e, "mirror", t)[0]) for t in np.arange(1.02, 4.9, 0.02)]

    on = run(True)
    beat_of = lambda t: math.floor((t - 0.37) * 2 + 1e-6)   # noqa: E731
    for (t0, a), (t1, b) in zip(on, on[1:]):
        if beat_of(t0) == beat_of(t1):
            assert a["fold_turn"] == pytest.approx(b["fold_turn"])
            assert b["fold_zoom"] <= a["fold_zoom"] + 1e-9           # eases off between beats
        else:
            assert (b["fold_turn"] - a["fold_turn"]) % math.tau == pytest.approx(math.pi / 8)   # one notch
            assert b["fold_zoom"] > 0.6                              # punches in on the beat
    off = run(False)
    turns = [s["fold_turn"] for _, s in off]
    assert len({round(x, 6) for x in turns}) > 0.9 * len(turns)      # turning all the time
    assert all(s["fold_zoom"] >= 0.0 for _, s in off)
    assert all(s["fold_zoom"] <= 0.0 for _, s in run(True, "edges")) # from the edges: copies come in
    assert all(s["fold_zoom"] == 0.0 for _, s in run(True, "none"))


def test_layer_effects_are_the_same_every_time_and_from_any_start():
    fx = {"lens": {"rate": 0.7}, "mirror": {"rate": 0.6, "layers": 2, "beat": False}}
    times = [7.3, 2.0, 11.9, 0.4, 7.3, 9.95]
    jumping = layered(fx)

    def strikes_at(e, t):
        return [lane.strike for lane in e.state(t).lanes]
    fresh = [strikes_at(layered(fx), t) for t in times]
    assert [strikes_at(jumping, t) for t in times] == fresh
    assert any(any(s) for s in fresh)


def lane_picture(r, lanes, t=0.5):
    st = FrameState(t, 0, 0, lanes, {}, ["#000000", "#808080", "#ffffff"], {}, {})
    r.render(st)
    r.render(st)
    return r.read().astype(int)


def test_the_lens_colours_only_its_layer(ctx):  # noqa: F811
    from shardloom.renderer import Renderer

    r = Renderer(ctx, W, H, Frames())
    voice = Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {})
    green = {"lens": 1.0, "lens_r": 0.0, "lens_g": 1.0, "lens_b": 0.0}
    plain = lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal")])
    lensed = lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal", green)])
    assert lensed[..., 1].mean() > 40 and lensed[..., 0].max() <= 2 and lensed[..., 2].max() <= 2
    assert np.abs(lensed - plain).mean() > 20
    # Under a solid layer the lens does not show; on top it does.
    top = LaneState(voice, 0, {}, 1.0, "normal")
    assert np.array_equal(lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal", green), top]), plain)
    assert np.array_equal(lane_picture(r, [top, LaneState(voice, 0, {}, 1.0, "normal", green)]), lensed)


def test_the_mirror_folds_the_layer(ctx):  # noqa: F811
    from shardloom.renderer import Renderer

    r = Renderer(ctx, W, H, Frames())
    voice = Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {})

    def folded(**kw):
        s = {"fold": 1.0, "fold_style": 0.0, "fold_segments": 6.0, "fold_zoom": 0.0, "fold_turn": 0.0, **kw}
        return lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal", s)])

    plain = lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal")])
    assert np.abs(plain - plain[:, ::-1]).mean() > 30                 # the test picture is a left-right gradient
    m = folded()
    assert np.abs(m - m[:, ::-1]).mean() < 3                          # mirrored: the same both ways
    q = folded(fold_style=1.0)
    assert np.abs(q - q[:, ::-1]).mean() < 3 and np.abs(q - q[::-1]).mean() < 3
    k = folded(fold_style=2.0, fold_segments=6.0)
    assert np.abs(k - plain).mean() > 10 and np.abs(k - m).mean() > 3
    assert np.abs(folded(fold_zoom=0.8) - m).mean() > 3               # zooming changes it
    assert np.abs(folded(fold_zoom=-0.8) - folded(fold_zoom=0.8)).mean() > 3
    half = lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal", {"fold": 0.5, "fold_style": 0.0})])
    assert np.abs(half - (plain + m) / 2).mean() < 3                  # half way: a cross-fade


def test_colour_flip_strobes_on_the_beat():
    # A beat every 0.5 s from 0.37 s. Lit for the first half of each flash, a new mix of channels each flash.
    for flashes in events.FLASHES:
        e = engine({"flip": {"flashes": flashes}})
        e.events.fire("flip", 1.0)
        seeds, lit_flashes = {}, set()
        for t in np.arange(1.01, 1.0 + events.EVENTS["flip"].seconds, 0.01):
            phase = (t - 0.37) * 2 * flashes
            if abs(phase - round(phase * 2) / 2) < 0.02:
                continue                                   # too close to an edge to call
            hit = e.state(t).events.get("flip")
            assert (hit is not None) == (phase % 1 < 0.5), (flashes, t)
            if hit:
                k = math.floor(phase)
                assert seeds.setdefault(k, hit[2]) == hit[2]      # one mix all through a flash
                lit_flashes.add(k)
        assert len(lit_flashes) >= int(1.4 * 2 * flashes)
        assert len(set(seeds.values())) == len(seeds)            # and a new one each flash


def test_colour_flip_turns_over_one_or_more_channels():
    mixes = {events.flip_channels(i / 700) for i in range(700)}
    assert len(mixes) == 7 and (False, False, False) not in mixes
    assert events.flip_channels(0.0) == (True, False, False) and events.flip_channels(0.9999) == (True, True, True)


def test_colour_flip_turns_over_its_channels(ctx):  # noqa: F811
    from shardloom.renderer import Renderer

    r = Renderer(ctx, W, H, Frames())
    voice = Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {})

    def picture(hits):
        st = FrameState(0.5, 0, 0, [LaneState(voice, 0, {}, 1.0, "normal")], {}, ["#000000", "#808080", "#ffffff"], {}, hits)
        r.render(st)
        r.render(st)
        return r.read().astype(int)

    plain = picture({})
    for m in range(1, 8):
        sd = (m - 0.5) / 7
        on = events.flip_channels(sd)
        img = picture({"flip": (1.0, 0.3, sd)})
        for ch in range(3):
            want = 255 - plain[..., ch] if on[ch] else plain[..., ch]
            assert np.abs(img[..., ch] - want).max() <= 2, (m, ch)


def test_the_kaleidoscope_leaves_get_their_own_colours():
    e = layered({}, lanes=1)
    e.project.shard_fx = {"mirror": {"leaves": 0.6, "beat": True}}
    e.events.fire("mirror", 1.0)
    got = [struck(e, "mirror", t)[0] for t in np.arange(1.02, 4.9, 0.02)]
    assert all(s["fold_leaves"] == 0.6 for s in got)
    assert len({s["fold_seed"] for s in got}) >= 6                # new colours on each beat
    e.project.shard_fx["mirror"]["beat"] = False
    assert len({struck(e, "mirror", t)[0]["fold_seed"] for t in np.arange(1.02, 4.9, 0.1)}) == 1
    e.project.shard_fx = {"mirror": {}}
    assert struck(e, "mirror", 2.0)[0]["fold_leaves"] == 0.0      # off unless asked: old projects look the same


def test_each_leaf_is_turned_over_differently(ctx):  # noqa: F811
    from shardloom.renderer import Renderer

    r = Renderer(ctx, W, H, Frames())
    voice = Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {})

    def folded(**kw):
        s = {"fold": 1.0, "fold_style": 0.0, "fold_segments": 6.0, "fold_zoom": 0.0, "fold_turn": 0.0,
             "fold_seed": 0.3, **kw}
        return lane_picture(r, [LaneState(voice, 0, {}, 1.0, "normal", s)])

    m = folded()
    assert np.abs(m - m[:, ::-1]).mean() < 3
    tinted = folded(fold_leaves=1.0)
    assert np.abs(tinted - m).mean() > 10
    assert np.abs(tinted - tinted[:, ::-1]).mean() > 10           # the two leaves differ in colour
    assert np.abs(folded(fold_leaves=1.0, fold_seed=0.7) - tinted).mean() > 5
    k = folded(fold_style=2.0, fold_leaves=1.0)
    hues = {tuple(k[y, x] // 32) for y, x in [(H // 2 + int(H * 0.3 * math.sin(a)), W // 2 + int(H * 0.3 * math.cos(a)))
                                                 for a in np.arange(0.1, math.tau, math.tau / 12)]}
    assert len(hues) >= 6                                         # twelve leaves, many colours


def test_tape_erase_snows_over_the_edges_and_the_dark_parts(ctx):  # noqa: F811
    """Tape erase: blocky snow at the edges and in the dark parts; the middle of a bright picture is left alone."""
    import moderngl

    from shardloom import shaders

    w, h = 320, 180
    img = np.full((h, w, 3), 150, np.uint8)
    img[110:170, 20:120] = 0                                  # a dark part, away from the edges
    prog = ctx.program(vertex_shader=shaders.VERTEX, fragment_shader=shaders.EVENTS)
    quad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes())
    vao = ctx.vertex_array(prog, [(quad, "2f", "pos")])
    tex = ctx.texture((w, h), 3, np.ascontiguousarray(img[::-1]).tobytes())
    out = ctx.texture((w, h), 3)
    fbo = ctx.framebuffer([out])
    tex.use(0)
    tex.use(1)
    prog["tex"].value, prog["prev"].value, prog["res"].value = 0, 1, (w, h)
    n = len(events.PICTURE)

    def draw(a, t):
        amt = [0.0] * n
        amt[events.PICTURE.index("erase")] = a
        for name, vals in (("amt", amt), ("age", [0.5] * n), ("sd", [0.3] * n)):
            if name in prog:
                prog[name].value = vals[:prog[name].array_length]
        prog["time"].value = t
        fbo.use()
        vao.render(moderngl.TRIANGLE_STRIP)
        return np.frombuffer(fbo.read(components=3), np.uint8).reshape(h, w, 3)[::-1].astype(int)

    plain = draw(0.0, 1.0)
    assert np.array_equal(plain, img)
    hit = draw(0.8, 1.0)
    edge = hit[:6].std()
    middle = hit[70:100, 140:200]
    assert edge > 40                                          # snow along the top
    assert hit[125:155, 40:100].std() > 30                    # and in the dark part
    # The bright middle only fades a little: most of it is left near its grey.
    assert (np.abs(middle - 150).max(axis=2) < 30).mean() > 0.8
    assert not np.array_equal(draw(0.8, 1.05)[:6], hit[:6])   # the snow changes from frame to frame
