"""flarewatch — gas-flaring and methane monitoring from satellite fire detections."""
from .detections import classify_detections, cluster_sites, site_catalog
from .emissions import EmissionFactors, emissions_from_volume, estimate_emissions
from .trends import theil_sen_trend, routine_flaring_flags
from .synthetic import make_detections

__all__ = ["classify_detections", "cluster_sites", "site_catalog", "EmissionFactors",
           "estimate_emissions", "emissions_from_volume", "theil_sen_trend", "routine_flaring_flags", "make_detections"]
__version__ = "0.1.0"
