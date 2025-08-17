# GitHub Events Monitor

A real-time GitHub events monitoring system that tracks specific events from the GitHub API and provides metrics through REST endpoints.

## Assignment Overview

This application monitors GitHub activity by polling the GitHub API events endpoint (`https://api.github.com/events`). It focuses on three specific event types:

- **WatchEvent** - When users star repositories
- **PullRequestEvent** - When pull requests are created, updated, or closed  
- **IssuesEvent** - When issues are opened, closed, or updated

The system provides two main metrics via REST API:

1. **Average time between pull requests** for any given repository
2. **Event count aggregation** grouped by event type for configurable time periods

**Bonus Feature**: Interactive web charts showing event trends and repository activity.

## Architecture (C4 Model - Level 1)

```
┌──────────────────────────────────────────────────────────────────┐
│                          GitHub Events Monitor                   │
│                             [Software System]                    │
│                                                                  │
│  Monitors GitHub events and provides real-time analytics via API │
└──────────────────────────────────────────────────────────────────┘
                                    │
                                    │ Polls events every 30s
                                    │ Rate limit: 5000/hour
                                    ▼
┌──────────────────────────────────────────────────────────────────┐
│                              GitHub API                          │
│                          [External System]                       │
│                                                                  │
│     Public events endpoint providing real-time activity data     │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│                           End Users                              │
│                            [Person]                              │
│                                                                  │
│      Developers and analysts monitoring GitHub activity          │
└──────────────────────────────────────────────────────────────────┘
                                    │
                                    │ HTTP requests
                                    │ JSON responses
                                    ▼
┌──────────────────────────────────────────────────────────────────┐
│                          GitHub Events Monitor                   │
│                             [Software System]                    │
│                                                                  │
│  Monitors GitHub events and provides real-time analytics via API │
└──────────────────────────────────────────────────────────────────┘
```

The system polls GitHub's public API, processes events in real-time, stores them in memory, and serves metrics through REST endpoints with web visualizations.

## How to Run

### Prerequisites

- Python 3.8+
- Internet connection for GitHub API access
- 4GB RAM recommended

### Quick Start

1. **Clone and setup**:
   ```bash
   git clone <repository-url>
   cd github-events-monitor
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**:
   ```bash
   python main.py
   ```

4. **Test it's working**:
   ```bash
   # Check health
   curl http://localhost:8000/health
   
   # Test main endpoints (wait a minute for data collection)
   curl "http://localhost:8000/events/summary?offset_minutes=10"
   curl "http://localhost:8000/repository/average-pr-time?repo=microsoft/vscode"
   ```

### Configuration (Optional)

For better rate limits, set a GitHub token:

```bash
# Get token from: GitHub Settings → Developer settings → Personal access tokens
export GITHUB_TOKEN="your_github_token_here"
python main.py
```

**With token**: 5,000 requests/hour vs 60 requests/hour without.

## API Endpoints

### 1. Events Summary (Required)

**GET** `/events/summary?offset_minutes=10`

Returns event counts grouped by type for a time period.

**Response**:
```json
[
  {
    "event_type": "PullRequestEvent",
    "count": 45,
    "percentage": 42.5
  },
  {
    "event_type": "WatchEvent", 
    "count": 38,
    "percentage": 35.8
  }
]
```

### 2. Average PR Time (Required)

**GET** `/repository/average-pr-time?repo=facebook/react`

Calculates average time between pull requests for a repository.

**Response**:
```json
{
  "repository": "facebook/react",
  "total_events": 156,
  "pull_request_events": 42,
  "average_time_between_prs": 87.5,
  "average_time_between_prs_human": "1.5 hours",
  "unique_actors": 28
}
```

### 3. Bonus Features

- **Events Timeline**: `/visualization/events?offset_minutes=60` - Interactive Chart.js timeline
- **Repository Activity**: `/visualization/repository-activity` - Bar chart comparing repos
- **Health Check**: `/health` - System status
- **API Docs**: `/docs` - Swagger documentation  
- **Dashboard**: `/` - Main web interface

## Design Decisions

### Data Storage
I chose in-memory storage using Python's `deque` for simplicity and speed. Data is lost on restart, but this keeps the implementation focused on the core requirements rather than database complexity.

- **Capacity**: Max 10,000 events to prevent memory issues
- **Cleanup**: Automatic removal of old events when storage is full
- **Deduplication**: Tracks processed event IDs to avoid duplicates

### Event Processing  
- **Real-time**: Events processed immediately when received
- **Filtering**: Only tracks the 3 required event types
- **Error handling**: Continues processing even if individual events fail

### Rate Limiting
- **Polling**: GitHub API every 30 seconds by default
- **Backoff**: Automatically slows down when rate limited
- **Token support**: Strongly recommend using a GitHub token for production

### PR Time Calculation
The trickiest part was calculating average time between PRs. I sort all PullRequestEvents chronologically, then calculate time gaps between consecutive events and average them.

## Project Structure

```
github-events-monitor/
├── main.py                 # FastAPI app and API endpoints
├── github_monitor.py       # GitHub API polling and event processing  
├── metrics.py              # Statistical calculations and analysis
├── models.py               # Pydantic data models and validation
├── config.py               # Configuration management
├── visualization.py        # Chart generation (bonus feature)
├── test_main.py           # Unit tests
├── requirements.txt        # Python dependencies
├── .gitignore             # Git ignore rules
└── README.md              # This documentation
```

## Testing

Run the test suite:

```bash
# Install test dependencies (already in requirements.txt)
pip install pytest pytest-asyncio

# Run tests
pytest
```

## Troubleshooting

**No events appearing?**
- Wait 1-2 minutes after startup for initial data collection
- Check `curl http://localhost:8000/health` for system status

**Rate limit issues?**
- Set a GitHub token: `export GITHUB_TOKEN="your_token"`
- Check current status: `curl http://localhost:8000/stats`

**Port conflicts?**
- Change port: `export API_PORT="8001"`

## Implementation Notes

This took about 8 hours to implement the core requirements, with additional time spent on testing, visualization features, and documentation. I focused on clean, readable code over complex optimizations.

Key technical choices:
- **FastAPI** for modern Python web development with auto-docs
- **httpx** for async HTTP client (better than requests for this use case)
- **Pydantic v2** for data validation and serialization
- **In-memory storage** for simplicity (could easily be swapped for a database)

The visualization bonus feature uses Chart.js for interactive charts served as HTML pages.

---

**Assignment completed in Python using FastAPI, implementing all required metrics with bonus visualizations.**