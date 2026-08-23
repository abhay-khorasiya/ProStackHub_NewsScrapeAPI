# ==========================================================
# config_loader.py
# Load and validate the NewsScrape API YAML configuration
# ==========================================================

from pathlib import Path
from typing import Any

import yaml


# ----------------------------------------------------------
# PROJECT PATHS
# ----------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

CONFIG_FILE = BASE_DIR / "config.yaml"


# ----------------------------------------------------------
# CUSTOM CONFIGURATION ERROR
# ----------------------------------------------------------

class ConfigError(Exception):
    """
    Raised when the project configuration is missing
    or contains invalid values.
    """

    pass


# ----------------------------------------------------------
# LOAD YAML CONFIGURATION
# ----------------------------------------------------------

def load_config(config_path: Path | None = None) -> dict[str, Any]:
    """
    Load configuration data from config.yaml.

    Args:
        config_path:
            Optional custom path to a YAML configuration file.

    Returns:
        Dictionary containing configuration data.

    Raises:
        ConfigError:
            If the file does not exist, cannot be parsed,
            or contains invalid configuration.
    """

    if config_path is None:
        config_path = CONFIG_FILE

    config_path = Path(config_path)

    # Check whether config.yaml exists
    if not config_path.exists():
        raise ConfigError(
            f"Configuration file not found: {config_path}"
        )

    try:

        with config_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            config = yaml.safe_load(file)

    except yaml.YAMLError as error:

        raise ConfigError(
            f"Invalid YAML configuration: {error}"
        ) from error

    except OSError as error:

        raise ConfigError(
            f"Could not read configuration file: {error}"
        ) from error

    # YAML file should contain a dictionary
    if not isinstance(config, dict):
        raise ConfigError(
            "Configuration file must contain a YAML dictionary."
        )

    validate_config(config)

    return config


# ----------------------------------------------------------
# VALIDATE CONFIGURATION
# ----------------------------------------------------------

def validate_config(config: dict[str, Any]) -> None:
    """
    Validate the main configuration sections and values.

    Raises:
        ConfigError:
            If a required section or value is missing.
    """

    required_sections = [
        "scraper",
        "sources",
        "database",
        "logging",
        "scheduler",
    ]

    # Check all required top-level sections
    for section in required_sections:

        if section not in config:

            raise ConfigError(
                f"Missing required configuration section: {section}"
            )

    validate_scraper_config(config["scraper"])

    validate_sources(config["sources"])

    validate_database_config(config["database"])

    validate_logging_config(config["logging"])

    validate_scheduler_config(config["scheduler"])


# ----------------------------------------------------------
# VALIDATE SCRAPER SETTINGS
# ----------------------------------------------------------

def validate_scraper_config(scraper: Any) -> None:
    """
    Validate global scraper settings.
    """

    if not isinstance(scraper, dict):
        raise ConfigError(
            "'scraper' configuration must be a dictionary."
        )

    required_fields = [
        "timeout",
        "retries",
        "retry_delay",
        "rate_limit",
        "max_articles_per_source",
        "user_agent",
    ]

    for field in required_fields:

        if field not in scraper:

            raise ConfigError(
                f"Missing scraper configuration value: {field}"
            )

    if not isinstance(scraper["timeout"], (int, float)):
        raise ConfigError(
            "scraper.timeout must be a number."
        )

    if scraper["timeout"] <= 0:
        raise ConfigError(
            "scraper.timeout must be greater than 0."
        )

    if not isinstance(scraper["retries"], int):
        raise ConfigError(
            "scraper.retries must be an integer."
        )

    if scraper["retries"] < 0:
        raise ConfigError(
            "scraper.retries cannot be negative."
        )

    if not isinstance(scraper["retry_delay"], (int, float)):
        raise ConfigError(
            "scraper.retry_delay must be a number."
        )

    if scraper["retry_delay"] < 0:
        raise ConfigError(
            "scraper.retry_delay cannot be negative."
        )

    if not isinstance(scraper["rate_limit"], (int, float)):
        raise ConfigError(
            "scraper.rate_limit must be a number."
        )

    if scraper["rate_limit"] < 0:
        raise ConfigError(
            "scraper.rate_limit cannot be negative."
        )

    if not isinstance(
        scraper["max_articles_per_source"],
        int
    ):
        raise ConfigError(
            "scraper.max_articles_per_source must be an integer."
        )

    if scraper["max_articles_per_source"] <= 0:
        raise ConfigError(
            "scraper.max_articles_per_source must be greater than 0."
        )

    if not isinstance(scraper["user_agent"], str):
        raise ConfigError(
            "scraper.user_agent must be a string."
        )

    if not scraper["user_agent"].strip():
        raise ConfigError(
            "scraper.user_agent cannot be empty."
        )


# ----------------------------------------------------------
# VALIDATE NEWS SOURCES
# ----------------------------------------------------------

def validate_sources(sources: Any) -> None:
    """
    Validate configured news sources.
    """

    if not isinstance(sources, list):

        raise ConfigError(
            "'sources' configuration must be a list."
        )

    if len(sources) == 0:

        raise ConfigError(
            "At least one news source must be configured."
        )

    enabled_count = 0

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

    source_names = set()

    for index, source in enumerate(sources, start=1):

        if not isinstance(source, dict):

            raise ConfigError(
                f"Source #{index} must be a dictionary."
            )

        # Check required source settings
        for field in required_fields:

            if field not in source:

                raise ConfigError(
                    f"Source #{index} is missing field: {field}"
                )

        name = source["name"]

        if not isinstance(name, str) or not name.strip():

            raise ConfigError(
                f"Source #{index} has an invalid name."
            )

        normalized_name = name.strip().lower()

        if normalized_name in source_names:

            raise ConfigError(
                f"Duplicate source name found: {name}"
            )

        source_names.add(normalized_name)

        if not isinstance(source["enabled"], bool):

            raise ConfigError(
                f"{name}: enabled must be true or false."
            )

        if source["enabled"]:

            enabled_count += 1

        # Validate URLs
        for url_field in [
            "base_url",
            "start_url",
        ]:

            url = source[url_field]

            if not isinstance(url, str):

                raise ConfigError(
                    f"{name}: {url_field} must be a string."
                )

            if not url.startswith(
                ("http://", "https://")
            ):

                raise ConfigError(
                    f"{name}: invalid {url_field}: {url}"
                )

        # Validate article selector
        if not isinstance(
            source["article_selector"],
            str
        ):

            raise ConfigError(
                f"{name}: article_selector must be a string."
            )

        if not source["article_selector"].strip():

            raise ConfigError(
                f"{name}: article_selector cannot be empty."
            )

        # Validate selector lists
        selector_fields = [
            "title_selectors",
            "author_selectors",
            "date_selectors",
        ]

        for selector_field in selector_fields:

            selectors = source[selector_field]

            if not isinstance(selectors, list):

                raise ConfigError(
                    f"{name}: {selector_field} must be a list."
                )

            if not all(
                isinstance(selector, str)
                for selector in selectors
            ):

                raise ConfigError(
                    f"{name}: all {selector_field} values "
                    "must be strings."
                )

        # Validate link attribute
        if not isinstance(
            source["link_attribute"],
            str
        ):

            raise ConfigError(
                f"{name}: link_attribute must be a string."
            )

        # Validate pagination when present
        pagination = source.get(
            "pagination",
            {}
        )

        if not isinstance(pagination, dict):

            raise ConfigError(
                f"{name}: pagination must be a dictionary."
            )

        if pagination:

            enabled = pagination.get(
                "enabled",
                False
            )

            max_pages = pagination.get(
                "max_pages",
                1
            )

            if not isinstance(enabled, bool):

                raise ConfigError(
                    f"{name}: pagination.enabled must be boolean."
                )

            if not isinstance(max_pages, int):

                raise ConfigError(
                    f"{name}: pagination.max_pages must be an integer."
                )

            if max_pages <= 0:

                raise ConfigError(
                    f"{name}: pagination.max_pages must be greater than 0."
                )

    if enabled_count == 0:

        raise ConfigError(
            "At least one news source must be enabled."
        )


# ----------------------------------------------------------
# VALIDATE DATABASE SETTINGS
# ----------------------------------------------------------

def validate_database_config(database: Any) -> None:
    """
    Validate SQLite database configuration.
    """

    if not isinstance(database, dict):

        raise ConfigError(
            "'database' configuration must be a dictionary."
        )

    if "path" not in database:

        raise ConfigError(
            "Missing database.path configuration."
        )

    if not isinstance(database["path"], str):

        raise ConfigError(
            "database.path must be a string."
        )

    if not database["path"].strip():

        raise ConfigError(
            "database.path cannot be empty."
        )


# ----------------------------------------------------------
# VALIDATE LOGGING SETTINGS
# ----------------------------------------------------------

def validate_logging_config(logging_config: Any) -> None:
    """
    Validate logging configuration.
    """

    if not isinstance(logging_config, dict):

        raise ConfigError(
            "'logging' configuration must be a dictionary."
        )

    required_fields = [
        "directory",
        "file",
        "level",
    ]

    for field in required_fields:

        if field not in logging_config:

            raise ConfigError(
                f"Missing logging configuration value: {field}"
            )

        if not isinstance(
            logging_config[field],
            str
        ):

            raise ConfigError(
                f"logging.{field} must be a string."
            )

        if not logging_config[field].strip():

            raise ConfigError(
                f"logging.{field} cannot be empty."
            )


# ----------------------------------------------------------
# VALIDATE SCHEDULER SETTINGS
# ----------------------------------------------------------

def validate_scheduler_config(scheduler: Any) -> None:
    """
    Validate APScheduler configuration.
    """

    if not isinstance(scheduler, dict):

        raise ConfigError(
            "'scheduler' configuration must be a dictionary."
        )

    if "enabled" not in scheduler:

        raise ConfigError(
            "Missing scheduler.enabled configuration."
        )

    if "interval_hours" not in scheduler:

        raise ConfigError(
            "Missing scheduler.interval_hours configuration."
        )

    if not isinstance(
        scheduler["enabled"],
        bool
    ):

        raise ConfigError(
            "scheduler.enabled must be boolean."
        )

    if not isinstance(
        scheduler["interval_hours"],
        (int, float)
    ):

        raise ConfigError(
            "scheduler.interval_hours must be a number."
        )

    if scheduler["interval_hours"] <= 0:

        raise ConfigError(
            "scheduler.interval_hours must be greater than 0."
        )


# ----------------------------------------------------------
# GET ENABLED NEWS SOURCES
# ----------------------------------------------------------

def get_enabled_sources(
    config: dict[str, Any]
) -> list[dict[str, Any]]:
    """
    Return only enabled news sources.
    """

    return [
        source
        for source in config["sources"]
        if source.get("enabled", False)
    ]


# ----------------------------------------------------------
# GET PROJECT-ABSOLUTE DATABASE PATH
# ----------------------------------------------------------

def get_database_path(
    config: dict[str, Any]
) -> Path:
    """
    Return the database path relative to the project root.
    """

    configured_path = Path(
        config["database"]["path"]
    )

    if configured_path.is_absolute():

        return configured_path

    return BASE_DIR / configured_path


# ----------------------------------------------------------
# GET LOG FILE PATH
# ----------------------------------------------------------

def get_log_file_path(
    config: dict[str, Any]
) -> Path:
    """
    Return the complete scraper log file path.
    """

    log_directory = Path(
        config["logging"]["directory"]
    )

    if not log_directory.is_absolute():

        log_directory = BASE_DIR / log_directory

    return (
        log_directory
        / config["logging"]["file"]
    )


# ----------------------------------------------------------
# DIRECT TEST
# ----------------------------------------------------------

if __name__ == "__main__":

    try:

        configuration = load_config()

        enabled_sources = get_enabled_sources(
            configuration
        )

        database_path = get_database_path(
            configuration
        )

        log_file_path = get_log_file_path(
            configuration
        )

        print("=" * 60)
        print("NewsScrape Configuration Loaded Successfully")
        print("=" * 60)

        print(
            f"Configured Sources: "
            f"{len(configuration['sources'])}"
        )

        print(
            f"Enabled Sources: "
            f"{len(enabled_sources)}"
        )

        print()

        for source in enabled_sources:

            print(
                f"✓ {source['name']}"
            )

        print()
        print(
            f"Database: {database_path}"
        )

        print(
            f"Log File: {log_file_path}"
        )

        print(
            "Scheduler Interval: "
            f"{configuration['scheduler']['interval_hours']} hours"
        )

        print("=" * 60)

    except ConfigError as error:

        print("=" * 60)
        print("Configuration Error")
        print("=" * 60)
        print(error)