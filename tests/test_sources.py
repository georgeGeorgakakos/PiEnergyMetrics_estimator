import pytest

from pipower import sources as S
from conftest import FIX

PMIC_TOTAL_W = 1.92408409473923  # hand-checked sum of I*V over the 12 rails in the fixture


def test_parse_pmic_pairs_current_with_voltage():
    rails = S.parse_pmic((FIX / "pmic_pi5.txt").read_text())
    assert len(rails) == 12                       # EXT5V_V and BATT_V have no current -> ignored
    assert "EXT5V" not in rails
    assert rails["VDD_CORE"] == pytest.approx(0.712844 * 0.72)
    assert sum(rails.values()) == pytest.approx(PMIC_TOTAL_W)


def test_parse_pmic_empty_on_pi4_style_output():
    assert S.parse_pmic("") == {}
    assert S.parse_pmic("EXT5V_V volt(24)=5.1V") == {}


def test_cpu_times_and_utilisation(monkeypatch):
    monkeypatch.setenv("PIPOWER_PROC_STAT", str(FIX / "proc_stat_a"))
    a = S.cpu_times()
    monkeypatch.setenv("PIPOWER_PROC_STAT", str(FIX / "proc_stat_b"))
    b = S.cpu_times()
    assert (b.total - a.total, b.idle - a.idle) == (1000, 300)
    assert S.utilization(a, b) == pytest.approx(0.7)
    assert S.utilization(b, b) == 0.0             # no time passed


def test_vcgencmd_values(fake_pi):
    fake_pi("pi4", FAKE_CLOCK=1200000000, FAKE_VOLT="0.8875", FAKE_TEMP="61.3")
    assert S.arm_clock_hz() == 1.2e9
    assert S.core_volts() == pytest.approx(0.8875)
    assert S.soc_temp_c() == pytest.approx(61.3)
    assert S.max_freq_hz() == 1.5e9
    assert S.board_model() == "Raspberry Pi 4 Model B Rev 1.4"


def test_pmic_availability(fake_pi):
    fake_pi("pi4")
    assert not S.pmic_available()
    with pytest.raises(S.SourceError):
        S.pmic_rails()
    fake_pi("pi5")
    assert sum(S.pmic_rails().values()) == pytest.approx(PMIC_TOTAL_W)


@pytest.mark.parametrize("value,now,labels", [
    (0x0, False, []),
    (0x50000, False, ["under-voltage has occurred", "throttling has occurred"]),
    (0x50005, True, ["under-voltage now", "throttled now",
                     "under-voltage has occurred", "throttling has occurred"]),
])
def test_throttled_decoding(value, now, labels):
    assert S.throttled_now(value) is now
    assert S.decode_throttled(value) == labels


def test_missing_vcgencmd(monkeypatch):
    monkeypatch.setenv("PIPOWER_VCGENCMD", "/nonexistent/vcgencmd")
    with pytest.raises(S.SourceError, match="not found"):
        S.core_volts()
