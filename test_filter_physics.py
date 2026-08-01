from filter_physics import *

cfg = FilterPhysicsConfig()
cfg.validate()

# Clean state must be zero degradation.
state = DegradationState()
dp, dpeq, ff = calculate_filter_pressure(0.0, 1.0, cfg)
zf, zh, delta = normalized_health(dpeq, 0.0, cfg)
assert abs(dp - cfg.DP_FILTER_CLEAN_REF_PA) < 1e-9
assert abs(delta) < 1e-12

# Lower airflow must reduce actual pressure but not rated-flow equivalent pressure.
dp1, eq1, _ = calculate_filter_pressure(10.0, 1.0, cfg)
dp2, eq2, _ = calculate_filter_pressure(10.0, 0.6, cfg)
assert dp2 < dp1
assert abs(eq2 - eq1) < 1e-9

# Fan power must be finite and positive.
q, dpo, dpt, p = calculate_fan_power(1.0, dp1, cfg)
assert q > 0 and dpt > 0 and p > 0

# Run all strategy-severity combinations.
for strategy in ["S0", "S1", "S2", "S3"]:
    for severity in SEVERITY_MULTIPLIERS:
        s = DegradationState()
        for _ in range(365):
            r = advance_degradation_step(s, strategy, severity, 1.0, 1.0, cfg)
        assert 0 <= r.degradation_index <= 1
print("All corrected filter-physics tests passed.")
