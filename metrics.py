"""
Metrics Calculator for GitHub Events Monitor

Handles statistical calculations and analysis of GitHub events.
"""
import logging
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import deque

from models import GitHubEvent, EventSummary, RepositoryStats, TimeOffset, RepositoryEventCount

logger = logging.getLogger(__name__)


def get_events_summary(events_storage: deque, time_offset: TimeOffset) -> List[EventSummary]:
    """Get event counts by type for the last N minutes."""
    cutoff = datetime.now() - time_offset.timedelta
    recent_events = [e for e in events_storage if e.created_at >= cutoff]

    if not recent_events:
        logger.info(f"No events in last {time_offset.minutes} minutes")
        return []

    # Count by event type and calculate percentages
    type_counts = Counter(event.type for event in recent_events)
    total = len(recent_events)

    summaries = []
    for event_type, count in type_counts.items():
        percentage = round((count / total) * 100, 2)
        summaries.append(EventSummary(
            event_type=event_type,
            count=count,
            percentage=percentage
        ))

    # Sort by count (most active first)
    summaries.sort(key=lambda x: x.count, reverse=True)

    logger.info(f"Found {len(summaries)} event types, {total} total events")
    return summaries


def get_events_by_repository(events_storage: deque, time_offset: TimeOffset,
                             limit: int = 10) -> List[RepositoryEventCount]:
    """Get top repositories by activity in the time period."""
    cutoff = datetime.now() - time_offset.timedelta
    recent_events = [e for e in events_storage if e.created_at >= cutoff]

    if not recent_events:
        return []

    # Group by repository
    repo_events = defaultdict(list)
    for event in recent_events:
        repo_events[event.repository].append(event)

    # Build stats for each repo
    repo_stats = []
    for repo, events in repo_events.items():
        event_breakdown = Counter(event.type for event in events)

        repo_stats.append(RepositoryEventCount(
            repository=repo,
            total_events=len(events),
            event_breakdown=dict(event_breakdown)
        ))

    # Sort by activity and limit results
    repo_stats.sort(key=lambda x: x.total_events, reverse=True)
    return repo_stats[:limit]


def _create_time_intervals(cutoff: datetime, interval_minutes: int) -> List[datetime]:
    """Create time intervals for bucketing events."""
    intervals = []
    current = cutoff
    end_time = datetime.now()

    while current < end_time:
        intervals.append(current)
        current += timedelta(minutes=interval_minutes)

    return intervals


def _bucket_events_by_time(events: List[GitHubEvent], intervals: List[datetime],
                           interval_minutes: int) -> Dict[int, Dict[str, int]]:
    """Group events into time buckets."""
    bucketed_data = defaultdict(lambda: defaultdict(int))

    for event in events:
        for i, interval_start in enumerate(intervals):
            interval_end = interval_start + timedelta(minutes=interval_minutes)
            if interval_start <= event.created_at < interval_end:
                bucketed_data[i][event.type] += 1
                break

    return bucketed_data


def _format_for_charts(bucketed_data: Dict[int, Dict[str, int]],
                       intervals: List[datetime], events: List[GitHubEvent]) -> Dict[str, Any]:
    """Convert bucketed data into Chart.js format."""
    labels = [interval.strftime("%H:%M") for interval in intervals]
    event_types = set(event.type for event in events)

    # Colors for different event types
    colors = {
        "PullRequestEvent": "#28a745",
        "WatchEvent": "#007bff",
        "IssuesEvent": "#ffc107"
    }

    # Build datasets for each event type
    datasets = []
    for event_type in sorted(event_types):
        data = [bucketed_data[i].get(event_type, 0) for i in range(len(intervals))]
        color = colors.get(event_type, "#6c757d")

        datasets.append({
            "label": event_type,
            "data": data,
            "borderColor": color,
            "backgroundColor": color + "33",
            "fill": False,
            "tension": 0.1
        })

    return {"labels": labels, "datasets": datasets}


def get_timeline_data(events_storage: deque, time_offset: TimeOffset,
                      interval_minutes: int = 5) -> Dict[str, Any]:
    """Create timeline data for charts by grouping events into time buckets."""
    cutoff = datetime.now() - time_offset.timedelta
    recent_events = [e for e in events_storage if e.created_at >= cutoff]

    if not recent_events:
        return {"labels": [], "datasets": []}

    # Create time intervals
    intervals = _create_time_intervals(cutoff, interval_minutes)

    # Group events into time buckets
    bucketed_data = _bucket_events_by_time(recent_events, intervals, interval_minutes)

    # Format for Chart.js
    return _format_for_charts(bucketed_data, intervals, recent_events)


def get_events_by_type(events_storage: deque) -> Dict[str, int]:
    """Simple count of all events by type."""
    event_counts = Counter(event.type for event in events_storage)
    return dict(event_counts)


def get_top_actors(events_storage: deque, time_offset: TimeOffset,
                   limit: int = 10) -> List[Dict[str, Any]]:
    """Find most active contributors in the time period."""
    cutoff = datetime.now() - time_offset.timedelta
    recent_events = [e for e in events_storage if e.created_at >= cutoff]

    if not recent_events:
        return []

    actor_counts = Counter(event.actor for event in recent_events)

    top_actors = []
    for actor, count in actor_counts.most_common(limit):
        actor_events = [e for e in recent_events if e.actor == actor]
        event_breakdown = Counter(e.type for e in actor_events)

        top_actors.append({
            "actor": actor,
            "total_events": count,
            "event_breakdown": dict(event_breakdown)
        })

    return top_actors


def get_summary_statistics(events_storage: deque) -> Dict[str, Any]:
    """Overall system stats for monitoring."""
    if not events_storage:
        return {"message": "No events available"}

    events_list = list(events_storage)

    # Basic counts
    total_events = len(events_list)
    event_types = get_events_by_type(events_storage)

    # Time range
    timestamps = [e.created_at for e in events_list]
    oldest = min(timestamps) if timestamps else None
    newest = max(timestamps) if timestamps else None

    # Top entities
    repo_counts = Counter(e.repository for e in events_list)
    actor_counts = Counter(e.actor for e in events_list)

    return {
        "total_events": total_events,
        "event_types": event_types,
        "date_range": {"oldest": oldest, "newest": newest},
        "top_repositories": [{"repository": repo, "events": count}
                             for repo, count in repo_counts.most_common(5)],
        "top_actors": [{"actor": actor, "events": count}
                       for actor, count in actor_counts.most_common(5)]
    }


class MetricsCalculator:
    """
    Calculates metrics from GitHub events including:
    - Event summaries by type
    - PR timing analysis
    - Timeline data for charts
    - Repository activity stats
    """

    def calculate_repository_stats(self, events_storage: deque, repository: str) -> RepositoryStats:
        """Calculate comprehensive stats for a repository including PR timing."""
        repo_events = [e for e in events_storage if e.repository == repository]

        if not repo_events:
            raise ValueError(f"No events found for repository '{repository}'")

        # Count different event types
        event_counts = Counter(event.type for event in repo_events)

        # Calculate average time between PRs
        pr_timing = self._calculate_pr_timing(repo_events)

        # Find first and last activity
        sorted_events = sorted(repo_events, key=lambda x: x.created_at)
        first_event = sorted_events[0].created_at
        last_event = sorted_events[-1].created_at

        # Count unique contributors
        unique_actors = len(set(event.actor for event in repo_events))

        return RepositoryStats(
            repository=repository,
            total_events=len(repo_events),
            pull_request_events=event_counts.get("PullRequestEvent", 0),
            watch_events=event_counts.get("WatchEvent", 0),
            issues_events=event_counts.get("IssuesEvent", 0),
            average_time_between_prs=pr_timing["average_minutes"],
            average_time_between_prs_human=pr_timing["human_readable"],
            first_event_time=first_event,
            last_event_time=last_event,
            unique_actors=unique_actors
        )

    def _calculate_pr_timing(self, repo_events: List[GitHubEvent]) -> Dict[str, Optional[Any]]:
        """Calculate average time between consecutive PR events."""
        pr_events = [e for e in repo_events if e.type == "PullRequestEvent"]

        if len(pr_events) < 2:
            return {"average_minutes": None, "human_readable": None}

        # Sort chronologically
        pr_events.sort(key=lambda x: x.created_at)

        # Calculate time gaps between consecutive PRs
        time_gaps = []
        for i in range(1, len(pr_events)):
            gap = pr_events[i].created_at - pr_events[i - 1].created_at
            time_gaps.append(gap.total_seconds() / 60)

        if not time_gaps:
            return {"average_minutes": None, "human_readable": None}

        # Calculate average
        avg_minutes = sum(time_gaps) / len(time_gaps)
        human_readable = self._format_duration(avg_minutes)

        return {
            "average_minutes": round(avg_minutes, 2),
            "human_readable": human_readable
        }

    @staticmethod
    def _format_duration(minutes: float) -> str:
        """Convert minutes to human-readable format."""
        if minutes < 1:
            return f"{int(minutes * 60)} seconds"
        elif minutes < 60:
            return f"{minutes:.1f} minutes"
        elif minutes < 1440:
            hours = minutes / 60
            return f"{hours:.1f} hours"
        else:
            days = minutes / 1440
            return f"{days:.1f} days"
