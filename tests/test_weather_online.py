# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_weather_online                                 ║
# ║  « refused before downloading »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  One online fetch for one site, and a                            ║
# ║  repeat refused before the files are fetched.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""One online fetch for one site: built from the registry, repeats refused early."""

from __future__ import annotations

import pytest

from fake_dwd import FakeDwd
from fencelens.errors import SourceExistsError
from fencelens.model.project import ProjectFile
from fencelens.weather import dwd
from fencelens.weather.online import OnlineChoice, OnlineWeather


@pytest.fixture
def fake_dwd(monkeypatch):
    fake = FakeDwd()
    monkeypatch.setattr(dwd, "fetch_bytes", fake.fetch_bytes)
    monkeypatch.setattr(dwd, "fetch_text", fake.fetch_text)
    return fake


def test_a_fetch_is_stored_and_a_repeat_is_refused_before_downloading(project_path, fake_dwd):
    choice = OnlineChoice("dwd", {"station": None})
    with ProjectFile.open(project_path) as project:
        online = OnlineWeather.build(project, "Demo", choice)
        assert online.request.site.name == "Demo"
        plan = online.plan()
        project.add_weather("Demo", online.fetch(plan))
        downloads = len(fake_dwd.requested)
        with pytest.raises(SourceExistsError) as refused:
            OnlineWeather.build(project, "Demo", choice).plan()
    assert refused.value.label == plan.label
    files_after = [url for url in fake_dwd.requested[downloads:] if url.endswith(".zip")]
    assert files_after == []
