"""
Configuration for the Dashboard MCP Server.
"""

import os


class Config:
    BASE_URL = os.getenv("DASHBOARD_API_BASE_URL", "https://api.cognax.ai/api")
    TIMEOUT = 30.0

    @staticmethod
    def get_auth_headers():
        """Get authentication headers for API requests."""
        token = os.getenv("DASHBOARD_API_KEY")
        if not token:
            raise ValueError("DASHBOARD_API_KEY environment variable not set")
        return {"Authorization": f"Bearer {token}"}
