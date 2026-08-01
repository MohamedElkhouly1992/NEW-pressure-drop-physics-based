# References supporting the corrected equations

## Filter testing and rated-flow resistance

1. ANSI/ASHRAE Standard 52.2, *Method of Testing General Ventilation Air-Cleaning Devices for Removal Efficiency by Particle Size*.  
   Use this standard to justify measuring/reporting initial and loaded filter resistance at specified airflow rates and using a defined test/rated airflow for maintenance comparisons.

## Flow dependence of filters and coils; total fan pressure

2. U.S. Department of Energy, EnergyPlus Engineering Reference, **Air System Fans**.  
   The component fan model states that fan electric power depends on airflow, fan pressure rise and efficiency. It also notes that duct-like pressure losses commonly scale approximately with flow squared, whereas filters and coils can follow a flow exponent approaching one. This supports the mixed linear–quadratic reduced-order form.

3. U.S. Department of Energy, EnergyPlus Input Output Reference, **Group – Fans**.  
   Supports the total-efficiency relation in which power delivered to the air is airflow multiplied by pressure rise and electrical input is obtained by division by total fan efficiency.

## Porous-media basis

4. Darcy, H. (1856). *Les fontaines publiques de la ville de Dijon*. Dalmont, Paris.  
   Classical viscous porous-medium pressure relation.

5. Forchheimer, P. (1901). “Wasserbewegung durch Boden.” *Zeitschrift des Vereines Deutscher Ingenieure*, 45, 1782–1788.  
   Classical inertial correction to Darcy flow, supporting the quadratic contribution.

## Filter dust loading

6. Huang, C., Jung, N., and Boor, B. E. (2025). “A novel methodology for rapid aging of HVAC filters using a synthetic submicron aerosol: Effects of HVAC system operational and environmental conditions on filter loading.” *Building and Environment*, 286, 113564. https://doi.org/10.1016/j.buildenv.2025.113564  
   Supports treating filter loading as a time-evolving physical state affected by operating and environmental conditions.

## Heat-exchanger fouling

7. Kern, D. Q., and Seaton, R. E. (1959). “A Theoretical Analysis of Thermal Surface Fouling.” *British Chemical Engineering*, 4(5), 258–262.  
   Original basis for asymptotic fouling resistance.

## Citation note for the manuscript

The exact mixed equation

`[ΔPclean + Kσ σ][γφ + (1−γ)φ²]`

is a reduced-order synthesis rather than a verbatim equation from one source. Cite ASHRAE 52.2 for rated-flow filter resistance, EnergyPlus for linear/quadratic component-flow behavior and fan power, Darcy/Forchheimer for porous resistance, and the filter-loading study for the evolving dust state. State that γ and Kσ are calibrated model coefficients.
