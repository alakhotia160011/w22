"""The overnight study should find a planted effect, and find nothing when there is none."""
from quant import overnight


def _quiet_big(revert):
    t = overnight.buckets(overnight.daily_table(overnight.fake_bars(revert=revert)))
    big = t[t["gap_z"].abs() >= 1]
    return overnight.follow_through(big, "overnight_vol")


def test_finds_planted_reversal():
    res = _quiet_big(revert=0.5)
    assert res.loc["quiet", "t_close"] < -2      # quiet gaps reverse
    assert abs(res.loc["busy", "t_close"]) < 2   # busy gaps don't


def test_no_effect_when_none_planted():
    res = _quiet_big(revert=0.0)
    assert (res["t_close"].abs() < 2.5).all()


def test_overnight_volume_goes_to_next_day():
    bars = overnight.fake_bars(n_days=30)
    t = overnight.daily_table(bars)
    # each day's ext_vol = 4 post bars from the day before + 6 pre bars today
    row = t.iloc[0]
    assert row["ext_vol"] in (4 * 20_000 + 6 * 50_000, 4 * 20_000 + 6 * 5_000)
