# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather                                             ║
# ║  « one station or grid cell per source »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Online providers and weather files, listed                      ║
# ║  explicitly, independent of each other.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Weather for a site: online providers (DWD, Open-Meteo) and files through presets.

``ONLINE_PROVIDERS`` is the one list of online providers; the command line
(and later the wizard) is built from it. Providers never import each
other. Each converts to the shared names and units of ``WEATHER_UNITS``;
the shared checks in :mod:`fencelens.model.series_checks` run after every
provider.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from fencelens.weather.base import OnlineProvider
from fencelens.weather.dwd import DwdProvider
from fencelens.weather.open_meteo import OpenMeteoProvider

ProviderOptions = dict[str, str | None]


@dataclass(frozen=True)
class ProviderEntry:
    """One online provider as offered to the user.

    Attributes:
        title:   What it is, shown in the command help.
        sends:   What it sends, said before anything is planned or fetched.
        build:   Makes the provider from the values of ``options``.
        options: Extra command-line options (name without ``--`` → help text).
        plans_offline: True if ``plan`` needs no network, so a dry run can show
            exactly what would be sent.
    """

    title: str
    sends: str
    build: Callable[[ProviderOptions], OnlineProvider]
    options: dict[str, str] = field(default_factory=dict)
    plans_offline: bool = False


ONLINE_PROVIDERS: dict[str, ProviderEntry] = {
    "dwd": ProviderEntry(
        title="stations of the German Weather Service (DWD), 10 min",
        sends=(
            "opendata.dwd.de: station and file lists (nothing about the site); the nearest "
            "station is chosen on this computer, then its files are downloaded (sends the "
            "station id)"
        ),
        build=lambda options: DwdProvider(options.get("station")),
        options={"station": "DWD station id instead of the nearest one"},
    ),
    "open-meteo": ProviderEntry(
        title="ERA5 reanalysis through Open-Meteo, hourly",
        sends="archive-api.open-meteo.com: the site centre rounded to 0.1° and the dates",
        build=lambda _options: OpenMeteoProvider(),
        plans_offline=True,
    ),
}
