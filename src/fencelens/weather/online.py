# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.online                                      ║
# ║  « plan, refuse a repeat, fetch »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  One online fetch for one site, shared                           ║
# ║  by the command line and the wizard.                             ║
# ╚══════════════════════════════════════════════════════════════════╝
"""One online weather fetch for one site: build, plan, fetch.

Shared by the command line and the import wizard, so both refuse a
source the site already has before anything is downloaded, and both run
the same checks on the answer.
"""

from __future__ import annotations

from dataclasses import dataclass

from fencelens.model.project import ProjectFile
from fencelens.model.series import SeriesImport
from fencelens.model.series_checks import prepare_weather
from fencelens.net import FetchPlan
from fencelens.weather import ONLINE_PROVIDERS, ProviderOptions
from fencelens.weather.base import OnlineProvider, WeatherRequest


@dataclass(frozen=True)
class OnlineChoice:
    """An entry of ``ONLINE_PROVIDERS`` by name, with values for its options."""

    provider: str
    options: ProviderOptions


@dataclass(frozen=True)
class OnlineWeather:
    """A provider and the request for one site of an open project."""

    project: ProjectFile
    site: str
    provider: OnlineProvider
    request: WeatherRequest

    @classmethod
    def build(cls, project: ProjectFile, site: str, choice: OnlineChoice) -> OnlineWeather:
        """Make the provider for the site's centre and study period.

        Raises:
            ProjectFileError: If the site is unknown or has no positions.
        """
        entry = ONLINE_PROVIDERS[choice.provider]
        request = WeatherRequest(project.site_info(site), *project.site_period(site))
        return cls(project, site, entry.build(choice.options), request)

    def plan(self) -> FetchPlan:
        """Plan the fetch; refuse a source the site already has.

        Raises:
            FetchError: If the plan needs a list that cannot be downloaded.
            ProjectFileError: If the site already has weather from the planned source.
        """
        plan = self.provider.plan(self.request)
        if plan.label:
            self.project.validate_new_weather(self.site, plan.label)
        return plan

    def fetch(self, plan: FetchPlan) -> SeriesImport:
        """Download ``plan`` and run the shared checks over the study period."""
        bundle = self.provider.fetch(self.request, plan)
        return prepare_weather(bundle, (self.request.start, self.request.end))
