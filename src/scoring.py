"""Deterministic, explainable 1-100 signal quality score. INFORMATIONAL ONLY.

Pure function of a SpreadSignal + optional context: no I/O, no randomness, no clock. The score never filters,
ranks, sizes or triggers anything, and does not touch scanner/risk rules. Components with missing inputs are
reported as ``available=False`` and excluded; the remaining components are rescaled to 100, so a missing input
neither helps nor hurts. Penalties are subtracted after rescaling. Result is clamped to [1, 100].
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.models import SpreadSignal

SCORE_VERSION = "v1"


@dataclass(frozen=True)
class ScoreContext:
    """Optional inputs the scanner itself cannot know. None/empty = not provided (component n/a)."""

    data_age_sec: float | None = None          # age of the quote snapshot
    event_flags: tuple[str, ...] = ()          # e.g. ("FOMC", "CPI", "EARNINGS") inside the trade window
    overlap_count: int = 0                     # open positions already held on the same underlying
    exhaustion_score: float | None = None      # 0..1 level/exhaustion context from an external source


@dataclass(frozen=True)
class Component:
    name: str
    points: float
    max_points: float
    available: bool
    detail: str

    def to_dict(self) -> dict:
        return {"name": self.name, "points": round(self.points, 1), "max": round(self.max_points, 1),
                "available": self.available, "detail": self.detail}


@dataclass(frozen=True)
class ScoreResult:
    total: int
    components: tuple[Component, ...]
    penalties: tuple[tuple[str, float], ...] = field(default_factory=tuple)
    version: str = SCORE_VERSION

    def summary(self) -> str:
        parts = [f"{c.name} {c.points:.0f}/{c.max_points:.0f}" for c in self.components if c.available]
        parts += [f"{n} -{p:.0f}" for n, p in self.penalties]
        return ", ".join(parts)

    def to_dict(self) -> dict:
        return {"total": self.total, "version": self.version, "informational": True,
                "components": [c.to_dict() for c in self.components],
                "penalties": [{"name": n, "points": p} for n, p in self.penalties]}


def _lin(x: float, lo: float, hi: float) -> float:
    """0 at/below lo, 1 at/above hi, linear between."""
    return 0.0 if hi == lo else max(0.0, min(1.0, (x - lo) / (hi - lo)))


def score_signal(sig: SpreadSignal, ctx: ScoreContext | None = None) -> ScoreResult:
    ctx = ctx or ScoreContext()
    comps: list[Component] = []

    cw = sig.credit / sig.width if sig.width else 0.0
    comps.append(Component("credit/width", 25 * _lin(cw, 0.10, 0.33), 25, True,
                           f"credit/width {cw:.0%} (0@10%, full@33%)"))

    if sig.short_iv and sig.short_iv > 0 and sig.dte > 0:
        em = sig.underlying_price * sig.short_iv * math.sqrt(sig.dte / 365)
        z = abs(sig.underlying_price - sig.short_strike) / em if em else 0.0
        comps.append(Component("EM distance", 25 * _lin(z, 0.5, 1.5), 25, True,
                               f"short strike {z:.2f}x expected move (full@1.5x)"))
    else:
        comps.append(Component("EM distance", 0, 25, False, "no IV on short leg"))

    comps.append(Component("DTE fit", 10 * min(_lin(sig.dte, 20, 30), 1 - _lin(sig.dte, 45, 55)), 10, True,
                           f"{sig.dte} DTE (full 30-45)"))

    if sig.max_leg_spread_pct is not None and sig.min_open_interest is not None:
        liq = 0.6 * (1 - _lin(sig.max_leg_spread_pct, 0.03, 0.15)) + 0.4 * _lin(sig.min_open_interest, 100, 1000)
        comps.append(Component("liquidity", 20 * liq, 20, True,
                               f"leg bid/ask {sig.max_leg_spread_pct:.0%}, min OI {sig.min_open_interest}"))
    else:
        comps.append(Component("liquidity", 0, 20, False, "leg liquidity not provided"))

    if ctx.data_age_sec is not None:
        comps.append(Component("freshness", 10 * (1 - _lin(ctx.data_age_sec, 60, 600)), 10, True,
                               f"quote age {ctx.data_age_sec:.0f}s (full<=60s, 0@600s)"))
    else:
        comps.append(Component("freshness", 0, 10, False, "quote age not provided"))

    if ctx.exhaustion_score is not None:
        comps.append(Component("level/exhaustion", 10 * max(0.0, min(1.0, ctx.exhaustion_score)), 10, True,
                               "external context"))
    else:
        comps.append(Component("level/exhaustion", 0, 10, False, "no level/exhaustion input"))

    max_avail = sum(c.max_points for c in comps if c.available)
    k = 100 / max_avail if max_avail else 0.0
    rescaled = tuple(
        Component(c.name, c.points * k, c.max_points * k, True, c.detail) if c.available else c for c in comps)

    pens: list[tuple[str, float]] = []
    if ctx.event_flags:
        pens.append((f"events {'/'.join(ctx.event_flags)}", min(25.0, 12.0 * len(ctx.event_flags))))
    if ctx.overlap_count > 0:
        pens.append((f"overlap x{ctx.overlap_count}", min(20.0, 10.0 * ctx.overlap_count)))

    raw = sum(c.points for c in rescaled) - sum(p for _, p in pens)
    return ScoreResult(total=int(max(1, min(100, round(raw)))), components=rescaled, penalties=tuple(pens))
