"""
Live external job listings via the Adzuna Jobs API (https://developer.adzuna.com/).

This is deliberately fail-safe: every function returns an empty list instead
of raising if no API key is configured, the network is unavailable, or Adzuna
errors out - so the rest of the app (internal, admin-posted jobs) keeps
working perfectly with zero setup. The live feed is an additive bonus once
ADZUNA_APP_ID / ADZUNA_APP_KEY are set.
"""

import json
import os
import time
import urllib.parse
import urllib.request

from dotenv import load_dotenv

load_dotenv()

ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY", "")
ADZUNA_COUNTRY = os.environ.get("ADZUNA_COUNTRY", "in")

CACHE_TTL_SECONDS = 900  # 15 minutes - keeps the app fast and API usage well within free-tier limits
_cache = {}


def is_configured():
    return bool(ADZUNA_APP_ID and ADZUNA_APP_KEY)


def fetch_live_jobs(query="", location="", results=6):
    """Real, current job postings from Adzuna. Never raises - returns []
    on any failure (no key configured, network error, bad response)."""
    if not is_configured():
        return []

    cache_key = (query.strip().lower(), location.strip().lower(), results)
    cached = _cache.get(cache_key)
    if cached and time.time() - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    params = {
        "app_id": ADZUNA_APP_ID,
        "app_key": ADZUNA_APP_KEY,
        "results_per_page": str(results),
        "content-type": "application/json",
    }
    if query:
        params["what"] = query
    if location:
        params["where"] = location

    url = f"https://api.adzuna.com/v1/api/jobs/{ADZUNA_COUNTRY}/search/1?{urllib.parse.urlencode(params)}"

    try:
        with urllib.request.urlopen(url, timeout=6) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception:
        return []

    jobs = []
    for item in data.get("results", []):
        company = (item.get("company") or {}).get("display_name", "").strip()
        location_name = (item.get("location") or {}).get("display_name", "").strip()
        jobs.append({
            "title": (item.get("title") or "").strip(),
            "company": company or "Unknown Company",
            "location": location_name,
            "salary_min": item.get("salary_min"),
            "salary_max": item.get("salary_max"),
            "description": (item.get("description") or "").strip()[:400],
            "url": item.get("redirect_url", "#"),
            "posted_at": (item.get("created") or "")[:10],
        })

    _cache[cache_key] = (time.time(), jobs)
    return jobs
