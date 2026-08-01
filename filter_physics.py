from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Literal
import math

Strategy = Literal["S0", "S1", "S2", "S3"]


@dataclass
class FilterPhysicsConfig:
    """Physics-informed AHU filter and fan-pressure configuration.

    Dust loading sigma is expressed in g/m2.
    K_DUST is expressed in Pa m2/g at reference airflow.
    """
    DP_FILTER_CLEAN_REF_PA: float = 150.0
    DP_FILTER_WARN_REF_PA: float = 320.0
    DP_FILTER_CRITICAL_REF_PA: float = 420.0
    K_DUST_PA_M2_PER_G: float = 6.0
    DUST_RATE_REF_G_M2_DAY: float = 1.2

    # Darcy–Forchheimer mixing:
    # flow_factor = gamma*phi + (1-gamma)*phi^2
    DARCY_FRACTION_GAMMA: float = 0.70

    # Reference supply airflow and non-filter system pressure.
    AIRFLOW_REF_M3_S: float = 20.0
    DP_OTHER_REF_PA: float = 650.0
    FAN_TOTAL_EFFICIENCY: float = 0.70

    # Heat-exchanger fouling.
    RF_STAR_M2K_W: float = 2.0e-4
    B_FOUL_PER_DAY: float = 0.015
    RF_WARN_M2K_W: float = 1.2e-4
    RF_CRITICAL_M2K_W: float = 1.6e-4

    # Health-index weights.
    W_FILTER: float = 0.50
    W_HX: float = 0.50

    # Service restoration efficiencies.
    FILTER_SERVICE_RECOVERY: float = 1.00
    HX_SERVICE_RECOVERY: float = 1.00

    # Maintenance scheduling.
    FILTER_INTERVAL_DAYS: int = 120
    HX_INTERVAL_DAYS: int = 240
    MIN_FILTER_SERVICE_INTERVAL_DAYS: int = 14
    MIN_HX_SERVICE_INTERVAL_DAYS: int = 30
    DEG_TRIGGER: float = 0.55

    def validate(self) -> None:
        if not 0.0 <= self.DARCY_FRACTION_GAMMA <= 1.0:
            raise ValueError("DARCY_FRACTION_GAMMA must be within [0, 1].")
        if self.DP_FILTER_WARN_REF_PA <= self.DP_FILTER_CLEAN_REF_PA:
            raise ValueError("Filter warning pressure must exceed clean pressure.")
        if self.DP_FILTER_CRITICAL_REF_PA <= self.DP_FILTER_WARN_REF_PA:
            raise ValueError("Filter critical pressure must exceed warning pressure.")
        if self.AIRFLOW_REF_M3_S <= 0.0:
            raise ValueError("AIRFLOW_REF_M3_S must be positive.")
        if not 0.0 < self.FAN_TOTAL_EFFICIENCY <= 1.0:
            raise ValueError("FAN_TOTAL_EFFICIENCY must be within (0, 1].")
        if abs((self.W_FILTER + self.W_HX) - 1.0) > 1e-9:
            raise ValueError("W_FILTER + W_HX must equal 1.")


@dataclass
class DegradationState:
    dust_loading_g_m2: float = 0.0
    fouling_resistance_m2k_w: float = 0.0
    days_since_filter_service: float = 0.0
    days_since_hx_service: float = 0.0
    filter_events: int = 0
    hx_events: int = 0


@dataclass
class StepResult:
    airflow_ratio: float
    airflow_m3_s: float
    dust_loading_g_m2: float
    filter_flow_factor: float
    dp_filter_pa: float
    dp_filter_equiv_ref_pa: float
    dp_other_pa: float
    dp_total_pa: float
    fan_power_kw: float
    fouling_resistance_m2k_w: float
    z_filter: float
    z_hx: float
    degradation_index: float
    filter_service: bool
    hx_service: bool


SEVERITY_MULTIPLIERS: Dict[str, float] = {
    "Mild": 0.80,
    "Moderate": 1.00,
    "Severe": 1.20,
    "High": 1.50,
}


def clip01(value: float) -> float:
    return min(1.0, max(0.0, float(value)))


def filter_flow_factor(phi: float, gamma: float) -> float:
    """Mixed Darcy–Forchheimer normalized flow factor."""
    phi = max(float(phi), 1e-6)
    return gamma * phi + (1.0 - gamma) * phi * phi


def update_dust_loading(
    sigma_g_m2: float,
    airflow_ratio: float,
    severity_multiplier: float,
    dust_rate_ref_g_m2_day: float,
    dt_days: float,
) -> float:
    """Effective calibrated dust-loading balance for the daily ROM."""
    if dt_days < 0:
        raise ValueError("dt_days cannot be negative.")
    increment = (
        max(severity_multiplier, 0.0)
        * max(dust_rate_ref_g_m2_day, 0.0)
        * max(airflow_ratio, 0.0)
        * dt_days
    )
    return max(0.0, sigma_g_m2 + increment)


def update_fouling_resistance(
    rf_m2k_w: float,
    rf_star_m2k_w: float,
    b_foul_per_day: float,
    severity_multiplier: float,
    dt_days: float,
) -> float:
    """Discrete Kern–Seaton asymptotic fouling update."""
    rf_star = max(rf_star_m2k_w, 1e-15)
    rf = min(max(rf_m2k_w, 0.0), rf_star)
    rate = max(b_foul_per_day, 0.0) * max(severity_multiplier, 0.0)
    return rf_star - (rf_star - rf) * math.exp(-rate * max(dt_days, 0.0))


def calculate_filter_pressure(
    sigma_g_m2: float,
    airflow_ratio: float,
    cfg: FilterPhysicsConfig,
) -> tuple[float, float, float]:
    """Return actual filter pressure, rated-flow equivalent pressure and flow factor."""
    ff = filter_flow_factor(airflow_ratio, cfg.DARCY_FRACTION_GAMMA)
    dp_ref_loaded = (
        cfg.DP_FILTER_CLEAN_REF_PA
        + cfg.K_DUST_PA_M2_PER_G * max(sigma_g_m2, 0.0)
    )
    dp_actual = dp_ref_loaded * ff
    dp_equiv_ref = dp_actual / max(ff, 1e-12)
    return dp_actual, dp_equiv_ref, ff


def calculate_fan_power(
    airflow_ratio: float,
    dp_filter_pa: float,
    cfg: FilterPhysicsConfig,
) -> tuple[float, float, float, float]:
    """Calculate other system pressure, total pressure, airflow and fan electric power."""
    phi = max(airflow_ratio, 0.0)
    airflow_m3_s = cfg.AIRFLOW_REF_M3_S * phi
    dp_other = cfg.DP_OTHER_REF_PA * phi * phi
    dp_total = max(dp_filter_pa, 0.0) + dp_other
    fan_power_kw = (
        airflow_m3_s * dp_total / cfg.FAN_TOTAL_EFFICIENCY / 1000.0
        if cfg.FAN_TOTAL_EFFICIENCY > 0.0 else math.inf
    )
    return airflow_m3_s, dp_other, dp_total, fan_power_kw


def normalized_health(
    dp_filter_equiv_ref_pa: float,
    rf_m2k_w: float,
    cfg: FilterPhysicsConfig,
) -> tuple[float, float, float]:
    """Clean-state-zero component health normalization."""
    z_filter = clip01(
        (dp_filter_equiv_ref_pa - cfg.DP_FILTER_CLEAN_REF_PA)
        / (cfg.DP_FILTER_CRITICAL_REF_PA - cfg.DP_FILTER_CLEAN_REF_PA)
    )
    z_hx = clip01(rf_m2k_w / cfg.RF_CRITICAL_M2K_W)
    delta = clip01(cfg.W_FILTER * z_filter + cfg.W_HX * z_hx)
    return z_filter, z_hx, delta


def maintenance_decision(
    strategy: Strategy,
    state: DegradationState,
    dp_filter_equiv_ref_pa: float,
    degradation_index: float,
    cfg: FilterPhysicsConfig,
) -> tuple[bool, bool]:
    """Corrected mapping:
    S0 reactive/critical; S1 scheduled; S2 condition-based; S3 condition-based + optimized control.
    """
    can_filter = state.days_since_filter_service >= cfg.MIN_FILTER_SERVICE_INTERVAL_DAYS
    can_hx = state.days_since_hx_service >= cfg.MIN_HX_SERVICE_INTERVAL_DAYS

    if strategy == "S0":
        filter_service = can_filter and dp_filter_equiv_ref_pa >= cfg.DP_FILTER_CRITICAL_REF_PA
        hx_service = can_hx and state.fouling_resistance_m2k_w >= cfg.RF_CRITICAL_M2K_W
    elif strategy == "S1":
        filter_service = can_filter and state.days_since_filter_service >= cfg.FILTER_INTERVAL_DAYS
        hx_service = can_hx and state.days_since_hx_service >= cfg.HX_INTERVAL_DAYS
    elif strategy in ("S2", "S3"):
        filter_service = can_filter and (
            dp_filter_equiv_ref_pa >= cfg.DP_FILTER_WARN_REF_PA
            or degradation_index >= cfg.DEG_TRIGGER
        )
        hx_service = can_hx and (
            state.fouling_resistance_m2k_w >= cfg.RF_WARN_M2K_W
            or degradation_index >= cfg.DEG_TRIGGER
        )
    else:
        raise ValueError(f"Unknown strategy: {strategy}")
    return filter_service, hx_service


def advance_degradation_step(
    state: DegradationState,
    strategy: Strategy,
    severity: str,
    airflow_ratio: float,
    dt_days: float,
    cfg: FilterPhysicsConfig,
) -> StepResult:
    cfg.validate()
    if severity not in SEVERITY_MULTIPLIERS:
        raise ValueError(f"Unknown severity: {severity}")

    severity_multiplier = SEVERITY_MULTIPLIERS[severity]
    phi = min(max(float(airflow_ratio), 0.05), 1.50)

    state.dust_loading_g_m2 = update_dust_loading(
        state.dust_loading_g_m2, phi, severity_multiplier,
        cfg.DUST_RATE_REF_G_M2_DAY, dt_days
    )
    state.fouling_resistance_m2k_w = update_fouling_resistance(
        state.fouling_resistance_m2k_w, cfg.RF_STAR_M2K_W,
        cfg.B_FOUL_PER_DAY, severity_multiplier, dt_days
    )
    state.days_since_filter_service += dt_days
    state.days_since_hx_service += dt_days

    dp_filter, dp_equiv, ff = calculate_filter_pressure(
        state.dust_loading_g_m2, phi, cfg
    )
    z_filter, z_hx, delta = normalized_health(
        dp_equiv, state.fouling_resistance_m2k_w, cfg
    )

    filter_service, hx_service = maintenance_decision(
        strategy, state, dp_equiv, delta, cfg
    )

    if filter_service:
        state.dust_loading_g_m2 *= (1.0 - cfg.FILTER_SERVICE_RECOVERY)
        state.days_since_filter_service = 0.0
        state.filter_events += 1

    if hx_service:
        state.fouling_resistance_m2k_w *= (1.0 - cfg.HX_SERVICE_RECOVERY)
        state.days_since_hx_service = 0.0
        state.hx_events += 1

    # Recalculate after maintenance so outputs reflect the post-service physical state.
    dp_filter, dp_equiv, ff = calculate_filter_pressure(
        state.dust_loading_g_m2, phi, cfg
    )
    z_filter, z_hx, delta = normalized_health(
        dp_equiv, state.fouling_resistance_m2k_w, cfg
    )
    airflow_m3_s, dp_other, dp_total, fan_power_kw = calculate_fan_power(
        phi, dp_filter, cfg
    )

    return StepResult(
        airflow_ratio=phi,
        airflow_m3_s=airflow_m3_s,
        dust_loading_g_m2=state.dust_loading_g_m2,
        filter_flow_factor=ff,
        dp_filter_pa=dp_filter,
        dp_filter_equiv_ref_pa=dp_equiv,
        dp_other_pa=dp_other,
        dp_total_pa=dp_total,
        fan_power_kw=fan_power_kw,
        fouling_resistance_m2k_w=state.fouling_resistance_m2k_w,
        z_filter=z_filter,
        z_hx=z_hx,
        degradation_index=delta,
        filter_service=filter_service,
        hx_service=hx_service,
    )
