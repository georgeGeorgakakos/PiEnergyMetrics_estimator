import json

import pytest

from pipower import model as M


def test_model_endpoints_match_published_figures():
    pi4 = M.PROFILES["pi4"]                       # pidramble.com, not throttled
    assert M.estimate_watts(0, 1, 1, pi4.p_idle, pi4.p_max) == pytest.approx(2.7)   # idle
    assert M.estimate_watts(1, 1, 1, pi4.p_idle, pi4.p_max) == pytest.approx(6.4)   # stress --cpu 4


def test_throttled_profiles_are_flagged():
    assert M.PROFILES["pi4-rpiltd"].throttled and M.PROFILES["pi5-nocooler"].throttled
    assert not M.PROFILES["pi4"].throttled and not M.PROFILES["pi5"].throttled
    assert all(p.url for p in M.PROFILES.values())   # every number has a reference


def test_model_single_core_on_quad_core():
    # one core flat out on a 4-core Pi 4 -> u = 0.25 -> 2.7 + 3.7 * 0.25
    assert M.estimate_watts(0.25, 1, 1, 2.7, 6.4) == pytest.approx(3.625)


def test_model_frequency_and_voltage_scaling():
    # throttled to 1.0 of 1.5 GHz at a lower voltage: dynamic part shrinks by f * V^2
    w = M.estimate_watts(1.0, 1.0 / 1.5, 0.8 / 0.9, 2.6, 6.2)
    assert w == pytest.approx(2.6 + 3.6 * (2 / 3) * (0.8 / 0.9) ** 2)


@pytest.mark.parametrize("model,key", [
    ("Raspberry Pi 4 Model B Rev 1.4", "pi4"),
    ("Raspberry Pi Compute Module 4 Rev 1.0", "pi4"),
    ("Raspberry Pi 400 Rev 1.0", "pi400"),
    ("Raspberry Pi 3 Model B Plus Rev 1.3", "pi3b+"),
    ("Raspberry Pi 3 Model B Rev 1.2", "pi3b"),
    ("Raspberry Pi 5 Model B Rev 1.0", "pi5"),
    ("Raspberry Pi Compute Module 5 Rev 1.0", "pi5"),
    ("Raspberry Pi 500 Rev 1.0", "pi500"),
    ("Raspberry Pi 500 Plus Rev 1.0", "pi500plus"),
    ("Raspberry Pi Zero 2 W Rev 1.0", None),
])
def test_profile_detection(model, key):
    assert M.detect_profile_key(model) == key


def test_profile_resolution_order(monkeypatch, tmp_path):
    cfg = tmp_path / "config.json"
    monkeypatch.setenv("PIPOWER_CONFIG", str(cfg))
    p = M.resolve_profile("Raspberry Pi 4 Model B Rev 1.4")
    assert (p.p_idle, p.p_max, p.v_max) == (2.7, 6.4, None)

    p = M.resolve_profile("Raspberry Pi 4 Model B Rev 1.4", profile_key="pi4-rpiltd")
    assert (p.p_idle, p.p_max, p.throttled) == (2.6, 6.2, True)

    cfg.write_text(json.dumps({"v_max": 0.9, "p_max": 6.5}))
    p = M.resolve_profile("Raspberry Pi 4 Model B Rev 1.4")
    assert (p.p_idle, p.p_max, p.v_max, p.source) == (2.7, 6.5, 0.9, "calibration file")

    p = M.resolve_profile("Raspberry Pi 4 Model B Rev 1.4", p_max=7.0)
    assert (p.p_max, p.source) == (7.0, "command line")
