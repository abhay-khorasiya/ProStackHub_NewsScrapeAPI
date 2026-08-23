# ==========================================================
# tests/test_config.py
# Tests for config_loader.py and config.yaml
# ==========================================================

from pathlib import Path

import pytest

from config_loader import (
    ConfigError,
    get_database_path,
    get_enabled_sources,
    get_log_file_path,
    load_config,
)


# ==========================================================
# TEST CONFIG LOAD
# ==========================================================

def test_config_loads_successfully():
    """
    config.yaml should load successfully.
    """

    config = load_config()

    assert isinstance(
        config,
        dict,
    )


# ==========================================================
# TEST REQUIRED SECTIONS
# ==========================================================

def test_required_config_sections_exist():
    """
    All required configuration sections should exist.
    """

    config = load_config()

    required_sections = [
        "scraper",
        "sources",
        "database",
        "logging",
        "scheduler",
    ]

    for section in required_sections:

        assert section in config


# ==========================================================
# TEST SCRAPER CONFIG
# ==========================================================

def test_scraper_config_values():
    """
    Scraper configuration should contain valid values.
    """

    config = load_config()

    scraper = config[
        "scraper"
    ]

    assert scraper[
        "timeout"
    ] > 0

    assert scraper[
        "retries"
    ] >= 0

    assert scraper[
        "retry_delay"
    ] >= 0

    assert scraper[
        "rate_limit"
    ] >= 0

    assert scraper[
        "max_articles_per_source"
    ] > 0

    assert isinstance(
        scraper[
            "user_agent"
        ],
        str,
    )

    assert scraper[
        "user_agent"
    ].strip()


# ==========================================================
# TEST THREE NEWS SOURCES
# ==========================================================

def test_three_news_sources_are_configured():
    """
    Internship task requires three news sources.
    """

    config = load_config()

    sources = config[
        "sources"
    ]

    assert len(
        sources
    ) >= 3


# ==========================================================
# TEST ENABLED SOURCES
# ==========================================================

def test_enabled_sources():
    """
    At least three news sources should currently be enabled.
    """

    config = load_config()

    enabled_sources = (
        get_enabled_sources(
            config
        )
    )

    assert len(
        enabled_sources
    ) >= 3


# ==========================================================
# TEST SOURCE NAMES
# ==========================================================

def test_expected_source_names():
    """
    Confirm configured news source names.
    """

    config = load_config()

    enabled_sources = (
        get_enabled_sources(
            config
        )
    )

    source_names = {
        source["name"]
        for source in enabled_sources
    }

    assert "BBC" in source_names

    assert (
        "The Guardian"
        in source_names
    )

    assert (
        "Al Jazeera"
        in source_names
    )


# ==========================================================
# TEST SOURCE REQUIRED FIELDS
# ==========================================================

def test_source_required_fields():
    """
    Every source should contain the fields required
    by the generic scraper.
    """

    config = load_config()

    required_fields = [
        "name",
        "enabled",
        "base_url",
        "start_url",
        "article_selector",
        "title_selectors",
        "author_selectors",
        "date_selectors",
        "link_attribute",
    ]

    for source in config[
        "sources"
    ]:

        for field in required_fields:

            assert field in source


# ==========================================================
# TEST SOURCE URLS
# ==========================================================

def test_source_urls_are_valid():
    """
    Every source URL should begin with http or https.
    """

    config = load_config()

    for source in config[
        "sources"
    ]:

        assert source[
            "base_url"
        ].startswith(
            (
                "http://",
                "https://",
            )
        )

        assert source[
            "start_url"
        ].startswith(
            (
                "http://",
                "https://",
            )
        )


# ==========================================================
# TEST SELECTOR LISTS
# ==========================================================

def test_source_selector_lists():
    """
    Title, author and date selectors should be lists.
    """

    config = load_config()

    for source in config[
        "sources"
    ]:

        assert isinstance(
            source[
                "title_selectors"
            ],
            list,
        )

        assert isinstance(
            source[
                "author_selectors"
            ],
            list,
        )

        assert isinstance(
            source[
                "date_selectors"
            ],
            list,
        )


# ==========================================================
# TEST DATABASE PATH
# ==========================================================

def test_database_path():
    """
    Database path helper should return a Path object.
    """

    config = load_config()

    database_path = (
        get_database_path(
            config
        )
    )

    assert isinstance(
        database_path,
        Path,
    )

    assert (
        database_path.name
        == "news.db"
    )


# ==========================================================
# TEST LOG FILE PATH
# ==========================================================

def test_log_file_path():
    """
    Log path helper should return scraper.log.
    """

    config = load_config()

    log_path = (
        get_log_file_path(
            config
        )
    )

    assert isinstance(
        log_path,
        Path,
    )

    assert (
        log_path.name
        == "scraper.log"
    )


# ==========================================================
# TEST SCHEDULER CONFIG
# ==========================================================

def test_scheduler_interval():
    """
    Scheduler should be enabled and configured
    for a six-hour interval.
    """

    config = load_config()

    scheduler = config[
        "scheduler"
    ]

    assert (
        scheduler[
            "enabled"
        ]
        is True
    )

    assert (
        scheduler[
            "interval_hours"
        ]
        == 6
    )


# ==========================================================
# TEST INVALID CONFIG FILE
# ==========================================================

def test_missing_config_file_raises_error(
    tmp_path
):
    """
    Loading a missing YAML file should raise ConfigError.
    """

    missing_file = (
        tmp_path
        / "missing.yaml"
    )

    with pytest.raises(
        ConfigError
    ):

        load_config(
            missing_file
        )


# ==========================================================
# TEST INVALID YAML CONTENT
# ==========================================================

def test_invalid_yaml_raises_error(
    tmp_path
):
    """
    Invalid YAML should raise ConfigError.
    """

    invalid_file = (
        tmp_path
        / "invalid.yaml"
    )

    invalid_file.write_text(
        """
        scraper:
          timeout: 15
          invalid: [
        """,
        encoding="utf-8",
    )

    with pytest.raises(
        ConfigError
    ):

        load_config(
            invalid_file
        )


# ==========================================================
# TEST MISSING REQUIRED SECTION
# ==========================================================

def test_missing_required_section_raises_error(
    tmp_path
):
    """
    YAML without required sections should fail validation.
    """

    config_file = (
        tmp_path
        / "incomplete.yaml"
    )

    config_file.write_text(
        """
scraper:
  timeout: 15
  retries: 3
  retry_delay: 2
  rate_limit: 1
  max_articles_per_source: 20
  user_agent: "Test Agent"

sources: []
""",
        encoding="utf-8",
    )

    with pytest.raises(
        ConfigError
    ):

        load_config(
            config_file
        )