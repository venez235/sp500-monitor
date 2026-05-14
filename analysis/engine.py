"""
Valuation analysis engine: zones, trend, DCA-multiplier logic.

Key references:
  - J.L. Collins: never sell, always buy, simplicity — "VTSAX and chill"
  - 银行螺丝钉: value-based DCA (buy more when undervalued, less/pause when overvalued)
  - Shiller CAPE: long-term mean ~17-18, 30+ historically stretched
  - Regular PE: historical mean ~16-17, > 25 = stretched
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# ── Constants ─────────────────────────────────────────────────────────────────

CAPE_MEAN_HISTORICAL = 17.0  # Shiller CAPE long-run average
PE_MEAN_HISTORICAL = 16.5  # Regular S&P 500 PE long-run average

# Valuation thresholds for CAPE
# These align with both Collins' "stocks are always a buy" baseline
# and 螺丝钉's tiered approach
CAPE_ZONES = [
    (0, 13.0, "极度低估", "#006400"),
    (13.0, 17.0, "低估", "#228B22"),
    (17.0, 22.0, "合理偏低", "#32CD32"),
    (22.0, 27.0, "合理偏高", "#FFD700"),
    (27.0, 32.0, "高估", "#FF8C00"),
    (32.0, 99.0, "极度高估", "#DC143C"),
]

PE_ZONES = [
    (0, 12.0, "极度低估", "#006400"),
    (12.0, 15.5, "低估", "#228B22"),
    (15.5, 19.5, "合理偏低", "#32CD32"),
    (19.5, 24.0, "合理偏高", "#FFD700"),
    (24.0, 28.0, "高估", "#FF8C00"),
    (28.0, 99.0, "极度高估", "#DC143C"),
]


@dataclass
class ValuationResult:
    cape: float
    cape_percentile: float
    pe_ttm: float | None
    cape_zone: str
    cape_zone_color: str
    pe_zone: str | None
    pe_zone_color: str | None
    dca_multiplier: float
    recommendation: str
    risk_level: str
    advice_details: list[str]


def classify_zone(value: float, zones: list[tuple]) -> tuple[str, str]:
    """Return (zone_name, color) for a PE/CAPE value."""
    for lo, hi, name, color in zones:
        if lo <= value <= hi:
            return name, color
    return "未知", "#808080"


# ── DCA multiplier (定投倍数) ────────────────────────────────────────────────

def compute_dca_multiplier(cape: float) -> float:
    """
    Compute the dollar-cost-averaging multiplier based on CAPE valuation.

    Logic inspired by 银行螺丝钉's "定期不定额":
      - CAPE <= 13: 2.0× (aggressively buy undervalued)
      - CAPE 13-17: 1.5× (buy more)
      - CAPE 17-22: 1.0× (normal buy)
      - CAPE 22-27: 0.7× (reduce buying)
      - CAPE 27-32: 0.3× (minimal buying — save cash / shift to bonds)
      - CAPE > 32:  0.1× (stop buying — wait or reallocate)
    """
    if cape <= 13:
        return 2.0
    elif cape <= 17:
        return 1.5
    elif cape <= 22:
        return 1.0
    elif cape <= 27:
        return 0.7
    elif cape <= 32:
        return 0.3
    else:
        return 0.1


def generate_dca_advice(cape: float, multiplier: float) -> list[str]:
    """Generate actionable DCA advice inspired by both books."""
    advice = []

    if multiplier >= 1.5:
        advice.append("当前估值偏低，建议加大定投力度")
        advice.append("市场恐慌时正是长期投资者的机会")
        advice.append("螺丝钉：估值越低，买入越多；柯林斯：下跌是打折促销")
    elif multiplier >= 1.0:
        advice.append("当前估值合理，保持正常定投节奏")
        advice.append("不必过度关注短期波动，坚持定期投入")
    elif multiplier >= 0.5:
        advice.append("当前估值偏高，适当降低定投金额")
        advice.append("可将部分资金转入债券或货币基金等待机会")
        advice.append("螺丝钉：估值越高，买入越少或暂停")
    else:
        advice.append("当前估值极高，暂停定投或仅维持极小仓位")
        advice.append("历史上CAPE > 30后长期回报率通常偏低")
        advice.append("柯林斯：长期看依然可以持有，但新资金需谨慎")

    # Collins-ism — always add this perspective
    if cape > 25:
        advice.append('柯林斯提醒：即使估值高，已持有的仓位不要恐慌卖出——"stay the course"')

    return advice


# ── Trend analysis ────────────────────────────────────────────────────────────

def analyze_cape_trend(df: pd.DataFrame) -> dict:
    """Analyze the CAPE ratio trend: short / medium / long-term signals."""
    if df.empty or "cape" not in df.columns:
        return {}

    cape = df["cape"].dropna()
    if len(cape) < 60:
        return {}

    latest = float(cape.iloc[-1])

    # Moving averages of CAPE itself (meta-analysis)
    ma12 = cape.rolling(12).mean()  # ~1 year
    ma60 = cape.rolling(60).mean()  # ~5 years
    ma120 = cape.rolling(120).mean()  # ~10 years

    # Current trend direction
    trend_1y = "上升" if latest > float(ma12.iloc[-1]) else "下降"
    trend_5y = "上升" if float(ma12.iloc[-1]) > float(ma60.iloc[-1]) else "下降"

    # Distance from long-term mean (reversion signal)
    mean_all = float(cape.mean())
    deviation_pct = (latest - mean_all) / mean_all * 100

    # Momentum: rate of change over last 6 months
    if len(cape) >= 6:
        roc_6m = (latest - float(cape.iloc[-7])) / float(cape.iloc[-7]) * 100
    else:
        roc_6m = 0.0

    # Volatility
    vol_1y = float(cape.tail(12).std())

    return {
        "cape_ma12": round(float(ma12.iloc[-1]), 2),
        "cape_ma60": round(float(ma60.iloc[-1]), 2),
        "cape_ma120": round(float(ma120.iloc[-1]), 2) if len(cape) >= 120 else None,
        "trend_1y": trend_1y,
        "trend_5y": trend_5y,
        "deviation_from_mean_pct": round(deviation_pct, 1),
        "momentum_6m_pct": round(roc_6m, 1),
        "volatility_1y": round(vol_1y, 2),
    }


# ── Comprehensive valuation assessment ────────────────────────────────────────

def assess_valuation(
    cape_data: dict,
    price_data: dict,
    cape_df: pd.DataFrame | None = None,
) -> ValuationResult:
    """Combine CAPE, PE, and trend data into a single recommendation."""

    cape = cape_data["cape"]
    cape_pct = cape_data["percentile"]
    pe_ttm = price_data.get("pe_ttm")

    cape_zone, cape_color = classify_zone(cape, CAPE_ZONES)
    pe_zone, pe_color = (None, None)
    if pe_ttm is not None:
        pe_zone, pe_color = classify_zone(pe_ttm, PE_ZONES)

    multiplier = compute_dca_multiplier(cape)

    # Risk level
    if cape <= 17:
        risk = "低 — 估值处于历史低位"
    elif cape <= 22:
        risk = "中低 — 估值在合理范围"
    elif cape <= 27:
        risk = "中高 — 估值偏高需谨慎"
    else:
        risk = "高 — 估值处于历史高位"

    # Recommendation summary
    rec = (
        f"建议定投倍数: {multiplier}×"
        if multiplier >= 1.0
        else f"建议定投倍数: {multiplier}× (减少投入)"
    )

    details = generate_dca_advice(cape, multiplier)

    return ValuationResult(
        cape=round(cape, 2),
        cape_percentile=cape_pct,
        pe_ttm=round(pe_ttm, 2) if pe_ttm else None,
        cape_zone=cape_zone,
        cape_zone_color=cape_color,
        pe_zone=pe_zone,
        pe_zone_color=pe_color,
        dca_multiplier=multiplier,
        recommendation=rec,
        risk_level=risk,
        advice_details=details,
    )


# ── Return forecast ───────────────────────────────────────────────────────────

def expected_return_estimate(cape: float, horizon_years: int = 10) -> dict:
    """
    Rough expected-return estimate based on CAPE.
    Uses the inverse relationship: 1/CAPE ≈ real return over 10yr horizon.
    Research: Campbell & Shiller (1998, 2001), many subsequent papers.
    """
    if cape <= 0:
        return {"real_cagr_pct": None, "nominal_cagr_pct": None}

    real_return = (1.0 / cape) * 100  # annualized real return estimate
    nominal_return = real_return + 2.5  # rough inflation assumption

    return {
        "real_cagr_pct": round(real_return, 2),
        "nominal_cagr_pct": round(nominal_return, 2),
        "horizon_years": horizon_years,
        "note": "基于CAPE的粗略估算，实际回报会受到多重因素影响，仅供参考",
    }
