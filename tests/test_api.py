# ==========================================================
# tests/test_api.py
# Tests for FastAPI endpoints
# ==========================================================

import pytest

from fastapi.testclient import TestClient

import app as app_module
import database


# ==========================================================
# TEST CLIENT FIXTURE
# ==========================================================

@pytest.fixture
def client(
    tmp_path,
    monkeypatch,
):
    """
    Create FastAPI TestClient using a temporary SQLite
    database.

    Scheduler is mocked so tests do not start a real
    background scheduler.
    """

    test_database_path = (
        tmp_path
        / "test_api_news.db"
    )

    # ------------------------------------------------------
    # USE TEMPORARY DATABASE
    # ------------------------------------------------------

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        test_database_path,
    )

    database.initialize_database()

    # ------------------------------------------------------
    # MOCK SCHEDULER START
    # ------------------------------------------------------

    def fake_start_scheduler():
        return True

    monkeypatch.setattr(
        app_module,
        "start_scheduler",
        fake_start_scheduler,
    )

    # ------------------------------------------------------
    # MOCK SCHEDULER STOP
    # ------------------------------------------------------

    def fake_stop_scheduler():
        return True

    monkeypatch.setattr(
        app_module,
        "stop_scheduler",
        fake_stop_scheduler,
    )

    # ------------------------------------------------------
    # MOCK SCHEDULER STATUS
    # ------------------------------------------------------

    def fake_scheduler_status():
        return {
            "enabled": True,
            "running": True,
            "interval_hours": 6.0,
            "next_run_time": (
                "2026-08-24T00:00:00+00:00"
            ),
        }

    monkeypatch.setattr(
        app_module,
        "get_scheduler_status",
        fake_scheduler_status,
    )

    # ------------------------------------------------------
    # CREATE CLIENT
    # ------------------------------------------------------

    with TestClient(
        app_module.app
    ) as test_client:

        yield test_client


# ==========================================================
# SAMPLE ARTICLES
# ==========================================================

@pytest.fixture
def seeded_articles(
    client
):
    """
    Add sample articles to the temporary database.
    """

    articles = [
        {
            "title": (
                "Python FastAPI Development News"
            ),
            "author": "Alice Reporter",
            "published_at": (
                "2026-08-20T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/api-article-1"
            ),
            "source": "BBC",
        },

        {
            "title": (
                "Artificial Intelligence Update"
            ),
            "author": "Bob Reporter",
            "published_at": (
                "2026-08-21T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/api-article-2"
            ),
            "source": "The Guardian",
        },

        {
            "title": (
                "Global Technology Industry News"
            ),
            "author": "Charlie Reporter",
            "published_at": (
                "2026-08-22T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/api-article-3"
            ),
            "source": "Al Jazeera",
        },

        {
            "title": (
                "Python Programming Tutorial News"
            ),
            "author": "David Reporter",
            "published_at": (
                "2026-08-23T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/api-article-4"
            ),
            "source": "BBC",
        },
    ]

    database.save_articles(
        articles
    )

    return articles


# ==========================================================
# TEST ROOT ENDPOINT
# ==========================================================

def test_root_endpoint(
    client
):
    """
    Root endpoint should return basic API information.
    """

    response = client.get(
        "/"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["message"]
        == "Welcome to NewsScrape API"
    )

    assert (
        data["version"]
        == "1.0.0"
    )

    assert (
        data["documentation"]
        == "/docs"
    )


# ==========================================================
# TEST HEALTH ENDPOINT
# ==========================================================

def test_health_endpoint(
    client
):
    """
    Health endpoint should report API, database
    and scheduler state.
    """

    response = client.get(
        "/health"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["status"]
        == "healthy"
    )

    assert (
        data["api"]["running"]
        is True
    )

    assert (
        data["database"]["connected"]
        is True
    )

    assert (
        data["scheduler"]["running"]
        is True
    )

    assert (
        data["scheduler"][
            "interval_hours"
        ]
        == 6.0
    )


# ==========================================================
# TEST EMPTY ARTICLES
# ==========================================================

def test_articles_empty_database(
    client
):
    """
    Articles endpoint should work even when database
    contains no articles.
    """

    response = client.get(
        "/articles"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["articles"]
        == []
    )

    assert (
        data["pagination"][
            "total_articles"
        ]
        == 0
    )


# ==========================================================
# TEST GET ARTICLES
# ==========================================================

def test_get_articles(
    client,
    seeded_articles,
):
    """
    GET /articles should return stored articles.
    """

    response = client.get(
        "/articles"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["pagination"][
            "total_articles"
        ]
        == 4
    )

    assert (
        len(data["articles"])
        == 4
    )


# ==========================================================
# TEST SOURCE FILTER
# ==========================================================

def test_articles_source_filter(
    client,
    seeded_articles,
):
    """
    GET /articles should filter by source.
    """

    response = client.get(
        "/articles",
        params={
            "source": "BBC",
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["pagination"][
            "total_articles"
        ]
        == 2
    )

    for article in data[
        "articles"
    ]:

        assert (
            article["source"]
            == "BBC"
        )


# ==========================================================
# TEST SEARCH FILTER
# ==========================================================

def test_articles_search_filter(
    client,
    seeded_articles,
):
    """
    GET /articles should search article titles.
    """

    response = client.get(
        "/articles",
        params={
            "search": "Python",
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["pagination"][
            "total_articles"
        ]
        == 2
    )

    for article in data[
        "articles"
    ]:

        assert (
            "Python"
            in article["title"]
        )


# ==========================================================
# TEST AUTHOR SEARCH
# ==========================================================

def test_articles_author_search(
    client,
    seeded_articles,
):
    """
    Search should also match author names.
    """

    response = client.get(
        "/articles",
        params={
            "search": "Bob Reporter",
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["pagination"][
            "total_articles"
        ]
        == 1
    )

    assert (
        data["articles"][0][
            "author"
        ]
        == "Bob Reporter"
    )


# ==========================================================
# TEST DATE RANGE
# ==========================================================

def test_articles_date_range(
    client,
    seeded_articles,
):
    """
    GET /articles should support date range filtering.
    """

    response = client.get(
        "/articles",
        params={
            "date_from": "2026-08-21",
            "date_to": "2026-08-22",
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["pagination"][
            "total_articles"
        ]
        == 2
    )


# ==========================================================
# TEST INVALID DATE
# ==========================================================

def test_invalid_date_format(
    client
):
    """
    Invalid date format should return HTTP 400.
    """

    response = client.get(
        "/articles",
        params={
            "date_from": "23-08-2026",
        },
    )

    assert (
        response.status_code
        == 400
    )

    data = response.json()

    assert (
        "YYYY-MM-DD"
        in data["detail"]
    )


# ==========================================================
# TEST INVALID DATE RANGE
# ==========================================================

def test_invalid_date_range(
    client
):
    """
    date_from later than date_to should return HTTP 400.
    """

    response = client.get(
        "/articles",
        params={
            "date_from": "2026-08-25",
            "date_to": "2026-08-20",
        },
    )

    assert (
        response.status_code
        == 400
    )

    data = response.json()

    assert (
        "date_from cannot be later"
        in data["detail"]
    )


# ==========================================================
# TEST PAGINATION
# ==========================================================

def test_articles_pagination(
    client,
    seeded_articles,
):
    """
    GET /articles should support pagination.
    """

    response = client.get(
        "/articles",
        params={
            "page": 1,
            "limit": 2,
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        len(data["articles"])
        == 2
    )

    assert (
        data["pagination"]["page"]
        == 1
    )

    assert (
        data["pagination"]["limit"]
        == 2
    )

    assert (
        data["pagination"][
            "total_pages"
        ]
        == 2
    )

    assert (
        data["pagination"][
            "has_next"
        ]
        is True
    )


# ==========================================================
# TEST SECOND PAGE
# ==========================================================

def test_articles_second_page(
    client,
    seeded_articles,
):
    """
    Second page should return remaining records.
    """

    response = client.get(
        "/articles",
        params={
            "page": 2,
            "limit": 2,
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        len(data["articles"])
        == 2
    )

    assert (
        data["pagination"][
            "has_previous"
        ]
        is True
    )


# ==========================================================
# TEST SORTING
# ==========================================================

def test_articles_sorting(
    client,
    seeded_articles,
):
    """
    Articles should support sorting by title.
    """

    response = client.get(
        "/articles",
        params={
            "sort_by": "title",
            "sort_order": "asc",
        },
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    titles = [
        article["title"]
        for article in data[
            "articles"
        ]
    ]

    assert (
        titles
        == sorted(titles)
    )


# ==========================================================
# TEST INVALID PAGE
# ==========================================================

def test_invalid_page_number(
    client
):
    """
    Page number below 1 should return validation error.
    """

    response = client.get(
        "/articles",
        params={
            "page": 0,
        },
    )

    assert (
        response.status_code
        == 422
    )


# ==========================================================
# TEST INVALID LIMIT
# ==========================================================

def test_invalid_article_limit(
    client
):
    """
    Limit above 100 should return validation error.
    """

    response = client.get(
        "/articles",
        params={
            "limit": 101,
        },
    )

    assert (
        response.status_code
        == 422
    )


# ==========================================================
# TEST INVALID SORT FIELD
# ==========================================================

def test_invalid_sort_field(
    client
):
    """
    Unsupported sort column should return validation error.
    """

    response = client.get(
        "/articles",
        params={
            "sort_by": "invalid_column",
        },
    )

    assert (
        response.status_code
        == 422
    )


# ==========================================================
# TEST SOURCES ENDPOINT
# ==========================================================

def test_sources_endpoint(
    client,
    seeded_articles,
):
    """
    GET /sources should return configured sources.
    """

    response = client.get(
        "/sources"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["total_configured"]
        >= 3
    )

    assert (
        data["total_enabled"]
        >= 3
    )

    source_names = {
        source["name"]
        for source in data[
            "sources"
        ]
    }

    assert (
        "BBC"
        in source_names
    )

    assert (
        "The Guardian"
        in source_names
    )

    assert (
        "Al Jazeera"
        in source_names
    )


# ==========================================================
# TEST SOURCE ARTICLE COUNTS
# ==========================================================

def test_source_article_counts(
    client,
    seeded_articles,
):
    """
    GET /sources should include stored article counts.
    """

    response = client.get(
        "/sources"
    )

    data = response.json()

    sources = {
        item["name"]: item[
            "stored_articles"
        ]
        for item in data[
            "sources"
        ]
    }

    assert (
        sources["BBC"]
        == 2
    )

    assert (
        sources["The Guardian"]
        == 1
    )

    assert (
        sources["Al Jazeera"]
        == 1
    )


# ==========================================================
# TEST MANUAL SCRAPE ENDPOINT
# ==========================================================

def test_manual_scrape_endpoint(
    client,
    monkeypatch,
):
    """
    POST /scrape should return scraper result.

    Real network scraping is mocked.
    """

    fake_result = {
        "run_id": 1,
        "status": "success",
        "total_sources": 3,
        "failed_sources": 0,
        "total_scraped": 60,
        "new_articles": 12,
        "duplicates": 48,
        "sources": [
            {
                "source": "BBC",
                "success": True,
                "scraped": 20,
                "new_articles": 4,
                "duplicates": 16,
                "failed_articles": 0,
            },

            {
                "source": "The Guardian",
                "success": True,
                "scraped": 20,
                "new_articles": 4,
                "duplicates": 16,
                "failed_articles": 0,
            },

            {
                "source": "Al Jazeera",
                "success": True,
                "scraped": 20,
                "new_articles": 4,
                "duplicates": 16,
                "failed_articles": 0,
            },
        ],
    }

    def fake_run_scrape():
        return fake_result

    monkeypatch.setattr(
        app_module,
        "run_scrape",
        fake_run_scrape,
    )

    response = client.post(
        "/scrape"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["result"][
            "status"
        ]
        == "success"
    )

    assert (
        data["result"][
            "total_scraped"
        ]
        == 60
    )

    assert (
        data["result"][
            "duplicates"
        ]
        == 48
    )


# ==========================================================
# TEST FAILED MANUAL SCRAPE
# ==========================================================

def test_failed_manual_scrape(
    client,
    monkeypatch,
):
    """
    When every source fails, POST /scrape should return 502.
    """

    fake_result = {
        "run_id": 2,
        "status": "failed",
        "total_sources": 3,
        "failed_sources": 3,
        "total_scraped": 0,
        "new_articles": 0,
        "duplicates": 0,
        "sources": [],
    }

    def fake_run_scrape():
        return fake_result

    monkeypatch.setattr(
        app_module,
        "run_scrape",
        fake_run_scrape,
    )

    response = client.post(
        "/scrape"
    )

    assert (
        response.status_code
        == 502
    )


# ==========================================================
# TEST SCRAPE HISTORY
# ==========================================================

def test_scrape_history_endpoint(
    client
):
    """
    GET /scrape-history should return recorded runs.
    """

    run_id = (
        database.start_scrape_run()
    )

    database.finish_scrape_run(
        run_id=run_id,
        total_scraped=60,
        new_articles=20,
        duplicates=40,
        failed_sources=0,
        total_sources=3,
    )

    response = client.get(
        "/scrape-history"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["count"]
        >= 1
    )

    assert (
        data["runs"][0]["id"]
        == run_id
    )


# ==========================================================
# TEST SCRAPE RUN DETAILS
# ==========================================================

def test_scrape_run_details(
    client
):
    """
    GET /scrape-history/{id} should return source stats.
    """

    run_id = (
        database.start_scrape_run()
    )

    database.record_source_stats(
        run_id=run_id,
        source="BBC",
        scraped_count=20,
        new_count=15,
        duplicate_count=5,
        success=True,
    )

    database.finish_scrape_run(
        run_id=run_id,
        total_scraped=20,
        new_articles=15,
        duplicates=5,
        failed_sources=0,
        total_sources=1,
    )

    response = client.get(
        f"/scrape-history/{run_id}"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["run"]["id"]
        == run_id
    )

    assert (
        len(data["sources"])
        == 1
    )

    assert (
        data["sources"][0][
            "source"
        ]
        == "BBC"
    )


# ==========================================================
# TEST UNKNOWN SCRAPE RUN
# ==========================================================

def test_unknown_scrape_run(
    client
):
    """
    Unknown scrape run should return HTTP 404.
    """

    response = client.get(
        "/scrape-history/999999"
    )

    assert (
        response.status_code
        == 404
    )


# ==========================================================
# TEST STATS ENDPOINT
# ==========================================================

def test_stats_endpoint(
    client,
    seeded_articles,
):
    """
    GET /stats should return article statistics.
    """

    response = client.get(
        "/stats"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data["success"]
        is True
    )

    assert (
        data["total_articles"]
        == 4
    )

    assert isinstance(
        data["source_counts"],
        list,
    )