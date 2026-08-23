# NewsScrape API

A config-driven news aggregation REST API built with **Python, FastAPI, BeautifulSoup, SQLite, and APScheduler**.

NewsScrape automatically collects articles from multiple news websites, normalizes the extracted data, prevents duplicate articles, stores results in SQLite, exposes REST API endpoints, and performs automatic scraping every 6 hours.

## Live Demo

- Swagger API Documentation: https://newscrape-api.onrender.com/docs
- Base API URL: https://newscrape-api.onrender.com

## Features

* Config-driven news scraping using YAML
* Multiple news source support
* BeautifulSoup HTML parsing
* Requests-based HTTP scraping
* Retry logic for failed requests
* Rate limiting between requests
* Headline extraction
* Author extraction
* Publication date extraction
* URL normalization
* Pagination support
* Maximum 20 articles per source
* SQLite persistence
* URL-based duplicate prevention
* Per-source scrape statistics
* Scrape execution history
* Automatic scraping every 6 hours
* Manual scraping through REST API
* Article search and filtering
* Pagination and sorting
* Health monitoring
* Interactive FastAPI Swagger documentation
* Automated test suite

## News Sources

The project currently supports:

* BBC
* The Guardian
* Al Jazeera

Additional sources can be added through `config.yaml` without changing the core scraper logic.

## Tech Stack

* Python
* FastAPI
* Uvicorn
* Requests
* BeautifulSoup4
* SQLite
* PyYAML
* APScheduler
* Pytest
* HTTPX

## Project Structure

```text
NewsScrapeAPI/
│
├── app.py
├── scraper.py
├── database.py
├── scheduler.py
├── config_loader.py
├── config.yaml
├── requirements.txt
├── README.md
├── ARCHITECTURE.md
├── .gitignore
│
├── data/
│   ├── news.db
│   └── logs/
│       └── scraper.log
│
└── tests/
    ├── __init__.py
    ├── test_config.py
    ├── test_database.py
    ├── test_scraper.py
    └── test_api.py
```

## Architecture Overview

The application is divided into several components.

### Configuration Layer

`config.yaml` stores:

* News source URLs
* CSS selectors
* Request timeout
* Retry settings
* Rate limiting
* Article limits
* Database path
* Logging configuration
* Scheduler interval

`config_loader.py` loads and validates this configuration.

### Scraper Layer

`scraper.py` handles:

* HTTP requests
* Retry logic
* Rate limiting
* BeautifulSoup parsing
* Headline extraction
* Author extraction
* Publication date extraction
* URL normalization
* Metadata extraction
* JSON-LD extraction
* Pagination
* Article normalization

### Database Layer

`database.py` manages SQLite operations.

The database stores:

* Articles
* Scrape runs
* Per-source scrape statistics

Article URLs have a unique constraint to prevent duplicate records.

### Scheduler Layer

`scheduler.py` uses APScheduler to execute scraping automatically every 6 hours.

It also prevents multiple scraping jobs from running at the same time.

### API Layer

`app.py` exposes the NewsScrape functionality through FastAPI REST endpoints.

## Installation

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd NewsScrapeAPI
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Run the Application

Start the FastAPI server:

```bash
uvicorn app:app --reload
```

The application will run at:

```text
http://127.0.0.1:8000
```

Swagger documentation:

```text
http://127.0.0.1:8000/docs
```

ReDoc documentation:

```text
http://127.0.0.1:8000/redoc
```

## API Endpoints

### Root

```http
GET /
```

Returns general application information.

### Health Check

```http
GET /health
```

Returns:

* API status
* Database status
* Scheduler status
* Article count
* Latest scrape information

### Get Articles

```http
GET /articles
```

Supported query parameters:

| Parameter    | Description                     |
| ------------ | ------------------------------- |
| `source`     | Filter by news source           |
| `date_from`  | Start date in YYYY-MM-DD format |
| `date_to`    | End date in YYYY-MM-DD format   |
| `search`     | Search title or author          |
| `page`       | Page number                     |
| `limit`      | Articles per page               |
| `sort_by`    | Sorting column                  |
| `sort_order` | asc or desc                     |

Example:

```http
GET /articles?source=BBC&page=1&limit=10
```

Search example:

```http
GET /articles?search=Python
```

Date range example:

```http
GET /articles?date_from=2026-08-01&date_to=2026-08-31
```

### Manual Scraping

```http
POST /scrape
```

Triggers scraping for all enabled news sources.

Example response:

```json
{
  "success": true,
  "message": "Scraping completed.",
  "result": {
    "run_id": 1,
    "status": "success",
    "total_sources": 3,
    "failed_sources": 0,
    "total_scraped": 60,
    "new_articles": 20,
    "duplicates": 40
  }
}
```

Actual article counts depend on the news websites and previously stored articles.

### Sources

```http
GET /sources
```

Returns configured sources and stored article counts.

### Scrape History

```http
GET /scrape-history
```

Returns recent scraping executions.

### Scrape Run Details

```http
GET /scrape-history/{run_id}
```

Returns per-source statistics for a specific scrape execution.

### Statistics

```http
GET /stats
```

Returns:

* Total article count
* Articles grouped by source
* Latest scrape information

## Automatic Scheduling

The scheduler automatically runs scraping every:

```text
6 hours
```

This can be configured in `config.yaml`:

```yaml
scheduler:
  enabled: true
  interval_hours: 6
```

## Adding a New News Source

New sources can be added directly to `config.yaml`.

Example:

```yaml
- name: "Example News"
  enabled: true

  base_url: "https://example.com"
  start_url: "https://example.com/news"

  article_selector: "a"

  title_selectors:
    - "h2"
    - "h3"

  author_selectors:
    - ".author"

  date_selectors:
    - "time"

  link_attribute: "href"

  pagination:
    enabled: false
    max_pages: 1
```

The core Python scraper does not need to be changed when the website can be handled by the existing selector-based extraction system.

## Duplicate Prevention

Each article URL is stored with a SQLite `UNIQUE` constraint.

When the scraper finds an article that already exists, the duplicate is skipped instead of being inserted again.

The scraper records:

* Total scraped articles
* New articles
* Duplicate articles
* Failed sources
* Success rate

## Logging

Scraper logs are written to:

```text
data/logs/scraper.log
```

Logs contain:

* HTTP requests
* Retry attempts
* Source execution status
* Scraped article counts
* Duplicate counts
* Errors
* Scheduler activity

## Testing

Run all automated tests:

```bash
python -m pytest -v
```

The test suite covers:

* YAML configuration
* Configuration validation
* Database initialization
* Article insertion
* Duplicate prevention
* Search
* Filters
* Pagination
* Scrape history
* Source statistics
* URL normalization
* HTML parsing
* Metadata extraction
* Pagination logic
* API endpoints
* API validation
* Manual scrape endpoint

Current result:

```text
81 passed
```

## Database

SQLite is used as the persistent storage system.

Main tables:

### articles

Stores:

* Title
* Author
* Published date
* URL
* Source
* Scraped date
* Created date

### scrape_runs

Stores information about every scraping execution.

### scrape_source_stats

Stores source-level statistics for individual scraping runs.

## Error Handling

The application handles:

* HTTP failures
* Invalid YAML configuration
* Request timeouts
* Rate limiting responses
* Server errors
* Invalid article data
* Duplicate URLs
* Source scraping failures
* Invalid API query parameters
* Database errors

If only some sources fail, the scraping run is recorded as:

```text
partial_success
```

If every source fails:

```text
failed
```

## Internship Task Coverage

This project implements the required NewsScrape API functionality:

* YAML-configured scraper
* BeautifulSoup + requests
* Rate limiting
* Retry logic
* Selector-based extraction
* Multiple news sources
* Headline normalization
* Author extraction
* Publication date extraction
* URL normalization
* Up to 20 articles per source
* SQLite persistence
* URL-based uniqueness
* Duplicate skipping
* Per-source counts
* `GET /articles`
* Search and filters
* Pagination
* Sorting
* `POST /scrape`
* APScheduler
* Automatic 6-hour scraping
* Scrape execution logging
* `GET /health`

## Future Improvements

Possible future improvements include:

* More news sources
* Asynchronous scraping
* Redis caching
* PostgreSQL support
* Docker deployment
* Authentication
* API rate limiting
* Web dashboard
* Sentiment analysis
* Article categorization

## Author

**Abhay Khorasiya**

Python Programming Internship Project

## License

This project is intended for educational and internship portfolio purposes.
