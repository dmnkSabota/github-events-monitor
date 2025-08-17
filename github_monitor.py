"""
GitHub Events Monitor

Monitors GitHub API events and stores them in memory for analysis.
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Set, Optional, Dict, Any
import httpx
from collections import deque

from models import GitHubEvent
from config import Config

logger = logging.getLogger(__name__)


class GitHubEventsMonitor:
    """Monitors GitHub events and stores them in memory."""

    def __init__(self):
        self.events: deque = deque(maxlen=Config.MAX_EVENTS)
        self.processed_ids: Set[str] = set()
        self.start_time: Optional[datetime] = None
        self._stop_monitoring = False
        self.client = self._setup_http_client()

    @staticmethod
    def _setup_http_client() -> httpx.AsyncClient:
        """Setup HTTP client with GitHub API headers."""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "github-events-monitor/1.0"
        }

        if Config.GITHUB_TOKEN:
            headers["Authorization"] = f"token {Config.GITHUB_TOKEN}"
            logger.info("Using GitHub token for authentication")

        return httpx.AsyncClient(timeout=30.0, headers=headers)

    async def start_monitoring(self) -> None:
        """Start the monitoring loop."""
        self.start_time = datetime.now()
        self._stop_monitoring = False
        logger.info("Starting GitHub events monitoring...")

        try:
            while not self._stop_monitoring:
                await self._poll_and_process()
                await asyncio.sleep(Config.POLLING_INTERVAL)
        except asyncio.CancelledError:
            logger.info("Monitoring cancelled")
        except Exception as e:
            logger.error(f"Fatal monitoring error: {e}")
        finally:
            await self.client.aclose()

    async def _poll_and_process(self) -> None:
        """Poll GitHub API and process new events."""
        try:
            response = await self.client.get(Config.GITHUB_API_URL)

            if response.status_code == 200:
                events_data = response.json()
                new_count = self._process_events(events_data)
                logger.info(f"Processed {len(events_data)} events, {new_count} new")
            elif response.status_code == 403:
                logger.warning("Rate limited, waiting...")
                await asyncio.sleep(Config.ERROR_RETRY_DELAY)
            else:
                logger.warning(f"GitHub API returned status {response.status_code}")
        except httpx.RequestError as e:
            logger.error(f"Request failed: {e}")
            await asyncio.sleep(Config.ERROR_RETRY_DELAY)

    def _process_events(self, events_data: List[Dict[str, Any]]) -> int:
        """Process events from GitHub API response."""
        new_events = 0

        for event_data in events_data:
            event_type = event_data.get('type')
            event_id = event_data.get('id')

            # Skip if not monitored type or already processed
            if (event_type not in Config.MONITORED_EVENTS or
                    event_id in self.processed_ids):
                continue

            # Create and store event
            github_event = self._create_event(event_data)
            if github_event:
                self.events.append(github_event)
                self.processed_ids.add(event_id)
                new_events += 1

        # Cleanup old processed IDs to prevent memory growth
        self._cleanup_processed_ids()
        return new_events

    @staticmethod
    def _create_event(event_data: Dict[str, Any]) -> Optional[GitHubEvent]:
        """Create GitHubEvent from API data."""
        try:
            # Parse timestamp
            timestamp_str = event_data.get('created_at', '')
            created_at = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            created_at = created_at.replace(tzinfo=None)

            # Extract required fields
            repo_name = event_data.get('repo', {}).get('name', 'unknown/unknown')
            actor_name = event_data.get('actor', {}).get('login', 'unknown')

            return GitHubEvent(
                id=event_data.get('id'),
                type=event_data.get('type'),
                actor=actor_name,
                repository=repo_name,
                created_at=created_at,
                payload=event_data.get('payload', {})
            )
        except Exception as e:
            logger.error(f"Error creating event: {e}")
            return None

    def _cleanup_processed_ids(self) -> None:
        """Remove old processed IDs to prevent memory growth."""
        if len(self.processed_ids) > Config.MAX_PROCESSED_IDS:
            old_ids = list(self.processed_ids)[:len(self.processed_ids)//3]
            self.processed_ids -= set(old_ids)

    def stop_monitoring(self) -> None:
        """Stop the monitoring loop."""
        self._stop_monitoring = True
        logger.info("Monitoring stop requested")

    @property
    def is_monitoring_active(self) -> bool:
        """Check if monitoring is currently active."""
        return not self._stop_monitoring

    def get_events_in_timeframe(self, minutes_back: int) -> List[GitHubEvent]:
        """Get events from the last N minutes."""
        cutoff = datetime.now() - timedelta(minutes=minutes_back)
        return [event for event in self.events if event.created_at >= cutoff]

    def get_events_by_repository(self, repository: str) -> List[GitHubEvent]:
        """Get all events for a specific repository."""
        return [event for event in self.events if event.repository == repository]

    def get_monitoring_status(self) -> Dict[str, Any]:
        """Get current monitoring status."""
        return {
            "monitoring_active": not self._stop_monitoring,
            "total_events": len(self.events),
            "start_time": self.start_time,
            "processed_ids_count": len(self.processed_ids)
        }
