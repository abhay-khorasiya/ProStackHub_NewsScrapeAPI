# ==========================================================
# tests/test_scraper.py
# Tests for scraper.py
# ==========================================================

from bs4 import BeautifulSoup

import scraper


# ==========================================================
# SAMPLE SOURCE CONFIG
# ==========================================================

def get_test_source():
    """
    Return a simple source configuration for scraper tests.
    """

    return {
        "name": "Test News",
        "enabled": True,
        "base_url": "https://example.com",
        "start_url": "https://example.com/news",
        "article_selector": "a.article",
        "title_selectors": [
            "h2",
        ],
        "author_selectors": [
            ".author",
        ],
        "date_selectors": [
            "time",
        ],
        "link_attribute": "href",
        "pagination": {
            "enabled": False,
            "max_pages": 1,
        },
    }


# ==========================================================
# TEST NORMALIZE TEXT
# ==========================================================

def test_normalize_text():
    """
    Extra whitespace should be removed.
    """

    result = scraper.normalize_text(
        "   Hello     World   "
    )

    assert result == "Hello World"


# ==========================================================
# TEST EMPTY TEXT
# ==========================================================

def test_normalize_empty_text():
    """
    Empty text should return None.
    """

    assert (
        scraper.normalize_text(
            "   "
        )
        is None
    )

    assert (
        scraper.normalize_text(
            None
        )
        is None
    )


# ==========================================================
# TEST ISO DATE
# ==========================================================

def test_normalize_iso_date():
    """
    ISO date should remain a valid ISO timestamp.
    """

    result = scraper.normalize_date(
        "2026-08-23T10:30:00Z"
    )

    assert result is not None

    assert (
        "2026-08-23T10:30:00"
        in result
    )


# ==========================================================
# TEST SIMPLE DATE
# ==========================================================

def test_normalize_simple_date():
    """
    Common date format should be converted to ISO.
    """

    result = scraper.normalize_date(
        "23 August 2026"
    )

    assert result is not None

    assert (
        result.startswith(
            "2026-08-23"
        )
    )


# ==========================================================
# TEST RELATIVE URL
# ==========================================================

def test_normalize_relative_url():
    """
    Relative URL should become absolute.
    """

    result = scraper.normalize_url(
        "/news/article-1",
        "https://example.com",
    )

    assert (
        result
        == "https://example.com/news/article-1"
    )


# ==========================================================
# TEST ABSOLUTE URL
# ==========================================================

def test_normalize_absolute_url():
    """
    Valid absolute URL should remain valid.
    """

    result = scraper.normalize_url(
        "https://example.com/news/article-1",
        "https://example.com",
    )

    assert (
        result
        == "https://example.com/news/article-1"
    )


# ==========================================================
# TEST URL FRAGMENT REMOVAL
# ==========================================================

def test_url_fragment_removed():
    """
    URL fragment should be removed.
    """

    result = scraper.normalize_url(
        "https://example.com/news/article#section",
        "https://example.com",
    )

    assert (
        result
        == "https://example.com/news/article"
    )


# ==========================================================
# TEST EXTERNAL URL REJECTED
# ==========================================================

def test_external_url_is_rejected():
    """
    Links belonging to another domain should be rejected.
    """

    result = scraper.normalize_url(
        "https://another-site.com/article",
        "https://example.com",
    )

    assert result is None


# ==========================================================
# TEST INVALID LINK TYPE
# ==========================================================

def test_invalid_link_type_is_rejected():
    """
    javascript, mailto and fragment links should be rejected.
    """

    assert (
        scraper.normalize_url(
            "javascript:void(0)",
            "https://example.com",
        )
        is None
    )

    assert (
        scraper.normalize_url(
            "mailto:test@example.com",
            "https://example.com",
        )
        is None
    )

    assert (
        scraper.normalize_url(
            "#section",
            "https://example.com",
        )
        is None
    )


# ==========================================================
# TEST VALID ARTICLE URL
# ==========================================================

def test_valid_article_url():
    """
    Same-domain URLs should be considered valid.
    """

    result = (
        scraper.is_valid_article_url(
            "https://example.com/news/story",
            "https://example.com",
        )
    )

    assert result is True


# ==========================================================
# TEST SUBDOMAIN ARTICLE URL
# ==========================================================

def test_subdomain_article_url():
    """
    Subdomains of configured source should be accepted.
    """

    result = (
        scraper.is_valid_article_url(
            "https://news.example.com/story",
            "https://example.com",
        )
    )

    assert result is True


# ==========================================================
# TEST TITLE EXTRACTION
# ==========================================================

def test_extract_title():
    """
    Title should be extracted using CSS selector.
    """

    html = """
    <a class="article" href="/story">
        <h2>Python 3.14 Released Today</h2>
    </a>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article = soup.select_one(
        "a.article"
    )

    result = scraper.extract_title(
        article,
        ["h2"],
    )

    assert (
        result
        == "Python 3.14 Released Today"
    )


# ==========================================================
# TEST TITLE FALLBACK
# ==========================================================

def test_extract_title_fallback():
    """
    Link text should be used when title selector is missing.
    """

    html = """
    <a class="article" href="/story">
        Breaking Technology News Today
    </a>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article = soup.select_one(
        "a.article"
    )

    result = scraper.extract_title(
        article,
        ["h2"],
    )

    assert (
        result
        == "Breaking Technology News Today"
    )


# ==========================================================
# TEST AUTHOR EXTRACTION
# ==========================================================

def test_extract_author():
    """
    Author should be extracted from configured selector.
    """

    html = """
    <div>
        <span class="author">
            John Smith
        </span>
    </div>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    result = scraper.extract_author(
        soup,
        [".author"],
    )

    assert result == "John Smith"


# ==========================================================
# TEST DATE EXTRACTION
# ==========================================================

def test_extract_date():
    """
    Datetime attribute should be preferred.
    """

    html = """
    <div>
        <time datetime="2026-08-23T08:00:00Z">
            23 August 2026
        </time>
    </div>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    result = scraper.extract_date(
        soup,
        ["time"],
    )

    assert result is not None

    assert (
        "2026-08-23T08:00:00"
        in result
    )


# ==========================================================
# TEST META AUTHOR
# ==========================================================

def test_extract_author_from_meta():
    """
    Author meta tag should be detected.
    """

    html = """
    <html>
        <head>
            <meta
                name="author"
                content="Jane Doe"
            >
        </head>
    </html>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    result = (
        scraper.extract_author_from_meta(
            soup
        )
    )

    assert result == "Jane Doe"


# ==========================================================
# TEST META DATE
# ==========================================================

def test_extract_date_from_meta():
    """
    Published date meta tag should be detected.
    """

    html = """
    <html>
        <head>
            <meta
                property="article:published_time"
                content="2026-08-23T09:00:00Z"
            >
        </head>
    </html>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    result = (
        scraper.extract_date_from_meta(
            soup
        )
    )

    assert result is not None

    assert (
        "2026-08-23T09:00:00"
        in result
    )


# ==========================================================
# TEST JSON-LD
# ==========================================================

def test_extract_json_ld_metadata():
    """
    JSON-LD author and published date should be extracted.
    """

    html = """
    <html>
        <head>
            <script type="application/ld+json">
            {
                "@type": "NewsArticle",
                "author": {
                    "@type": "Person",
                    "name": "Test Reporter"
                },
                "datePublished": "2026-08-23T07:30:00Z"
            }
            </script>
        </head>
    </html>
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    author, published_at = (
        scraper.extract_json_ld_metadata(
            soup
        )
    )

    assert (
        author
        == "Test Reporter"
    )

    assert published_at is not None

    assert (
        "2026-08-23T07:30:00"
        in published_at
    )


# ==========================================================
# TEST PAGE ARTICLE EXTRACTION
# ==========================================================

def test_extract_articles_from_page():
    """
    Articles should be extracted from listing HTML.
    """

    source_config = (
        get_test_source()
    )

    html = """
    <html>
        <body>

            <a
                class="article"
                href="/article-1"
            >
                <h2>
                    Python Programming Continues to Grow
                </h2>

                <span class="author">
                    Alice Reporter
                </span>

                <time
                    datetime="2026-08-23T10:00:00Z"
                >
                    Today
                </time>
            </a>

            <a
                class="article"
                href="/article-2"
            >
                <h2>
                    Artificial Intelligence News Update
                </h2>

                <span class="author">
                    Bob Reporter
                </span>

                <time
                    datetime="2026-08-23T11:00:00Z"
                >
                    Today
                </time>
            </a>

        </body>
    </html>
    """

    seen_urls = set()

    articles, soup = (
        scraper.extract_articles_from_page(
            html=html,
            source_config=source_config,
            seen_urls=seen_urls,
            remaining_limit=20,
        )
    )

    assert (
        len(articles)
        == 2
    )

    assert (
        articles[0]["source"]
        == "Test News"
    )

    assert (
        articles[0]["url"]
        == "https://example.com/article-1"
    )

    assert (
        articles[0]["author"]
        == "Alice Reporter"
    )

    assert (
        len(seen_urls)
        == 2
    )


# ==========================================================
# TEST DUPLICATE URL HANDLING
# ==========================================================

def test_duplicate_urls_are_skipped():
    """
    Same URL should only be extracted once.
    """

    source_config = (
        get_test_source()
    )

    html = """
    <html>
        <body>

            <a
                class="article"
                href="/same-article"
            >
                <h2>
                    First Version of Duplicate News
                </h2>
            </a>

            <a
                class="article"
                href="/same-article"
            >
                <h2>
                    Second Version of Duplicate News
                </h2>
            </a>

        </body>
    </html>
    """

    seen_urls = set()

    articles, soup = (
        scraper.extract_articles_from_page(
            html=html,
            source_config=source_config,
            seen_urls=seen_urls,
            remaining_limit=20,
        )
    )

    assert (
        len(articles)
        == 1
    )

    assert (
        len(seen_urls)
        == 1
    )


# ==========================================================
# TEST ARTICLE LIMIT
# ==========================================================

def test_article_limit():
    """
    remaining_limit should limit extracted articles.
    """

    source_config = (
        get_test_source()
    )

    html = """
    <html>
        <body>

            <a class="article" href="/1">
                <h2>First Long Enough News Article</h2>
            </a>

            <a class="article" href="/2">
                <h2>Second Long Enough News Article</h2>
            </a>

            <a class="article" href="/3">
                <h2>Third Long Enough News Article</h2>
            </a>

        </body>
    </html>
    """

    articles, soup = (
        scraper.extract_articles_from_page(
            html=html,
            source_config=source_config,
            seen_urls=set(),
            remaining_limit=2,
        )
    )

    assert (
        len(articles)
        == 2
    )


# ==========================================================
# TEST URL TEMPLATE PAGINATION
# ==========================================================

def test_pagination_url_template():
    """
    Pagination URL template should create next page URL.
    """

    source_config = (
        get_test_source()
    )

    source_config[
        "pagination"
    ] = {
        "enabled": True,
        "max_pages": 3,
        "url_template": (
            "https://example.com/news?page={page}"
        ),
    }

    soup = BeautifulSoup(
        "<html></html>",
        "html.parser",
    )

    result = (
        scraper.get_next_page_url(
            soup=soup,
            source_config=source_config,
            current_page=1,
        )
    )

    assert (
        result
        == "https://example.com/news?page=2"
    )


# ==========================================================
# TEST DISABLED PAGINATION
# ==========================================================

def test_disabled_pagination():
    """
    Disabled pagination should return None.
    """

    source_config = (
        get_test_source()
    )

    soup = BeautifulSoup(
        "<html></html>",
        "html.parser",
    )

    result = (
        scraper.get_next_page_url(
            soup=soup,
            source_config=source_config,
            current_page=1,
        )
    )

    assert result is None


# ==========================================================
# TEST SCRAPE SOURCE WITHOUT NETWORK
# ==========================================================

def test_scrape_source(
    monkeypatch
):
    """
    scrape_source() should work with mocked HTML
    without making real HTTP requests.
    """

    source_config = (
        get_test_source()
    )

    html = """
    <html>
        <body>

            <a
                class="article"
                href="/article-1"
            >
                <h2>
                    Python Backend Development News
                </h2>

                <span class="author">
                    Test Author One
                </span>

                <time
                    datetime="2026-08-23T10:00:00Z"
                >
                    Today
                </time>
            </a>

            <a
                class="article"
                href="/article-2"
            >
                <h2>
                    FastAPI Development News Today
                </h2>

                <span class="author">
                    Test Author Two
                </span>

                <time
                    datetime="2026-08-23T11:00:00Z"
                >
                    Today
                </time>
            </a>

        </body>
    </html>
    """

    # ------------------------------------------------------
    # MOCK PAGE DOWNLOAD
    # ------------------------------------------------------

    def fake_fetch_page(url):
        return html

    monkeypatch.setattr(
        scraper,
        "fetch_page",
        fake_fetch_page,
    )

    # ------------------------------------------------------
    # SKIP REAL ARTICLE DETAIL REQUESTS
    # ------------------------------------------------------

    def fake_enrich(
        article,
        source_config,
    ):
        return article

    monkeypatch.setattr(
        scraper,
        "enrich_article_metadata",
        fake_enrich,
    )

    articles = (
        scraper.scrape_source(
            source_config
        )
    )

    assert (
        len(articles)
        == 2
    )

    assert (
        articles[0]["source"]
        == "Test News"
    )

    assert (
        articles[1]["source"]
        == "Test News"
    )


# ==========================================================
# TEST SCRAPE SOURCE FAILURE
# ==========================================================

def test_scrape_source_raises_when_no_articles(
    monkeypatch
):
    """
    scrape_source() should fail when no valid articles exist.
    """

    source_config = (
        get_test_source()
    )

    def fake_fetch_page(url):
        return """
        <html>
            <body>
                <h1>No Articles Here</h1>
            </body>
        </html>
        """

    monkeypatch.setattr(
        scraper,
        "fetch_page",
        fake_fetch_page,
    )

    try:

        scraper.scrape_source(
            source_config
        )

        assert False

    except RuntimeError as error:

        assert (
            "No articles extracted"
            in str(error)
        )