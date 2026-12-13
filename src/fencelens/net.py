# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — net                                                 ║
# ║  « the only door to the internet »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  HTTP downloads with a timeout and a tool name;                  ║
# ║  failures become FetchError naming the host.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The only place that talks to the internet: plain HTTPS GET with a timeout.

The caller shows the user what is sent: weather fetches are opt-in (the
command line needs ``--online``, the import wizard an online choice that
says what it sends), the map background says so in the status bar
and can be switched off. Requests carry a generic user agent
with the program version and nothing else about the user.
"""

from __future__ import annotations

import http.client
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit

from fencelens import __version__
from fencelens.constants import APP_NAME, NET_TIMEOUT_S
from fencelens.errors import FetchError

USER_AGENT = f"{APP_NAME}/{__version__}"


class SameHostRedirects(urllib.request.HTTPRedirectHandler):
    """Follow redirects only within the host that was asked."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201, PLR0913, PLR0917
        if urlsplit(newurl).netloc != urlsplit(req.full_url).netloc:
            raise FetchError(f"{urlsplit(req.full_url).netloc} redirected to another host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(SameHostRedirects)


@dataclass(frozen=True)
class FetchPlan:
    """What a fetch will send and download.

    Attributes:
        sent:    One line per request, saying what it reveals.
        urls:    The files to download.
        details: Provider-specific choices made while planning (e.g. the station).
        label:   The source label, if known before fetching (to refuse a repeat early).
    """

    sent: tuple[str, ...]
    urls: tuple[str, ...]
    details: object = None
    label: str = ""


def fetch_bytes(url: str) -> bytes:
    """The body of ``url``.

    Raises:
        FetchError: Naming the host and the reason, if the request fails.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    host = urlsplit(url).netloc
    try:
        with OPENER.open(request, timeout=NET_TIMEOUT_S) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise FetchError(f"{host} answered {error.code} for {urlsplit(url).path}") from None
    except http.client.HTTPException:
        raise FetchError(f"{host} broke off the download of {urlsplit(url).path}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", error)
        raise FetchError(f"{host} cannot be reached ({reason})") from None


def fetch_text(url: str, encoding: str = "utf-8") -> str:
    """The body of ``url`` as text.

    Raises:
        FetchError: If the request fails.
    """
    return fetch_bytes(url).decode(encoding)
