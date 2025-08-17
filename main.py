"""
GitHub Events Monitor - Main FastAPI Application

REST API server that provides metrics from GitHub event monitoring.
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
import uvicorn

from github_monitor import GitHubEventsMonitor
from metrics import MetricsCalculator, get_events_summary, get_events_by_repository, get_events_by_type
from models import EventSummary, RepositoryStats, TimeOffset
from visualization import create_events_chart, create_repository_activity_chart

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

monitor = GitHubEventsMonitor()
metrics_calculator = MetricsCalculator()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Start/stop the background monitoring when the app starts/stops."""
    monitor_task = None
    try:
        monitor_task = asyncio.create_task(monitor.start_monitoring())
        logger.info("GitHub Events Monitor started")
        yield
    except Exception as e:
        logger.error(f"Failed to start monitor: {e}")
        raise
    finally:
        if monitor_task:
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass
        logger.info("GitHub Events Monitor stopped")


application = FastAPI(
    title="GitHub Events Monitor",
    description="Real-time GitHub events monitoring with metrics API",
    version="1.0.0",
    lifespan=lifespan
)


@application.get("/", response_class=HTMLResponse)
async def get_home_page():
    """Home page with API overview."""
    total_events = len(monitor.events)
    last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>GitHub Events Monitor</title>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
            .container {{ max-width: 800px; margin: 0 auto; background: white; 
                         padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
            h1 {{ color: #333; text-align: center; }}
            h2 {{ color: #555; }}
            a {{ color: #007bff; text-decoration: none; }}
            a:hover {{ text-decoration: underline; }}
            ul {{ line-height: 1.8; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>GitHub Events Monitor API</h1>

            <h2>Current Status</h2>
            <p><strong>Total events collected:</strong> {total_events}</p>
            <p><strong>Last updated:</strong> {last_updated}</p>

            <h2>Available Endpoints</h2>
            <ul>
                <li><a href="/docs">API Documentation (Swagger)</a></li>
                <li><a href="/events/summary?offset_minutes=240">Events Summary (last 4 hours)</a></li>
                <li><a href="/repository/average-pr-time?repo=microsoft/vscode">Average PR Time Example</a></li>
                <li><a href="/visualization/events">Events Visualization</a></li>
                <li><a href="/health">Health Check</a></li>
            </ul>
        </div>
    </body>
    </html>
    """


@application.get("/health")
async def health_check():
    """Basic health check endpoint."""
    uptime = 0
    if monitor.start_time:
        uptime = (datetime.now() - monitor.start_time).total_seconds() / 60

    return {
        "status": "healthy",
        "timestamp": datetime.now(),
        "total_events": len(monitor.events),
        "monitoring_active": monitor.is_monitoring_active,
        "uptime_minutes": round(uptime, 1)
    }


@application.get("/events/summary", response_model=List[EventSummary])
async def get_events_summary_endpoint(
    offset_minutes: int = Query(240, ge=1, le=1440, description="Look back time in minutes")
):
    """Get event counts grouped by type for the specified time period."""
    time_offset = TimeOffset(minutes=offset_minutes)
    summary = get_events_summary(monitor.events, time_offset)

    if not summary:
        logger.info(f"No events found for {offset_minutes} minutes")
        return []

    logger.info(f"Returned {len(summary)} event types for {offset_minutes} minutes")
    return summary


@application.get("/repository/average-pr-time", response_model=RepositoryStats)
async def get_average_pr_time(
    repo: str = Query(..., description="Repository in format 'owner/repo'")
):
    """Calculate average time between pull requests for a repository."""
    # Basic validation
    if not repo or "/" not in repo or repo.count("/") != 1:
        raise HTTPException(
            status_code=400,
            detail="Repository must be in format 'owner/repo' (e.g., 'microsoft/vscode')"
        )

    try:
        stats = metrics_calculator.calculate_repository_stats(monitor.events, repo)
        logger.info(f"Calculated stats for '{repo}': {stats.total_events} events")
        return stats
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@application.get("/events/by-repository")
async def get_events_by_repository_endpoint(
    offset_minutes: int = Query(240, ge=1, le=1440, description="Look back time in minutes"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of repositories")
):
    """Get events grouped by repository for the time period."""
    time_offset = TimeOffset(minutes=offset_minutes)
    events_by_repo = get_events_by_repository(
        monitor.events, time_offset, limit
    )

    return {
        "repositories": events_by_repo,
        "total_repositories": len(events_by_repo),
        "time_period_minutes": offset_minutes
    }


@application.get("/visualization/events", response_class=HTMLResponse)
async def visualize_events(
    offset_minutes: int = Query(240, ge=1, le=1440, description="Look back time in minutes")
):
    """Interactive timeline chart of events."""
    time_offset = TimeOffset(minutes=offset_minutes)
    return create_events_chart(monitor.events, time_offset)


@application.get("/visualization/repository-activity", response_class=HTMLResponse)
async def visualize_repository_activity(
    offset_minutes: int = Query(240, ge=1, le=1440, description="Look back time in minutes"),
    top_repos: int = Query(10, ge=1, le=20, description="Number of top repositories")
):
    """Repository activity comparison chart."""
    time_offset = TimeOffset(minutes=offset_minutes)
    return create_repository_activity_chart(monitor.events, time_offset, top_repos)


@application.get("/stats")
async def get_system_stats():
    """System statistics for monitoring and debugging."""
    events_by_type = get_events_by_type(monitor.events)

    uptime = 0
    if monitor.start_time:
        uptime = (datetime.now() - monitor.start_time).total_seconds() / 60

    oldest_event = None
    newest_event = None
    if monitor.events:
        timestamps = [e.created_at for e in monitor.events]
        oldest_event = min(timestamps)
        newest_event = max(timestamps)

    return {
        "system": {
            "total_events": len(monitor.events),
            "monitoring_active": monitor.is_monitoring_active,
            "uptime_minutes": round(uptime, 1)
        },
        "events": {
            "by_type": events_by_type,
            "oldest_event": oldest_event,
            "newest_event": newest_event
        }
    }


if __name__ == "__main__":
    uvicorn.run(
        "main:application",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )