from __future__ import annotations

from dataclasses import asdict
import pandas as pd
import streamlit as st

from filter_physics import (
    FilterPhysicsConfig,
    DegradationState,
    SEVERITY_MULTIPLIERS,
    advance_degradation_step,
)

st.set_page_config(page_title="Corrected HVAC Filter Physics", layout="wide")
st.title("Corrected HVAC Filter–Fan Degradation Model")
st.caption(
    "Flow-dependent Darcy–Forchheimer filter resistance, rated-flow maintenance normalization, "
    "Kern–Seaton fouling, corrected S0–S3 mapping, and total fan-pressure calculation."
)

with st.sidebar:
    st.header("Simulation")
    days = st.number_input("Simulation days", 1, 3650, 365, 1)
    dt_days = st.selectbox("Time step (days)", [1.0, 0.5, 0.25], index=0)
    strategy = st.selectbox("Strategy", ["S0", "S1", "S2", "S3"], index=3)
    severity = st.selectbox("Severity", list(SEVERITY_MULTIPLIERS), index=1)
    airflow_ratio = st.slider("Airflow ratio φ", 0.50, 1.20, 1.00, 0.01)

st.subheader("Physics parameters")
c1, c2, c3, c4 = st.columns(4)
dp_clean = c1.number_input("Clean filter ΔP at rated flow (Pa)", 1.0, value=150.0)
dp_warn = c2.number_input("Warning ΔP at rated flow (Pa)", 1.0, value=320.0)
dp_crit = c3.number_input("Critical ΔP at rated flow (Pa)", 1.0, value=420.0)
gamma = c4.slider("Darcy fraction γ", 0.0, 1.0, 0.70, 0.01)

c1, c2, c3, c4 = st.columns(4)
k_dust = c1.number_input("Dust resistance coefficient (Pa·m²/g)", 0.0, value=6.0)
dust_rate = c2.number_input("Rated dust loading (g/m²/day)", 0.0, value=1.2)
q_ref = c3.number_input("Reference airflow (m³/s)", 0.01, value=20.0)
dp_other = c4.number_input("Other system ΔP at rated flow (Pa)", 0.0, value=650.0)

cfg = FilterPhysicsConfig(
    DP_FILTER_CLEAN_REF_PA=dp_clean,
    DP_FILTER_WARN_REF_PA=dp_warn,
    DP_FILTER_CRITICAL_REF_PA=dp_crit,
    K_DUST_PA_M2_PER_G=k_dust,
    DUST_RATE_REF_G_M2_DAY=dust_rate,
    DARCY_FRACTION_GAMMA=gamma,
    AIRFLOW_REF_M3_S=q_ref,
    DP_OTHER_REF_PA=dp_other,
)

if st.button("Run corrected model", type="primary"):
    state = DegradationState()
    rows = []
    n_steps = int(days / dt_days)
    for k in range(n_steps):
        result = advance_degradation_step(
            state=state,
            strategy=strategy,
            severity=severity,
            airflow_ratio=airflow_ratio,
            dt_days=dt_days,
            cfg=cfg,
        )
        rows.append({"day": (k + 1) * dt_days, **asdict(result)})

    df = pd.DataFrame(rows)
    st.session_state["corrected_results"] = df
    st.session_state["corrected_state"] = asdict(state)

if "corrected_results" in st.session_state:
    df = st.session_state["corrected_results"]
    state = st.session_state["corrected_state"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Final rated-flow filter ΔP", f"{df['dp_filter_equiv_ref_pa'].iloc[-1]:.1f} Pa")
    m2.metric("Final actual filter ΔP", f"{df['dp_filter_pa'].iloc[-1]:.1f} Pa")
    m3.metric("Final fan power", f"{df['fan_power_kw'].iloc[-1]:.2f} kW")
    m4.metric("Final degradation index", f"{df['degradation_index'].iloc[-1]:.3f}")

    st.line_chart(
        df.set_index("day")[[
            "dp_filter_pa", "dp_filter_equiv_ref_pa", "dp_total_pa"
        ]]
    )
    st.line_chart(
        df.set_index("day")[[
            "dust_loading_g_m2", "degradation_index"
        ]]
    )
    st.write(
        f"Filter services: **{state['filter_events']}**; "
        f"HX services: **{state['hx_events']}**"
    )
    st.dataframe(df.tail(50), use_container_width=True)
    st.download_button(
        "Download corrected time series CSV",
        df.to_csv(index=False).encode("utf-8"),
        "corrected_filter_physics_results.csv",
        "text/csv",
    )

st.subheader("Implemented equation")
st.latex(
    r"\Delta P_f(t)=\left[\Delta P_{f,0,\mathrm{ref}}+K_\sigma\sigma(t)\right]"
    r"\left[\gamma\phi(t)+(1-\gamma)\phi^2(t)\right]"
)
st.latex(
    r"\Delta P_{\mathrm{tot}}(t)=\Delta P_f(t)+"
    r"\Delta P_{\mathrm{other,ref}}\phi^2(t)"
)
st.latex(
    r"P_{\mathrm{fan}}(t)=\frac{\dot V(t)\Delta P_{\mathrm{tot}}(t)}{\eta_{\mathrm{fan,tot}}}"
)
