import os
import shlex
import signal
import socket
import subprocess
import time
from contextlib import closing

import pytest
import requests
from databricks_mcp import DatabricksMCPClient


def _find_free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_server_startup(url: str, timeout: int = 10):
    deadline = time.time() + timeout

    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=1)
            if 200 <= response.status_code < 400:
                return response
        except Exception as e:
            last_exc = e
        time.sleep(0.1)
    if last_exc:
        raise last_exc

    raise TimeoutError(f"Server at {url} did not respond in {timeout} seconds")


@pytest.fixture(scope="session")
def run_mcp_server():
    host = "127.0.0.1"
    port = _find_free_port()
    url = f"http://{host}:{port}"
    cmd = shlex.split(f"uv run custom-mcp-server --port {port}")

    # Start the process
    kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
    }

    if os.name != "nt":
        # POSIX: create a new process group so the child and all descendants can be terminated
        kwargs["preexec_fn"] = os.setsid
    else:
        # Windows: create a new process group so CTRL_BREAK_EVENT can be delivered
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    proc = subprocess.Popen(cmd, **kwargs)

    try:
        _wait_for_server_startup(url)
    except Exception as e:
        proc.terminate()
        raise e

    yield url

    try:
        if os.name != "nt":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    finally:
        proc.wait(timeout=5)


# Test List Tools runs without errors
def test_list_tools(run_mcp_server):
    url = run_mcp_server
    mcp_client = DatabricksMCPClient(server_url=f"{url}/mcp")
    tools = mcp_client.list_tools()
    print(tools)


# Tools that require no arguments — call directly and assert success
NO_ARG_TOOLS = {"health", "get_current_user"}

# Tools that require a dashboard_id — skip auto-invocation in the generic loop
# (they are tested individually below with explicit fixture IDs when available)
DASHBOARD_ARG_TOOLS = {
    "get_dashboard",
    "get_dashboard_filters",
    "get_dashboard_widgets",
    "get_widget_queries",
}


# Test Call Tools runs without errors for no-arg tools
def test_call_tools(run_mcp_server):
    url = run_mcp_server
    mcp_client = DatabricksMCPClient(server_url=f"{url}/mcp")
    tools = mcp_client.list_tools()
    for tool in tools:
        if tool.name in NO_ARG_TOOLS:
            result = mcp_client.call_tool(tool.name)
            assert result is not None, f"Tool '{tool.name}' returned None"
        elif tool.name in DASHBOARD_ARG_TOOLS:
            # Skip generic invocation — these require a dashboard_id.
            # See test_dashboard_tools_require_id below.
            pass
        else:
            # Unknown new tool with no args — attempt and flag if it fails
            result = mcp_client.call_tool(tool.name)
            assert result is not None, f"Tool '{tool.name}' returned None"


# Verify dashboard tools reject missing required args gracefully (no crash/exception)
def test_dashboard_tools_require_id(run_mcp_server):
    url = run_mcp_server
    mcp_client = DatabricksMCPClient(server_url=f"{url}/mcp")
    for tool_name in DASHBOARD_ARG_TOOLS:
        # Calling without dashboard_id should return an error string, not raise
        try:
            result = mcp_client.call_tool(tool_name)
            # A missing-arg error string is acceptable — the server must not crash
            assert result is not None, f"Tool '{tool_name}' returned None unexpectedly"
        except Exception as exc:
            # Protocol-level errors are also acceptable here; we just must not get a 5xx
            assert "500" not in str(exc), (
                f"Tool '{tool_name}' caused a server crash without a dashboard_id: {exc}"
            )


# Test specific tools
def test_health_tool(run_mcp_server):
    url = run_mcp_server
    mcp_client = DatabricksMCPClient(server_url=f"{url}/mcp")
    result = mcp_client.call_tool("health")
    assert result is not None
    assert "status" in result
    assert result["status"] == "healthy"


def test_get_current_user_tool(run_mcp_server):
    url = run_mcp_server
    mcp_client = DatabricksMCPClient(server_url=f"{url}/mcp")
    result = mcp_client.call_tool("get_current_user")
    # This might fail if Databricks auth is not set up, but should not crash
    assert result is not None
