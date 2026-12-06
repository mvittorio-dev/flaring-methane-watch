"""Flared volume, CO2 and methane-slip estimation.

All factors are explicit and overridable — publish the ones you use.
Defaults are order-of-magnitude literature values for screening, *not* for
regulatory reporting:

* ``bcm_per_mw_night``: volume per unit of nightly radiant heat. The default is an
  uncalibrated placeholder for the synthetic demo; checked against real World Bank volumes
  it may be low by up to an order of magnitude. Elvidge et al. (2016) calibrate a modified
  radiant heat against national annual flared volumes (regression through the origin), so
  the factor depends on the sensor product and on how radiant heat is aggregated.
  Calibrate it for your data with ``calibrate_bcm_per_mw_night`` before quoting volumes.
* Combustion efficiency 0.98 is the regulatory assumption; field studies in the
  Permian found ~0.91 effective destruction once unlit flares are included
  (Plant et al., 2022, *Science* 377).
* GWP: IPCC AR6 fossil methane, GWP100 = 29.8, GWP20 = 82.5.
"""
from dataclasses import dataclass

import pandas as pd


@dataclass
class EmissionFactors:
    bcm_per_mw_night: float = 2.0e-6     # billion m³ per MW·night: placeholder, calibrate before use
    ch4_mole_fraction: float = 0.80
    destruction_efficiency: float = 0.98
    kg_ch4_per_m3: float = 0.678         # ~15 °C, 1 atm
    t_co2_per_m3_burned: float = 0.0027  # ~2.7 kg CO2 per m³ associated gas burned
    gwp100: float = 29.8
    gwp20: float = 82.5


def _add_emissions(c: pd.DataFrame, m3, f: EmissionFactors) -> pd.DataFrame:
    burned = m3 * f.destruction_efficiency
    ch4_t = m3 * f.ch4_mole_fraction * (1 - f.destruction_efficiency) * f.kg_ch4_per_m3 / 1000
    c["volume_mm3"] = m3 / 1e6
    c["co2_kt"] = burned * f.t_co2_per_m3_burned / 1000
    c["ch4_slip_t"] = ch4_t
    c["co2e100_kt"] = c["co2_kt"] + ch4_t * f.gwp100 / 1000
    c["co2e20_kt"] = c["co2_kt"] + ch4_t * f.gwp20 / 1000
    return c


def estimate_emissions(catalog: pd.DataFrame, factors: EmissionFactors = EmissionFactors()):
    """Add volume (million m³), CO2 (kt), CH4 slip (t) and CO2e (kt, GWP100 & GWP20) per site."""
    m3 = catalog["total_rh_mw_nights"] * factors.bcm_per_mw_night * 1e9
    return _add_emissions(catalog.copy(), m3, factors)


def emissions_from_volume(df: pd.DataFrame, bcm_col: str = "bcm",
                          factors: EmissionFactors = EmissionFactors()):
    """Same outputs as :func:`estimate_emissions`, starting from a flared volume already
    estimated elsewhere (e.g. the World Bank / EOG annual site volumes, in billion m³).
    ``bcm_per_mw_night`` is not used."""
    return _add_emissions(df.copy(), df[bcm_col] * 1e9, factors)


def calibrate_bcm_per_mw_night(rh_mw_nights, reported_bcm) -> float:
    """Least-squares slope through the origin of reported volume on summed radiant heat.

    Pass one value per area-year (e.g. basins or countries with reported flaring volumes,
    such as the World Bank Global Gas Flaring data) and the matching summed MW·nights from
    the same detection product. Same form as the Elvidge et al. (2016) calibration.
    """
    import numpy as np
    x = np.asarray(rh_mw_nights, float)
    y = np.asarray(reported_bcm, float)
    if len(x) < 2 or not (x > 0).all():
        raise ValueError("need at least two positive radiant-heat sums")
    return float((x * y).sum() / (x * x).sum())
