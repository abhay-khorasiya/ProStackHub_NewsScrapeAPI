# NewsScrape API — Architecture

## 1. Project Overview

**NewsScrape API** is a config-driven news aggregation system built using Python.

The application automatically collects articles from multiple news websites, normalizes the extracted information, stores articles in SQLite, prevents duplicate records, exposes REST API endpoints through FastAPI, and performs automatic scraping using APScheduler.

The system is designed so that news sources and selectors can be changed through YAML configuration without modifying the core scraper logic.

---

## 2. Project Goals

The main goals of the project are:

* Build a reusable web scraping system
* Support multiple news websites
* Keep scraping configuration outside Python code
* Extract structured article information
* Prevent duplicate articles
* Store scraping history
* Provide REST API access to collected data
* Support filtering, pagination, searching, and sorting
* Automatically execute scraping every 6 hours
* Provide pipeline health information
* Maintain a testable and modular architecture

---

## 3. Technology Stack

The project uses the following technologies:

| Technology         | Purpose                       |
| ------------------ | ----------------------------- |
| Python             | Core programming language     |
| FastAPI            | REST API framework            |
| Uvicorn            | ASGI development server       |
| Requests           | HTTP requests                 |
| BeautifulSoup4     | HTML parsing and extraction   |
| PyYAML             | YAML configuration            |
| SQLite             | Persistent data storage       |
| APScheduler        | Automatic background scraping |
| Pytest             | Automated testing             |
| HTTPX / TestClient | FastAPI endpoint testing      |

---

## 4. High-Level Architecture

The project follows a modular layered architecture.

```text
                    ┌─────────────────────┐
                    │     config.yaml     │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  config_loader.py   │
                    │ Load + Validate     │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │     scraper.py      │
                    │ Requests + BS4      │
                    │ Parse + Normalize   │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │    database.py      │
                    │ SQLite Persistence  │
                    │ Deduplication       │
                    └──────────┬──────────┘
                               │
             ┌─────────────────┴─────────────────┐
             │                                   │
             ▼                                   ▼
    ┌──────────────────┐              ┌──────────────────┐
    │  scheduler.py    │              │     app.py       │
    │ APScheduler      │              │ FastAPI REST API │
    └──────────────────┘              └──────────────────┘
```

---

## 5. Project Structure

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

---

# 6. Configuration Layer

## File

```text
config.yaml
```

The configuration file controls the scraper without requiring changes to Python code.

It contains:

* News source names
* Base URLs
* Start URLs
* CSS selectors
* Author selectors
* Date selectors
* Pagination configuration
* HTTP timeout
* Retry count
* Retry delay
* Rate limit
* Maximum articles
* Database location
* Logging configuration
* Scheduler interval

Example:

```yaml
scraper:
  timeout: 15
  retries: 3
  retry_delay: 2
  rate_limit: 1.5
  max_articles_per_source: 20

scheduler:
  enabled: true
  interval_hours: 6
```

---

# 7. Configuration Loader

## File

```text
config_loader.py
```

The configuration loader is responsible for reading and validating `config.yaml`.

### Responsibilities

* Load YAML configuration
* Check required sections
* Validate scraper settings
* Validate source configuration
* Validate URLs
* Validate selector lists
* Detect duplicate source names
* Validate database path
* Validate scheduler configuration
* Return enabled sources

### Design Decision

Configuration validation is performed before scraping begins.

This avoids situations where the scraper starts with incomplete or invalid source configuration and fails later during execution.

---

# 8. Scraper Layer

## File

```text
scraper.py
```

The scraper contains the core data extraction logic.

### Main Responsibilities

* Send HTTP requests
* Apply retry logic
* Apply rate limiting
* Parse HTML with BeautifulSoup
* Extract headlines
* Extract authors
* Extract publication dates
* Normalize URLs
* Normalize text
* Support pagination
* Extract metadata from article pages
* Extract JSON-LD data
* Process multiple sources
* Save results to SQLite
* Record scraping statistics

---

# 9. HTTP Request Strategy

The application uses a shared `requests.Session`.

This provides:

* Reusable HTTP connections
* Common request headers
* Custom User-Agent
* Timeout handling
* Redirect support

Requests include retry handling for common temporary errors such as:

```text
429
500
502
503
504
```

When a request fails, the scraper waits before trying again.

This improves reliability when news websites temporarily reject or fail requests.

---

# 10. Rate Limiting

The scraper waits between requests.

Rate limiting is configured in `config.yaml`.

Example:

```yaml
rate_limit: 1.5
```

This means the scraper waits approximately 1.5 seconds between HTTP requests.

### Reason

Without rate limiting, large numbers of requests could:

* Overload websites
* Trigger anti-bot protection
* Cause HTTP 429 responses
* Reduce scraper reliability

---

# 11. Selector-Based Extraction

Each website defines its own CSS selectors in `config.yaml`.

Example:

```yaml
title_selectors:
  - "h2"
  - "h3"

author_selectors:
  - ".author"

date_selectors:
  - "time"
```

The generic scraper reads these selectors dynamically.

### Advantage

Adding another compatible news source usually requires only editing:

```text
config.yaml
```

instead of writing another scraper function.

---

# 12. Article Data Model

Each normalized article follows this structure:

```json
{
  "title": "Article headline",
  "author": "Author Name",
  "published_at": "2026-08-23T10:00:00+00:00",
  "url": "https://example.com/article",
  "source": "BBC",
  "scraped_at": "2026-08-23T12:00:00+00:00"
}
```

Required values:

```text
title
url
source
```

Optional values:

```text
author
published_at
```

---

# 13. Metadata Extraction

Some news listing pages do not provide complete author or publication date information.

To handle this, the scraper can open the individual article page.

The metadata extraction strategy is:

```text
Configured CSS selectors
        ↓
HTML meta tags
        ↓
JSON-LD structured data
```

This improves the chance of obtaining:

* Author name
* Publication date

---

# 14. URL Normalization

News websites frequently use relative links.

Example:

```text
/news/article-123
```

The scraper converts them into:

```text
https://example.com/news/article-123
```

The scraper also:

* Removes URL fragments
* Rejects JavaScript links
* Rejects email links
* Rejects phone links
* Rejects unrelated external domains
* Prevents duplicate URLs inside the same scrape operation

---

# 15. Pagination Architecture

The scraper includes generic pagination support.

Two strategies are supported.

## URL Template

Example:

```yaml
pagination:
  enabled: true
  max_pages: 3
  url_template: "https://example.com/news?page={page}"
```

## Next-Page Selector

A CSS selector can be configured for the site's next-page button.

The scraper stops when:

* Maximum pages are reached
* Maximum articles are collected
* No next page exists
* Next page is identical to current page

---

# 16. Article Limit

The scraper is configured to collect up to:

```text
20 articles per source
```

With three enabled sources, one execution can therefore process approximately:

```text
3 × 20 = 60 articles
```

Actual numbers may vary depending on website availability and HTML structure.

---

# 17. Database Architecture

## File

```text
database.py
```

SQLite is used as the database because it is:

* Lightweight
* Serverless
* Easy to deploy
* Reliable for this project size
* Included with Python

The database contains three primary tables.

---

# 18. Articles Table

The `articles` table stores normalized news articles.

Fields include:

```text
id
title
author
published_at
url
source
scraped_at
created_at
```

The `url` field has a:

```text
UNIQUE
```

constraint.

This is the main mechanism used for database-level deduplication.

---

# 19. Duplicate Prevention

Duplicate prevention happens at multiple levels.

### During Scraping

A `seen_urls` set prevents the same URL from being processed more than once during one source scrape.

### During Database Insertion

SQLite enforces:

```text
UNIQUE(url)
```

If an article already exists:

```text
save_article()
```

returns:

```text
False
```

instead of inserting another record.

This makes repeated scraping safe.

---

# 20. Scrape Runs Table

The `scrape_runs` table stores information about each scraper execution.

Fields include:

```text
id
started_at
finished_at
status
total_scraped
new_articles
duplicates
failed_sources
success_rate
error_message
```

Possible run statuses include:

```text
running
success
partial_success
failed
```

---

# 21. Source Statistics Table

The `scrape_source_stats` table stores per-source statistics.

Fields include:

```text
run_id
source
scraped_count
new_count
duplicate_count
success
error_message
created_at
```

This makes it possible to understand exactly which source succeeded or failed.

---

# 22. API Architecture

## File

```text
app.py
```

FastAPI is used to expose collected news data.

The API provides:

```text
GET  /
GET  /health
GET  /articles
GET  /sources
POST /scrape
GET  /scrape-history
GET  /scrape-history/{run_id}
GET  /stats
```

---

# 23. GET /articles

This endpoint exposes stored articles.

Supported filters include:

```text
source
date_from
date_to
search
page
limit
sort_by
sort_order
```

Example:

```text
GET /articles?source=BBC&page=1&limit=10
```

Search example:

```text
GET /articles?search=Python
```

Date range:

```text
GET /articles?date_from=2026-08-01&date_to=2026-08-31
```

---

# 24. POST /scrape

This endpoint manually starts a scraper execution.

Workflow:

```text
POST /scrape
      ↓
run_scrape()
      ↓
Scrape enabled sources
      ↓
Normalize articles
      ↓
Save articles
      ↓
Skip duplicates
      ↓
Record statistics
      ↓
Return result
```

Example result:

```json
{
  "status": "success",
  "total_sources": 3,
  "failed_sources": 0,
  "total_scraped": 60,
  "new_articles": 12,
  "duplicates": 48
}
```

The values depend on the current news websites and existing database records.

---

# 25. Scheduler Architecture

## File

```text
scheduler.py
```

APScheduler runs scraping automatically.

Configuration:

```yaml
scheduler:
  enabled: true
  interval_hours: 6
```

The scraper therefore executes automatically every:

```text
6 hours
```

---

# 26. Scheduler Concurrency Protection

A Python `Lock` is used to prevent two scraper executions from running simultaneously.

Example situation:

```text
Scheduled scrape is running
        +
User calls POST /scrape
```

The scheduler's lock prevents multiple scheduled jobs from overlapping.

APScheduler also uses:

```text
max_instances=1
```

to reduce duplicate background executions.

---

# 27. Health Monitoring

The API exposes:

```text
GET /health
```

It checks:

* API availability
* Database connection
* Stored article count
* Scheduler state
* Scheduler next execution time
* Latest scrape run

Possible service states:

```text
healthy
degraded
```

This makes it easier to understand whether the scraping pipeline is operating correctly.

---

# 28. Logging

The project creates logs at:

```text
data/logs/scraper.log
```

Logged information includes:

* Source being scraped
* HTTP requests
* Retry attempts
* Article counts
* Metadata extraction
* Duplicate counts
* Source failures
* Scheduler runs
* Scrape completion

Logging helps diagnose failures without modifying application code.

---

# 29. Error Handling Strategy

The application handles failures at multiple levels.

## HTTP Level

Handled cases include:

* Request timeout
* Connection failure
* HTTP 429
* HTTP 500
* HTTP 502
* HTTP 503
* HTTP 504

## Scraping Level

Handled cases include:

* Invalid article URL
* Missing title
* Missing selectors
* No extracted articles
* Metadata extraction failure

## Database Level

Handled cases include:

* Duplicate URLs
* Invalid article data
* SQLite errors

## API Level

Handled cases include:

* Invalid date format
* Invalid pagination
* Invalid sorting
* Invalid date range
* Missing scrape history
* Complete scraping failure

---

# 30. Partial Failure Design

One failing source should not stop the entire scraper.

Example:

```text
BBC           → success
Guardian      → success
Al Jazeera    → failed
```

The run status becomes:

```text
partial_success
```

This design improves reliability because available sources still produce useful results.

---

# 31. Testing Architecture

Testing is divided into four modules.

```text
test_config.py
test_database.py
test_scraper.py
test_api.py
```

## Config Tests

Verify:

* YAML loading
* Required sections
* Source configuration
* URL validation
* Scheduler configuration
* Invalid configuration handling

## Database Tests

Verify:

* Database creation
* Article insertion
* Duplicate prevention
* Article search
* Filtering
* Pagination
* Scrape history
* Source statistics
* Database health

## Scraper Tests

Verify:

* Text normalization
* Date normalization
* URL normalization
* Domain validation
* Title extraction
* Author extraction
* Date extraction
* Meta extraction
* JSON-LD extraction
* Duplicate URL handling
* Pagination
* Article limits
* Source scraping

The scraper tests use mocked HTML instead of depending on live news websites.

## API Tests

Verify:

* Root endpoint
* Health endpoint
* Article endpoint
* Search
* Source filtering
* Date filtering
* Pagination
* Sorting
* Invalid query validation
* Sources endpoint
* Manual scrape endpoint
* Scrape history
* Statistics

---

# 32. Test Result

The complete project test suite currently contains:

```text
81 tests
```

Current result:

```text
81 passed
```

This validates the main configuration, database, scraper, and API behavior.

---

# 33. Important Architecture Decisions

## Decision 1 — YAML Configuration

### Reason

Source-specific selectors change more frequently than the application logic.

### Benefit

New sources can be added without modifying the main scraper.

---

## Decision 2 — SQLite

### Reason

The project does not require a separate database server.

### Benefit

Simple local development and deployment.

---

## Decision 3 — Unique URL Constraint

### Reason

News websites frequently show the same article repeatedly.

### Benefit

Database-level duplicate protection.

---

## Decision 4 — FastAPI

### Reason

FastAPI provides:

* Type validation
* Automatic documentation
* Query parameter validation
* High development speed

### Benefit

The project automatically provides Swagger UI at:

```text
/docs
```

---

## Decision 5 — APScheduler

### Reason

The scraper must run automatically every six hours.

### Benefit

The scheduling logic stays inside the Python application.

---

## Decision 6 — Modular Components

The application separates:

```text
configuration
scraping
database
scheduler
API
testing
```

### Benefit

Each component can be tested and modified independently.

---

# 34. Challenges Faced

## Challenge 1 — News Website HTML Changes

News websites can frequently modify:

* HTML structure
* CSS classes
* Headline elements
* Metadata locations

### Solution

Selectors are placed inside `config.yaml`.

This makes updates possible without rewriting the scraper.

---

## Challenge 2 — Missing Article Metadata

Listing pages do not always contain author and publication date.

### Solution

The scraper attempts multiple extraction methods:

```text
Configured selector
        ↓
Meta tags
        ↓
JSON-LD
```

---

## Challenge 3 — Duplicate Articles

Repeated scraping naturally encounters the same articles.

### Solution

Two-level deduplication is used:

```text
Python seen_urls
+
SQLite UNIQUE(url)
```

---

## Challenge 4 — Slow Scraping

Opening article detail pages increases scraping time.

### Solution

Rate limiting is intentionally used for safer and more reliable requests.

The scraper prioritizes reliability over maximum request speed.

---

## Challenge 5 — Source Failure

A single website can block scraping or become temporarily unavailable.

### Solution

Each source is executed independently.

Failure of one source does not automatically stop all other sources.

---

## Challenge 6 — Testing Live Scrapers

Tests that depend directly on BBC, Guardian, or Al Jazeera would be unreliable because website content changes.

### Solution

Unit tests use mocked HTML documents.

This keeps tests:

* Fast
* Repeatable
* Independent from the internet
* Stable

---

# 35. Security and Reliability Considerations

The application includes several reliability measures:

* Request timeout
* Retry limits
* Rate limiting
* Domain validation
* URL validation
* Database constraints
* API input validation
* Scheduler concurrency protection
* Source-level exception handling
* Logging

The project does not store passwords, API keys, or private user information.

---

# 36. Data Flow

Complete application flow:

```text
                     config.yaml
                          │
                          ▼
                  config_loader.py
                          │
                          ▼
                    scraper.py
                          │
            ┌─────────────┴─────────────┐
            │                           │
            ▼                           ▼
      News Website                Article Page
            │                           │
            └─────────────┬─────────────┘
                          ▼
               BeautifulSoup Parser
                          │
                          ▼
                  Normalize Article
                          │
                          ▼
                    database.py
                          │
                          ▼
                       SQLite
                          │
              ┌───────────┴───────────┐
              ▼                       ▼
           app.py                scheduler.py
              │                       │
              ▼                       ▼
        REST API User          Automatic Scraping
```

---

# 37. Scraping Run Flow

```text
run_scrape()
    │
    ▼
Create scrape run
    │
    ▼
Load enabled sources
    │
    ▼
Scrape Source 1
    │
    ├── Fetch listing
    ├── Extract articles
    ├── Normalize URLs
    ├── Fetch metadata
    ├── Save articles
    └── Record stats
    │
    ▼
Scrape Source 2
    │
    ▼
Scrape Source 3
    │
    ▼
Calculate totals
    │
    ▼
Update scrape run
    │
    ▼
Return result
```

---

# 38. Future Improvements

The current architecture can later be extended with:

* Async HTTP requests
* PostgreSQL
* Redis caching
* Docker
* Authentication
* More news sources
* Article categories
* Sentiment analysis
* NLP-based summaries
* Web dashboard
* Background task queues
* Prometheus monitoring
* Deployment health alerts

---

# 39. Conclusion

NewsScrape API demonstrates a complete Python backend and automation workflow combining:

```text
Web Scraping
+
Configuration Management
+
Data Normalization
+
SQLite Persistence
+
REST API Development
+
Background Scheduling
+
Automated Testing
```

The modular architecture keeps configuration, scraping, database operations, scheduling, API logic, and testing separated.

This makes the system easier to maintain, debug, test, and extend.
