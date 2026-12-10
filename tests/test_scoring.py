from datetime import date

from src.alerts.notifiers import format_signal
from src.models import SpreadSignal, SpreadType
from src.scoring import ScoreContext, score_signal


def sig(**kw):
    base = dict(spread_type=SpreadType.BULL_PUT, symbol="SPY", expiry=date(2026, 2, 13), dte=39,
                underlying_price=500.0, short_strike=470.0, long_strike=465.0, width=5.0, credit=1.2,
                max_profit=120, max_loss=380, roc=0.31, short_delta=0.15, pop=0.85, breakeven=468.8,
                otm_pct=0.06, short_iv=0.20, max_leg_spread_pct=0.05, min_open_interest=800)
    base.update(kw)
    return SpreadSignal(**base)


def test_deterministic_and_bounded():
    a, b = score_signal(sig()), score_signal(sig())
    assert a == b and 1 <= a.total <= 100


def test_components_explain_total():
    r = score_signal(sig())
    assert abs(sum(c.points for c in r.components) - r.total) <= 1
    assert {c.name for c in r.components} >= {"credit/width", "EM distance", "liquidity"}


def test_better_credit_scores_higher():
    assert score_signal(sig(credit=1.5)).total > score_signal(sig(credit=0.5)).total


def test_missing_inputs_are_na_and_rescaled():
    r = score_signal(sig(short_iv=None, max_leg_spread_pct=None, min_open_interest=None))
    assert not next(c for c in r.components if c.name == "EM distance").available
    assert 1 <= r.total <= 100


def test_penalties_reduce_score_and_floor_at_one():
    base = score_signal(sig()).total
    pen = score_signal(sig(), ScoreContext(event_flags=("FOMC",), overlap_count=2))
    assert pen.total < base and pen.penalties
    worst = score_signal(sig(credit=0.1, dte=5, short_iv=5.0, max_leg_spread_pct=0.5, min_open_interest=0),
                         ScoreContext(event_flags=("A", "B", "C"), overlap_count=5, data_age_sec=9999))
    assert worst.total >= 1


def test_score_does_not_change_signal_and_alert_marks_manual():
    s = sig()
    before = s.to_dict()
    r = score_signal(s)
    assert s.to_dict() == before
    assert "מידע בלבד" in format_signal(s, r) and "ציון" in format_signal(s, r)
    assert "ציון" not in format_signal(s)
