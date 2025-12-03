"""Strava MCP Server - FastMCP implementation."""

import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from .client import StravaClient

# Initialize FastMCP server
mcp = FastMCP("strava")

# Lazy client initialization
_client = None


def get_client() -> StravaClient:
    """Get or create Strava client."""
    global _client
    if _client is None:
        _client = StravaClient()
    return _client


@mcp.tool()
def get_recent_activities(per_page: int = 30, page: int = 1) -> list[dict[str, Any]]:
    """
    Fetch recent activities from Strava.

    Args:
        per_page: Number of activities to fetch (default 30, max 200)
        page: Page number for pagination (default 1)

    Returns:
        List of activity summaries with details like distance, time, elevation, etc.
    """
    return get_client().get_recent_activities(per_page=per_page, page=page)


@mcp.tool()
def get_activity(activity_id: int) -> dict[str, Any]:
    """
    Get detailed information for a single activity.

    Args:
        activity_id: Strava activity ID

    Returns:
        Detailed activity data including segments, splits, and effort details
    """
    return get_client().get_activity(activity_id)


@mcp.tool()
def get_activity_streams(
    activity_id: int,
    keys: str = "heartrate,temp,altitude,distance,time,cadence,watts",
) -> dict[str, Any]:
    """
    Get time-series stream data for an activity.

    Args:
        activity_id: Strava activity ID
        keys: Comma-separated list of stream types (heartrate, temp, altitude, distance, time, cadence, watts)

    Returns:
        Dictionary of stream data arrays indexed by stream type
    """
    return get_client().get_activity_streams(activity_id, keys=keys)


@mcp.tool()
def get_athlete(refresh: bool = False) -> dict[str, Any]:
    """
    Get authenticated athlete profile.

    Cached locally for 1 day to reduce API calls.

    Args:
        refresh: Force cache refresh (default False)

    Returns:
        Athlete profile with ID, name, weight, etc.
    """
    return get_client().get_athlete(refresh=refresh)


@mcp.tool()
def get_athlete_stats() -> dict[str, Any]:
    """
    Get athlete statistics (yearly and all-time totals).

    Returns:
        Statistics including total distance, elevation, and time for recent/ytd/all-time periods
    """
    return get_client().get_athlete_stats()


@mcp.tool()
def get_activity_photos(activity_id: int, size: int = 600) -> list[dict[str, Any]]:
    """
    Get photos attached to an activity.

    Args:
        activity_id: Strava activity ID
        size: Photo size in pixels (default 600)

    Returns:
        List of photo data with URLs and metadata
    """
    return get_client().get_activity_photos(activity_id, size=size)


@mcp.tool()
def get_gear(refresh: bool = False) -> dict[str, list[dict[str, Any]]]:
    """
    Get athlete's gear list (bikes and shoes).

    Cached locally for 1 week to reduce API calls.

    Args:
        refresh: Force cache refresh (default False)

    Returns:
        Dictionary with 'bikes' and 'shoes' lists containing gear details
    """
    return get_client().get_gear(refresh=refresh)


@mcp.tool()
def reauthorize() -> str:
    """
    Force a new OAuth authorization flow.

    Useful if scopes need updating or tokens are invalid.

    Returns:
        Success message
    """
    client = get_client()
    client.auth.clear_tokens()
    # Trigger new auth flow by requesting a token
    client.auth.get_valid_access_token()
    return "Reauthorization successful. New tokens stored."


def main():
    """Run the MCP server."""
    try:
        mcp.run()
    except KeyboardInterrupt:
        print("\nShutting down Strava MCP server...", file=sys.stderr)
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
