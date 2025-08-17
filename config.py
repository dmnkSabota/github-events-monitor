"""
Configuration for GitHub Events Monitor

Application configuration with environment variable support.
"""
import os
from typing import Set, Dict, Any


class Config:
    """Application configuration with environment variable support."""

    # GitHub API configuration
    GITHUB_API_URL = "https://api.github.com/events"
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

    # Event types to monitor
    MONITORED_EVENTS: Set[str] = {
        "WatchEvent",
        "PullRequestEvent",
        "IssuesEvent"
    }

    # Polling and timing settings
    POLLING_INTERVAL = int(os.getenv("POLLING_INTERVAL", "30"))
    ERROR_RETRY_DELAY = int(os.getenv("ERROR_RETRY_DELAY", "60"))

    # Storage limits for in-memory storage
    MAX_EVENTS = int(os.getenv("MAX_EVENTS", "10000"))
    MAX_PROCESSED_IDS = int(os.getenv("MAX_PROCESSED_IDS", "50000"))

    # API server settings
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", "8000"))

    # Logging configuration
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"

    @classmethod
    def validate(cls) -> None:
        """Validate critical configuration settings."""
        if cls.POLLING_INTERVAL < 10:
            raise ValueError("POLLING_INTERVAL must be at least 10 seconds")

        if cls.MAX_EVENTS < 100:
            raise ValueError("MAX_EVENTS must be at least 100")

        if not (1000 <= cls.API_PORT <= 65535):
            raise ValueError("API_PORT must be between 1000-65535")

    @classmethod
    def get_summary(cls) -> Dict[str, Any]:
        """Get current configuration for debugging."""
        return {
            "github_token_set": bool(cls.GITHUB_TOKEN),
            "polling_interval": cls.POLLING_INTERVAL,
            "max_events": cls.MAX_EVENTS,
            "api_port": cls.API_PORT,
            "debug_mode": cls.DEBUG,
            "monitored_events": list(cls.MONITORED_EVENTS)
        }


# Event type metadata for visualization
EVENT_TYPES = {
    "WatchEvent": {"color": "#007bff", "priority": "low"},
    "PullRequestEvent": {"color": "#28a745", "priority": "high"},
    "IssuesEvent": {"color": "#ffc107", "priority": "medium"}
}

# API documentation metadata
API_INFO = {
    "title": "GitHub Events Monitor API",
    "description": "Real-time GitHub events monitoring with PR metrics",
    "version": "1.0.0"
}

# Validate configuration on import
Config.validate()
