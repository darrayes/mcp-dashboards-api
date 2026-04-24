"""
Tools module for the MCP server.

This module defines all the tools (functions) that the MCP server exposes to clients.
Tools are the core functionality of an MCP server - they are callable functions that
AI assistants and other clients can invoke to perform specific actions.

Each tool should:
- Have a clear, descriptive name
- Include comprehensive docstrings (used by AI to understand when to call the tool)
- Return structured data (typically dict or list)
- Handle errors gracefully

"""

import json
import httpx
from typing import Any, Optional

from server import utils
from .config import Config


# ─────────────────────────────────────────────
# HTTP HELPERS
# ─────────────────────────────────────────────
async def api_get(path: str, params: Optional[dict] = None) -> dict:
    """Make authenticated GET request to Dashboard API."""
    async with httpx.AsyncClient(timeout=Config.TIMEOUT) as client:
        # Always include pagination params if not already provided
        query_params = params or {}
        if "page_number" not in query_params and "page_size" not in query_params:
            query_params.setdefault("page_number", 1)
            query_params.setdefault("page_size", 100)

        response = await client.get(
            f"{Config.BASE_URL}{path}",
            headers=Config.get_auth_headers(),
            params=query_params,
        )
        response.raise_for_status()
        return response.json()


async def api_post(path: str, body: Optional[dict] = None) -> dict:
    """Make authenticated POST request to Dashboard API."""
    async with httpx.AsyncClient(timeout=Config.TIMEOUT) as client:
        response = await client.post(
            f"{Config.BASE_URL}{path}",
            headers=Config.get_auth_headers(),
            json=body or {},
        )
        response.raise_for_status()
        return response.json()


def format_response(data: Any, context_label: str = "") -> str:
    """
    Format API response into clean, agent-readable text.
    LLMs understand structured text better than raw JSON dumps.
    """
    if isinstance(data, list):
        return f"{context_label} ({len(data)} items):\n" + json.dumps(data, indent=2)
    elif isinstance(data, dict):
        return f"{context_label}:\n" + json.dumps(data, indent=2)
    return str(data)


def load_tools(mcp_server):
    """
    Register all MCP tools with the server.

    This function is called during server initialization to register all available
    tools with the MCP server instance. Tools are registered using the @mcp_server.tool
    decorator, which makes them available to clients via the MCP protocol.

    Args:
        mcp_server: The FastMCP server instance to register tools with. This is the
                   main server object that handles tool registration and routing.

    Example:
        To add a new tool, define it within this function using the decorator:

        @mcp_server.tool
        def my_new_tool(param: str) -> dict:
            '''Description of what the tool does.'''
            return {"result": f"Processed {param}"}
    """

    @mcp_server.tool
    def health() -> dict:
        """
        Check the health of the MCP server and Databricks connection.

        This is a simple diagnostic tool that confirms the server is running properly.
        It's useful for:
        - Monitoring and health checks
        - Testing the MCP connection
        - Verifying the server is responsive

        Returns:
            dict: A dictionary containing:
                - status (str): The health status ("healthy" if operational)
                - message (str): A human-readable status message

        Example response:
            {
                "status": "healthy",
                "message": "Custom MCP Server is healthy and connected to Databricks Apps."
            }
        """
        return {
            "status": "healthy",
            "message": "Custom MCP Server is healthy and connected to Databricks Apps.",
        }

    # @mcp_server.tool
    # def get_current_user() -> dict:
    #     """
    #     Get information about the current authenticated user.

    #     This tool retrieves details about the user who is currently authenticated
    #     with the MCP server. When deployed as a Databricks App, this returns
    #     information about the end user making the request. When running locally,
    #     it returns information about the developer's Databricks identity.

    #     Useful for:
    #     - Personalizing responses based on the user
    #     - Authorization checks
    #     - Audit logging
    #     - User-specific operations

    #     Returns:
    #         dict: A dictionary containing:
    #             - display_name (str): The user's display name
    #             - user_name (str): The user's username/email
    #             - active (bool): Whether the user account is active

    #     Example response:
    #         {
    #             "display_name": "John Doe",
    #             "user_name": "john.doe@example.com",
    #             "active": true
    #         }

    #     Raises:
    #         Returns error dict if authentication fails or user info cannot be retrieved.
    #     """
    #     try:
    #         w = utils.get_user_authenticated_workspace_client()
    #         user = w.current_user.me()
    #         return {
    #             "display_name": user.display_name,
    #             "user_name": user.user_name,
    #             "active": user.active,
    #         }
    #     except Exception as e:
    #         return {"error": str(e), "message": "Failed to retrieve user information"}

    @mcp_server.tool
    async def get_dashboard(dashboard_id: str) -> str:
        """
        Fetch details of a specific dashboard by its ID. Returns dashboard
        metadata, title, description, owner, and configuration.
        """
        try:
            data = await api_get(f"/dashboard/{dashboard_id}")
            return format_response(data, f"Dashboard [{dashboard_id}] Details")
        except httpx.HTTPStatusError as e:
            return f"API Error {e.response.status_code}: {e.response.text[:500]}"
        except httpx.RequestError as e:
            return f"Connection error: {str(e)}"
        except Exception as e:
            return f"Unexpected error: {str(e)}"

    # @mcp_server.tool
    # async def get_dashboard_tables(dashboard_id: str) -> str:
    #     """
    #     Fetch all data tables attached to a dashboard. Use when you need
    #     to understand the underlying data sources.
    #     """
    #     try:
    #         data = await api_get(f"/dashboard/table/fetch-tables{dashboard_id}")
    #         return format_response(data, f"Tables in Dashboard [{dashboard_id}]")
    #     except httpx.HTTPStatusError as e:
    #         return f"API Error {e.response.status_code}: {e.response.text[:500]}"
    #     except httpx.RequestError as e:
    #         return f"Connection error: {str(e)}"
    #     except Exception as e:
    #         return f"Tables endpoint not yet available. Error: {str(e)[:200]}"

    # @mcp_server.tool
    # async def get_table_schema_and_data(dashboard_id: str, table_id: str) -> str:
    #     """
    #     Fetch the schema (columns, data types) and sample data of a specific
    #     table within a dashboard.
    #     """
    #     try:
    #         data = await api_get(f"/dashboard/table/{dashboard_id}/{table_id}")
    #         return format_response(
    #             data,
    #             f"Schema & Data — Table [{table_id}] in Dashboard [{dashboard_id}]",
    #         )
    #     except httpx.HTTPStatusError as e:
    #         return f"API Error {e.response.status_code}: {e.response.text[:500]}"
    #     except httpx.RequestError as e:
    #         return f"Connection error: {str(e)}"
    #     except Exception as e:
    #         return f"Table schema endpoint not yet available. Error: {str(e)[:200]}"

    @mcp_server.tool
    async def get_dashboard_filters(dashboard_id: str) -> str:
        """Fetch all filters configured on a dashboard."""
        try:
            data = await api_get(f"/dashboard/{dashboard_id}/filter")
            return format_response(data, f"Filters on Dashboard [{dashboard_id}]")
        except httpx.HTTPStatusError as e:
            return f"API Error {e.response.status_code}: {e.response.text[:500]}"
        except httpx.RequestError as e:
            return f"Connection error: {str(e)}"
        except Exception as e:
            return f"Filters endpoint not yet available. Error: {str(e)[:200]}"

    # @mcp_server.tool
    # async def get_filter_column_values(dashboard_id: str, column_name: str) -> str:
    #     """
    #     Fetch the available values for a specific filter column in a dashboard.
    #     """
    #     try:
    #         data = await api_post(
    #             f"/dashboard/{dashboard_id}/filter/value", {"column": column_name}
    #         )
    #         return format_response(
    #             data,
    #             f"Available values for column '{column_name}' in Dashboard [{dashboard_id}]",
    #         )
    #     except httpx.HTTPStatusError as e:
    #         return f"API Error {e.response.status_code}: {e.response.text[:500]}"
    #     except httpx.RequestError as e:
    #         return f"Connection error: {str(e)}"
    #     except Exception as e:
    #         return f"Filter values endpoint not yet available. Error: {str(e)[:200]}"

    @mcp_server.tool
    async def get_dashboard_widgets(dashboard_id: str) -> str:
        """
        Fetch all widgets (charts, tables, KPIs, text blocks) inside a dashboard.
        """
        try:
            data = await api_get(f"/widget/by-dashboard/{dashboard_id}")
            return format_response(data, f"Widgets in Dashboard [{dashboard_id}]")
        except httpx.HTTPStatusError as e:
            return f"API Error {e.response.status_code}: {e.response.text[:500]}"
        except httpx.RequestError as e:
            return f"Connection error: {str(e)}"
        except Exception as e:
            return f"Widgets endpoint not yet available. Error: {str(e)[:200]}"

    @mcp_server.tool
    async def get_widget_queries(dashboard_id: str) -> str:
        """
        Fetch the underlying queries/SQL powering the widgets of a dashboard.
        """
        try:
            data = await api_get(f"/widget/queries/{dashboard_id}")
            return format_response(
                data, f"Widget Queries for Dashboard [{dashboard_id}]"
            )
        except httpx.HTTPStatusError as e:
            return f"API Error {e.response.status_code}: {e.response.text[:500]}"
        except httpx.RequestError as e:
            return f"Connection error: {str(e)}"
        except Exception as e:
            return f"Queries endpoint not yet available. Error: {str(e)[:200]}"

    # @mcp_server.tool
    # async def export_widget_data(widget_id: str) -> str:
    #     """Export the data behind a specific widget as CSV."""
    #     try:
    #         data = await api_get(f"/widget/export/{widget_id}")
    #         return format_response(data, f"Exported Data from Widget [{widget_id}]")
    #     except httpx.HTTPStatusError as e:
    #         return f"API Error {e.response.status_code}: {e.response.text[:500]}"
    #     except httpx.RequestError as e:
    #         return f"Connection error: {str(e)}"
    #     except Exception as e:
    #         return f"Export endpoint not yet available. Error: {str(e)[:200]}"

    # @mcp_server.tool
    # async def refresh_dashboard(dashboard_id: str) -> str:
    #     """Trigger a refresh of the dashboard data and return latest status."""
    #     try:
    #         data = await api_get(f"/dashboard/{dashboard_id}/refresh")
    #         return format_response(
    #             data, f"Refresh Status for Dashboard [{dashboard_id}]"
    #         )
    #     except httpx.HTTPStatusError as e:
    #         return f"API Error {e.response.status_code}: {e.response.text[:500]}"
    #     except httpx.RequestError as e:
    #         return f"Connection error: {str(e)}"
    #     except Exception as e:
    #         return f"Refresh endpoint not yet available. Error: {str(e)[:200]}"

    """
    TODO: Add more tools as necessary
    """
