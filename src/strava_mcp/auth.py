"""OAuth flow and token management for Strava API."""

import os
import sys
import time
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx

from .cache import Cache


class OAuthHandler(BaseHTTPRequestHandler):
    """HTTP handler for OAuth callback."""

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress default logging."""
        pass

    def do_GET(self) -> None:
        """Handle GET request from OAuth callback."""
        query = urlparse(self.path).query
        params = parse_qs(query)

        if "code" in params:
            self.server.auth_code = params["code"][0]  # type: ignore
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h1>Authorization successful!</h1>"
                b"<p>You can close this tab and return to the terminal.</p></body></html>"
            )
        else:
            error = params.get("error", ["Unknown error"])[0]
            self.server.auth_code = None  # type: ignore
            self.send_response(400)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(
                f"<html><body><h1>Authorization failed</h1>"
                f"<p>Error: {error}</p></body></html>".encode()
            )


class StravaAuth:
    """Manages Strava OAuth flow and token refresh."""

    TOKEN_URL = "https://www.strava.com/oauth/token"
    AUTH_URL = "https://www.strava.com/oauth/authorize"
    SCOPES = "read_all,activity:read_all,profile:read_all"

    def __init__(self):
        self.client_id = os.environ.get("STRAVA_CLIENT_ID")
        self.client_secret = os.environ.get("STRAVA_CLIENT_SECRET")
        self.token_cache = Cache("tokens")

        if not self.client_id or not self.client_secret:
            raise ValueError(
                "STRAVA_CLIENT_ID and STRAVA_CLIENT_SECRET environment variables are required"
            )

    def get_valid_access_token(self) -> str:
        """
        Get a valid access token, refreshing if needed.

        Returns:
            Valid access token.
        """
        tokens = self.token_cache.get()

        # Check if we have valid tokens
        if tokens and "access_token" in tokens and "expires_at" in tokens:
            # Check if token is still valid (with 60 second buffer)
            if tokens["expires_at"] > time.time() + 60:
                return tokens["access_token"]

            # Try to refresh
            if "refresh_token" in tokens:
                try:
                    return self._refresh_token(tokens["refresh_token"])
                except Exception as e:
                    print(f"Token refresh failed: {e}", file=sys.stderr)
                    # Fall through to OAuth flow

        # No valid tokens, need to authenticate
        return self._oauth_flow()

    def _refresh_token(self, refresh_token: str) -> str:
        """
        Refresh access token using refresh token.

        Args:
            refresh_token: Refresh token.

        Returns:
            New access token.
        """
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

        response = httpx.post(self.TOKEN_URL, data=data)
        response.raise_for_status()

        token_data = response.json()
        self._store_tokens(token_data)

        return token_data["access_token"]

    def _oauth_flow(self, port: int = 8089) -> str:
        """
        Perform OAuth flow to get initial tokens.

        Args:
            port: Local port for callback server.

        Returns:
            Access token.
        """
        redirect_uri = f"http://localhost:{port}/callback"
        auth_url = (
            f"{self.AUTH_URL}?"
            f"client_id={self.client_id}&"
            f"response_type=code&"
            f"redirect_uri={redirect_uri}&"
            f"scope={self.SCOPES}&"
            f"approval_prompt=auto"
        )

        print("\nOpening browser for Strava authorization...", file=sys.stderr)
        print(f"If browser doesn't open, visit: {auth_url}\n", file=sys.stderr)

        # Try to open browser
        try:
            webbrowser.open(auth_url)
        except Exception:
            print("Could not open browser automatically.", file=sys.stderr)

        # Start local server to receive callback
        server = HTTPServer(("localhost", port), OAuthHandler)
        server.auth_code = None  # type: ignore

        print(f"Waiting for authorization callback on port {port}...", file=sys.stderr)
        server.handle_request()  # Blocks until callback received

        if not hasattr(server, "auth_code") or server.auth_code is None:
            raise RuntimeError("Authorization failed - no code received")

        # Exchange code for tokens
        return self._exchange_code(server.auth_code, redirect_uri)

    def _exchange_code(self, code: str, redirect_uri: str) -> str:
        """
        Exchange authorization code for tokens.

        Args:
            code: Authorization code.
            redirect_uri: Redirect URI used in authorization.

        Returns:
            Access token.
        """
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "grant_type": "authorization_code",
        }

        response = httpx.post(self.TOKEN_URL, data=data)
        response.raise_for_status()

        token_data = response.json()
        self._store_tokens(token_data)

        print("Authorization successful!", file=sys.stderr)
        return token_data["access_token"]

    def _store_tokens(self, token_data: dict[str, Any]) -> None:
        """
        Store tokens in cache.

        Args:
            token_data: Token response from Strava API.
        """
        self.token_cache.set(
            {
                "access_token": token_data["access_token"],
                "refresh_token": token_data["refresh_token"],
                "expires_at": token_data["expires_at"],
            }
        )

    def clear_tokens(self) -> None:
        """Clear stored tokens (forces re-authentication)."""
        self.token_cache.clear()
