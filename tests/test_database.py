# ==========================================================
# tests/test_database.py
# Tests for SQLite database functionality
# ==========================================================

import pytest

import database


# ==========================================================
# TEMPORARY DATABASE FIXTURE
# ==========================================================

@pytest.fixture
def temp_database(tmp_path, monkeypatch):
    """
    Use a temporary SQLite database for every test.

    This prevents tests from changing the real data/news.db.
    """

    test_db_path = (
        tmp_path
        / "test_news.db"
    )

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        test_db_path,
    )

    database.initialize_database()

    return test_db_path


# ==========================================================
# SAMPLE ARTICLE
# ==========================================================

@pytest.fixture
def sample_article():
    """
    Return a sample article used by database tests.
    """

    return {
        "title": "Python Test News Article",
        "author": "Abhay",
        "published_at": (
            "2026-08-23T10:00:00+00:00"
        ),
        "url": (
            "https://example.com/"
            "python-test-news"
        ),
        "source": "BBC",
    }


# ==========================================================
# TEST DATABASE INITIALIZATION
# ==========================================================

def test_initialize_database(
    temp_database
):
    """
    Database file should be created successfully.
    """

    assert temp_database.exists()


# ==========================================================
# TEST SAVE ARTICLE
# ==========================================================

def test_save_article(
    temp_database,
    sample_article,
):
    """
    A new article should be inserted successfully.
    """

    result = database.save_article(
        sample_article
    )

    assert result is True

    assert (
        database.get_article_count()
        == 1
    )


# ==========================================================
# TEST DUPLICATE ARTICLE
# ==========================================================

def test_duplicate_article_is_skipped(
    temp_database,
    sample_article,
):
    """
    Same URL should not be inserted twice.
    """

    first_result = (
        database.save_article(
            sample_article
        )
    )

    second_result = (
        database.save_article(
            sample_article
        )
    )

    assert first_result is True

    assert second_result is False

    assert (
        database.get_article_count()
        == 1
    )


# ==========================================================
# TEST ARTICLE EXISTS
# ==========================================================

def test_article_exists(
    temp_database,
    sample_article,
):
    """
    article_exists() should correctly identify saved URLs.
    """

    database.save_article(
        sample_article
    )

    assert (
        database.article_exists(
            sample_article["url"]
        )
        is True
    )

    assert (
        database.article_exists(
            "https://example.com/missing"
        )
        is False
    )


# ==========================================================
# TEST INVALID ARTICLE
# ==========================================================

def test_invalid_article_raises_error(
    temp_database
):
    """
    Article without title should fail validation.
    """

    invalid_article = {
        "title": "",
        "url": (
            "https://example.com/test"
        ),
        "source": "BBC",
    }

    with pytest.raises(
        ValueError
    ):

        database.save_article(
            invalid_article
        )


# ==========================================================
# TEST SAVE MULTIPLE ARTICLES
# ==========================================================

def test_save_multiple_articles(
    temp_database
):
    """
    Multiple articles should be stored correctly.
    """

    articles = [
        {
            "title": "Article One",
            "author": "Author One",
            "published_at": (
                "2026-08-21T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/article-1"
            ),
            "source": "BBC",
        },
        {
            "title": "Article Two",
            "author": "Author Two",
            "published_at": (
                "2026-08-22T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/article-2"
            ),
            "source": "The Guardian",
        },
        {
            "title": "Article Three",
            "author": "Author Three",
            "published_at": (
                "2026-08-23T10:00:00+00:00"
            ),
            "url": (
                "https://example.com/article-3"
            ),
            "source": "Al Jazeera",
        },
    ]

    result = database.save_articles(
        articles
    )

    assert (
        result["total"]
        == 3
    )

    assert (
        result["new_articles"]
        == 3
    )

    assert (
        result["duplicates"]
        == 0
    )

    assert (
        result["failed"]
        == 0
    )

    assert (
        database.get_article_count()
        == 3
    )


# ==========================================================
# TEST SAVE MULTIPLE WITH DUPLICATE
# ==========================================================

def test_save_articles_counts_duplicates(
    temp_database,
    sample_article,
):
    """
    save_articles() should count duplicate URLs.
    """

    database.save_article(
        sample_article
    )

    articles = [
        sample_article,
        {
            "title": "Another News Article",
            "author": "Test Author",
            "published_at": (
                "2026-08-23T11:00:00+00:00"
            ),
            "url": (
                "https://example.com/"
                "another-news"
            ),
            "source": "BBC",
        },
    ]

    result = database.save_articles(
        articles
    )

    assert (
        result["total"]
        == 2
    )

    assert (
        result["new_articles"]
        == 1
    )

    assert (
        result["duplicates"]
        == 1
    )

    assert (
        database.get_article_count()
        == 2
    )


# ==========================================================
# TEST GET ARTICLES
# ==========================================================

def test_get_articles(
    temp_database,
    sample_article,
):
    """
    Stored articles should be returned by get_articles().
    """

    database.save_article(
        sample_article
    )

    result = database.get_articles()

    assert (
        len(result["articles"])
        == 1
    )

    assert (
        result["articles"][0]["title"]
        == sample_article["title"]
    )

    assert (
        result["pagination"][
            "total_articles"
        ]
        == 1
    )


# ==========================================================
# TEST SOURCE FILTER
# ==========================================================

def test_filter_articles_by_source(
    temp_database
):
    """
    Articles should be filterable by news source.
    """

    database.save_articles(
        [
            {
                "title": "BBC Article",
                "url": (
                    "https://example.com/bbc"
                ),
                "source": "BBC",
            },
            {
                "title": "Guardian Article",
                "url": (
                    "https://example.com/guardian"
                ),
                "source": "The Guardian",
            },
        ]
    )

    result = database.get_articles(
        source="BBC"
    )

    assert (
        result["pagination"][
            "total_articles"
        ]
        == 1
    )

    assert (
        result["articles"][0]["source"]
        == "BBC"
    )


# ==========================================================
# TEST SEARCH FILTER
# ==========================================================

def test_search_articles(
    temp_database
):
    """
    Search should match article titles.
    """

    database.save_articles(
        [
            {
                "title": (
                    "Python Programming News"
                ),
                "url": (
                    "https://example.com/python"
                ),
                "source": "BBC",
            },
            {
                "title": (
                    "Stock Market Update"
                ),
                "url": (
                    "https://example.com/stocks"
                ),
                "source": "BBC",
            },
        ]
    )

    result = database.get_articles(
        search="Python"
    )

    assert (
        result["pagination"][
            "total_articles"
        ]
        == 1
    )

    assert (
        "Python"
        in result["articles"][0]["title"]
    )


# ==========================================================
# TEST DATE FILTER
# ==========================================================

def test_date_range_filter(
    temp_database
):
    """
    Articles should be filterable using date range.
    """

    database.save_articles(
        [
            {
                "title": "Old Article",
                "published_at": (
                    "2026-08-10T10:00:00+00:00"
                ),
                "url": (
                    "https://example.com/old"
                ),
                "source": "BBC",
            },
            {
                "title": "New Article",
                "published_at": (
                    "2026-08-23T10:00:00+00:00"
                ),
                "url": (
                    "https://example.com/new"
                ),
                "source": "BBC",
            },
        ]
    )

    result = database.get_articles(
        date_from="2026-08-20",
        date_to="2026-08-25",
    )

    assert (
        result["pagination"][
            "total_articles"
        ]
        == 1
    )

    assert (
        result["articles"][0]["title"]
        == "New Article"
    )


# ==========================================================
# TEST PAGINATION
# ==========================================================

def test_article_pagination(
    temp_database
):
    """
    Pagination should correctly divide articles.
    """

    articles = []

    for number in range(
        1,
        6,
    ):

        articles.append(
            {
                "title": (
                    f"News Article {number}"
                ),
                "url": (
                    "https://example.com/"
                    f"article-{number}"
                ),
                "source": "BBC",
            }
        )

    database.save_articles(
        articles
    )

    result = database.get_articles(
        page=1,
        limit=2,
    )

    assert (
        len(result["articles"])
        == 2
    )

    assert (
        result["pagination"][
            "total_articles"
        ]
        == 5
    )

    assert (
        result["pagination"][
            "total_pages"
        ]
        == 3
    )

    assert (
        result["pagination"][
            "has_next"
        ]
        is True
    )


# ==========================================================
# TEST ARTICLE SOURCE COUNTS
# ==========================================================

def test_article_source_counts(
    temp_database
):
    """
    Source statistics should count stored articles.
    """

    database.save_articles(
        [
            {
                "title": "BBC One",
                "url": (
                    "https://example.com/bbc-1"
                ),
                "source": "BBC",
            },
            {
                "title": "BBC Two",
                "url": (
                    "https://example.com/bbc-2"
                ),
                "source": "BBC",
            },
            {
                "title": "Guardian One",
                "url": (
                    "https://example.com/guardian-1"
                ),
                "source": "The Guardian",
            },
        ]
    )

    sources = (
        database.get_article_sources()
    )

    source_counts = {
        item["source"]: (
            item["article_count"]
        )
        for item in sources
    }

    assert (
        source_counts["BBC"]
        == 2
    )

    assert (
        source_counts["The Guardian"]
        == 1
    )


# ==========================================================
# TEST SCRAPE RUN
# ==========================================================

def test_scrape_run_history(
    temp_database
):
    """
    Scrape execution should be recorded in history.
    """

    run_id = (
        database.start_scrape_run()
    )

    assert isinstance(
        run_id,
        int,
    )

    database.finish_scrape_run(
        run_id=run_id,
        total_scraped=20,
        new_articles=15,
        duplicates=5,
        failed_sources=0,
        total_sources=3,
    )

    latest_run = (
        database.get_latest_scrape_run()
    )

    assert latest_run is not None

    assert (
        latest_run["id"]
        == run_id
    )

    assert (
        latest_run["status"]
        == "success"
    )

    assert (
        latest_run["total_scraped"]
        == 20
    )

    assert (
        latest_run["success_rate"]
        == 100.0
    )


# ==========================================================
# TEST PARTIAL SUCCESS
# ==========================================================

def test_partial_success_scrape_run(
    temp_database
):
    """
    Run should be partial_success when some sources fail.
    """

    run_id = (
        database.start_scrape_run()
    )

    database.finish_scrape_run(
        run_id=run_id,
        total_scraped=40,
        new_articles=30,
        duplicates=10,
        failed_sources=1,
        total_sources=3,
        error_message=(
            "One source failed"
        ),
    )

    latest_run = (
        database.get_latest_scrape_run()
    )

    assert (
        latest_run["status"]
        == "partial_success"
    )

    assert (
        latest_run["failed_sources"]
        == 1
    )


# ==========================================================
# TEST SOURCE RUN STATISTICS
# ==========================================================

def test_source_statistics(
    temp_database
):
    """
    Per-source scrape statistics should be stored.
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

    stats = (
        database.get_source_stats(
            run_id
        )
    )

    assert (
        len(stats)
        == 1
    )

    assert (
        stats[0]["source"]
        == "BBC"
    )

    assert (
        stats[0]["scraped_count"]
        == 20
    )

    assert (
        stats[0]["success"]
        is True
    )


# ==========================================================
# TEST DATABASE HEALTH
# ==========================================================

def test_database_health(
    temp_database,
    sample_article,
):
    """
    Database health check should report connection status.
    """

    database.save_article(
        sample_article
    )

    health = (
        database.get_database_health()
    )

    assert (
        health["connected"]
        is True
    )

    assert (
        health["article_count"]
        == 1
    )