# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — fake_dwd                                            ║
# ║  « made-up stations, recorded requests »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  A DWD Open Data server in memory for                            ║
# ║  provider tests and privacy checks.                              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A fake DWD Open Data server with made-up stations around 50° N, 10° E.

Station 00001 (1 km away) has temperature, wind and precipitation but no
solar; 00002 (22 km) has only solar; 00003 is the nearest but closed in
2020. Requested URLs are recorded, so tests can check what was sent.
"""

from __future__ import annotations

import io
import zipfile

from fencelens.errors import FetchError
from fencelens.weather.dwd import BASE_URL, PRODUCTS

CENTRE = (50.0, 10.0)
LIST_HEADER = (
    "Stations_id von_datum bis_datum Stationshoehe geoBreite geoLaenge Stationsname Bundesland"
    " Abgabe\n----------- --------- --------- ------------- --------- --------- ------------"
    " ---------- ------\n"
)
STATIONS = {
    "00001": ("20200101", "20261231", 50.01, 10.01, "Musterdorf"),
    "00002": ("20200101", "20261231", 50.2, 10.0, "Höhenberg"),
    "00003": ("19900101", "20201231", 50.005, 10.0, "Altstadt"),
}
PRODUCT_STATIONS = {"TU": "00001 00003", "wind": "00001 00003", "nieder": "00001", "SOLAR": "00002"}
HEADERS = {
    "TU": "STATIONS_ID;MESS_DATUM;  QN;PP_10;TT_10;TM5_10;RF_10;TD_10;eor",
    "wind": "STATIONS_ID;MESS_DATUM;  QN;FF_10;DD_10;eor",
    "nieder": "STATIONS_ID;MESS_DATUM;  QN;RWS_DAU_10;RWS_10;RWS_IND_10;eor",
    "SOLAR": "STATIONS_ID;MESS_DATUM;  QN;DS_10;GS_10;SD_10;LS_10;eor",
}
# Values per product for 2026-06-01 00:00, 00:10 and 00:20 UTC.
ROWS = {
    "TU": [
        "1013.0;  14.5;  12.0;  80.0;  10.0",
        "-999;  14.7;  12.1;  79.0;  10.0",
        "1013.2;  99.0;  12.0;  78.0;  10.0",
    ],
    "wind": ["3.2;  180", "3.4;  185", "-999;  -999"],
    "nieder": ["0;  0.0;  0", "10;  0.2;  1", "0;  0.0;  0"],
    "SOLAR": ["0;  6.0;  0.1;  0", "0;  6.0;  0.1;  0", "0;  6.0;  0.1;  0"],
}
TIMES = ("202606010000", "202606010010", "202606010020")


def station_list(file_code: str) -> bytes:
    lines = [LIST_HEADER]
    for station_id in PRODUCT_STATIONS[file_code].split():
        start, end, lat, lon, name = STATIONS[station_id]
        lines.append(
            f"{station_id} {start} {end}           100     {lat:.4f}   {lon:.4f}"
            f" {name:<40} Testland{' ' * 33}Frei\n"
        )
    return "".join(lines).replace("\n", "\r\n").encode("latin-1")


def product_zip(file_code: str, rows: list[str], times: tuple[str, ...] = TIMES) -> bytes:
    lines = [HEADERS[file_code]]
    lines += [f"         1;{time};    3;{row};eor" for time, row in zip(times, rows, strict=True)]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Metadaten_Geographie_00001.txt", "nothing")
        archive.writestr(
            f"produkt_zehn_min_{file_code}_00001.txt", "\n".join(lines).encode("latin-1")
        )
    return buffer.getvalue()


def listing(names: list[str]) -> bytes:
    return "".join(f'<a href="{name}">{name}</a>\n' for name in names).encode()


class FakeDwd:
    """URL → body; anything else answers like a missing file."""

    def __init__(self) -> None:
        self.requested: list[str] = []
        self.files: dict[str, bytes] = {}
        for product in PRODUCTS:
            code = product.file_code
            folder = f"{BASE_URL}/{product.folder}"
            for part in ("historical", "recent"):
                self.files[product.list_url(part)] = station_list(code)
            ids = PRODUCT_STATIONS[code].split()
            self.files[f"{folder}/historical/"] = listing(
                [f"10minutenwerte_{code}_{i}_20200101_20251231_hist.zip" for i in ids]
            )
            self.files[f"{folder}/recent/"] = listing(
                [f"10minutenwerte_{code}_{i}_akt.zip" for i in ids]
            )
            for station_id in ids:
                self.files[f"{folder}/recent/10minutenwerte_{code}_{station_id}_akt.zip"] = (
                    product_zip(code, ROWS[code])
                )

    def fetch_bytes(self, url: str) -> bytes:
        self.requested.append(url)
        if url not in self.files:
            raise FetchError(f"opendata.dwd.de answered 404 for {url}")
        return self.files[url]

    def fetch_text(self, url: str, encoding: str = "utf-8") -> str:
        return self.fetch_bytes(url).decode(encoding)
