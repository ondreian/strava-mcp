"""Strava API client wrapper."""

from datetime import timedelta
from typing import Any

import httpx

from .auth import StravaAuth
from .cache import Cache


class StravaClient:
    """Wrapper for Strava API v3."""

    BASE_URL = "https://www.strava.com/api/v3"

    def __init__(self):
        self.auth = StravaAuth()
        self.athlete_cache = Cache("athlete")
        self.gear_cache = Cache("gear")

    def _get(
        self, endpoint: str, params: dict[str, Any] | None = None, retry: bool = True
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """
        Make GET request to Strava API.

        Args:
            endpoint: API endpoint (e.g., "/athlete").
            params: Query parameters.
            retry: Whether to retry on network errors.

        Returns:
            JSON response data.
        """
        access_token = self.auth.get_valid_access_token()
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.BASE_URL}{endpoint}"

        try:
            response = httpx.get(url, headers=headers, params=params, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                # Rate limited
                retry_after = e.response.headers.get("Retry-After", "unknown")
                raise RuntimeError(
                    f"Rate limit exceeded. Retry after {retry_after} seconds."
                )
            elif e.response.status_code == 401 and retry:
                # Unauthorized - try to refresh token and retry once
                self.auth.clear_tokens()
                return self._get(endpoint, params, retry=False)
            else:
                raise
        except (httpx.NetworkError, httpx.TimeoutException) as e:
            if retry:
                # Retry once on network errors
                return self._get(endpoint, params, retry=False)
            else:
                raise RuntimeError(f"Network error: {e}")

    def get_athlete(self, refresh: bool = False) -> dict[str, Any]:
        """
        Get authenticated athlete profile.

        Args:
            refresh: Force cache refresh.

        Returns:
            Athlete profile data.
        """
        if not refresh:
            cached = self.athlete_cache.get(max_age=timedelta(days=1))
            if cached:
                return cached

        data = self._get("/athlete")
        self.athlete_cache.set(data)
        return data

    def get_athlete_stats(self) -> dict[str, Any]:
        """
        Get athlete statistics (yearly/all-time totals).

        Returns:
            Athlete statistics.
        """
        athlete = self.get_athlete()
        athlete_id = athlete["id"]
        return self._get(f"/athletes/{athlete_id}/stats")

    def get_recent_activities(
        self, per_page: int = 30, page: int = 1
    ) -> list[dict[str, Any]]:
        """
        Get recent activities.

        Args:
            per_page: Number of activities per page (max 200).
            page: Page number.

        Returns:
            List of activity summaries.
        """
        params = {"per_page": per_page, "page": page}
        result = self._get("/athlete/activities", params=params)
        return result if isinstance(result, list) else []

    def get_activity(self, activity_id: int) -> dict[str, Any]:
        """
        Get detailed activity information.

        Args:
            activity_id: Activity ID.

        Returns:
            Detailed activity data.
        """
        params = {"include_all_efforts": "true"}
        result = self._get(f"/activities/{activity_id}", params=params)
        return result if isinstance(result, dict) else {}

    def get_activity_streams(
        self,
        activity_id: int,
        keys: str = "heartrate,temp,altitude,distance,time,cadence,watts",
    ) -> dict[str, Any]:
        """
        Get activity stream data (time-series).

        Args:
            activity_id: Activity ID.
            keys: Comma-separated stream types.

        Returns:
            Stream data.
        """
        params = {"keys": keys, "key_by_type": "true"}
        result = self._get(f"/activities/{activity_id}/streams", params=params)
        return result if isinstance(result, dict) else {}

    def get_activity_photos(
        self, activity_id: int, size: int = 600
    ) -> list[dict[str, Any]]:
        """
        Get photos for an activity.

        Args:
            activity_id: Activity ID.
            size: Photo size in pixels.

        Returns:
            List of photo data.
        """
        params = {"size": size}
        result = self._get(f"/activities/{activity_id}/photos", params=params)
        return result if isinstance(result, list) else []

    def get_gear(self, refresh: bool = False) -> dict[str, list[dict[str, Any]]]:
        """
        Get athlete's gear (bikes and shoes).

        Args:
            refresh: Force cache refresh.

        Returns:
            Dict with 'bikes' and 'shoes' lists.
        """
        if not refresh:
            cached = self.gear_cache.get(max_age=timedelta(weeks=1))
            if cached:
                return cached

        athlete = self.get_athlete(refresh=refresh)
        gear_data = {"bikes": athlete.get("bikes", []), "shoes": athlete.get("shoes", [])}

        self.gear_cache.set(gear_data)
        return gear_data
