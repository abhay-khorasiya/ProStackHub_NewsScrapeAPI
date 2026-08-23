# ==========================================================
# database.py
# SQLite database layer for NewsScrape API
# ==========================================================

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config_loader import (
    get_database_path,
    load_config,
)


# ----------------------------------------------------------
# CONFIGURATION
# ----------------------------------------------------------

CONFIG = load_config()

DATABASE_PATH = get_database_path(CONFIG)


# ----------------------------------------------------------
# DATE / TIME HELPER
# ----------------------------------------------------------

def utc_now() -> str:
    """
    Return current UTC time as an ISO formatted string.
    """

    return datetime.now(
        timezone.utc
    ).isoformat()


# ----------------------------------------------------------
# DATABASE CONNECTION
# ----------------------------------------------------------

@contextmanager
def get_connection():
    """
    Create a SQLite database connection.

    Automatically commits successful operations and rolls
    back when an error occurs.
    """

    database_path = Path(DATABASE_PATH)

    # Create data directory automatically
    database_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        database_path,
        timeout=30,
    )

    connection.row_factory = sqlite3.Row

    # Enable foreign key support
    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    try:

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# ----------------------------------------------------------
# INITIALIZE DATABASE
# ----------------------------------------------------------

def initialize_database() -> None:
    """
    Create all required database tables and indexes.
    """

    with get_connection() as connection:

        # --------------------------------------------------
        # ARTICLES TABLE
        # --------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                title TEXT NOT NULL,

                author TEXT,

                published_at TEXT,

                url TEXT NOT NULL UNIQUE,

                source TEXT NOT NULL,

                scraped_at TEXT NOT NULL,

                created_at TEXT NOT NULL
            )
            """
        )

        # --------------------------------------------------
        # SCRAPE RUNS TABLE
        # --------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                started_at TEXT NOT NULL,

                finished_at TEXT,

                status TEXT NOT NULL DEFAULT 'running',

                total_scraped INTEGER NOT NULL DEFAULT 0,

                new_articles INTEGER NOT NULL DEFAULT 0,

                duplicates INTEGER NOT NULL DEFAULT 0,

                failed_sources INTEGER NOT NULL DEFAULT 0,

                success_rate REAL NOT NULL DEFAULT 0,

                error_message TEXT
            )
            """
        )

        # --------------------------------------------------
        # SOURCE STATS TABLE
        # --------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scrape_source_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                run_id INTEGER NOT NULL,

                source TEXT NOT NULL,

                scraped_count INTEGER NOT NULL DEFAULT 0,

                new_count INTEGER NOT NULL DEFAULT 0,

                duplicate_count INTEGER NOT NULL DEFAULT 0,

                success INTEGER NOT NULL DEFAULT 1,

                error_message TEXT,

                created_at TEXT NOT NULL,

                FOREIGN KEY (run_id)
                    REFERENCES scrape_runs(id)
                    ON DELETE CASCADE
            )
            """
        )

        # --------------------------------------------------
        # INDEXES
        # --------------------------------------------------

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_articles_source
            ON articles(source)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_articles_published_at
            ON articles(published_at)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_articles_created_at
            ON articles(created_at)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_scrape_runs_started_at
            ON scrape_runs(started_at)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_source_stats_run_id
            ON scrape_source_stats(run_id)
            """
        )


# ----------------------------------------------------------
# NORMALIZE ARTICLE DATA
# ----------------------------------------------------------

def normalize_article(
    article: dict[str, Any]
) -> dict[str, Any]:
    """
    Validate and normalize article data before saving.

    Required fields:
        title
        url
        source
    """

    title = str(
        article.get("title", "")
    ).strip()

    url = str(
        article.get("url", "")
    ).strip()

    source = str(
        article.get("source", "")
    ).strip()

    if not title:
        raise ValueError(
            "Article title cannot be empty."
        )

    if not url:
        raise ValueError(
            "Article URL cannot be empty."
        )

    if not source:
        raise ValueError(
            "Article source cannot be empty."
        )

    author = article.get("author")

    if author is not None:

        author = str(author).strip()

        if not author:

            author = None

    published_at = article.get(
        "published_at"
    )

    if published_at is not None:

        published_at = str(
            published_at
        ).strip()

        if not published_at:

            published_at = None

    scraped_at = article.get(
        "scraped_at"
    ) or utc_now()

    return {
        "title": title,
        "author": author,
        "published_at": published_at,
        "url": url,
        "source": source,
        "scraped_at": scraped_at,
    }


# ----------------------------------------------------------
# SAVE SINGLE ARTICLE
# ----------------------------------------------------------

def save_article(
    article: dict[str, Any]
) -> bool:
    """
    Save one article.

    Returns:
        True  -> new article inserted
        False -> article already exists
    """

    normalized = normalize_article(
        article
    )

    created_at = utc_now()

    try:

        with get_connection() as connection:

            connection.execute(
                """
                INSERT INTO articles (
                    title,
                    author,
                    published_at,
                    url,
                    source,
                    scraped_at,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    normalized["title"],
                    normalized["author"],
                    normalized["published_at"],
                    normalized["url"],
                    normalized["source"],
                    normalized["scraped_at"],
                    created_at,
                ),
            )

        return True

    except sqlite3.IntegrityError as error:

        # URL UNIQUE constraint means duplicate article
        if "UNIQUE constraint failed" in str(error):

            return False

        raise


# ----------------------------------------------------------
# SAVE MULTIPLE ARTICLES
# ----------------------------------------------------------

def save_articles(
    articles: list[dict[str, Any]]
) -> dict[str, int]:
    """
    Save multiple articles.

    Returns statistics about inserted and duplicate records.
    """

    new_articles = 0
    duplicates = 0
    failed = 0

    for article in articles:

        try:

            inserted = save_article(
                article
            )

            if inserted:

                new_articles += 1

            else:

                duplicates += 1

        except (
            ValueError,
            sqlite3.DatabaseError,
        ):

            failed += 1

    return {
        "total": len(articles),
        "new_articles": new_articles,
        "duplicates": duplicates,
        "failed": failed,
    }


# ----------------------------------------------------------
# CHECK WHETHER URL EXISTS
# ----------------------------------------------------------

def article_exists(
    url: str
) -> bool:
    """
    Check whether an article URL already exists.
    """

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT 1
            FROM articles
            WHERE url = ?
            LIMIT 1
            """,
            (url,),
        ).fetchone()

    return row is not None


# ----------------------------------------------------------
# START SCRAPE RUN
# ----------------------------------------------------------

def start_scrape_run() -> int:
    """
    Create a new scrape run.

    Returns:
        New scrape run ID.
    """

    started_at = utc_now()

    with get_connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO scrape_runs (
                started_at,
                status
            )
            VALUES (?, ?)
            """,
            (
                started_at,
                "running",
            ),
        )

        run_id = cursor.lastrowid

    if run_id is None:

        raise RuntimeError(
            "Failed to create scrape run."
        )

    return int(run_id)


# ----------------------------------------------------------
# RECORD SOURCE STATISTICS
# ----------------------------------------------------------

def record_source_stats(
    run_id: int,
    source: str,
    scraped_count: int,
    new_count: int,
    duplicate_count: int,
    success: bool = True,
    error_message: str | None = None,
) -> None:
    """
    Store scraping statistics for one news source.
    """

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO scrape_source_stats (
                run_id,
                source,
                scraped_count,
                new_count,
                duplicate_count,
                success,
                error_message,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                source,
                scraped_count,
                new_count,
                duplicate_count,
                1 if success else 0,
                error_message,
                utc_now(),
            ),
        )


# ----------------------------------------------------------
# FINISH SCRAPE RUN
# ----------------------------------------------------------

def finish_scrape_run(
    run_id: int,
    total_scraped: int,
    new_articles: int,
    duplicates: int,
    failed_sources: int,
    total_sources: int,
    error_message: str | None = None,
) -> None:
    """
    Mark a scrape run as completed or failed.
    """

    finished_at = utc_now()

    if total_sources > 0:

        successful_sources = (
            total_sources
            - failed_sources
        )

        success_rate = round(
            (
                successful_sources
                / total_sources
            )
            * 100,
            2,
        )

    else:

        success_rate = 0.0

    if failed_sources == 0:

        status = "success"

    elif failed_sources < total_sources:

        status = "partial_success"

    else:

        status = "failed"

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE scrape_runs
            SET
                finished_at = ?,
                status = ?,
                total_scraped = ?,
                new_articles = ?,
                duplicates = ?,
                failed_sources = ?,
                success_rate = ?,
                error_message = ?
            WHERE id = ?
            """,
            (
                finished_at,
                status,
                total_scraped,
                new_articles,
                duplicates,
                failed_sources,
                success_rate,
                error_message,
                run_id,
            ),
        )


# ----------------------------------------------------------
# GET ARTICLES
# ----------------------------------------------------------

def get_articles(
    source: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict[str, Any]:
    """
    Retrieve articles with filters, pagination and sorting.
    """

    # ------------------------------------------------------
    # VALIDATION
    # ------------------------------------------------------

    page = max(
        int(page),
        1,
    )

    limit = max(
        min(
            int(limit),
            100,
        ),
        1,
    )

    allowed_sort_columns = {
        "id",
        "title",
        "source",
        "published_at",
        "scraped_at",
        "created_at",
    }

    if sort_by not in allowed_sort_columns:

        sort_by = "created_at"

    sort_order = sort_order.lower()

    if sort_order not in {
        "asc",
        "desc",
    }:

        sort_order = "desc"

    # ------------------------------------------------------
    # BUILD FILTERS
    # ------------------------------------------------------

    conditions = []

    parameters: list[Any] = []

    if source:

        conditions.append(
            "LOWER(source) = LOWER(?)"
        )

        parameters.append(
            source.strip()
        )

    if date_from:

        conditions.append(
            """
            DATE(
                COALESCE(
                    published_at,
                    created_at
                )
            ) >= DATE(?)
            """
        )

        parameters.append(
            date_from
        )

    if date_to:

        conditions.append(
            """
            DATE(
                COALESCE(
                    published_at,
                    created_at
                )
            ) <= DATE(?)
            """
        )

        parameters.append(
            date_to
        )

    if search:

        conditions.append(
            """
            (
                LOWER(title)
                LIKE LOWER(?)

                OR

                LOWER(
                    COALESCE(author, '')
                )
                LIKE LOWER(?)
            )
            """
        )

        search_term = (
            f"%{search.strip()}%"
        )

        parameters.extend(
            [
                search_term,
                search_term,
            ]
        )

    where_clause = ""

    if conditions:

        where_clause = (
            "WHERE "
            + " AND ".join(
                conditions
            )
        )

    # ------------------------------------------------------
    # COUNT RESULTS
    # ------------------------------------------------------

    with get_connection() as connection:

        total_row = connection.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM articles
            {where_clause}
            """,
            parameters,
        ).fetchone()

        total = (
            total_row["total"]
            if total_row
            else 0
        )

        # --------------------------------------------------
        # FETCH PAGE
        # --------------------------------------------------

        offset = (
            page - 1
        ) * limit

        query_parameters = (
            parameters
            + [
                limit,
                offset,
            ]
        )

        rows = connection.execute(
            f"""
            SELECT
                id,
                title,
                author,
                published_at,
                url,
                source,
                scraped_at,
                created_at

            FROM articles

            {where_clause}

            ORDER BY
                {sort_by}
                {sort_order.upper()}

            LIMIT ?
            OFFSET ?
            """,
            query_parameters,
        ).fetchall()

    articles = [
        dict(row)
        for row in rows
    ]

    total_pages = (
        (total + limit - 1)
        // limit
        if total > 0
        else 0
    )

    return {
        "articles": articles,
        "pagination": {
            "page": page,
            "limit": limit,
            "total_articles": total,
            "total_pages": total_pages,
            "has_next": (
                page < total_pages
            ),
            "has_previous": (
                page > 1
                and total_pages > 0
            ),
        },
    }


# ----------------------------------------------------------
# GET AVAILABLE SOURCES
# ----------------------------------------------------------

def get_article_sources() -> list[dict[str, Any]]:
    """
    Return all sources currently stored in the database
    with article counts.
    """

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                source,
                COUNT(*) AS article_count

            FROM articles

            GROUP BY source

            ORDER BY source ASC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


# ----------------------------------------------------------
# GET TOTAL ARTICLE COUNT
# ----------------------------------------------------------

def get_article_count() -> int:
    """
    Return total number of stored articles.
    """

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM articles
            """
        ).fetchone()

    if row is None:

        return 0

    return int(
        row["total"]
    )


# ----------------------------------------------------------
# GET LATEST SCRAPE RUN
# ----------------------------------------------------------

def get_latest_scrape_run() -> dict[str, Any] | None:
    """
    Return the latest scrape run.
    """

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT
                id,
                started_at,
                finished_at,
                status,
                total_scraped,
                new_articles,
                duplicates,
                failed_sources,
                success_rate,
                error_message

            FROM scrape_runs

            ORDER BY id DESC

            LIMIT 1
            """
        ).fetchone()

    if row is None:

        return None

    return dict(row)


# ----------------------------------------------------------
# GET SOURCE STATS FOR A RUN
# ----------------------------------------------------------

def get_source_stats(
    run_id: int
) -> list[dict[str, Any]]:
    """
    Return per-source statistics for a scrape run.
    """

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                id,
                run_id,
                source,
                scraped_count,
                new_count,
                duplicate_count,
                success,
                error_message,
                created_at

            FROM scrape_source_stats

            WHERE run_id = ?

            ORDER BY source ASC
            """,
            (run_id,),
        ).fetchall()

    results = []

    for row in rows:

        item = dict(row)

        item["success"] = bool(
            item["success"]
        )

        results.append(
            item
        )

    return results


# ----------------------------------------------------------
# GET SCRAPE HISTORY
# ----------------------------------------------------------

def get_scrape_history(
    limit: int = 20
) -> list[dict[str, Any]]:
    """
    Return recent scrape runs.
    """

    limit = max(
        min(
            int(limit),
            100,
        ),
        1,
    )

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                id,
                started_at,
                finished_at,
                status,
                total_scraped,
                new_articles,
                duplicates,
                failed_sources,
                success_rate,
                error_message

            FROM scrape_runs

            ORDER BY id DESC

            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


# ----------------------------------------------------------
# DATABASE HEALTH
# ----------------------------------------------------------

def get_database_health() -> dict[str, Any]:
    """
    Return information used later by GET /health.
    """

    try:

        with get_connection() as connection:

            connection.execute(
                "SELECT 1"
            ).fetchone()

        return {
            "connected": True,
            "database_path": str(
                DATABASE_PATH
            ),
            "article_count": (
                get_article_count()
            ),
            "latest_scrape": (
                get_latest_scrape_run()
            ),
        }

    except sqlite3.DatabaseError as error:

        return {
            "connected": False,
            "database_path": str(
                DATABASE_PATH
            ),
            "article_count": 0,
            "latest_scrape": None,
            "error": str(error),
        }


# ----------------------------------------------------------
# DIRECT TEST
# ----------------------------------------------------------

if __name__ == "__main__":

    print("=" * 60)
    print("NewsScrape Database Setup")
    print("=" * 60)

    initialize_database()

    print(
        "✓ Database initialized successfully"
    )

    print(
        f"✓ Database path: {DATABASE_PATH}"
    )

    print()

    # Test article
    test_article = {
        "title": (
            "NewsScrape Database Test Article"
        ),
        "author": "NewsScrape",
        "published_at": utc_now(),
        "url": (
            "https://example.com/"
            "newscrape-database-test"
        ),
        "source": "Test Source",
    }

    inserted = save_article(
        test_article
    )

    if inserted:

        print(
            "✓ Test article inserted"
        )

    else:

        print(
            "✓ Test article already exists "
            "(duplicate correctly skipped)"
        )

    print()

    print(
        f"Total articles: "
        f"{get_article_count()}"
    )

    print()

    print(
        "Database health:"
    )

    health = get_database_health()

    for key, value in health.items():

        print(
            f"{key}: {value}"
        )

    print("=" * 60)