# ==========================================================
# app.py
# Main FastAPI application for NewsScrape API
# ==========================================================

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    status,
)

from config_loader import (
    get_enabled_sources,
    load_config,
)

from database import (
    get_article_count,
    get_article_sources,
    get_articles,
    get_database_health,
    get_latest_scrape_run,
    get_scrape_history,
    get_source_stats,
    initialize_database,
)

from scheduler import (
    get_scheduler_status,
    start_scheduler,
    stop_scheduler,
)

from scraper import run_scrape


# ==========================================================
# CONFIGURATION
# ==========================================================

CONFIG = load_config()

ENABLED_SOURCES = get_enabled_sources(
    CONFIG
)


# ==========================================================
# DATE VALIDATION
# ==========================================================

def validate_date(
    value: str | None,
    field_name: str,
) -> str | None:
    """
    Validate YYYY-MM-DD query parameter.

    Returns the same value when valid.
    """

    if value is None:

        return None

    try:

        datetime.strptime(
            value,
            "%Y-%m-%d",
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"{field_name} must use "
                "YYYY-MM-DD format."
            ),
        ) from error

    return value


# ==========================================================
# APPLICATION LIFESPAN
# ==========================================================

@asynccontextmanager
async def lifespan(
    app: FastAPI
):
    """
    Initialize database and scheduler when the API starts.

    Stop the scheduler safely when the API shuts down.
    """

    print()
    print("=" * 60)
    print("Starting NewsScrape API...")
    print("=" * 60)

    # ------------------------------------------------------
    # DATABASE
    # ------------------------------------------------------

    initialize_database()

    print(
        "✓ Database initialized"
    )

    # ------------------------------------------------------
    # SCHEDULER
    # ------------------------------------------------------

    try:

        scheduler_started = (
            start_scheduler()
        )

        scheduler_status = (
            get_scheduler_status()
        )

        if scheduler_status[
            "enabled"
        ]:

            if (
                scheduler_started
                or scheduler_status[
                    "running"
                ]
            ):

                print(
                    "✓ Scheduler started"
                )

                print(
                    "✓ Automatic scraping every "
                    f"{scheduler_status['interval_hours']} "
                    "hours"
                )

            else:

                print(
                    "⚠ Scheduler enabled but "
                    "not running"
                )

        else:

            print(
                "⚠ Scheduler disabled "
                "in config.yaml"
            )

    except Exception as error:

        print(
            "⚠ Scheduler could not start:"
        )

        print(
            f"  {error}"
        )

    print("=" * 60)
    print()

    yield

    # ------------------------------------------------------
    # SHUTDOWN
    # ------------------------------------------------------

    try:

        stop_scheduler()

    except Exception:

        pass

    print()
    print(
        "NewsScrape API stopped."
    )


# ==========================================================
# FASTAPI APPLICATION
# ==========================================================

app = FastAPI(
    title="NewsScrape API",

    description=(
        "A config-driven news aggregation API built "
        "with FastAPI, BeautifulSoup, SQLite and "
        "APScheduler."
    ),

    version="1.0.0",

    lifespan=lifespan,
)


# ==========================================================
# ROOT ENDPOINT
# ==========================================================

@app.get(
    "/",
    tags=["General"],
)
def root():
    """
    Basic API information.
    """

    return {
        "success": True,

        "message": (
            "Welcome to NewsScrape API"
        ),

        "version": "1.0.0",

        "documentation": "/docs",

        "endpoints": {
            "health": "/health",
            "articles": "/articles",
            "sources": "/sources",
            "scrape": "/scrape",
            "history": "/scrape-history",
        },
    }


# ==========================================================
# HEALTH ENDPOINT
# ==========================================================

@app.get(
    "/health",
    tags=["Monitoring"],
)
def health():
    """
    Return database, scheduler and latest scraping status.
    """

    database_health = (
        get_database_health()
    )

    scheduler_status = (
        get_scheduler_status()
    )

    latest_scrape = (
        get_latest_scrape_run()
    )

    # ------------------------------------------------------
    # DETERMINE OVERALL HEALTH
    # ------------------------------------------------------

    database_ok = database_health.get(
        "connected",
        False,
    )

    scheduler_enabled = (
        scheduler_status.get(
            "enabled",
            False,
        )
    )

    scheduler_running = (
        scheduler_status.get(
            "running",
            False,
        )
    )

    if (
        database_ok
        and (
            not scheduler_enabled
            or scheduler_running
        )
    ):

        service_status = "healthy"

    else:

        service_status = "degraded"

    return {
        "status": service_status,

        "api": {
            "running": True,
            "version": "1.0.0",
        },

        "database": {
            "connected": database_health.get(
                "connected",
                False,
            ),

            "article_count": database_health.get(
                "article_count",
                0,
            ),
        },

        "scheduler": scheduler_status,

        "latest_scrape": latest_scrape,
    }


# ==========================================================
# GET ARTICLES
# ==========================================================

@app.get(
    "/articles",
    tags=["Articles"],
)
def articles(
    source: str | None = Query(
        default=None,
        description=(
            "Filter articles by news source"
        ),
    ),

    date_from: str | None = Query(
        default=None,
        description=(
            "Start publication date: YYYY-MM-DD"
        ),
        examples=["2026-08-01"],
    ),

    date_to: str | None = Query(
        default=None,
        description=(
            "End publication date: YYYY-MM-DD"
        ),
        examples=["2026-08-23"],
    ),

    search: str | None = Query(
        default=None,
        description=(
            "Search article title or author"
        ),
    ),

    page: int = Query(
        default=1,
        ge=1,
        description="Page number",
    ),

    limit: int = Query(
        default=10,
        ge=1,
        le=100,
        description=(
            "Articles returned per page"
        ),
    ),

    sort_by: Literal[
        "id",
        "title",
        "source",
        "published_at",
        "scraped_at",
        "created_at",
    ] = Query(
        default="created_at",
        description="Column used for sorting",
    ),

    sort_order: Literal[
        "asc",
        "desc",
    ] = Query(
        default="desc",
        description="Sort direction",
    ),
):
    """
    Retrieve stored articles.

    Supports:
        - source filtering
        - date range filtering
        - text search
        - pagination
        - sorting
    """

    date_from = validate_date(
        date_from,
        "date_from",
    )

    date_to = validate_date(
        date_to,
        "date_to",
    )

    # ------------------------------------------------------
    # CHECK DATE RANGE
    # ------------------------------------------------------

    if (
        date_from is not None
        and date_to is not None
    ):

        start_date = datetime.strptime(
            date_from,
            "%Y-%m-%d",
        )

        end_date = datetime.strptime(
            date_to,
            "%Y-%m-%d",
        )

        if start_date > end_date:

            raise HTTPException(
                status_code=(
                    status.HTTP_400_BAD_REQUEST
                ),
                detail=(
                    "date_from cannot be later "
                    "than date_to."
                ),
            )

    # ------------------------------------------------------
    # CLEAN SEARCH VALUES
    # ------------------------------------------------------

    if source is not None:

        source = source.strip()

        if not source:

            source = None

    if search is not None:

        search = search.strip()

        if not search:

            search = None

    result = get_articles(
        source=source,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return {
        "success": True,

        "filters": {
            "source": source,
            "date_from": date_from,
            "date_to": date_to,
            "search": search,
            "sort_by": sort_by,
            "sort_order": sort_order,
        },

        **result,
    }


# ==========================================================
# GET SOURCES
# ==========================================================

@app.get(
    "/sources",
    tags=["Articles"],
)
def sources():
    """
    Return configured sources and article counts.
    """

    stored_sources = (
        get_article_sources()
    )

    stored_counts = {
        item["source"]: (
            item["article_count"]
        )
        for item in stored_sources
    }

    configured_sources = []

    for source in CONFIG[
        "sources"
    ]:

        configured_sources.append(
            {
                "name": source["name"],

                "enabled": source[
                    "enabled"
                ],

                "start_url": source[
                    "start_url"
                ],

                "stored_articles": (
                    stored_counts.get(
                        source["name"],
                        0,
                    )
                ),
            }
        )

    return {
        "success": True,

        "total_configured": len(
            configured_sources
        ),

        "total_enabled": len(
            ENABLED_SOURCES
        ),

        "sources": (
            configured_sources
        ),
    }


# ==========================================================
# MANUAL SCRAPE
# ==========================================================

@app.post(
    "/scrape",
    tags=["Scraping"],
)
def scrape():
    """
    Trigger scraping manually.

    Scrapes every enabled news source and saves
    new articles into SQLite.
    """

    try:

        result = run_scrape()

        if result[
            "status"
        ] == "failed":

            raise HTTPException(
                status_code=(
                    status.HTTP_502_BAD_GATEWAY
                ),
                detail={
                    "message": (
                        "All news sources failed "
                        "during scraping."
                    ),

                    "result": result,
                },
            )

        return {
            "success": True,

            "message": (
                "Scraping completed."
            ),

            "result": result,
        }

    except HTTPException:

        raise

    except Exception as error:

        raise HTTPException(
            status_code=(
                status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            detail={
                "message": (
                    "Scraping could not be completed."
                ),

                "error": str(
                    error
                ),
            },
        ) from error


# ==========================================================
# SCRAPE HISTORY
# ==========================================================

@app.get(
    "/scrape-history",
    tags=["Monitoring"],
)
def scrape_history(
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description=(
            "Number of recent scrape runs"
        ),
    )
):
    """
    Return recent scraper execution history.
    """

    history = get_scrape_history(
        limit=limit
    )

    return {
        "success": True,

        "count": len(
            history
        ),

        "runs": history,
    }


# ==========================================================
# SCRAPE RUN DETAILS
# ==========================================================

@app.get(
    "/scrape-history/{run_id}",
    tags=["Monitoring"],
)
def scrape_run_details(
    run_id: int,
):
    """
    Return source-level statistics for one scrape run.
    """

    history = get_scrape_history(
        limit=100
    )

    matching_run = None

    for run in history:

        if run["id"] == run_id:

            matching_run = run

            break

    if matching_run is None:

        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                f"Scrape run {run_id} "
                "was not found."
            ),
        )

    source_stats = (
        get_source_stats(
            run_id
        )
    )

    return {
        "success": True,

        "run": matching_run,

        "sources": source_stats,
    }


# ==========================================================
# STATISTICS ENDPOINT
# ==========================================================

@app.get(
    "/stats",
    tags=["Monitoring"],
)
def stats():
    """
    Return simple API statistics.
    """

    article_count = (
        get_article_count()
    )

    source_counts = (
        get_article_sources()
    )

    latest_scrape = (
        get_latest_scrape_run()
    )

    return {
        "success": True,

        "total_articles": (
            article_count
        ),

        "source_counts": (
            source_counts
        ),

        "latest_scrape": (
            latest_scrape
        ),
    }


# ==========================================================
# DIRECT EXECUTION
# ==========================================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "app:app",

        host="127.0.0.1",

        port=8000,

        reload=True,
    )