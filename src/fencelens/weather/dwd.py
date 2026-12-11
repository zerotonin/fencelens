# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — weather.dwd                                         ║
# ║  « ten-minute observations, quirks in one place »                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Four products per station, MEZ before 2000,                     ║
# ║  J/cm² and hours converted, stand-in stations.                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Station observations of the German Weather Service (DWD Open Data, 10 min).

Quirks handled here and nowhere else:

- Four products per station: air temperature (with humidity and pressure),
  wind, precipitation and solar. Not every station has every product; a
  missing one is reported with the nearest station that has it.
- Station lists are downloaded whole and the station is chosen locally;
  only the station id appears in the files requested (Decisions D4).
- Times (``MESS_DATUM``) are UTC from 2000 on and MEZ (UTC+1) before.
  Sums and means refer to the ten minutes ending at the time stamp.
- Units: global radiation ``GS_10`` is J/cm² per ten minutes (converted to
  a mean W/m²), sunshine ``SD_10`` is hours (converted to minutes);
  ``-999`` means missing.
- Files: ``historical`` holds quality-checked years, ``recent`` about the
  last 500 days; where both cover a time, the historical value is kept.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fencelens.constants import CC_BY_4
from fencelens.errors import FetchError
from fencelens.geo import compute_distance_km
from fencelens.model.report import Finding
from fencelens.model.series import WEATHER_COLUMNS, SeriesBundle, SeriesSource
from fencelens.net import FetchPlan, fetch_bytes, fetch_text
from fencelens.weather.base import WeatherRequest
from fencelens.weather.dwd_stations import (
    STATION_ID_DIGITS,
    Station,
    choose_station,
    find_station,
    parse_station_list,
)

BASE_URL = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/10_minutes"
LICENCE = CC_BY_4
ATTRIBUTION = "Source: Deutscher Wetterdienst (DWD Open Data)"
INTERVAL_MINUTES = 10
LIST_ENCODING = "latin-1"
MISSING = -999.0
UTC_SINCE = pd.Timestamp("2000-01-01", tz="UTC")
MEZ_OFFSET = pd.Timedelta(hours=1)
J_PER_CM2_PER_10_MIN_TO_W_PER_M2 = 1e4 / 600
MINUTES_PER_HOUR = 60.0
HISTORICAL_SPAN = re.compile(r"_(\d{8})_(\d{8})_hist\.zip$")


@dataclass(frozen=True)
class Product:
    """One DWD 10-minute product: folder, file and list codes, column conversions."""

    folder: str
    file_code: str
    list_code: str
    columns: dict[str, tuple[str, float]]

    def list_url(self, part: str) -> str:
        return (
            f"{BASE_URL}/{self.folder}/{part}/zehn_min_{self.list_code}_Beschreibung_Stationen.txt"
        )


PRODUCTS = (
    Product(
        "air_temperature",
        "TU",
        "tu",
        {"TT_10": ("air_temp", 1.0), "RF_10": ("rel_humidity", 1.0), "PP_10": ("pressure", 1.0)},
    ),
    Product("wind", "wind", "ff", {"FF_10": ("wind_speed", 1.0)}),
    Product("precipitation", "nieder", "rr", {"RWS_10": ("precipitation", 1.0)}),
    Product(
        "solar",
        "SOLAR",
        "sd",
        {
            "GS_10": ("shortwave_radiation", J_PER_CM2_PER_10_MIN_TO_W_PER_M2),
            "SD_10": ("sunshine", MINUTES_PER_HOUR),
        },
    ),
)
PARTS = ("historical", "recent")


@dataclass(frozen=True)
class DwdChoice:
    """The station chosen, its distance, and the products it lacks (with a nearer stand-in)."""

    station: Station
    distance_km: float
    lacking: dict[str, tuple[Station, float] | None]


class DwdProvider:
    """DWD station observations; pass ``station_id`` to skip the automatic choice."""

    name = "dwd"

    def __init__(self, station_id: str | None = None) -> None:
        self.station_id = station_id

    def plan(self, request: WeatherRequest) -> FetchPlan:
        """Choose the station locally and list its files; sends nothing about the site."""
        period = request.padded_days()
        lists = {product.folder: load_stations(product) for product in PRODUCTS}
        choice = self.choose(lists, request)
        urls = []
        for product in PRODUCTS:
            if product.folder not in choice.lacking:
                urls += list_station_files(product, choice.station.station_id, period)
        station = choice.station
        sent = (
            "opendata.dwd.de: station and file lists of 4 products (nothing about the site)",
            f"opendata.dwd.de: {len(urls)} files of station {station.station_id} ({station.name})",
        )
        return FetchPlan(
            sent, tuple(urls), choice, label=f"DWD {station.station_id} {station.name}"
        )

    def choose(self, lists: dict[str, list[Station]], request: WeatherRequest) -> DwdChoice:
        """The station, and which products it lacks in the period (with a stand-in).

        Without a station id the nearest air-temperature station is chosen. A
        given id may be a station with only some products (e.g. wind), as a
        second source for what the first one lacks.

        Raises:
            FetchError: If a given station id is unknown or nothing reports in the period.
        """
        period = request.padded_days()
        centre = request.require_centre()
        if self.station_id is None:
            station, distance = choose_station(lists[PRODUCTS[0].folder], centre, period)
        else:
            station = find_any_station(lists, self.station_id)
            distance = float(
                compute_distance_km(np.array([station.lat]), np.array([station.lon]), centre)[0]
            )
        lacking = {}
        for product in PRODUCTS:
            own = find_station(lists[product.folder], station.station_id)
            if own is None or own.end <= period[0] or own.start >= period[1]:
                lacking[product.folder] = nearest_or_none(lists[product.folder], centre, period)
        if len(lacking) == len(PRODUCTS):
            raise FetchError(f"DWD station {station.station_id} reports nothing in the period")
        return DwdChoice(station, distance, lacking)

    def fetch(self, request: WeatherRequest, plan: FetchPlan) -> SeriesBundle:
        """Download the planned files into one 10-minute table."""
        choice = plan.details
        if not isinstance(choice, DwdChoice):
            raise TypeError("the plan was not made by DwdProvider.plan")
        tables = [load_product(product, plan.urls) for product in PRODUCTS]
        table = request.clip(merge_products([t for t in tables if not t.empty]))
        station = choice.station
        source = SeriesSource(
            provider=self.name,
            label=plan.label,
            interval_minutes=INTERVAL_MINUTES,
            licence=LICENCE,
            attribution=ATTRIBUTION,
            request="\n".join(plan.sent),
            station_id=station.station_id,
            position=(station.lat, station.lon),
            distance_km=choice.distance_km,
        )
        return SeriesBundle(source, table, (find_lacking_products(choice),))


def find_any_station(lists: dict[str, list[Station]], station_id: str) -> Station:
    """The station ``station_id`` from the first product list that has it.

    Raises:
        FetchError: If no product list has it.
    """
    for product in PRODUCTS:
        station = find_station(lists[product.folder], station_id)
        if station is not None:
            return station
    raise FetchError(f"DWD has no 10-minute station {station_id.zfill(STATION_ID_DIGITS)}")


def nearest_or_none(
    stations: list[Station], centre: tuple[float, float], period: tuple[pd.Timestamp, pd.Timestamp]
) -> tuple[Station, float] | None:
    try:
        return choose_station(stations, centre, period)
    except FetchError:
        return None


def load_stations(product: Product) -> list[Station]:
    """Stations of the historical and recent lists, each with its widest span."""
    merged: dict[str, Station] = {}
    for part in PARTS:
        url = product.list_url(part)
        stations = parse_station_list(fetch_bytes(url).decode(LIST_ENCODING))
        if not stations:
            raise FetchError(
                f"the DWD station list {file_name(url)} cannot be read (format changed?)"
            )
        for station in stations:
            known = merged.get(station.station_id)
            if known is not None:
                station = Station(
                    station.station_id,
                    station.name,
                    station.lat,
                    station.lon,
                    min(known.start, station.start),
                    max(known.end, station.end),
                )
            merged[station.station_id] = station
    return list(merged.values())


def list_station_files(
    product: Product, station_id: str, period: tuple[pd.Timestamp, pd.Timestamp]
) -> list[str]:
    """URLs of the historical files overlapping ``period`` and, if needed, the recent file."""
    start, end = period
    pattern = re.compile(rf'href="(10minutenwerte_{product.file_code}_{station_id}_[^"]+\.zip)"')
    urls, covered_until = [], None
    folder = f"{BASE_URL}/{product.folder}"
    for name in pattern.findall(fetch_text(f"{folder}/historical/")):
        span = HISTORICAL_SPAN.search(name)
        if span is None:
            continue
        first, last = (pd.Timestamp(day, tz="UTC") for day in span.groups())
        last += pd.Timedelta(days=1)
        covered_until = last if covered_until is None else max(covered_until, last)
        if first < end and last > start:
            urls.append(f"{folder}/historical/{name}")
    if covered_until is None or covered_until < end:
        recent = pattern.findall(fetch_text(f"{folder}/recent/"))
        urls += [f"{folder}/recent/{name}" for name in recent]
    return urls


def load_product(product: Product, urls: tuple[str, ...]) -> pd.DataFrame:
    """All files of one product, historical values first, converted to shared names."""
    marker = f"/10minutenwerte_{product.file_code}_"
    frames = [read_product_file(url, product) for url in urls if marker in url]
    if not frames:
        return pd.DataFrame()
    table = pd.concat(frames, ignore_index=True).drop_duplicates("time")
    return table.sort_values("time", ignore_index=True)


def read_product_file(url: str, product: Product) -> pd.DataFrame:
    """Download and parse one product file.

    Raises:
        FetchError: Naming the file, if it is cut off or its format changed.
    """
    try:
        return parse_product_zip(fetch_bytes(url), product)
    except zipfile.BadZipFile:
        raise FetchError(f"DWD file {file_name(url)} is not a complete archive") from None
    except ValueError as error:
        raise FetchError(f"DWD file {file_name(url)} cannot be read ({error})") from None


def file_name(url: str) -> str:
    return url.rsplit("/", 1)[-1]


def parse_product_zip(data: bytes, product: Product) -> pd.DataFrame:
    """The ``produkt_*.txt`` of a DWD zip as time + shared variables.

    Raises:
        FetchError: If the archive holds no product file.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = [name for name in archive.namelist() if name.startswith("produkt")]
        if not names:
            raise FetchError(f"DWD archive for {product.folder} holds no product file")
        text = archive.read(names[0]).decode(LIST_ENCODING)
    return parse_product_text(text, product)


def parse_product_text(text: str, product: Product) -> pd.DataFrame:
    """The product table as time + shared variables.

    Raises:
        ValueError: If columns are missing or times are not ``YYYYMMDDHHMM``.
    """
    raw = pd.read_csv(io.StringIO(text), sep=";", dtype=str, skipinitialspace=True)
    raw = raw.rename(columns=str.strip)
    missing = [column for column in ("MESS_DATUM", *product.columns) if column not in raw]
    if missing:
        raise ValueError(f"columns {missing} are missing; the format may have changed")
    stamps = raw["MESS_DATUM"].str.strip()
    times = pd.to_datetime(stamps, format="%Y%m%d%H%M", utc=True, errors="coerce")
    if times.isna().any():
        raise ValueError(f"MESS_DATUM {stamps[times.isna()].iloc[0]!r} is not YYYYMMDDHHMM")
    times = times.where(times >= UTC_SINCE, times - MEZ_OFFSET)
    table = pd.DataFrame({"time": times.dt.as_unit("ms")})
    for column, (variable, factor) in product.columns.items():
        values = pd.to_numeric(raw[column].str.strip(), errors="coerce")
        table[variable] = values.where(values != MISSING) * factor
    return table


def merge_products(tables: list[pd.DataFrame]) -> pd.DataFrame:
    """One row per time with every shared variable; absent ones stay empty."""
    merged = pd.DataFrame({"time": pd.Series(dtype="datetime64[ms, UTC]")})
    for table in tables:
        merged = merged.merge(table, on="time", how="outer")
    for column in WEATHER_COLUMNS[1:]:
        if column not in merged:
            merged[column] = float("nan")
    merged = merged.astype(dict.fromkeys(WEATHER_COLUMNS[1:], float))
    return merged[list(WEATHER_COLUMNS)].sort_values("time", ignore_index=True)


def find_lacking_products(choice: DwdChoice) -> Finding:
    """Variables the station lacks, each with the nearest station that has them.

    Variables no station has are left to the shared ``empty_variables`` finding.
    """
    examples = []
    for product in PRODUCTS:
        stand_in = choice.lacking.get(product.folder)
        if stand_in is None:
            continue
        station, km = stand_in
        examples += [
            {
                "variable": variable,
                "station": f"{station.station_id} {station.name}",
                "distance": round(km, 1),
            }
            for variable, _ in product.columns.values()
        ]
    return Finding("station_lacks_variables", len(examples), tuple(examples))
