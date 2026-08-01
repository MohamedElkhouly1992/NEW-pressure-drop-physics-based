# Corrected HVAC Filter–Fan Physics Bundle

This package is a clean, executable implementation of the revised filter equation for the uploaded HVAC ROM project.

## Main correction

The previous project used a dust-only pressure relation:

`ΔP = ΔPclean + Kclog σ`

The corrected formulation separates:

1. Slow dust accumulation.
2. Immediate airflow dependence.
3. Filter pressure from the remainder of the AHU/duct pressure.
4. Actual pressure from rated-flow-equivalent pressure used by maintenance logic.

Implemented equation:

`ΔPf = [ΔPf,0,ref + Kσ σ] [γ φ + (1−γ) φ²]`

where `φ = Vdot / Vdot_ref`.

The total fan pressure and power are:

`ΔPtot = ΔPf + ΔPother,ref φ²`

`Pfan = Vdot ΔPtot / ηfan,total`

## Other corrections

- Clean filter condition now gives `δ = 0`.
- Severity changes deterioration rate only; it does not also multiply `K_DUST`.
- S0 = reactive/critical maintenance.
- S1 = scheduled preventive maintenance.
- S2 = condition-based maintenance.
- S3 = condition-based maintenance plus optimized control.
- Maintenance thresholds use rated-flow-equivalent filter pressure.
- Minimum service intervals prevent repeated maintenance at adjacent time steps.
- Partial post-service recovery is supported.
- Heat-exchanger fouling is updated using a discrete Kern–Seaton equation.

## Run locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Files

- `filter_physics.py`: corrected physics and maintenance module.
- `streamlit_app.py`: executable demonstration and calibration interface.
- `test_filter_physics.py`: unit/integration checks.
- `REFERENCES.md`: equation basis and recommended citations.

## Integration into the full project

The complete original engine was available in this conversation as a referenced uploaded file, but not as a local editable byte stream. Therefore this bundle does not claim to be a byte-for-byte patched copy of every existing UI and reporting function. It is a tested, drop-in physics module for replacing the existing filter/degradation block in `hvac_v3_engine.py`.

Add the new configuration fields, call `advance_degradation_step(...)` inside the scenario loop, and map returned values to the existing export columns.
