"""Unit tests for scrape.py. No network: a fake session stands in for requests."""

import json
import sys

import pytest
import requests

import scrape

HTTP_OK = 200
HTTP_TOO_MANY = 429
HTTP_SERVER_ERROR = 500


class FakeResp:
    """Minimal requests.Response stand-in."""

    def __init__(self, body=None, status=HTTP_OK, bad_json=False):
        self.status_code = status
        self._body = body
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("bad json")
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class FakeSession:
    """Returns queued responses (or raises queued exceptions) per method."""

    def __init__(self, gets=None, posts=None):
        self.gets = list(gets or [])
        self.posts = list(posts or [])

    @staticmethod
    def _next(queue):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def get(self, *a, **kw):
        return self._next(self.gets)

    def post(self, *a, **kw):
        return self._next(self.posts)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    # Delays are politeness only; skip them in tests.
    monkeypatch.setattr(scrape.time, "sleep", lambda s: None)


def raw_job(job_id, title="Cloud Engineer", **extra):
    return {"id": job_id, "title": title, **extra}


def page(jobs, total, page_size=20):
    return {"data": jobs, "totalCount": total, "solMetadata": {"pageSize": page_size}}


# --- extract_keywords -------------------------------------------------------
@pytest.mark.parametrize(
    "title, expected",
    [
        ("", []),
        (None, []),
        ("Senior Cloud Engineer - Gold Coast", ["cloud", "engineer"]),
        ("C# .NET Developer, developer", ["c#", "net", "developer"]),
        ("A IT x2 Support", ["it", "support"]),
    ],
)
def test_extract_keywords(title, expected):
    assert scrape.extract_keywords(title) == expected


# --- search_page / parse_job ------------------------------------------------
def test_search_page_returns_json():
    body = page([], 0)
    assert scrape.search_page(FakeSession(gets=[FakeResp(body)]), "6282", 1) == body


def test_search_page_raises_on_http_error():
    with pytest.raises(requests.HTTPError):
        scrape.search_page(FakeSession(gets=[FakeResp(status=HTTP_SERVER_ERROR)]), "6282", 1)


def test_parse_job_full():
    data = raw_job(
        7,
        salaryLabel="$100k",
        listingDate="2026-12-01",
        advertiser={"id": "a1", "description": "Acme"},
        workTypes=["Full time"],
        locations=[{"label": "Southport"}],
        classifications=[{"subclassification": {"description": "Developers"}}],
    )
    job = scrape.parse_job(data)
    assert job["job_id"] == "7"
    assert job["business_name"] == "Acme"
    assert job["advertiser_id"] == "a1"
    assert job["work_type"] == "Full time"
    assert job["area"] == "Southport"
    assert job["job_type"] == "Developers"
    assert job["pay_range"] == "$100k"
    assert job["url"].endswith("/job/7")


def test_parse_job_minimal():
    job = scrape.parse_job({"id": 1, "classifications": [{"subclassification": None}]})
    assert job["business_name"] == ""
    assert job["advertiser_id"] is None
    assert job["job_type"] == ""


# --- scrape_jobs ------------------------------------------------------------
def test_scrape_jobs_paginates_and_dedupes(monkeypatch):
    monkeypatch.setattr(scrape, "IT_SUBCATS", ["a", "b"])

    # Subcat a: 2 pages; subcat b: repeats job 1 plus one new; missing solMetadata.
    session = FakeSession(gets=[
        FakeResp(page([raw_job(1)], total=2, page_size=1)),
        FakeResp(page([raw_job(2)], total=2, page_size=1)),
        FakeResp({"data": [raw_job(1), raw_job(3)], "totalCount": 2}),
    ])
    assert set(scrape.scrape_jobs(session)) == {"1", "2", "3"}


def test_scrape_jobs_stops_at_page_cap(monkeypatch):
    monkeypatch.setattr(scrape, "IT_SUBCATS", ["a"])
    pages = [FakeResp(page([raw_job(i)], total=100, page_size=1)) for i in range(30)]
    assert len(scrape.scrape_jobs(FakeSession(gets=pages))) == 25


def test_scrape_jobs_limit(monkeypatch):
    monkeypatch.setattr(scrape, "IT_SUBCATS", ["a"])
    session = FakeSession(gets=[FakeResp(page([raw_job(1), raw_job(2), raw_job(3)], total=3))])
    assert list(scrape.scrape_jobs(session, limit=2)) == ["1", "2"]


def test_scrape_jobs_skips_failed_subcat(monkeypatch):
    monkeypatch.setattr(scrape, "IT_SUBCATS", ["a", "b"])
    session = FakeSession(gets=[
        requests.ConnectionError("down"),
        FakeResp(page([raw_job(9)], total=1)),
    ])
    assert list(scrape.scrape_jobs(session)) == ["9"]


# --- fetch_description ------------------------------------------------------
def gql(job):
    return {"data": {"jobDetails": {"job": job}}}


@pytest.mark.parametrize(
    "post, expected",
    [
        (requests.Timeout(), ("", "timeout")),
        (requests.ConnectionError(), ("", "request_error")),
        (FakeResp(status=HTTP_TOO_MANY), ("", "rate_limited")),
        (FakeResp(status=HTTP_SERVER_ERROR), ("", "http_error")),
        (FakeResp(bad_json=True), ("", "invalid_json")),
        (FakeResp({"errors": ["RATE_LIMITED"]}), ("", "rate_limited")),
        (FakeResp({"errors": ["Too Many Requests"]}), ("", "rate_limited")),
        (FakeResp({"errors": ["boom"]}), ("", "graphql_error")),
        (FakeResp({"data": None}), ("", "not_found")),
        (FakeResp(gql({"content": None})), ("", "success")),
        (FakeResp(gql({"content": "<p>hi</p>"})), ("<p>hi</p>", "success")),
    ],
)
def test_fetch_description(post, expected):
    assert scrape.fetch_description(FakeSession(posts=[post]), "1") == expected


# --- backfill_descriptions --------------------------------------------------
def test_backfill_retries_transient_then_succeeds():
    jobs = {"1": {}}
    session = FakeSession(posts=[FakeResp(status=HTTP_TOO_MANY), FakeResp(gql({"content": "x"}))])
    scrape.backfill_descriptions(session, jobs)
    assert jobs["1"]["job_description"] == "x"


def test_backfill_gives_up_after_three_attempts():
    jobs = {str(i): {} for i in range(10)}
    posts = [FakeResp(gql({"content": "ok"}))] * 9 + [FakeResp(status=HTTP_SERVER_ERROR)] * 3
    scrape.backfill_descriptions(FakeSession(posts=posts), jobs)
    assert jobs["9"]["job_description"] == ""
    assert jobs["0"]["job_description"] == "ok"


# --- rotate_previous --------------------------------------------------------
def test_rotate_no_latest(tmp_path):
    scrape.rotate_previous(tmp_path, "2026-12-06")
    assert list(tmp_path.iterdir()) == []


def test_rotate_corrupt_latest_left_alone(tmp_path):
    (tmp_path / "latest.json").write_text("{not json")
    scrape.rotate_previous(tmp_path, "2026-12-06")
    assert (tmp_path / "latest.json").exists()


def test_rotate_same_day_kept(tmp_path):
    (tmp_path / "latest.json").write_text(json.dumps({"date": "2026-12-06"}))
    scrape.rotate_previous(tmp_path, "2026-12-06")
    assert (tmp_path / "latest.json").exists()


def test_rotate_prior_day_archived(tmp_path):
    (tmp_path / "latest.json").write_text(json.dumps({"date": "2026-12-05"}))
    scrape.rotate_previous(tmp_path, "2026-12-06")
    assert (tmp_path / "2026-12-05.json").exists()
    assert not (tmp_path / "latest.json").exists()


# --- write_manifest ---------------------------------------------------------
def test_write_manifest(tmp_path):
    for name in ["2026-12-04.json", "latest.json", "manifest.json", "notes.json"]:
        (tmp_path / name).write_text("{}")
    scrape.write_manifest(tmp_path, "2026-12-06")
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["dates"] == ["2026-12-06", "2026-12-04"]
    assert manifest["latest_date"] == "2026-12-06"
    assert manifest["history"] == []


def test_write_manifest_history_oldest_first(tmp_path):
    (tmp_path / "2026-12-05.json").write_text(json.dumps({"date": "2026-12-05", "total_jobs": 50}))
    (tmp_path / "2026-12-04.json").write_text(json.dumps({"date": "2026-12-04", "total_jobs": 48}))
    (tmp_path / "latest.json").write_text(json.dumps({"date": "2026-12-06", "total_jobs": 51}))
    scrape.write_manifest(tmp_path, "2026-12-06")
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert [(h["date"], h["total_jobs"]) for h in manifest["history"]] == [
        ("2026-12-04", 48),
        ("2026-12-05", 50),
        ("2026-12-06", 51),
    ]
    assert manifest["history"][0]["new_jobs"] is None


# --- build_snapshot ---------------------------------------------------------
def test_build_snapshot_tallies_and_sorts():
    jobs = {
        "1": {"job_title": "Cloud Engineer", "posted_date": "2026-12-01"},
        "2": {"job_title": "Cloud Architect", "posted_date": "2026-12-03"},
    }
    snap = scrape.build_snapshot(jobs, "2026-12-06")
    assert snap["total_jobs"] == 2
    assert snap["keywords"][0] == {"term": "cloud", "count": 2, "share": 1.0}
    assert [j["posted_date"] for j in snap["jobs"]] == ["2026-12-03", "2026-12-01"]


def test_build_snapshot_empty():
    snap = scrape.build_snapshot({}, "2026-12-06")
    assert snap["total_jobs"] == 0
    assert snap["keywords"] == []


# --- main -------------------------------------------------------------------
def run_main(monkeypatch, tmp_path, session, *flags):
    monkeypatch.setattr(scrape, "IT_SUBCATS", ["a"])
    monkeypatch.setattr(scrape.requests, "Session", lambda: session)
    monkeypatch.setattr(sys, "argv", ["scrape.py", "--out", str(tmp_path), "--delay", "0", *flags])
    scrape.main()
    return json.loads((tmp_path / "data" / "latest.json").read_text())


def test_main_with_descriptions(monkeypatch, tmp_path):
    session = FakeSession(
        gets=[FakeResp(page([raw_job(1, listingDate="2026-12-01")], total=1))],
        posts=[FakeResp(gql({"content": "<p>d</p>"}))],
    )
    snap = run_main(monkeypatch, tmp_path, session, "--limit", "5")
    assert snap["jobs"][0]["job_description"] == "<p>d</p>"
    assert (tmp_path / "data" / "manifest.json").exists()


def test_main_no_descriptions(monkeypatch, tmp_path):
    session = FakeSession(gets=[FakeResp(page([raw_job(1, listingDate="2026-12-01")], total=1))])
    snap = run_main(monkeypatch, tmp_path, session, "--no-descriptions", "--limit", "5")
    assert snap["jobs"][0]["job_description"] == ""


def test_main_quality_failure_writes_nothing(monkeypatch, tmp_path):
    # Uncapped run with 1 job is below the volume floor: exit 1, data/ untouched.
    session = FakeSession(gets=[FakeResp(page([raw_job(1)], total=1))])
    with pytest.raises(SystemExit) as exc:
        run_main(monkeypatch, tmp_path, session, "--no-descriptions")
    assert exc.value.code == 1
    assert list((tmp_path / "data").iterdir()) == []
