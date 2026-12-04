"""Effects switched on by the music (fast or slow tempo, high or low energy ...), and the colour delay as an effect."""

import numpy as np
import pytest

from shardloom import fx as fxlib
from shardloom import prism as prismlib
from shardloom.analysis import analyse_samples
from shardloom.events import Scheduler
from shardloom.sequencer import Engine, Lane, Modulation, Pattern, Project, Step
from shardloom.slicer import Shard

from conftest import click_track

# Quiet for the first 30 seconds, loud after.
ANALYSIS = analyse_samples(click_track(120, 60.0, loud_from=30.0)).with_grid(120.0, 0.0)


def shards(n=6, frames=40):
    out = [Shard(i, f"{i:04d}.npy", "src", 0.0, 1.0, frames, motion=i / n) for i in range(n)]
    for i, s in enumerate(out):
        s.energy = i / (n - 1)
    return out


def project(**kw):
    p = Project(seed=3)
    p.lanes = [Lane("L0"), Lane("L1", blend="screen")]
    # Every other step cuts, so each lane changes shard often.
    p.patterns = [Pattern("A", 16, [[Step(on=s % 2 == 0, jitter=1.0) for s in range(16)] for _ in range(2)])]
    for k, v in kw.items():
        setattr(p, k, v)
    p.normalise()
    return p


def engine(p):
    return Engine(p, shards(), ANALYSIS, pool_fps=30.0)


def test_drive_and_holds():
    assert fxlib.drive("follow", 0.5, 0.3) == 0.3
    assert fxlib.drive("above", 0.5, 0.9) == 1.0 and fxlib.drive("above", 0.5, 0.1) == 0.0
    assert fxlib.drive("below", 0.5, 0.1) == 1.0 and fxlib.drive("below", 0.5, 0.9) == 0.0
    assert fxlib.drive("above", 0.5, 0.5) == pytest.approx(0.5)
    assert fxlib.holds("above", 0.5, 0.5) and not fxlib.holds("below", 0.5, 0.5) and fxlib.holds("always", 0.5, 0.0)
    assert fxlib.tempo_value(120) == 0.5 and fxlib.tempo_bpm(0.25) == 90.0


def test_tempo_source_reads_the_songs_tempo():
    e = engine(project())
    assert e.tempo(10.0) == pytest.approx(120.0, abs=0.5)
    assert e.tempo(0.5) == pytest.approx(120.0, abs=0.5)
    assert e.source("tempo", 10.0) == pytest.approx(0.5, abs=0.01)
    # Double time cuts faster but the song's tempo is still the song's.
    e = engine(project(tempo_scale=2.0))
    assert e.tempo(10.0) == pytest.approx(120.0, abs=0.5)
    e = engine(project(grid={"bpm": 150.0, "offset": 0.0}))
    assert e.tempo(10.0) == pytest.approx(150.0, abs=0.5)


def test_a_modulation_can_switch_an_effect_on_above_or_below_a_level():
    loud = Modulation("intensity", "master.invert", 1.0, "above", 0.5)
    quiet = Modulation("intensity", "all.bw", 0.8, "below", 0.5)
    e = engine(project(modulations=[loud, quiet]))
    for t in np.arange(8.0, 26.0, 0.5):
        st = e.state(t)
        assert st.master.get("invert", 0.0) == 0.0
        assert all(l.fx.get("bw") == pytest.approx(0.8) for l in st.lanes)
    for t in np.arange(40.0, 58.0, 0.5):
        st = e.state(t)
        assert st.master["invert"] == 1.0
        assert all(not l.fx.get("bw") for l in st.lanes)
    # By tempo: 120 BPM is fast above 100 and not above 140.
    fast = Modulation("tempo", "master.zoom", 0.6, "above", fxlib.tempo_value(100))
    slow = Modulation("tempo", "master.hue", 0.6, "above", fxlib.tempo_value(140))
    st = engine(project(modulations=[fast, slow])).state(12.0)
    assert st.master["zoom"] == pytest.approx(0.6) and "hue" not in st.master or st.master["hue"] == 0.0
    # Saved and loaded.
    p = project(modulations=[loud])
    assert Project.from_dict(p.to_dict()).modulations == [loud]
    assert Project.from_dict({"modulations": [{"source": "bass", "target": "master.zoom", "amount": 0.2}]}) \
        .modulations[0].mode == "follow"


def test_shard_effects_strike_only_while_their_condition_holds():
    def strikes(when):
        p = project(shard_fx={"tear": {"rate": 1.0, "strength": 1.0, **when},
                              "visuals": {"rate": 1.0, "strength": 1.0, **when}})
        e = engine(p)
        out = {"tear": set(), "visuals": set()}
        for t in np.arange(0.0, 60.0, 0.1):
            hits = e.state(t).events
            for name in out:
                if name in hits:
                    out[name].add(float(e.events.started[name]))   # when the strike began (they last a while)
        return out

    always = strikes({})
    loud = strikes({"when": "intensity", "when_mode": "above", "when_level": 0.5})
    quiet = strikes({"when": "intensity", "when_mode": "below", "when_level": 0.5})
    for name in ("tear", "visuals"):
        assert any(t < 30 for t in always[name]) and any(t > 32 for t in always[name])
        assert loud[name] and all(t > 28 for t in loud[name])
        assert quiet[name] and all(t < 32 for t in quiet[name])
    # A tempo the song never reaches: nothing.
    fast = strikes({"when": "tempo", "when_mode": "above", "when_level": fxlib.tempo_value(160)})
    assert not fast["tear"] and not fast["visuals"]


def test_the_colour_delay_takeover_can_follow_any_source():
    loud = {**prismlib.default_prism(), "on": True, "source": "intensity", "mode": "above", "level": 0.5}
    e = engine(project(prism=loud))
    assert all(e.state(t).prism is None for t in np.arange(6.0, 28.0, 0.5))
    assert all(e.state(t).prism["amount"] == 1.0 for t in np.arange(36.0, 58.0, 0.5))
    fast = {**loud, "source": "tempo", "level": fxlib.tempo_value(100)}
    e = engine(project(prism=fast))
    assert all(e.state(t).prism["amount"] == 1.0 for t in np.arange(6.0, 58.0, 0.5))


def test_the_colour_delay_effect_takes_each_layer_from_frames_before():
    gap = 6
    p = project(prism={**prismlib.default_prism(), "gap": gap, "order": "brg"})
    p.lanes[0].fx = {"rgb_delay": 0.7}
    e = engine(p)
    plain = engine(project())
    seen_other = False
    for t in np.arange(2.0, 20.0, 0.13):
        st = e.state(t)
        l0, l1 = st.lanes
        assert l1.delayed is None
        if l0.voice is None:            # between notes
            assert l0.delayed is None
            continue
        assert l0.delayed["order"] == "brg"
        for k, (shard, frame) in enumerate(l0.delayed["frames"], start=1):
            v, f = e.lane_frame(0, t - k * gap / 30.0)
            assert (shard, frame) == ((v.shard, f) if v else (l0.voice.shard, l0.frame))
            seen_other |= shard != l0.voice.shard
        # The layers themselves are what they would have been.
        assert (l0.voice.shard, l0.frame) == (plain.state(t).lanes[0].voice.shard, plain.state(t).lanes[0].frame)
    # Across a cut the earlier frames come from the shard before.
    assert seen_other


def test_the_colour_delay_on_the_whole_picture_reaches_every_layer():
    p = project(master_fx={"rgb_delay": 0.4})
    p.lanes[1].mute = True
    st = engine(p).state(9.0)
    assert st.lanes[0].fx["rgb_delay"] == pytest.approx(0.4) and st.lanes[0].delayed
    assert st.lanes[1].delayed is None
    # Switched on by the music, as any effect.
    p = project(modulations=[Modulation("intensity", "master.rgb_delay", 1.0, "below", 0.5)])
    e = engine(p)
    assert e.state(12.0).lanes[0].delayed and e.state(50.0).lanes[0].delayed is None


def test_same_from_any_starting_point():
    p = project(master_fx={"rgb_delay": 0.5},
                modulations=[Modulation("tempo", "all.glitch", 0.5, "above", 0.4)],
                shard_fx={"tear": {"rate": 0.8, "when": "intensity", "when_mode": "above", "when_level": 0.5}})
    times = [44.1, 3.3, 31.7, 12.25, 58.0]
    a = engine(p)
    want = [a.state(t) for t in sorted(times)]
    for t, w in zip(sorted(times), want):
        got = engine(p).state(t)
        assert [l.delayed for l in got.lanes] == [l.delayed for l in w.lanes]
        assert got.events.keys() == w.events.keys() and got.master == w.master
