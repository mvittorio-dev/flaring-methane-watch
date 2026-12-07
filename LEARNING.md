# Learning with flaring-methane-watch

These are the questions and exercises I use when teaching with this repo. They are meant for students, but anyone learning satellite monitoring of gas flaring, or emissions accounting in general, is welcome to use them. Each question points to the code where the idea lives. The answer sketches are short and deliberately incomplete: try first, then open them. If you find a better answer or a mistake, please open an issue or a pull request.

**Before you start:** `pip install -e ".[dev]"`, then run `python examples/demo.py` (synthetic nightly detections with known sites and trends) and `python examples/permian_gis_demo.py` (real 2019 World Bank flare volumes and NOAA anomaly polygons for the Permian Basin, plus clearly labelled synthetic years).

**Levels:** ● foundations · ●● working with the code · ●●● open-ended

---

## 1. Detecting flares from space

### 1.1 ● How does VIIRS Nightfire see a flare, and how do you tell a flare from a wildfire?

*Look at:* `classify_detections()` in [`src/flarewatch/detections.py`](src/flarewatch/detections.py).

<details><summary>Answer sketch</summary>

- **What VIIRS sees.** At night, VIIRS measures in the near- and short-wave infrared bands. A flare is a sub-pixel source, far smaller than the 750 m pixel, but very hot. VIIRS Nightfire (Elvidge et al., 2013) fits a Planck curve to the multi-band signal and estimates the source's *temperature* and its *radiant heat* (MW).
- **Telling sources apart by temperature.** Gas flares burn at about 1,600-2,000 K, while vegetation fires burn at about 1,000-1,300 K. A temperature window separates most flares from biomass burning. Some industrial sources (steel mills, refineries) overlap and need site context.
- **What it cannot see:**
  - flares on cloudy nights;
  - daytime-only flaring (the overpass is around 01:30 local time);
  - unlit flares and venting (methane without heat);
  - neighbouring pads, which merge into one detection at 750 m.
</details>

### 1.2 ●● From detections to sites

*Look at:* `cluster_sites()` and `site_catalog()`.

DBSCAN with the haversine metric groups repeated detections into persistent sites.

1. On the synthetic detections, vary `eps_km` (0.375, 0.75, 1.5) and `min_samples` (3, 5, 10). Compare the number of sites with the true number (the `true_site` column).
2. Explain the trade-off: what merges, and what is lost as transient noise?
3. Why is persistence (the share of nights a site is seen) a useful policy indicator?

---

## 2. From radiant heat to emissions

### 2.1 ● How do you get from radiant heat to flared volume, CO₂ and methane, and which assumptions matter most?

*Look at:* [`emissions.py`](src/flarewatch/emissions.py), especially `EmissionFactors` and `calibrate_bcm_per_mw_night()`.

<details><summary>Answer sketch</summary>

- **Volume.** Radiant heat summed over nights is converted to gas volume with a calibration factor (bcm per MW·night). Elvidge et al. (2016) fit it by regression through the origin against *national* reported volumes. The repo's default is a placeholder: calibrate it before quoting volumes.
- **CO₂** comes from the volume burned × about 2.7 kg CO₂ per m³ of associated gas (it depends on gas composition).
- **Methane slip** = volume × methane fraction × (1 − destruction efficiency) × methane density.
- **CO₂-equivalent** uses the IPCC AR6 global warming potentials for fossil methane: 29.8 over 100 years and 82.5 over 20 years.
- **The assumption that matters most** is destruction efficiency. Regulators assume 98%. Field measurements in the Permian found about 91% once unlit flares are included (Plant et al., 2022).
</details>

### 2.2 ●● How much does destruction efficiency matter?

```python
import pandas as pd
from flarewatch.emissions import EmissionFactors, emissions_from_volume
df = pd.DataFrame({"bcm": [0.01]})          # 10 million m³ flared
for de in (0.98, 0.95, 0.91):
    r = emissions_from_volume(df, factors=EmissionFactors(destruction_efficiency=de)).iloc[0]
    print(de, round(r.co2_kt, 1), round(r.ch4_slip_t, 1), round(r.co2e100_kt, 1), round(r.co2e20_kt, 1))
```

From 98% to 91%, CO₂ barely changes, methane slip rises about 4.5×, and 20-year CO₂-equivalent rises about 80%. Explain why methane dominates the change on a 20-year horizon. Which horizon would you use for a policy brief, and why should you report both?

### 2.3 ●●● Calibrate the volume factor

`calibrate_bcm_per_mw_night()` fits reported volumes against summed radiant heat. Using the shipped 2019 World Bank volumes and synthetic radiant heat, or real VIIRS Nightfire data if you have access:

1. Fit the factor.
2. Compute the scatter around the fit.
3. Explain why a factor calibrated on *national* totals may not hold for an individual site.

---

## 3. Trends and policy

### 3.1 ● Why use Theil-Sen and Kendall's tau for flaring trends instead of ordinary least squares?

*Look at:* `theil_sen_trend()` and `routine_flaring_flags()` in [`trends.py`](src/flarewatch/trends.py).

<details><summary>Answer sketch</summary>

- **Robustness.** Monthly flaring series are noisy, with outliers (a single upset event) and missing data (cloudy months). Theil-Sen takes the median of all pairwise slopes, so a few extreme months do not drive the trend, and it gives a confidence interval.
- **Kendall's tau** (the Mann-Kendall test) tests for a monotonic trend without assuming normality.
- **Routine flaring.** The share of recent nights a site flares (`routine_flaring_flags`) is an operational proxy for "routine" flaring under the World Bank's Zero Routine Flaring by 2030. It is a *flag* for follow-up, not a legal finding: maintenance and safety flaring are allowed.
- **Watch out for cloud.** Persistence is lower in cloudy months, so compare like with like (season, region).
</details>

### 3.2 ●● Rasters for regulators

*Look at:* `monthly_stack()`, `persistence()` and `change()` in [`rasters.py`](src/flarewatch/rasters.py), and the Permian figures in the README.

Explain what a "zero" cell in the monthly stack means, and what it does *not* mean. Then design a change map between two years that would not mislead a regulator, considering cloud cover, how many nights were observed, and the minimum level of radiant heat to count.

---

## 4. Going further

- ●●● **Methane plumes.** Flares that are unlit or venting are invisible to VIIRS but can show up as methane plumes. See the sibling repo [oil-gas-leak-watch](https://github.com/mvittorio-dev/oil-gas-leak-watch). Design a check that combines the two.
- ●●● **Attribution.** Linking a site to an operator needs well and permit data plus a human check. List the sources for one US state and the main ways attribution can go wrong.
- ●●● **Communicating uncertainty.** Write a one-paragraph summary of a basin's flaring trend for a non-specialist, including the main caveats, without hiding the result behind them.

## Further reading

The references in the [README](README.md#references): Elvidge et al. (2013, 2016) on VIIRS Nightfire and volume calibration, Plant et al. (2022) on destruction efficiency, IPCC AR6 for methane GWPs, the World Bank Global Gas Flaring Tracker for national volumes, and the ORNL DAAC 2012-2019 survey for open annual site volumes.
