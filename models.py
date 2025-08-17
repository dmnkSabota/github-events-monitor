"""
Data models for GitHub Events Monitor

Pydantic models for data validation and serialization.
"""
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field


class GitHubEvent(BaseModel):
    """Represents a GitHub event from the API."""
    id: str
    type: str
    actor: str
    repository: str
    created_at: datetime
    payload: Dict[str, Any] = {}

    @classmethod
    def validate_event_type(cls, v):
        allowed = {"WatchEvent", "PullRequestEvent", "IssuesEvent"}
        if v not in allowed:
            raise ValueError(f"Event type must be one of: {allowed}")
        return v

    @classmethod
    def validate_repository_format(cls, v):
        if not v or '/' not in v or v.count('/') != 1:
            raise ValueError("Repository must be in format 'owner/repo'")
        return v

    model_config = {"json_encoders": {datetime: lambda v: v.isoformat()}}


class EventSummary(BaseModel):
    """Summary of events by type for the events summary endpoint."""
    event_type: str
    count: int = Field(..., ge=0)
    percentage: float = Field(..., ge=0, le=100)

    @classmethod
    def round_percentage(cls, v):
        return round(v, 2)


class TimeOffset(BaseModel):
    """Time offset for queries (1 minute to 24 hours)."""
    minutes: int = Field(..., ge=1, le=1440)

    @property
    def timedelta(self) -> timedelta:
        return timedelta(minutes=self.minutes)

    @property
    def human_readable(self) -> str:
        if self.minutes < 60:
            return f"{self.minutes} minutes"
        elif self.minutes < 1440:
            hours = self.minutes / 60
            return f"{hours:.1f} hours"
        else:
            days = self.minutes / 1440
            return f"{days:.1f} days"


class RepositoryStats(BaseModel):
    """Statistics for the repository average PR time endpoint."""
    repository: str
    total_events: int = Field(..., ge=0)
    pull_request_events: int = Field(..., ge=0)
    watch_events: int = Field(..., ge=0)
    issues_events: int = Field(..., ge=0)

    # PR timing metrics
    average_time_between_prs: Optional[float] = None
    average_time_between_prs_human: Optional[str] = None

    # Additional context
    first_event_time: Optional[datetime] = None
    last_event_time: Optional[datetime] = None
    unique_actors: int = Field(..., ge=0)

    @classmethod
    def validate_repository_format(cls, v):
        if not v or '/' not in v or v.count('/') != 1:
            raise ValueError("Repository must be in format 'owner/repo'")
        return v

    model_config = {"json_encoders": {datetime: lambda v: v.isoformat() if v else None}}


class RepositoryEventCount(BaseModel):
    """Event count per repository for grouping endpoints."""
    repository: str
    total_events: int = Field(..., ge=0)
    event_breakdown: Dict[str, int] = {}

    @property
    def most_common_event_type(self) -> Optional[str]:
        if not self.event_breakdown:
            return None
        return max(self.event_breakdown.items(), key=lambda x: x[1])[0]
