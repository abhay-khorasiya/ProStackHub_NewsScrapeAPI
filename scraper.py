# ==========================================================
# scraper.py
# Config-driven news scraper for NewsScrape API
# ==========================================================

import json
import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Tag

from config_loader import (
    get_enabled_sources,
    get_log_file_path,
    load_config,
)

from database import (
    finish_scrape_run,
    initialize_database,
    record_source_stats,
    save_articles,
    start_scrape_run,
)


# ==========================================================
# CONFIGURATION
# ==========================================================

CONFIG = load_config()

SCRAPER_CONFIG = CONFIG["scraper"]

ENABLED_SOURCES = get_enabled_sources(
    CONFIG
)


# ==========================================================
# LOGGING
# ==========================================================

LOG_FILE = get_log_file_path(
    CONFIG
)

LOG_FILE.parent.mkdir(
    parents=True,
    exist_ok=True,
)


logger = logging.getLogger(
    "newscrape"
)

logger.setLevel(
    getattr(
        logging,
        CONFIG["logging"]["level"].upper(),
        logging.INFO,
    )
)


if not logger.handlers:

    # ------------------------------------------------------
    # FILE LOGGER
    # ------------------------------------------------------

    file_handler = logging.FileHandler(
        LOG_FILE,
        encoding="utf-8",
    )

    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        )
    )

    logger.addHandler(
        file_handler
    )

    # ------------------------------------------------------
    # CONSOLE LOGGER
    # ------------------------------------------------------

    console_handler = logging.StreamHandler()

    console_handler.setFormatter(
        logging.Formatter(
            "%(levelname)s | %(message)s"
        )
    )

    logger.addHandler(
        console_handler
    )


# ==========================================================
# REQUEST SESSION
# ==========================================================

SESSION = requests.Session()

SESSION.headers.update(
    {
        "User-Agent": SCRAPER_CONFIG["user_agent"],
        "Accept": (
            "text/html,"
            "application/xhtml+xml,"
            "application/xml;q=0.9,"
            "*/*;q=0.8"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
    }
)


# ==========================================================
# HELPER: CURRENT UTC TIME
# ==========================================================

def utc_now() -> str:
    """
    Return current UTC time in ISO format.
    """

    return datetime.now(
        timezone.utc
    ).isoformat()


# ==========================================================
# HELPER: NORMALIZE TEXT
# ==========================================================

def normalize_text(
    value: str | None
) -> str | None:
    """
    Normalize whitespace in text.

    Returns None when text is empty.
    """

    if value is None:

        return None

    normalized = " ".join(
        value.split()
    ).strip()

    if not normalized:

        return None

    return normalized


# ==========================================================
# HELPER: NORMALIZE DATE
# ==========================================================

def normalize_date(
    value: str | None
) -> str | None:
    """
    Attempt to normalize common date formats into
    ISO 8601 format.

    Unknown formats are returned as cleaned strings.
    """

    value = normalize_text(
        value
    )

    if not value:

        return None

    # ------------------------------------------------------
    # ISO DATE
    # ------------------------------------------------------

    try:

        iso_value = value.replace(
            "Z",
            "+00:00",
        )

        parsed = datetime.fromisoformat(
            iso_value
        )

        if parsed.tzinfo is None:

            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

        return parsed.isoformat()

    except ValueError:

        pass

    # ------------------------------------------------------
    # RFC / EMAIL STYLE DATE
    # ------------------------------------------------------

    try:

        parsed = parsedate_to_datetime(
            value
        )

        if parsed.tzinfo is None:

            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

        return parsed.isoformat()

    except (
        TypeError,
        ValueError,
        OverflowError,
    ):

        pass

    # ------------------------------------------------------
    # COMMON FORMATS
    # ------------------------------------------------------

    common_formats = [
        "%Y-%m-%d",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
        "%b %d, %Y",
    ]

    for date_format in common_formats:

        try:

            parsed = datetime.strptime(
                value,
                date_format,
            )

            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

            return parsed.isoformat()

        except ValueError:

            continue

    # Unknown format.
    # Keep original cleaned value instead of losing it.

    return value


# ==========================================================
# RATE LIMIT
# ==========================================================

def wait_for_rate_limit() -> None:
    """
    Wait between HTTP requests.

    Rate limit duration comes from config.yaml.
    """

    delay = float(
        SCRAPER_CONFIG.get(
            "rate_limit",
            1,
        )
    )

    if delay > 0:

        time.sleep(
            delay
        )


# ==========================================================
# HTTP REQUEST WITH RETRIES
# ==========================================================

def fetch_page(
    url: str
) -> str:
    """
    Fetch HTML from a URL using retry logic.

    Raises requests.RequestException if all attempts fail.
    """

    timeout = float(
        SCRAPER_CONFIG.get(
            "timeout",
            15,
        )
    )

    retries = int(
        SCRAPER_CONFIG.get(
            "retries",
            3,
        )
    )

    retry_delay = float(
        SCRAPER_CONFIG.get(
            "retry_delay",
            2,
        )
    )

    total_attempts = retries + 1

    last_error: Exception | None = None

    for attempt in range(
        1,
        total_attempts + 1,
    ):

        try:

            logger.info(
                "Fetching %s "
                "(attempt %s/%s)",
                url,
                attempt,
                total_attempts,
            )

            wait_for_rate_limit()

            response = SESSION.get(
                url,
                timeout=timeout,
                allow_redirects=True,
            )

            # Retry server-side and rate-limit errors
            if response.status_code in {
                429,
                500,
                502,
                503,
                504,
            }:

                raise requests.HTTPError(
                    (
                        f"HTTP "
                        f"{response.status_code}"
                    ),
                    response=response,
                )

            response.raise_for_status()

            if not response.encoding:

                response.encoding = (
                    response.apparent_encoding
                )

            return response.text

        except requests.RequestException as error:

            last_error = error

            logger.warning(
                "Request failed for %s: %s",
                url,
                error,
            )

            if attempt < total_attempts:

                logger.info(
                    "Retrying in %s seconds...",
                    retry_delay,
                )

                time.sleep(
                    retry_delay
                )

    if isinstance(
        last_error,
        requests.RequestException,
    ):

        raise last_error

    raise requests.RequestException(
        f"Unable to fetch URL: {url}"
    )


# ==========================================================
# URL VALIDATION
# ==========================================================

def is_valid_article_url(
    url: str,
    base_url: str,
) -> bool:
    """
    Validate an article URL.

    Only HTTP/HTTPS URLs belonging to the configured
    news domain are accepted.
    """

    try:

        parsed_url = urlparse(
            url
        )

        parsed_base = urlparse(
            base_url
        )

    except ValueError:

        return False

    if parsed_url.scheme not in {
        "http",
        "https",
    }:

        return False

    if not parsed_url.netloc:

        return False

    article_host = (
        parsed_url.netloc
        .lower()
        .removeprefix("www.")
    )

    base_host = (
        parsed_base.netloc
        .lower()
        .removeprefix("www.")
    )

    if article_host == base_host:

        return True

    if article_host.endswith(
        "." + base_host
    ):

        return True

    return False


# ==========================================================
# BUILD ABSOLUTE URL
# ==========================================================

def normalize_url(
    url: str | None,
    base_url: str,
) -> str | None:
    """
    Convert relative URLs into absolute URLs.
    """

    url = normalize_text(
        url
    )

    if not url:

        return None

    lowered = url.lower()

    if lowered.startswith(
        (
            "javascript:",
            "mailto:",
            "tel:",
            "#",
        )
    ):

        return None

    absolute_url = urljoin(
        base_url,
        url,
    )

    # Remove URL fragments
    parsed = urlparse(
        absolute_url
    )

    cleaned_url = parsed._replace(
        fragment=""
    ).geturl()

    if not is_valid_article_url(
        cleaned_url,
        base_url,
    ):

        return None

    return cleaned_url


# ==========================================================
# FIND FIRST MATCHING ELEMENT
# ==========================================================

def find_first_selector(
    container: Tag | BeautifulSoup,
    selectors: list[str],
) -> Tag | None:
    """
    Return the first element matching any CSS selector.
    """

    for selector in selectors:

        try:

            element = container.select_one(
                selector
            )

        except Exception:

            continue

        if element:

            return element

    return None


# ==========================================================
# EXTRACT TITLE
# ==========================================================

def extract_title(
    article_element: Tag,
    selectors: list[str],
) -> str | None:
    """
    Extract article title.
    """

    title_element = find_first_selector(
        article_element,
        selectors,
    )

    if title_element:

        title = normalize_text(
            title_element.get_text(
                " ",
                strip=True,
            )
        )

        if title:

            return title

    # Fallback to text inside the article link
    fallback = normalize_text(
        article_element.get_text(
            " ",
            strip=True,
        )
    )

    if fallback:

        return fallback

    return None


# ==========================================================
# EXTRACT AUTHOR
# ==========================================================

def extract_author(
    container: Tag | BeautifulSoup,
    selectors: list[str],
) -> str | None:
    """
    Extract author from selectors.
    """

    author_element = find_first_selector(
        container,
        selectors,
    )

    if not author_element:

        return None

    return normalize_text(
        author_element.get_text(
            " ",
            strip=True,
        )
    )


# ==========================================================
# EXTRACT DATE
# ==========================================================

def extract_date(
    container: Tag | BeautifulSoup,
    selectors: list[str],
) -> str | None:
    """
    Extract publication date.
    """

    date_element = find_first_selector(
        container,
        selectors,
    )

    if not date_element:

        return None

    # Prefer datetime attribute when available
    date_value = date_element.get(
        "datetime"
    )

    if not date_value:

        date_value = date_element.get_text(
            " ",
            strip=True,
        )

    return normalize_date(
        date_value
    )


# ==========================================================
# META TAG AUTHOR
# ==========================================================

def extract_author_from_meta(
    soup: BeautifulSoup
) -> str | None:
    """
    Try common metadata fields for article author.
    """

    selectors = [
        "meta[name='author']",
        "meta[property='article:author']",
        "meta[name='byl']",
    ]

    for selector in selectors:

        meta = soup.select_one(
            selector
        )

        if meta:

            content = normalize_text(
                meta.get(
                    "content"
                )
            )

            if content:

                return content

    return None


# ==========================================================
# META TAG DATE
# ==========================================================

def extract_date_from_meta(
    soup: BeautifulSoup
) -> str | None:
    """
    Try common metadata fields for article publication date.
    """

    selectors = [
        "meta[property='article:published_time']",
        "meta[name='article:published_time']",
        "meta[name='pubdate']",
        "meta[name='publish-date']",
        "meta[name='date']",
        "meta[itemprop='datePublished']",
    ]

    for selector in selectors:

        meta = soup.select_one(
            selector
        )

        if meta:

            value = (
                meta.get("content")
                or meta.get("datetime")
            )

            value = normalize_date(
                value
            )

            if value:

                return value

    return None


# ==========================================================
# JSON-LD METADATA
# ==========================================================

def extract_json_ld_metadata(
    soup: BeautifulSoup
) -> tuple[str | None, str | None]:
    """
    Try to extract author and datePublished from JSON-LD.
    """

    author = None
    published_at = None

    scripts = soup.find_all(
        "script",
        attrs={
            "type": "application/ld+json"
        },
    )

    for script in scripts:

        raw_data = script.string

        if not raw_data:

            continue

        try:

            data = json.loads(
                raw_data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ):

            continue

        items: list[Any]

        if isinstance(
            data,
            list,
        ):

            items = data

        else:

            items = [
                data
            ]

        while items:

            item = items.pop(
                0
            )

            if not isinstance(
                item,
                dict,
            ):

                continue

            graph = item.get(
                "@graph"
            )

            if isinstance(
                graph,
                list,
            ):

                items.extend(
                    graph
                )

            # ----------------------------------------------
            # DATE
            # ----------------------------------------------

            if not published_at:

                date_value = item.get(
                    "datePublished"
                )

                if date_value:

                    published_at = normalize_date(
                        str(date_value)
                    )

            # ----------------------------------------------
            # AUTHOR
            # ----------------------------------------------

            if not author:

                author_data = item.get(
                    "author"
                )

                if isinstance(
                    author_data,
                    dict,
                ):

                    author = normalize_text(
                        author_data.get(
                            "name"
                        )
                    )

                elif isinstance(
                    author_data,
                    list,
                ):

                    names = []

                    for author_item in author_data:

                        if isinstance(
                            author_item,
                            dict,
                        ):

                            name = normalize_text(
                                author_item.get(
                                    "name"
                                )
                            )

                            if name:

                                names.append(
                                    name
                                )

                        elif isinstance(
                            author_item,
                            str,
                        ):

                            name = normalize_text(
                                author_item
                            )

                            if name:

                                names.append(
                                    name
                                )

                    if names:

                        author = ", ".join(
                            names
                        )

                elif isinstance(
                    author_data,
                    str,
                ):

                    author = normalize_text(
                        author_data
                    )

            if author and published_at:

                return (
                    author,
                    published_at,
                )

    return (
        author,
        published_at,
    )


# ==========================================================
# ENRICH ARTICLE METADATA
# ==========================================================

def enrich_article_metadata(
    article: dict[str, Any],
    source_config: dict[str, Any],
) -> dict[str, Any]:
    """
    Visit an article page when author or published date
    is missing from the listing page.
    """

    if (
        article.get("author")
        and article.get("published_at")
    ):

        return article

    url = article["url"]

    try:

        html = fetch_page(
            url
        )

    except requests.RequestException as error:

        logger.warning(
            "Could not enrich metadata for %s: %s",
            url,
            error,
        )

        return article

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    # ------------------------------------------------------
    # CONFIG-BASED AUTHOR
    # ------------------------------------------------------

    if not article.get(
        "author"
    ):

        article["author"] = extract_author(
            soup,
            source_config.get(
                "author_selectors",
                [],
            ),
        )

    # ------------------------------------------------------
    # CONFIG-BASED DATE
    # ------------------------------------------------------

    if not article.get(
        "published_at"
    ):

        article["published_at"] = extract_date(
            soup,
            source_config.get(
                "date_selectors",
                [],
            ),
        )

    # ------------------------------------------------------
    # META FALLBACKS
    # ------------------------------------------------------

    if not article.get(
        "author"
    ):

        article["author"] = (
            extract_author_from_meta(
                soup
            )
        )

    if not article.get(
        "published_at"
    ):

        article["published_at"] = (
            extract_date_from_meta(
                soup
            )
        )

    # ------------------------------------------------------
    # JSON-LD FALLBACK
    # ------------------------------------------------------

    if (
        not article.get("author")
        or not article.get(
            "published_at"
        )
    ):

        json_author, json_date = (
            extract_json_ld_metadata(
                soup
            )
        )

        if not article.get(
            "author"
        ):

            article["author"] = (
                json_author
            )

        if not article.get(
            "published_at"
        ):

            article["published_at"] = (
                json_date
            )

    return article


# ==========================================================
# GET NEXT PAGE URL
# ==========================================================

def get_next_page_url(
    soup: BeautifulSoup,
    source_config: dict[str, Any],
    current_page: int,
) -> str | None:
    """
    Return next pagination URL when pagination is configured.

    Supports:
        url_template
        next_page_selector
    """

    pagination = source_config.get(
        "pagination",
        {},
    )

    if not pagination.get(
        "enabled",
        False,
    ):

        return None

    max_pages = int(
        pagination.get(
            "max_pages",
            1,
        )
    )

    if current_page >= max_pages:

        return None

    # ------------------------------------------------------
    # URL TEMPLATE
    # Example:
    # https://example.com/news?page={page}
    # ------------------------------------------------------

    url_template = pagination.get(
        "url_template"
    )

    if url_template:

        try:

            return url_template.format(
                page=current_page + 1
            )

        except (
            KeyError,
            ValueError,
        ):

            logger.warning(
                "Invalid pagination URL template "
                "for %s",
                source_config["name"],
            )

            return None

    # ------------------------------------------------------
    # NEXT BUTTON SELECTOR
    # ------------------------------------------------------

    next_selector = pagination.get(
        "next_page_selector"
    )

    if next_selector:

        try:

            next_element = soup.select_one(
                next_selector
            )

        except Exception:

            next_element = None

        if not next_element:

            return None

        href = next_element.get(
            "href"
        )

        return normalize_url(
            href,
            source_config["base_url"],
        )

    return None


# ==========================================================
# EXTRACT ARTICLES FROM ONE PAGE
# ==========================================================

def extract_articles_from_page(
    html: str,
    source_config: dict[str, Any],
    seen_urls: set[str],
    remaining_limit: int,
) -> tuple[
    list[dict[str, Any]],
    BeautifulSoup,
]:
    """
    Extract article records from a news listing page.
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article_selector = (
        source_config[
            "article_selector"
        ]
    )

    article_elements = soup.select(
        article_selector
    )

    articles = []

    for element in article_elements:

        if len(articles) >= remaining_limit:

            break

        if not isinstance(
            element,
            Tag,
        ):

            continue

        # --------------------------------------------------
        # URL
        # --------------------------------------------------

        link_attribute = source_config.get(
            "link_attribute",
            "href",
        )

        href = element.get(
            link_attribute
        )

        url = normalize_url(
            href,
            source_config["base_url"],
        )

        if not url:

            continue

        if url in seen_urls:

            continue

        # --------------------------------------------------
        # TITLE
        # --------------------------------------------------

        title = extract_title(
            element,
            source_config.get(
                "title_selectors",
                [],
            ),
        )

        if not title:

            continue

        # Ignore extremely short navigation-like text
        if len(title) < 15:

            continue

        # --------------------------------------------------
        # AUTHOR
        # --------------------------------------------------

        author = extract_author(
            element,
            source_config.get(
                "author_selectors",
                [],
            ),
        )

        # --------------------------------------------------
        # DATE
        # --------------------------------------------------

        published_at = extract_date(
            element,
            source_config.get(
                "date_selectors",
                [],
            ),
        )

        # --------------------------------------------------
        # ARTICLE OBJECT
        # --------------------------------------------------

        article = {
            "title": title,
            "author": author,
            "published_at": published_at,
            "url": url,
            "source": source_config["name"],
            "scraped_at": utc_now(),
        }

        seen_urls.add(
            url
        )

        articles.append(
            article
        )

    return (
        articles,
        soup,
    )


# ==========================================================
# SCRAPE ONE NEWS SOURCE
# ==========================================================

def scrape_source(
    source_config: dict[str, Any]
) -> list[dict[str, Any]]:
    """
    Scrape up to the configured maximum number of articles
    from one news source.
    """

    source_name = source_config[
        "name"
    ]

    max_articles = int(
        SCRAPER_CONFIG[
            "max_articles_per_source"
        ]
    )

    logger.info(
        "=" * 60
    )

    logger.info(
        "Starting source: %s",
        source_name,
    )

    current_url = source_config[
        "start_url"
    ]

    current_page = 1

    seen_urls: set[str] = set()

    articles: list[
        dict[str, Any]
    ] = []

    while (
        current_url
        and len(articles) < max_articles
    ):

        logger.info(
            "%s | page %s | %s",
            source_name,
            current_page,
            current_url,
        )

        html = fetch_page(
            current_url
        )

        remaining_limit = (
            max_articles
            - len(articles)
        )

        page_articles, soup = (
            extract_articles_from_page(
                html=html,
                source_config=source_config,
                seen_urls=seen_urls,
                remaining_limit=remaining_limit,
            )
        )

        logger.info(
            "%s | extracted %s article(s) "
            "from page %s",
            source_name,
            len(page_articles),
            current_page,
        )

        articles.extend(
            page_articles
        )

        if len(articles) >= max_articles:

            break

        next_url = get_next_page_url(
            soup=soup,
            source_config=source_config,
            current_page=current_page,
        )

        if not next_url:

            break

        if next_url == current_url:

            break

        current_url = next_url

        current_page += 1

    if not articles:

        raise RuntimeError(
            (
                f"No articles extracted from "
                f"{source_name}. "
                f"The site's HTML selectors may "
                f"have changed or the request "
                f"may have been blocked."
            )
        )

    # ------------------------------------------------------
    # ARTICLE DETAIL METADATA
    # ------------------------------------------------------

    logger.info(
        "%s | enriching article metadata",
        source_name,
    )

    enriched_articles = []

    for index, article in enumerate(
        articles,
        start=1,
    ):

        logger.info(
            "%s | metadata %s/%s",
            source_name,
            index,
            len(articles),
        )

        enriched = enrich_article_metadata(
            article,
            source_config,
        )

        enriched_articles.append(
            enriched
        )

    logger.info(
        "%s | completed with %s article(s)",
        source_name,
        len(enriched_articles),
    )

    return enriched_articles


# ==========================================================
# SCRAPE ALL ENABLED SOURCES
# ==========================================================

def run_scrape() -> dict[str, Any]:
    """
    Run scraping for every enabled source.

    Saves articles into SQLite and records scrape run
    statistics.
    """

    initialize_database()

    enabled_sources = get_enabled_sources(
        CONFIG
    )

    if not enabled_sources:

        raise RuntimeError(
            "No enabled news sources found."
        )

    run_id = start_scrape_run()

    logger.info(
        "=" * 60
    )

    logger.info(
        "NewsScrape run started | run_id=%s",
        run_id,
    )

    logger.info(
        "Enabled sources: %s",
        len(enabled_sources),
    )

    total_scraped = 0

    total_new = 0

    total_duplicates = 0

    failed_sources = 0

    source_results = []

    run_errors = []

    # ------------------------------------------------------
    # SCRAPE EACH SOURCE
    # ------------------------------------------------------

    for source_config in enabled_sources:

        source_name = source_config[
            "name"
        ]

        try:

            articles = scrape_source(
                source_config
            )

            save_result = save_articles(
                articles
            )

            scraped_count = len(
                articles
            )

            new_count = save_result[
                "new_articles"
            ]

            duplicate_count = save_result[
                "duplicates"
            ]

            failed_articles = save_result[
                "failed"
            ]

            source_success = (
                failed_articles == 0
            )

            source_error = None

            if failed_articles > 0:

                source_success = False

                source_error = (
                    f"{failed_articles} article(s) "
                    f"could not be saved."
                )

                failed_sources += 1

                run_errors.append(
                    (
                        f"{source_name}: "
                        f"{source_error}"
                    )
                )

            total_scraped += (
                scraped_count
            )

            total_new += (
                new_count
            )

            total_duplicates += (
                duplicate_count
            )

            record_source_stats(
                run_id=run_id,
                source=source_name,
                scraped_count=scraped_count,
                new_count=new_count,
                duplicate_count=duplicate_count,
                success=source_success,
                error_message=source_error,
            )

            result = {
                "source": source_name,
                "success": source_success,
                "scraped": scraped_count,
                "new_articles": new_count,
                "duplicates": duplicate_count,
                "failed_articles": (
                    failed_articles
                ),
            }

            source_results.append(
                result
            )

            logger.info(
                (
                    "%s | scraped=%s | "
                    "new=%s | duplicates=%s | "
                    "failed=%s"
                ),
                source_name,
                scraped_count,
                new_count,
                duplicate_count,
                failed_articles,
            )

        except Exception as error:

            failed_sources += 1

            error_message = str(
                error
            )

            run_errors.append(
                (
                    f"{source_name}: "
                    f"{error_message}"
                )
            )

            logger.exception(
                "Source failed: %s",
                source_name,
            )

            record_source_stats(
                run_id=run_id,
                source=source_name,
                scraped_count=0,
                new_count=0,
                duplicate_count=0,
                success=False,
                error_message=error_message,
            )

            source_results.append(
                {
                    "source": source_name,
                    "success": False,
                    "scraped": 0,
                    "new_articles": 0,
                    "duplicates": 0,
                    "failed_articles": 0,
                    "error": error_message,
                }
            )

    # ------------------------------------------------------
    # FINISH RUN
    # ------------------------------------------------------

    combined_error = None

    if run_errors:

        combined_error = " | ".join(
            run_errors
        )

    finish_scrape_run(
        run_id=run_id,
        total_scraped=total_scraped,
        new_articles=total_new,
        duplicates=total_duplicates,
        failed_sources=failed_sources,
        total_sources=len(
            enabled_sources
        ),
        error_message=combined_error,
    )

    if failed_sources == 0:

        status = "success"

    elif failed_sources < len(
        enabled_sources
    ):

        status = "partial_success"

    else:

        status = "failed"

    final_result = {
        "run_id": run_id,
        "status": status,
        "total_sources": len(
            enabled_sources
        ),
        "failed_sources": (
            failed_sources
        ),
        "total_scraped": (
            total_scraped
        ),
        "new_articles": (
            total_new
        ),
        "duplicates": (
            total_duplicates
        ),
        "sources": source_results,
    }

    logger.info(
        "=" * 60
    )

    logger.info(
        "NewsScrape run completed"
    )

    logger.info(
        "Status: %s",
        status,
    )

    logger.info(
        "Total scraped: %s",
        total_scraped,
    )

    logger.info(
        "New articles: %s",
        total_new,
    )

    logger.info(
        "Duplicates: %s",
        total_duplicates,
    )

    logger.info(
        "Failed sources: %s",
        failed_sources,
    )

    logger.info(
        "=" * 60
    )

    return final_result


# ==========================================================
# DIRECT EXECUTION
# ==========================================================

if __name__ == "__main__":

    print()
    print("=" * 65)
    print("NewsScrape API - Manual Scraper Test")
    print("=" * 65)

    print(
        f"Configured sources: "
        f"{len(ENABLED_SOURCES)}"
    )

    for source in ENABLED_SOURCES:

        print(
            f"  - {source['name']}"
        )

    print()
    print(
        "Starting scraping..."
    )

    print(
        "This can take a few minutes because "
        "rate limiting is enabled."
    )

    print()

    try:

        result = run_scrape()

        print()
        print("=" * 65)
        print("SCRAPING RESULT")
        print("=" * 65)

        print(
            f"Run ID        : "
            f"{result['run_id']}"
        )

        print(
            f"Status        : "
            f"{result['status']}"
        )

        print(
            f"Sources       : "
            f"{result['total_sources']}"
        )

        print(
            f"Failed Sources: "
            f"{result['failed_sources']}"
        )

        print(
            f"Total Scraped : "
            f"{result['total_scraped']}"
        )

        print(
            f"New Articles  : "
            f"{result['new_articles']}"
        )

        print(
            f"Duplicates    : "
            f"{result['duplicates']}"
        )

        print()

        print("Per-source results:")

        for source_result in result[
            "sources"
        ]:

            print()

            print(
                f"Source     : "
                f"{source_result['source']}"
            )

            print(
                f"Success    : "
                f"{source_result['success']}"
            )

            print(
                f"Scraped    : "
                f"{source_result['scraped']}"
            )

            print(
                f"New        : "
                f"{source_result['new_articles']}"
            )

            print(
                f"Duplicates : "
                f"{source_result['duplicates']}"
            )

            if source_result.get(
                "error"
            ):

                print(
                    f"Error      : "
                    f"{source_result['error']}"
                )

        print()
        print("=" * 65)

    except Exception as error:

        print()
        print("=" * 65)
        print("SCRAPING FAILED")
        print("=" * 65)

        print(
            f"Error: {error}"
        )

        print("=" * 65)