import numpy as np
import pytest

from shardloom import prism as prismlib
from shardloom.analysis import analyse_samples
from shardloom.sequencer import Engine, Lane, Pattern, Project, Step
from shardloom.slicer import Shard

from conftest import click_track

# Quiet for the first 30 seconds, loud after.
ANALYSIS = analyse_samples(click_track(120, 60.0, loud_from=30.0)).with_grid(120.0, 0.0)


def shards(n=8, frames=30):
    out = [Shard(i, f"{i:04d}.npy", "src", 0.0, 1.0, frames, motion=i / n) for i in range(n)]
    for i, s in enumerate(out):
        s.energy = i / (n - 1)
    return out


def project(**prism):
    p = Project(seed=5)
    p.lanes = [Lane("L0"), Lane("L1", blend="screen")]
    p.patterns = [Pattern("A", 16, [[Step(on=True) for _ in range(16)] for _ in range(2)])]
    p.prism = {**prismlib.default_prism(), "on": True, **prism}
    p.normalise()
    return p


def engine(p, n=8):
    return Engine(p, shards(n), ANALYSIS, pool_fps=30.0)


def test_off_by_default():
    p = project()
    p.prism = prismlib.default_prism()
    e = engine(p)
    assert all(e.state(t).prism is None for t in np.arange(0.0, 60.0, 0.5))


def test_quiet_passages_get_the_colour_delay_and_loud_ones_the_layers():
    e = engine(project())
    quiet = [e.state(t).prism for t in np.arange(6.0, 28.0, 0.25)]
    loud = [e.state(t).prism for t in np.arange(36.0, 58.0, 0.25)]
    assert sum(1 for q in quiet if q and q["amount"] >= 1.0) > 0.9 * len(quiet)
    assert all(q is None for q in loud)
    # It crosses over within a beat, smoothly.
    amounts = [(s.prism or {"amount": 0.0})["amount"] for s in (e.state(t) for t in np.arange(26.0, 36.0, 1 / 30))]
    assert any(0.0 < a < 1.0 for a in amounts)
    assert max(abs(a - b) for a, b in zip(amounts, amounts[1:])) < 0.2
    # The layers carry on underneath, so the picture after a quiet passage is the one it would have been.
    assert e.state(40.0).lanes[0].frame == engine(project(on=False)).state(40.0).lanes[0].frame


def test_each_colour_runs_frames_behind_the_one_before():
    e = engine(project(gap=10, order="rgb"))
    t = 12.3
    r, g, b = e.state(t).prism["frames"]
    s = prismlib.settings(e.project)
    assert r == e.prism.frame(t, s)
    assert g == e.prism.frame(t - 10 / 30, s)
    assert b == e.prism.frame(t - 20 / 30, s)
    e = engine(project(gap=6, order="bgr"))
    r, g, b = e.state(t).prism["frames"]
    assert (b, g, r) == tuple(e.prism.frame(t - k * 6 / 30, s) for k in range(3))


def test_the_shard_plays_slowly_and_bounces_at_its_ends():
    e = engine(project(slow=0.25, hold=8))
    s = prismlib.settings(e.project)
    # Hold 1 runs from beat 8 to 16: 4 to 8 seconds at 120 BPM.
    seen = [e.prism.frame(t, s) for t in np.arange(4.0, 8.0, 1 / 30)]
    assert len({shard for shard, _ in seen}) == 1
    frames = [f for _, f in seen]
    steps = [b - a for a, b in zip(frames, frames[1:])]
    assert set(steps) <= {-1, 0, 1}
    # A quarter speed: a frame of the shard every four frames of the video.
    assert sum(1 for x in steps if x) == pytest.approx(len(steps) / 4, abs=2)
    assert [prismlib.bounce(i, 4) for i in range(8)] == [0, 1, 2, 3, 2, 1, 0, 1]


def test_shards_change_each_hold_and_prefer_calm_ones():
    e = engine(project(hold=2), n=10)
    held = [e.prism.shard(h) for h in range(200)]
    assert all(a != b for a, b in zip(held, held[1:]))
    assert np.mean([e.shards[i].energy for i in held]) < 0.4


def test_same_from_any_starting_point():
    times = [3.1, 17.77, 25.0, 9.4, 29.9]
    a = engine(project())
    want = [a.state(t).prism for t in sorted(times)]
    got = [engine(project()).state(t).prism for t in sorted(times)]
    assert got == want


def test_settings_are_kept_in_range_and_saved(tmp_path):
    p = project(level=3, slow=0.0, gap=99, hold=0.2, order="xyz", source="nope", mode="sideways")
    s = prismlib.settings(p)
    assert (s["level"], s["slow"], s["gap"], s["hold"], s["order"]) == (1.0, 0.05, 30, 1, "rgb")
    assert (s["source"], s["mode"]) == ("intensity", "below")
    p = project(gap=7, order="gbr")
    p.save(tmp_path)
    assert Project.load(tmp_path).prism == p.prism
    assert Project.from_dict({}).prism == prismlib.default_prism()
    # 0.13 kept the quiet level as "below".
    old = Project.from_dict({"prism": {"on": True, "below": 0.6, "gap": 4}})
    assert old.prism == {**prismlib.default_prism(), "on": True, "level": 0.6, "gap": 4}
    assert prismlib.settings(Project(prism={"on": True, "below": 0.2}))["level"] == 0.2


def test_the_renderer_takes_each_colour_from_its_own_frame():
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
            return np.full((36, 64, 3), 10 * index + shard, np.uint8)

    r = Renderer(ctx, 64, 36, Frames())
    lanes = [LaneState(Voice(0, 0, 0, 0.0, 99.0, 1.0, False, 0, {}), 20, {}, 1.0, "normal")]

    def draw(amount):
        st = FrameState(1.0, 0, 0, lanes, {}, fxlib.PALETTES[0], {"beat_phase": 0.0}, {}, None,
                        {"amount": amount, "frames": [(1, 3), (2, 7), (0, 12)]})
        r.render(st)
        return r.read()[18, 32].astype(int)

    assert list(draw(1.0)) == [31, 72, 120]
    # Half way: half the layers' picture (frame 20 of shard 0: 200 grey) and half the colour delay.
    assert list(draw(0.5)) == pytest.approx([115.5, 136, 160], abs=1.5)
    ctx.release()


# ---- the Colour delay shard effect: takes over one layer when it strikes ----------------------------------------

def three_layers(prism_fx, **prism):
    p = Project(seed=5)
    p.lanes = [Lane("L0"), Lane("L1", blend="screen"), Lane("L2", blend="add")]
    p.patterns = [Pattern("A", 16, [[Step(on=True) for _ in range(16)] for _ in range(3)])]
    p.prism = {**prismlib.default_prism(), **prism}
    p.shard_fx = {"prism": {"rate": 1.0, "sync": 0.0, **prism_fx}}
    p.normalise()
    return p


def taken(st):
    """The layers the Colour delay effect has taken over in a frame state (their red is the layer's input)."""
    return [li for li, lane in enumerate(st.lanes) if lane.delayed and lane.delayed["order"] == "rgb"
            and lane.voice is not None and lane.voice.t0 == st.t]


def test_the_shard_effect_takes_over_the_chosen_layer_with_the_colour_delay():
    p = three_layers({"layer": 2}, gap=6, order="gbr", slow=0.5, hold=4)
    e = engine(p)
    plain = engine(three_layers({"rate": 0.0}))
    seen = 0
    for t in np.arange(0.0, 60.0, 0.1):
        st = e.state(t)
        if "prism" not in st.events:
            continue
        seen += 1
        assert taken(st) == [1]
        lane = st.lanes[1]
        frames = e.prism.layer(t, 1)
        # The colour delay's frames, whatever the takeover's on and level are, in its own colour order.
        assert [(lane.voice.shard, lane.frame)] + list(lane.delayed["frames"]) == frames
        gap = 6 / p.fps
        assert frames == [e.prism.frame(t - "gbr".index(c) * gap, prismlib.settings(p), 1) for c in "rgb"]
        assert 0.0 < lane.fx["rgb_delay"] <= 1.0
        # The other layers play as they would without it.
        other = plain.state(t)
        for li in (0, 2):
            assert (st.lanes[li].voice.shard, st.lanes[li].frame) == (other.lanes[li].voice.shard, other.lanes[li].frame)
        assert st.prism is None      # the takeover of the whole picture stays off
    assert seen > 50


def test_a_random_layer_each_strike_and_never_a_muted_one():
    p = three_layers({"layer": 0, "rate": 0.6})
    p.lanes[0].mute = True
    e = engine(p)
    layers = set()
    for t in np.arange(0.0, 60.0, 0.1):
        st = e.state(t)
        if "prism" in st.events:
            got = taken(st)
            assert len(got) == 1
            layers.update(got)
    assert layers == {1, 2}
    # A chosen layer that is muted falls back to a random one that plays.
    p.shard_fx["prism"]["layer"] = 1
    e = engine(p)
    assert all(taken(st) in ([1], [2]) for st in (e.state(t) for t in np.arange(0.0, 30.0, 0.2))
               if "prism" in st.events)


def test_the_shard_effect_follows_its_layers_shards_and_is_the_same_from_any_point():
    p = three_layers({"layer": 3}, hold=2)
    p.lanes[2].shards = [1, 2, 3]
    e = engine(p)
    times = [t for t in np.arange(0.0, 60.0, 0.25) if "prism" in e.state(t).events]
    assert times
    for t in times:
        assert all(s in (1, 2, 3) for s, _ in e.prism.layer(t, 2))
    forward = [(st.lanes[2].voice.shard, st.lanes[2].frame, tuple(st.lanes[2].delayed["frames"]))
               for st in (e.state(t) for t in times)]
    e2 = engine(p)
    backward = [(st.lanes[2].voice.shard, st.lanes[2].frame, tuple(st.lanes[2].delayed["frames"]))
                for st in (e2.state(t) for t in reversed(times))]
    assert forward == backward[::-1]
