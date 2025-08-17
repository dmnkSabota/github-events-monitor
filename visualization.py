"""
Data Visualization for GitHub Events Monitor

Creates interactive charts showing event activity over time.
"""
import json
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from collections import deque

from models import TimeOffset

CHART_COLORS = {
    "PullRequestEvent": "#28a745",
    "WatchEvent": "#007bff",
    "IssuesEvent": "#ffc107",
    "default": "#6c757d"
}

CHART_STYLES = """
body { font-family: Arial, sans-serif; margin: 20px; background: #f8f9fa; }
.container { max-width: 1200px; margin: 0 auto; background: white; 
             padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
.chart-container { position: relative; height: 400px; margin: 20px 0; }
.info { background: #e9ecef; padding: 10px; border-radius: 5px; margin-bottom: 20px; }
h1 { color: #333; text-align: center; }
"""


def create_events_chart(events_storage: deque, time_offset: TimeOffset) -> str:
    """Create an interactive timeline chart showing events over time."""
    cutoff = datetime.now() - time_offset.timedelta
    recent_events = [e for e in events_storage if e.created_at >= cutoff]

    if not recent_events:
        return _no_data_page("No events found in the specified time period")

    # Create timeline data (5-minute intervals)
    timeline_data = _create_timeline(recent_events, time_offset)

    # Event statistics for the info box
    event_counts = Counter(event.type for event in recent_events)
    total = len(recent_events)

    stats_html = _create_stats_html(event_counts, total)

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>GitHub Events Timeline</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            {CHART_STYLES}
            .stats {{ display: flex; justify-content: space-around; margin: 20px 0; 
                     padding: 15px; background: #f8f9fa; border-radius: 5px; }}
            .stat {{ text-align: center; }}
            .stat-value {{ font-size: 24px; font-weight: bold; color: #007bff; }}
            .stat-label {{ font-size: 14px; color: #6c757d; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>GitHub Events Timeline</h1>
            <div class="info">
                <strong>Time Period:</strong> Last {time_offset.minutes} minutes | 
                <strong>Total Events:</strong> {total} | 
                <strong>Generated:</strong> {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
            </div>
            
            <div class="stats">{stats_html}</div>
            
            <div class="chart-container">
                <canvas id="eventsChart"></canvas>
            </div>

            <script>
                const ctx = document.getElementById('eventsChart').getContext('2d');
                new Chart(ctx, {{
                    type: 'line',
                    data: {json.dumps(timeline_data)},
                    options: {{
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {{
                            title: {{ display: true, text: 'GitHub Events Over Time (5-minute intervals)' }},
                            legend: {{ display: true, position: 'top' }}
                        }},
                        scales: {{
                            x: {{ title: {{ display: true, text: 'Time' }} }},
                            y: {{ title: {{ display: true, text: 'Number of Events' }}, beginAtZero: true }}
                        }}
                    }}
                }});
            </script>
        </div>
    </body>
    </html>
    """


def create_repository_activity_chart(events_storage: deque, time_offset: TimeOffset, top_repos: int = 10) -> str:
    """Create a bar chart showing top repository activity."""
    cutoff = datetime.now() - time_offset.timedelta
    recent_events = [e for e in events_storage if e.created_at >= cutoff]

    if not recent_events:
        return _no_data_page("No repository activity found in the specified time period")

    # Group events by repository
    repo_activity = defaultdict(lambda: defaultdict(int))
    for event in recent_events:
        repo_activity[event.repository][event.type] += 1

    # Get top repositories by total activity
    repo_totals = {repo: sum(events.values()) for repo, events in repo_activity.items()}
    top_repositories = sorted(repo_totals.items(), key=lambda x: x[1], reverse=True)[:top_repos]

    # Prepare chart data
    chart_data = _prepare_repository_chart_data(repo_activity, top_repositories)

    # Repository details list
    details_html = _create_repository_details_html(top_repositories, repo_activity)

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Repository Activity</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            {CHART_STYLES}
            .chart-container {{ position: relative; height: 500px; margin: 20px 0; }}
            .repository-list {{ margin-top: 20px; background: #f8f9fa; padding: 15px; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Top Repository Activity</h1>
            <div class="info">
                <strong>Time Period:</strong> Last {time_offset.minutes} minutes | 
                <strong>Top Repositories:</strong> {len(top_repositories)} | 
                <strong>Generated:</strong> {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
            </div>

            <div class="chart-container">
                <canvas id="repoChart"></canvas>
            </div>

            <div class="repository-list">
                <h3>Repository Details</h3>
                {details_html}
            </div>

            <script>
                const ctx = document.getElementById('repoChart').getContext('2d');
                new Chart(ctx, {{
                    type: 'bar',
                    data: {json.dumps(chart_data)},
                    options: {{
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {{
                            title: {{ display: true, text: 'Repository Activity by Event Type' }},
                            legend: {{ display: true, position: 'top' }}
                        }},
                        scales: {{
                            x: {{ 
                                title: {{ display: true, text: 'Repository' }},
                                ticks: {{ maxRotation: 45, minRotation: 45 }}
                            }},
                            y: {{ 
                                title: {{ display: true, text: 'Number of Events' }},
                                beginAtZero: true
                            }}
                        }}
                    }}
                }});
            </script>
        </div>
    </body>
    </html>
    """


def _create_timeline(events, time_offset, interval_minutes=5):
    """Create timeline data by bucketing events into time intervals."""
    cutoff = datetime.now() - time_offset.timedelta

    # Create time intervals
    intervals = []
    current = cutoff
    end_time = datetime.now()

    while current < end_time:
        intervals.append(current)
        current += timedelta(minutes=interval_minutes)

    # Group events into time buckets
    bucketed_data = defaultdict(lambda: defaultdict(int))

    for event in events:
        for i, interval_start in enumerate(intervals):
            interval_end = interval_start + timedelta(minutes=interval_minutes)
            if interval_start <= event.created_at < interval_end:
                bucketed_data[i][event.type] += 1
                break

    # Format for Chart.js
    labels = [interval.strftime("%H:%M") for interval in intervals]
    event_types = set(event.type for event in events)

    datasets = []
    for event_type in sorted(event_types):
        data = [bucketed_data[i].get(event_type, 0) for i in range(len(intervals))]
        color = CHART_COLORS.get(event_type, CHART_COLORS["default"])

        datasets.append({
            "label": event_type,
            "data": data,
            "borderColor": color,
            "backgroundColor": color + "33",
            "fill": False,
            "tension": 0.1
        })

    return {"labels": labels, "datasets": datasets}


def _create_stats_html(event_counts: Counter, total: int) -> str:
    """Create HTML for event statistics."""
    stats_html = ""
    for event_type, count in event_counts.most_common():
        percentage = (count / total) * 100
        stats_html += f"""
        <div class="stat">
            <div class="stat-value">{count}</div>
            <div class="stat-label">{event_type}<br>({percentage:.1f}%)</div>
        </div>"""
    return stats_html


def _prepare_repository_chart_data(repo_activity, top_repositories):
    """Prepare chart data for repository activity visualization."""
    labels = [repo for repo, _ in top_repositories]
    event_types = set()
    for events in repo_activity.values():
        event_types.update(events.keys())

    datasets = []
    for event_type in sorted(event_types):
        data = [repo_activity[repo].get(event_type, 0) for repo, _ in top_repositories]
        color = CHART_COLORS.get(event_type, CHART_COLORS["default"])

        datasets.append({
            "label": event_type,
            "data": data,
            "backgroundColor": color,
            "borderColor": color,
            "borderWidth": 1
        })

    return {"labels": labels, "datasets": datasets}


def _create_repository_details_html(top_repositories, repo_activity):
    """Create HTML for repository details list."""
    details_html = ""
    for repo, total_count in top_repositories:
        event_breakdown = repo_activity[repo]
        breakdown_str = ", ".join([f"{event_type}: {count}"
                                   for event_type, count in event_breakdown.items()])
        details_html += f"""
        <div style="display: flex; justify-content: space-between; padding: 5px 0; border-bottom: 1px solid #dee2e6;">
            <span><strong>{repo}</strong></span>
            <span>{total_count} events ({breakdown_str})</span>
        </div>"""
    return details_html


def _no_data_page(message):
    """Simple page for when there's no data to show."""
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>GitHub Events Monitor - No Data</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 50px; text-align: center; background: #f8f9fa; }}
            .container {{ max-width: 600px; margin: 0 auto; background: white; padding: 40px; 
                         border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
            .message {{ font-size: 18px; color: #6c757d; margin: 20px 0; }}
            .icon {{ font-size: 48px; color: #dee2e6; font-weight: bold; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="icon">📊</div>
            <h1>No Data Available</h1>
            <div class="message">{message}</div>
            <p>Please try again later or adjust the time period.</p>
            <a href="/">← Back to Home</a>
        </div>
    </body>
    </html>
    """
