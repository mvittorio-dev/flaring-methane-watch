# Technical notes

How flares are detected and grouped, how radiant heat becomes volumes and emissions, which assumptions matter most, and what the outputs can and cannot support. Each section points to the code. Corrections are welcome as issues or pull requests.

To reproduce the numbers below: `pip install -e ".[dev]"`, then `python examples/demo.py` (synthetic nightly detections with known sites and trends) or `python examples/permian_gis_demo.py` (real 2019 World Bank flare volumes and NOAA anomaly polygons for the Permian Basin, plus clearly labelled synthetic years).

---

## 1. Detection and sites

*Code:* `classify_detections()`, `cluster_sites()` and `site_catalog()` in [`detections.py`](src/flarewatch/detections.py).

- **What VIIRS Nightfire measures.** At night, VIIRS records near- and short-wave infrared. A flare is far smaller than the 750 m pixel but very hot, and Nightfire fits a Planck curve to the multi-band signal to estimate the source temperature and radiant heat in MW (Elvidge et al., 2013).
- **Flares versus other fires.** Gas flares burn at about 1,600-2,000 K, vegetation fires at about 1,000-1,300 K. `classify_detections` keeps detections between 1,400 and 2,400 K. Some industrial sources (steel mills, refineries) fall in the same range and need site context.
- **Sites.** `cluster_sites` groups repeated detections with DBSCAN on great-circle distance (default `eps_km=0.75`, `min_samples=5`); label −1 marks transient detections. `site_catalog` reports location, first and last night seen, number of nights, persistence (nights seen ÷ nights in the record), mean temperature and total radiant heat.
- **Choosing the parameters.** A larger `eps_km` merges neighbouring pads into one site; a smaller one can split a site whose detections scatter by a pixel. A larger `min_samples` drops short-lived flaring as noise. On the synthetic data the 40 sites are well separated and are recovered for any `eps_km` between 0.375 and 1.5 km and `min_samples` between 3 and 10, so the synthetic demo does not stress this choice. In dense fields such as the Permian, check the result against pad locations.
- **What it cannot see:**
  - flares on cloudy nights;
  - flaring only in daytime (the overpass is around 01:30 local time);
  - unlit flares and venting (methane without heat);
  - neighbouring pads closer than about 750 m, which merge.

---

## 2. From radiant heat to emissions

*Code:* `EmissionFactors`, `emissions_from_volume()`, `estimate_emissions()` and `calibrate_bcm_per_mw_night()` in [`emissions.py`](src/flarewatch/emissions.py).

- **Volume.** Radiant heat summed over nights × a calibration factor (bcm per MW·night). Elvidge et al. (2016) fit this factor by regression through the origin against national reported volumes. **The default in `EmissionFactors` (2.0e-6) is a placeholder:** calibrate it with `calibrate_bcm_per_mw_night()` before quoting volumes.
- **CO₂** = volume burned × about 2.7 kg CO₂ per m³; the factor depends on gas composition.
- **Methane slip** = volume × methane fraction × (1 − destruction efficiency) × methane density.
- **CO₂-equivalent** uses the IPCC AR6 values for fossil methane: GWP100 = 29.8, GWP20 = 82.5.

### Destruction efficiency is the assumption that matters most

For 10 million m³ flared (`pd.DataFrame({"bcm": [0.01]})`):

| Destruction efficiency | CO₂ (kt) | Methane slip (t) | CO₂e, 100 yr (kt) | CO₂e, 20 yr (kt) |
|---|---|---|---|---|
| 98% (regulatory assumption) | 26.5 | 108.5 | 29.7 | 35.4 |
| 95% | 25.6 | 271.2 | 33.7 | 48.0 |
| 91% (Plant et al., 2022, Permian incl. unlit flares) | 24.6 | 488.2 | 39.1 | 64.8 |

From 98% to 91%, CO₂ barely changes, methane slip rises about 4.5 times, and 20-year CO₂-equivalent rises about 80%. Report both horizons: the 20-year figure shows the near-term warming effect that the 100-year figure dilutes.

### Calibration caveats

A factor fitted on national totals mixes many flare types, gas compositions and reporting practices. It is reasonable for basin or country totals and much weaker for a single site. Report the scatter around the fit, not just the factor.

---

## 3. Trends and routine flaring

*Code:* `theil_sen_trend()` and `routine_flaring_flags()` in [`trends.py`](src/flarewatch/trends.py); `monthly_stack()`, `persistence()`, `change()` and `site_trends()` in [`rasters.py`](src/flarewatch/rasters.py).

- **Theil-Sen and Mann-Kendall.** Monthly flaring series have outliers (single upset events) and gaps (cloudy months). Theil-Sen takes the median of all pairwise slopes, so a few extreme months do not drive the trend, and it gives a confidence interval. Kendall's tau tests for a monotonic trend without assuming normality.
- **Routine flaring flags.** `routine_flaring_flags(min_persistence=0.3, window="90D")` flags sites seen on at least 30% of nights in a 90-day window. This is an operational proxy for "routine" flaring under the World Bank's Zero Routine Flaring by 2030 initiative. It is a flag for follow-up, not a legal finding: safety and maintenance flaring are allowed.
- **Reading the rasters.** A zero cell in the monthly stack means *no detection*, not *no flaring*: the month may have been cloudy, or the flare unlit or small. For change maps between years, compare like with like (same months, similar numbers of clear nights) and set a minimum radiant heat below which a cell is not counted as a change.

---

## 4. Limits

- Radiant heat is not volume; the conversion is a calibrated approximation.
- Clouds, daytime-only flaring, unlit flares and venting are missed. Unlit flares and venting can sometimes be found as methane plumes; see [oil-gas-leak-watch](https://github.com/mvittorio-dev/oil-gas-leak-watch).
- Neighbouring pads closer than the pixel size merge into one site.
- Linking a site to an operator needs well and permit data and a human check.
- The 2023-24 detections in the demos are synthetic and labelled as such.

---

## References

See the [README](README.md#references): Elvidge et al. (2013, 2016) on VIIRS Nightfire and volume calibration, Plant et al. (2022) on destruction efficiency, IPCC AR6 for methane GWPs, the World Bank Global Gas Flaring Tracker for national volumes, and the ORNL DAAC survey for open annual site volumes.
