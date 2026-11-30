"""Small, cached adapter for the public Jobicy remote-jobs feed."""
import hashlib
import html
import json
from html.parser import HTMLParser
from urllib import error, parse, request
from urllib.parse import urlparse

from flask import current_app

from ..errors import BadGateway

JOBICY_URL = "https://jobicy.com/api/jobs"
CACHE_TTL_SECONDS = 900
RESULT_LIMIT = 30
DESCRIPTION_LIMIT = 6000
RESPONSE_LIMIT_BYTES = 2_000_000


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.skip_depth += 1
        elif tag in {"p", "div", "br", "li", "h1", "h2", "h3"} and not self.skip_depth:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1
        elif tag in {"p", "div", "li"} and not self.skip_depth:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)


def _plain_text(value, limit=DESCRIPTION_LIMIT):
    if not isinstance(value, str):
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(value)
        cleaned = " ".join(" ".join(parser.parts).split())
    except Exception:
        cleaned = html.unescape(value)
    return cleaned[:limit]


def _job_url(value):
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname not in {"jobicy.com", "www.jobicy.com"}:
        return None
    return value


def _normalize_job(job):
    if not isinstance(job, dict):
        return None
    source_url = _job_url(job.get("url"))
    title = _plain_text(job.get("jobTitle"), 200)
    if not source_url or not title:
        return None
    try:
        job_id = int(job["id"])
    except (KeyError, TypeError, ValueError):
        return None
    job_types = job.get("jobType", [])
    if isinstance(job_types, str):
        job_types = [job_types]
    if not isinstance(job_types, list):
        job_types = []
    salary_min = job.get("annualSalaryMin")
    salary_max = job.get("annualSalaryMax")
    salary_currency = _plain_text(job.get("salaryCurrency"), 8)
    salary = ""
    if salary_min or salary_max:
        salary = f"{salary_min or '—'}–{salary_max or '—'} {salary_currency}".strip()
    return {
        "id": job_id,
        "title": title,
        "company": _plain_text(job.get("companyName"), 160) or "Company not listed",
        "location": _plain_text(job.get("jobGeo"), 160) or "Remote",
        "job_type": ", ".join(_plain_text(item, 60) for item in job_types if isinstance(item, str))[:180],
        "level": _plain_text(job.get("jobLevel"), 80),
        "excerpt": _plain_text(job.get("jobExcerpt"), 600),
        "description": _plain_text(job.get("jobDescription"), DESCRIPTION_LIMIT),
        "published_at": _plain_text(job.get("pubDate"), 40),
        "salary": salary,
        "source": "Jobicy",
        "source_url": source_url,
    }


def _cache_key(keywords, geo):
    raw = json.dumps([keywords.casefold(), geo], separators=(",", ":"))
    return "jobicy:feed:" + hashlib.sha256(raw.encode()).hexdigest()


def _get_cached(redis, key):
    try:
        cached = redis.get(key)
        if cached:
            if isinstance(cached, bytes):
                cached = cached.decode("utf-8")
            result = json.loads(cached)
            if isinstance(result, list):
                return result
    except Exception:
        current_app.logger.warning("Job feed cache read failed; fetching provider data")
    return None


def search_jobs(keywords: str, geo: str) -> list[dict]:
    """Fetch up to 30 recent listings, caching successful provider responses for 15 minutes."""
    keywords = (keywords or "").strip()[:70]
    geo = geo if geo in {"anywhere", "usa", "canada", "europe", "apac", "latam"} else "anywhere"
    cache_key = _cache_key(keywords, geo)
    redis = current_app.extensions.get("redis")
    if redis:
        cached = _get_cached(redis, cache_key)
        if cached is not None:
            return cached

    params = {"count": RESULT_LIMIT}
    if keywords:
        params["tag"] = keywords
    if geo != "anywhere":
        params["geo"] = geo
    url = f"{JOBICY_URL}?{parse.urlencode(params)}"
    req = request.Request(url, headers={"Accept": "application/json", "User-Agent": "MarginaliaJobMatcher/1.0"})
    try:
        with request.urlopen(req, timeout=10) as response:
            raw_body = response.read(RESPONSE_LIMIT_BYTES + 1)
        if len(raw_body) > RESPONSE_LIMIT_BYTES:
            raise ValueError("Job feed response exceeded its size limit")
        payload = json.loads(raw_body)
        if not isinstance(payload, dict) or payload.get("success") is False or not isinstance(payload.get("jobs"), list):
            raise ValueError("Unexpected job feed response")
        jobs = []
        seen = set()
        for raw_job in payload["jobs"][:RESULT_LIMIT]:
            job = _normalize_job(raw_job)
            if job and job["id"] not in seen:
                jobs.append(job)
                seen.add(job["id"])
    except error.HTTPError as exc:
        current_app.logger.warning("Job feed returned HTTP %s", exc.code)
        raise BadGateway("The remote job feed is temporarily unavailable. Please try again.", code="job_source_unavailable") from exc
    except Exception as exc:
        current_app.logger.warning("Job feed request failed (%s)", type(exc).__name__)
        raise BadGateway("The remote job feed is temporarily unavailable. Please try again.", code="job_source_unavailable") from exc

    if redis:
        try:
            redis.setex(cache_key, CACHE_TTL_SECONDS, json.dumps(jobs, ensure_ascii=False))
        except Exception:
            current_app.logger.warning("Job feed cache write failed")
    return jobs
