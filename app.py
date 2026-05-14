"""
S&P 500 估值监控仪表盘
======================
数据源: 东方财富 (实时价格) + DataHub.io / 罗伯特·席勒 (CAPE历史) + PE智能估算
策略参考: J.L.柯林斯《简单致富》 + 银行螺丝钉《指数基金投资指南》
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

# Make imports work when run directly
sys.path.insert(0, str(Path(__file__).resolve().parent))

from data import (
    fetch_shiller_cape,
    fetch_sp500_price_and_pe,
    get_cape_percentile_table,
    get_latest_cape,
)
from analysis import (
    analyze_cape_trend,
    assess_valuation,
    expected_return_estimate,
)

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="S&P 500 估值仪表盘",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("📈 S&P 500 估值监控 & 定投建议")
st.caption(
    "数据源: Yahoo Finance + 罗伯特·席勒 (Robert Shiller) 官网  |  "
    "策略参考: J.L.柯林斯 + 银行螺丝钉"
)

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ 设置")

    if st.button("🔄 刷新数据", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.divider()

    st.markdown("### 📊 显示选项")
    show_cape_chart = st.checkbox("席勒 CAPE 历史图表", value=True)
    show_zone_table = st.checkbox("估值区间参照表", value=True)
    show_return_est = st.checkbox("预期回报估算", value=True)

    st.divider()

    st.markdown("### 📖 策略说明")
    st.markdown(
        """
        **定投倍数** 参考银行螺丝钉的"定期不定额"策略：
        - CAPE ≤ 13 → **2.0×** 大力买入
        - CAPE 13-17 → **1.5×** 加量买入
        - CAPE 17-22 → **1.0×** 正常定投
        - CAPE 22-27 → **0.7×** 减少买入
        - CAPE 27-32 → **0.3×** 极小仓位
        - CAPE > 32 → **0.1×** 暂停定投

        核心理念来自柯林斯：**Stay the course** — 已持有仓位不要恐慌卖出。
        """
    )

    st.divider()
    st.caption("数据缓存: Shiller数据7天，实时价格1小时")

# ── Data loading ──────────────────────────────────────────────────────────────

@st.cache_data(ttl=3600)
def load_price_data():
    return fetch_sp500_price_and_pe()


@st.cache_data(ttl=86400 * 7)
def load_cape_data():
    return fetch_shiller_cape()


@st.cache_data(ttl=86400)
def load_cape_summary():
    return get_latest_cape()


try:
    with st.spinner("正在获取数据..."):
        price_data = load_price_data()
        cape_df = load_cape_data()
        cape_data = load_cape_summary()
except Exception as e:
    st.error(f"数据获取失败: {e}")
    st.info(
        "可能的原因：网络连接问题、yfinance API 限流、或席勒官网暂时不可用。"
        "请稍后重试。"
    )
    st.stop()

# ── Top metrics row ──────────────────────────────────────────────────────────

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric(
        "S&P 500 指数",
        f"{price_data['price']:,.0f}",
        delta=None,
    )

with col2:
    pe_ttm = price_data.get("pe_ttm")
    pe_low = price_data.get("pe_range_low")
    pe_high = price_data.get("pe_range_high")
    if pe_ttm:
        pe_display = f"{pe_ttm:.1f}"
        delta_str = f"估算区间: {pe_low:.1f}~{pe_high:.1f}" if pe_low and pe_high else None
    else:
        pe_display = "N/A"
        delta_str = None
    st.metric("当前 PE TTM (估算)", pe_display, delta=delta_str)

with col3:
    st.metric(
        "席勒 CAPE (10年周期调整PE)",
        f"{cape_data['cape']:.1f}",
        delta=f"均值: {cape_data['mean']:.1f}",
    )

with col4:
    pct = cape_data["percentile"]
    if pct is not None:
        color = "inverse" if pct > 50 else "normal"
        st.metric(
            "CAPE 历史分位",
            f"{pct:.1f}%",
            delta=f"{pct - 50:.1f}% vs 50%",
            delta_color=color,
        )
    else:
        st.metric("CAPE 历史分位", "N/A")

with col5:
    div_yield = price_data.get("dividend_yield")
    st.metric(
        "股息率",
        f"{div_yield:.2f}%" if div_yield else "N/A",
    )

# ── Valuation assessment ─────────────────────────────────────────────────────

st.divider()
st.subheader("🎯 综合估值评估")

valuation = assess_valuation(cape_data, price_data, cape_df)
trend = analyze_cape_trend(cape_df)
return_est = expected_return_estimate(cape_data["cape"]) if show_return_est else {}

# Valuation zone cards
zone_col1, zone_col2, zone_col3 = st.columns(3)

with zone_col1:
    cape_color = valuation.cape_zone_color
    st.markdown(
        f"""
        <div style="background:{cape_color}22; border-left:4px solid {cape_color};
                    padding:16px; border-radius:8px;">
            <h4 style="margin:0; color:{cape_color};">CAPE 估值区间</h4>
            <p style="font-size:24px; margin:8px 0; font-weight:bold;">{valuation.cape_zone}</p>
            <p style="margin:0; color:#666;">CAPE = {valuation.cape} | 分位: {valuation.cape_percentile}%</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with zone_col2:
    pe_color = valuation.pe_zone_color or "#808080"
    pe_zone = valuation.pe_zone or "N/A"
    pe_val = f"{valuation.pe_ttm:.1f}" if valuation.pe_ttm else "N/A"
    st.markdown(
        f"""
        <div style="background:{pe_color}22; border-left:4px solid {pe_color};
                    padding:16px; border-radius:8px;">
            <h4 style="margin:0; color:{pe_color};">PE (TTM) 估值区间</h4>
            <p style="font-size:24px; margin:8px 0; font-weight:bold;">{pe_zone}</p>
            <p style="margin:0; color:#666;">PE = {pe_val}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with zone_col3:
    multiplier = valuation.dca_multiplier
    if multiplier >= 1.5:
        m_color = "#006400"
        m_emoji = "🟢"
    elif multiplier >= 1.0:
        m_color = "#228B22"
        m_emoji = "🟡"
    elif multiplier >= 0.5:
        m_color = "#FF8C00"
        m_emoji = "🟠"
    else:
        m_color = "#DC143C"
        m_emoji = "🔴"

    st.markdown(
        f"""
        <div style="background:{m_color}22; border-left:4px solid {m_color};
                    padding:16px; border-radius:8px;">
            <h4 style="margin:0; color:{m_color};">{m_emoji} 定投建议</h4>
            <p style="font-size:24px; margin:8px 0; font-weight:bold;">{multiplier}× 定投倍数</p>
            <p style="margin:0; color:#666;">风险等级: {valuation.risk_level}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ── Detailed advice ──────────────────────────────────────────────────────────

st.divider()
st.subheader("💡 详细定投建议")

advice_cols = st.columns(2)
with advice_cols[0]:
    st.markdown("#### 📋 行动清单")
    for i, detail in enumerate(valuation.advice_details, 1):
        st.markdown(f"{i}. {detail}")

with advice_cols[1]:
    if trend:
        st.markdown("#### 📐 CAPE 趋势指标")
        trend_df = pd.DataFrame(
            {
                "指标": [
                    "1年CAPE均线",
                    "5年CAPE均线",
                    "10年CAPE均线",
                    "1年趋势",
                    "5年趋势",
                    "偏离均值 (%)",
                    "6个月动量 (%)",
                    "1年波动率",
                ],
                "数值": [
                    trend["cape_ma12"],
                    trend["cape_ma60"],
                    trend.get("cape_ma120", "N/A"),
                    trend["trend_1y"],
                    trend["trend_5y"],
                    trend["deviation_from_mean_pct"],
                    trend["momentum_6m_pct"],
                    trend["volatility_1y"],
                ],
            }
        )
        st.dataframe(trend_df, hide_index=True, use_container_width=True)

    if return_est:
        st.markdown("#### 📈 预期回报估算 (10年期)")
        st.metric(
            "估算实际年化回报",
            f"{return_est['real_cagr_pct']}%",
            delta=f"名义: {return_est['nominal_cagr_pct']}%",
        )
        st.caption(return_est.get("note", ""))

# ── Charts ────────────────────────────────────────────────────────────────────

st.divider()

if show_cape_chart:
    st.subheader("📊 席勒 CAPE 历史走势 (1881年至今)")

    chart_col1, chart_col2 = st.columns([3, 1])

    with chart_col1:
        # Main CAPE chart
        fig = go.Figure()

        # CAPE line
        fig.add_trace(
            go.Scatter(
                x=cape_df["date"],
                y=cape_df["cape"],
                mode="lines",
                name="CAPE (席勒PE)",
                line=dict(color="#1f77b4", width=1.5),
                hovertemplate="日期: %{x}<br>CAPE: %{y:.1f}<extra></extra>",
            )
        )

        # Long-term mean
        cape_mean = cape_df["cape"].mean()
        fig.add_hline(
            y=cape_mean,
            line_dash="dash",
            line_color="gray",
            annotation_text=f"历史均值: {cape_mean:.1f}",
            annotation_position="top right",
        )

        # Zone shading
        fig.add_hrect(y0=0, y1=13, fillcolor="green", opacity=0.08, name="极度低估")
        fig.add_hrect(y0=27, y1=32, fillcolor="orange", opacity=0.08, name="高估")
        fig.add_hrect(y0=32, y1=200, fillcolor="red", opacity=0.08, name="极度高估")

        # Current value marker
        latest_cape = cape_df["cape"].iloc[-1]
        latest_date = cape_df["date"].iloc[-1]
        fig.add_trace(
            go.Scatter(
                x=[latest_date],
                y=[latest_cape],
                mode="markers+text",
                name="当前 CAPE",
                marker=dict(color="red", size=12, symbol="star"),
                text=[f"  {latest_cape:.1f}"],
                textposition="middle right",
                textfont=dict(color="red", size=14, family="Arial Black"),
                showlegend=True,
            )
        )

        fig.update_layout(
            xaxis_title="日期",
            yaxis_title="CAPE Ratio",
            hovermode="x unified",
            height=500,
            template="plotly_white",
            legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01),
        )

        st.plotly_chart(fig, use_container_width=True)

    with chart_col2:
        st.markdown("#### 估值区间图例")
        st.markdown(
            """
            <div style="font-size:14px;">
            <span style="color:#006400;">⬛ 极度低估</span> CAPE &lt; 13<br>
            <span style="color:#228B22;">⬛ 低估</span> 13-17<br>
            <span style="color:#32CD32;">⬛ 合理偏低</span> 17-22<br>
            <span style="color:#FFD700;">⬛ 合理偏高</span> 22-27<br>
            <span style="color:#FF8C00;">⬛ 高估</span> 27-32<br>
            <span style="color:#DC143C;">⬛ 极度高估</span> CAPE &gt; 32
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("#### 历史统计")
        stats_df = pd.DataFrame(
            {
                "统计量": ["均值", "中位数", "最低", "最高", "标准差", "当前"],
                "CAPE": [
                    f"{cape_df['cape'].mean():.1f}",
                    f"{cape_df['cape'].median():.1f}",
                    f"{cape_df['cape'].min():.1f}",
                    f"{cape_df['cape'].max():.1f}",
                    f"{cape_df['cape'].std():.1f}",
                    f"{latest_cape:.1f}",
                ],
            }
        )
        st.dataframe(stats_df, hide_index=True, use_container_width=True)

# ── Recent CAPE zoom ─────────────────────────────────────────────────────────

st.subheader("🔍 近20年 CAPE 走势")

cape_20y = cape_df[cape_df["date"] >= pd.Timestamp.now() - pd.DateOffset(years=20)]

fig2 = go.Figure()

# Add zone bands
zone_colors = [
    (0, 13, "rgba(0,100,0,0.1)", "极度低估"),
    (13, 17, "rgba(34,139,34,0.1)", "低估"),
    (17, 22, "rgba(50,205,50,0.08)", "合理偏低"),
    (22, 27, "rgba(255,215,0,0.08)", "合理偏高"),
    (27, 32, "rgba(255,140,0,0.1)", "高估"),
    (32, 100, "rgba(220,20,60,0.1)", "极度高估"),
]
for lo, hi, color, name in zone_colors:
    fig2.add_hrect(y0=lo, y1=hi, fillcolor=color, layer="below", name=name)

fig2.add_trace(
    go.Scatter(
        x=cape_20y["date"],
        y=cape_20y["cape"],
        mode="lines",
        name="CAPE",
        line=dict(color="#1f77b4", width=2),
        hovertemplate="日期: %{x}<br>CAPE: %{y:.1f}<extra></extra>",
    )
)

fig2.add_hline(y=cape_mean, line_dash="dash", line_color="gray", annotation_text="历史均值")

fig2.update_layout(
    xaxis_title="日期",
    yaxis_title="CAPE",
    height=400,
    template="plotly_white",
    hovermode="x unified",
)

st.plotly_chart(fig2, use_container_width=True)

# ── PE Percentile distribution ────────────────────────────────────────────────

st.subheader("📊 CAPE 历史分布")

dist_col1, dist_col2 = st.columns(2)

with dist_col1:
    # Histogram of CAPE values
    fig_hist = px.histogram(
        cape_df["cape"].dropna(),
        nbins=80,
        title="CAPE 历史分布直方图 (1881年至今)",
        labels={"value": "CAPE", "count": "频次"},
        color_discrete_sequence=["#1f77b4"],
    )
    # Add current value line
    fig_hist.add_vline(
        x=latest_cape,
        line_dash="dash",
        line_color="red",
        annotation_text=f"当前: {latest_cape:.1f}",
        annotation_position="top",
    )
    fig_hist.update_layout(template="plotly_white", height=350)
    st.plotly_chart(fig_hist, use_container_width=True)

with dist_col2:
    # Box plot by decade
    cape_df_decade = cape_df.copy()
    cape_df_decade["decade"] = (cape_df_decade["date"].dt.year // 10) * 10
    cape_df_decade = cape_df_decade[cape_df_decade["decade"] >= 1900]

    fig_box = px.box(
        cape_df_decade,
        x="decade",
        y="cape",
        title="各年代 CAPE 分布 (箱线图)",
        labels={"decade": "年代", "cape": "CAPE"},
        color_discrete_sequence=["#1f77b4"],
    )
    fig_box.update_layout(template="plotly_white", height=350)
    st.plotly_chart(fig_box, use_container_width=True)

# ── Valuation zone reference table ────────────────────────────────────────────

if show_zone_table:
    st.divider()
    st.subheader("📋 CAPE 关键分位参照表")

    pct_table = get_cape_percentile_table(cape_df)
    st.dataframe(pct_table, hide_index=True, use_container_width=True)

# ── Footer ────────────────────────────────────────────────────────────────────

st.divider()
st.caption(
    f"数据更新时间: {price_data.get('timestamp', 'Unknown')}  |  "
    f"CAPE 数据日期: {cape_data.get('date', 'Unknown')}  |  "
    f"数据源: {' + '.join(price_data.get('sources', []))}  |  "
    "PE为CAPE估算值，仅供投资参考，不构成投资建议"
)
