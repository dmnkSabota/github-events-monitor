"""
Tests for GitHub Events Monitor

Unit tests covering the main functionality of the application.
"""
import pytest
from datetime import datetime, timedelta
from collections import deque
from fastapi.testclient import TestClient

from main import application
from models import GitHubEvent, TimeOffset
from metrics import MetricsCalculator, get_events_summary, get_events_by_repository
from github_monitor import GitHubEventsMonitor

client = TestClient(application)


class TestAPI:
    """Test REST API endpoints."""

    def test_home_page(self):
        """Home page should return HTML with basic info."""
        response = client.get("/")
        assert response.status_code == 200
        assert "GitHub Events Monitor" in response.text
        assert "Total events collected" in response.text

    def test_health_check(self):
        """Health endpoint should return basic system status."""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert "total_events" in data
        assert "monitoring_active" in data

    def test_events_summary_endpoint(self):
        """Events summary should return empty list when no events."""
        response = client.get("/events/summary?offset_minutes=10")
        assert response.status_code == 200
        assert response.json() == []

    def test_events_summary_validation(self):
        """Should validate time offset parameters."""
        response = client.get("/events/summary?offset_minutes=0")
        assert response.status_code == 422

        response = client.get("/events/summary?offset_minutes=2000")
        assert response.status_code == 422

    def test_repository_stats_invalid_format(self):
        """Should reject invalid repository formats."""
        response = client.get("/repository/average-pr-time?repo=invalid")
        assert response.status_code == 400
        assert "owner/repo" in response.json()["detail"]

    def test_repository_stats_not_found(self):
        """Should return 404 for repositories with no events."""
        response = client.get("/repository/average-pr-time?repo=owner/repo")
        assert response.status_code == 404

    def test_stats_endpoint(self):
        """System stats should return basic metrics."""
        response = client.get("/stats")
        assert response.status_code == 200

        data = response.json()
        assert "system" in data
        assert "events" in data
        assert data["system"]["total_events"] == 0

    def test_visualization_endpoints(self):
        """Visualization endpoints should return HTML."""
        response = client.get("/visualization/events?offset_minutes=60")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")

        response = client.get("/visualization/repository-activity?offset_minutes=120")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")


class TestModels:
    """Test data models work correctly."""

    def test_github_event_creation(self):
        """Should create GitHubEvent with all required fields."""
        event = GitHubEvent(
            id="12345",
            type="PullRequestEvent",
            actor="testuser",
            repository="owner/repo",
            created_at=datetime.now(),
            payload={"action": "opened"}
        )

        assert event.id == "12345"
        assert event.type == "PullRequestEvent"
        assert event.actor == "testuser"
        assert event.repository == "owner/repo"

    def test_time_offset_validation(self):
        """Should validate time offset ranges."""
        offset = TimeOffset(minutes=60)
        assert offset.minutes == 60

        with pytest.raises(ValueError):
            TimeOffset(minutes=0)

        with pytest.raises(ValueError):
            TimeOffset(minutes=2000)


class TestMetricsCalculator:
    """Test the metrics calculation logic."""

    def setup_method(self):
        """Create test data for each test."""
        self.calculator = MetricsCalculator()
        self.events = deque()

        now = datetime.now()
        self.events.extend([
            GitHubEvent(
                id="1",
                type="PullRequestEvent",
                actor="user1",
                repository="owner/repo",
                created_at=now - timedelta(minutes=5),
                payload={}
            ),
            GitHubEvent(
                id="2",
                type="WatchEvent",
                actor="user2",
                repository="owner/repo",
                created_at=now - timedelta(minutes=3),
                payload={}
            ),
            GitHubEvent(
                id="3",
                type="PullRequestEvent",
                actor="user1",
                repository="owner/repo",
                created_at=now - timedelta(minutes=1),
                payload={}
            )
        ])

    def test_events_summary(self):
        """Should group events by type and calculate percentages."""
        time_offset = TimeOffset(minutes=10)
        summary = get_events_summary(self.events, time_offset)

        assert len(summary) == 2

        event_types = {s.event_type for s in summary}
        assert "PullRequestEvent" in event_types
        assert "WatchEvent" in event_types

        pr_summary = next(s for s in summary if s.event_type == "PullRequestEvent")
        assert pr_summary.count == 2
        assert pr_summary.percentage == 66.67

    def test_repository_stats(self):
        """Should calculate comprehensive repository statistics."""
        stats = self.calculator.calculate_repository_stats(self.events, "owner/repo")

        assert stats.repository == "owner/repo"
        assert stats.total_events == 3
        assert stats.pull_request_events == 2
        assert stats.watch_events == 1
        assert stats.unique_actors == 2

        # Should calculate average time between PRs (5 min - 1 min = 4 minutes)
        assert stats.average_time_between_prs == 4.0
        assert stats.average_time_between_prs_human == "4.0 minutes"

    def test_repository_stats_no_events(self):
        """Should raise error for repositories with no events."""
        with pytest.raises(ValueError, match="No events found"):
            self.calculator.calculate_repository_stats(self.events, "nonexistent/repo")

    def test_repository_stats_insufficient_prs(self):
        """Should handle repositories with fewer than 2 PRs."""
        events = deque([
            GitHubEvent(
                id="1",
                type="PullRequestEvent",
                actor="user1",
                repository="single/pr",
                created_at=datetime.now(),
                payload={}
            ),
            GitHubEvent(
                id="2",
                type="WatchEvent",
                actor="user2",
                repository="single/pr",
                created_at=datetime.now(),
                payload={}
            )
        ])

        stats = self.calculator.calculate_repository_stats(events, "single/pr")
        assert stats.average_time_between_prs is None
        assert stats.average_time_between_prs_human is None

    def test_events_by_repository(self):
        """Should group events by repository."""
        time_offset = TimeOffset(minutes=10)
        repo_events = get_events_by_repository(self.events, time_offset, limit=5)

        assert len(repo_events) == 1
        assert repo_events[0].repository == "owner/repo"
        assert repo_events[0].total_events == 3


class TestGitHubMonitor:
    """Test the GitHub monitoring functionality."""

    def test_monitor_initialization(self):
        """Should initialize with empty state."""
        monitor = GitHubEventsMonitor()

        assert len(monitor.events) == 0
        assert len(monitor.processed_ids) == 0
        assert monitor.start_time is None
        assert monitor.is_monitoring_active

    def test_create_event_from_api_data(self):
        """Should convert GitHub API data to our event model."""
        monitor = GitHubEventsMonitor()

        api_data = {
            "id": "12345",
            "type": "PullRequestEvent",
            "created_at": "2023-01-01T12:00:00Z",
            "actor": {"login": "testuser"},
            "repo": {"name": "owner/repo"},
            "payload": {"action": "opened"}
        }

        event = monitor._create_event(api_data)

        assert event is not None
        assert event.id == "12345"
        assert event.type == "PullRequestEvent"
        assert event.actor == "testuser"
        assert event.repository == "owner/repo"

    def test_create_event_handles_missing_data(self):
        """Should handle API data with missing fields."""
        monitor = GitHubEventsMonitor()

        api_data = {
            "id": "12345",
            "type": "PullRequestEvent",
            "created_at": "2023-01-01T12:00:00Z",
            "actor": {},
            "repo": {},
            "payload": {}
        }

        event = monitor._create_event(api_data)

        assert event is not None
        assert event.actor == "unknown"
        assert event.repository == "unknown/unknown"

    def test_get_events_in_timeframe(self):
        """Should filter events by time window."""
        monitor = GitHubEventsMonitor()
        now = datetime.now()

        monitor.events.extend([
            GitHubEvent(
                id="1",
                type="PullRequestEvent",
                actor="user1",
                repository="owner/repo",
                created_at=now - timedelta(minutes=5),
                payload={}
            ),
            GitHubEvent(
                id="2",
                type="WatchEvent",
                actor="user2",
                repository="owner/repo",
                created_at=now - timedelta(minutes=15),
                payload={}
            )
        ])

        recent_events = monitor.get_events_in_timeframe(10)

        assert len(recent_events) == 1
        assert recent_events[0].id == "1"

    def test_get_events_by_repository(self):
        """Should filter events by repository."""
        monitor = GitHubEventsMonitor()

        monitor.events.extend([
            GitHubEvent(
                id="1",
                type="PullRequestEvent",
                actor="user1",
                repository="owner/repo1",
                created_at=datetime.now(),
                payload={}
            ),
            GitHubEvent(
                id="2",
                type="WatchEvent",
                actor="user2",
                repository="owner/repo2",
                created_at=datetime.now(),
                payload={}
            )
        ])

        repo1_events = monitor.get_events_by_repository("owner/repo1")
        assert len(repo1_events) == 1
        assert repo1_events[0].repository == "owner/repo1"


if __name__ == "__main__":
    pytest.main([__file__])
