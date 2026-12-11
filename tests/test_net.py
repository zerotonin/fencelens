# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_net                                            ║
# ║  « no traceback for a dead link »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Bodies, tool name and failure messages.                         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Network failures become FetchError naming the host, never a traceback."""

from __future__ import annotations

import http.client
import io
import urllib.error
import urllib.request

import pytest

from fencelens import net
from fencelens.errors import FetchError

URL = "https://example.org/data/file.zip"


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def test_the_body_is_returned_and_the_tool_named(monkeypatch):
    seen = {}

    def fake_open(request, timeout):
        seen["agent"], seen["timeout"] = request.get_header("User-agent"), timeout
        return Answer("grüße".encode())

    monkeypatch.setattr(net.OPENER, "open", fake_open)
    assert net.fetch_text(URL) == "grüße"
    assert seen["agent"].startswith("fencelens/")
    assert seen["timeout"] > 0


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (
            urllib.error.HTTPError(URL, 404, "Not Found", None, None),
            "example.org answered 404 for /data/file.zip",
        ),
        (urllib.error.URLError("no route"), "example.org cannot be reached .no route."),
        (TimeoutError("timed out"), "example.org cannot be reached .timed out."),
        (
            http.client.IncompleteRead(b"par"),
            "example.org broke off the download of /data/file.zip",
        ),
    ],
)
def test_failures_name_host_and_reason(monkeypatch, error, message):
    def fail(_request, timeout):
        raise error

    monkeypatch.setattr(net.OPENER, "open", fail)
    with pytest.raises(FetchError, match=message):
        net.fetch_bytes(URL)


def test_redirects_stay_on_the_host_that_was_asked():
    handler = net.SameHostRedirects()
    request = urllib.request.Request(URL)
    with pytest.raises(FetchError, match="example.org redirected to another host"):
        handler.redirect_request(request, None, 302, "Found", {}, "https://elsewhere.test/x")
    same = handler.redirect_request(request, None, 302, "Found", {}, "https://example.org/new")
    assert same.full_url == "https://example.org/new"
