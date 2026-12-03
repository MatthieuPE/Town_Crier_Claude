"""Tests of the HTTP helper."""

import io
import urllib.error

import pytest

from town_crier_fetch import http


@pytest.mark.fetch
@pytest.mark.unit
def test_forbidden_is_retried(monkeypatch):
    """arXiv throttles cloud runners with 403 or 429: both are retried, with growing waits."""
    answers = [403, 429, None]
    waits = []

    def fake_urlopen(req, timeout):
        code = answers.pop(0)
        if code:
            raise urllib.error.HTTPError(req.full_url, code, "throttled", {}, None)
        return io.BytesIO(b"ok")

    monkeypatch.setattr(http.urllib.request, "urlopen", fake_urlopen)
    assert http.get("https://export.arxiv.org/api/query", sleep=waits.append) == b"ok"
    assert waits == [20.0, 40.0]


@pytest.mark.fetch
@pytest.mark.unit
def test_not_found_is_not_retried(monkeypatch):
    """Other client errors stop at once."""
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 404, "missing", {}, None)

    monkeypatch.setattr(http.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(http.FetchError, match="404"):
        http.get("https://example.org", sleep=lambda s: None)
    assert len(calls) == 1
