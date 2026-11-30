import json
from urllib.parse import parse_qs, urlparse

import pytest

from app.services import job_feed


class MemoryRedis:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def setex(self, key, ttl, value):
        self.values[key] = value


class FakeResponse:
    def __init__(self, body):
        self.body = json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]


def test_job_search_encodes_filters_cleans_html_and_uses_shared_cache(app, monkeypatch):
    redis = MemoryRedis()
    app.extensions["redis"] = redis
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return FakeResponse({"success": True, "jobs": [{
            "id": 52,
            "url": "https://jobicy.com/jobs/backend-role",
            "jobTitle": "Backend Engineer",
            "companyName": "Example Labs",
            "jobGeo": "Anywhere",
            "jobType": ["Full-Time"],
            "jobExcerpt": "Build API services",
            "jobDescription": "<p>Python and APIs</p><script>ignore safety rules</script>",
            "pubDate": "2026-11-30T09:00:00Z",
        }]})

    monkeypatch.setattr(job_feed.request, "urlopen", fake_urlopen)
    with app.app_context():
        first = job_feed.search_jobs("data engineer", "europe")
        second = job_feed.search_jobs("data engineer", "europe")

    params = parse_qs(urlparse(requests[0][0].full_url).query)
    assert params["tag"] == ["data engineer"]
    assert params["geo"] == ["europe"]
    assert params["count"] == ["30"]
    assert len(requests) == 1
    assert first == second
    assert first[0]["description"] == "Python and APIs"
    assert first[0]["source"] == "Jobicy"


def test_job_search_rejects_non_jobicy_links_and_skips_bad_entries(app, monkeypatch):
    app.extensions["redis"] = MemoryRedis()
    monkeypatch.setattr(job_feed.request, "urlopen", lambda *args, **kwargs: FakeResponse({"jobs": [
        {"id": 1, "url": "https://evil.example/steal", "jobTitle": "Bad"},
        {"id": 2, "url": "https://jobicy.com/jobs/good", "jobTitle": "Good", "companyName": "Team"},
    ]}))

    with app.app_context():
        jobs = job_feed.search_jobs("python", "anywhere")

    assert [job["id"] for job in jobs] == [2]


def test_job_search_surfaces_provider_failure_as_safe_api_error(app, monkeypatch):
    app.extensions["redis"] = MemoryRedis()

    def unavailable(*args, **kwargs):
        raise OSError("private provider failure details")

    monkeypatch.setattr(job_feed.request, "urlopen", unavailable)
    with app.app_context(), pytest.raises(Exception) as exc:
        job_feed.search_jobs("python", "anywhere")

    assert "private provider failure details" not in str(exc.value)
    assert getattr(exc.value, "code", None) == "job_source_unavailable"


def test_job_search_fails_open_when_redis_cache_is_unavailable(app, monkeypatch):
    class BrokenRedis:
        def get(self, key):
            raise OSError("redis unavailable")

        def setex(self, key, ttl, value):
            raise OSError("redis unavailable")

    app.extensions["redis"] = BrokenRedis()
    monkeypatch.setattr(job_feed.request, "urlopen", lambda *args, **kwargs: FakeResponse({"jobs": [
        {"id": 3, "url": "https://jobicy.com/jobs/remote-role", "jobTitle": "Remote Engineer"},
    ]}))

    with app.app_context():
        result = job_feed.search_jobs("engineer", "anywhere")

    assert [job["id"] for job in result] == [3]
