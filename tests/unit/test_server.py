"""Unit tests for server entrypoint and transport modes."""

from unittest.mock import patch

import pytest

from ovirt_mcp.config import OvirtConfig
from ovirt_mcp.server import main


def test_server_main_stdio(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test server.main runs stdio by default."""
    cfg = OvirtConfig(
        _env_file=None,  # type: ignore[call-arg]
        ovirt_password="test",  # type: ignore[arg-type]
        mcp_transport="stdio",
    )
    monkeypatch.setattr("ovirt_mcp.server.get_config", lambda: cfg)

    with patch("ovirt_mcp.server.mcp.run") as mock_run:
        main([])
        mock_run.assert_called_once_with(transport="stdio")


def test_server_main_sse(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test server.main runs SSE when configured."""
    cfg = OvirtConfig(
        _env_file=None,  # type: ignore[call-arg]
        ovirt_password="test",  # type: ignore[arg-type]
        mcp_transport="sse",
        mcp_host="0.0.0.0",
        mcp_port=8000,
    )
    monkeypatch.setattr("ovirt_mcp.server.get_config", lambda: cfg)

    with patch("ovirt_mcp.server.mcp.run") as mock_run:
        main([])
        mock_run.assert_called_once_with(
            transport="sse",
            host="0.0.0.0",
            port=8000,
        )


def test_server_cli_help_version_and_list_tools(capsys: pytest.CaptureFixture[str]) -> None:
    """Test --help, --version, and --list-tools exit cleanly with useful output."""
    with pytest.raises(SystemExit) as help_exc:
        main(["--help"])
    assert help_exc.value.code == 0
    help_out = capsys.readouterr().out
    assert "ovirt-mcp" in help_out
    assert "--check" in help_out
    assert "--list-tools" in help_out

    with pytest.raises(SystemExit) as ver_exc:
        main(["--version"])
    assert ver_exc.value.code == 0
    ver_out = capsys.readouterr().out
    assert "ovirt-mcp" in ver_out

    with pytest.raises(SystemExit) as list_exc:
        main(["--list-tools"])
    assert list_exc.value.code == 0
    list_out = capsys.readouterr().out
    assert "ovirt_test_connection" in list_out


def test_server_cli_transport_override(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test CLI --transport, --host, --port override config."""
    cfg = OvirtConfig(
        _env_file=None,  # type: ignore[call-arg]
        ovirt_password="test",  # type: ignore[arg-type]
        mcp_transport="stdio",
    )
    monkeypatch.setattr("ovirt_mcp.server.get_config", lambda: cfg)

    with patch("ovirt_mcp.server.mcp.run") as mock_run:
        main(["--transport", "streamable-http", "--host", "127.0.0.1", "--port", "9123"])
        mock_run.assert_called_once_with(
            transport="streamable-http",
            host="127.0.0.1",
            port=9123,
        )


@pytest.mark.asyncio
async def test_ovirt_mcp_server_error_wrapping() -> None:
    """Test OvirtMCPServer wraps unexpected crashes into ToolError with error details."""
    from mcp.server.mcpserver.exceptions import ToolError

    from ovirt_mcp.client.exceptions import NotFoundError
    from ovirt_mcp.server import OvirtMCPServer

    test_server = OvirtMCPServer(name="test_err_server")

    @test_server.tool(name="tool_unexpected_crash")
    def tool_unexpected_crash() -> str:
        raise ValueError("Critical Pydantic or internal failure detail")

    @test_server.tool(name="tool_ovirt_error")
    def tool_ovirt_error() -> str:
        raise NotFoundError("VM", "vm-not-found-123")

    # 1. Unexpected crash should surface message
    with pytest.raises(ToolError) as exc_info:
        await test_server.call_tool("tool_unexpected_crash", {})
    assert "Critical Pydantic or internal failure detail" in str(exc_info.value)

    # 2. OvirtMCPError should pass through
    with pytest.raises(ToolError) as exc_info2:
        await test_server.call_tool("tool_ovirt_error", {})
    assert "VM 'vm-not-found-123' not found" in str(exc_info2.value)


def test_server_check_cli_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test check_connection_cli returns 0 on successful engine check."""
    from unittest.mock import MagicMock

    from ovirt_mcp.server import check_connection_cli

    mock_client = MagicMock()
    mock_client.test_connection.return_value = {
        "status": "connected",
        "product_name": "oVirt Engine",
        "version": "4.5.5",
        "url": "https://olvm.example.com/ovirt-engine/api",
    }
    monkeypatch.setattr("ovirt_mcp.server.get_client", lambda: mock_client)

    exit_code = check_connection_cli()
    assert exit_code == 0
    mock_client.test_connection.assert_called_once()


def test_server_check_cli_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test check_connection_cli returns 1 on failed engine check."""
    from unittest.mock import MagicMock

    from ovirt_mcp.server import check_connection_cli

    mock_client = MagicMock()
    mock_client.test_connection.side_effect = RuntimeError("Connection refused")
    monkeypatch.setattr("ovirt_mcp.server.get_client", lambda: mock_client)

    exit_code = check_connection_cli()
    assert exit_code == 1


def test_all_mutating_tools_have_confirm_and_dry_run() -> None:
    """Verify Tier 3 invariant: all 132 mutating MCP tools expose confirm and dry_run."""
    import ast
    import inspect
    from pathlib import Path

    from ovirt_mcp.server import mcp
    from ovirt_mcp.tool_metadata import READ_ONLY_TOOLS

    tools = mcp._tool_manager._tools
    read_only_names = READ_ONLY_TOOLS

    server_path = Path(__file__).resolve().parents[2] / "src" / "ovirt_mcp" / "server.py"
    server_src = server_path.read_text(encoding="utf-8")
    server_tree = ast.parse(server_src)

    alias_map: dict[str, str] = {}
    for node in server_tree.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                asname = alias.asname or alias.name
                alias_map[asname] = f"{node.module}.{alias.name}"

    mutating_checked = 0
    for node in server_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in tools:
            if node.name in read_only_names:
                continue
            mutating_checked += 1
            sig = inspect.signature(tools[node.name].fn)
            assert "confirm" in sig.parameters, f"{node.name} missing confirm"
            assert "dry_run" in sig.parameters, f"{node.name} missing dry_run"
            assert sig.parameters["confirm"].default is False
            assert sig.parameters["dry_run"].default is False

            calls = [
                n
                for n in ast.walk(node)
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id in alias_map
            ]
            assert calls, f"{node.name} has no delegated call"
            kw_names = {kw.arg for kw in calls[0].keywords}
            assert {"confirm", "dry_run"}.issubset(kw_names), (
                f"{node.name} does not forward confirm and dry_run"
            )

    assert mutating_checked == 132
    assert len(read_only_names) == 65


@pytest.mark.asyncio
async def test_all_tools_have_mcp_standard_metadata() -> None:
    """Verify every registered tool exposes name, title, description, inputSchema, outputSchema, and ToolAnnotations."""
    from ovirt_mcp.server import mcp
    from ovirt_mcp.tool_metadata import READ_ONLY_TOOLS

    listed = await mcp.list_tools()
    assert len(listed) == 197

    for t in listed:
        assert t.name
        assert t.title, f"{t.name} missing title"
        assert t.description, f"{t.name} missing description"
        assert t.input_schema is not None, f"{t.name} missing inputSchema"
        for prop_name, prop_schema in (t.input_schema.get("properties") or {}).items():
            assert prop_schema.get("description"), (
                f"{t.name}.{prop_name} missing parameter description in inputSchema"
            )
        assert t.output_schema is not None, f"{t.name} missing outputSchema"
        assert t.annotations is not None, f"{t.name} missing ToolAnnotations"
        assert t.annotations.open_world_hint is True
        if t.name in READ_ONLY_TOOLS:
            assert t.annotations.read_only_hint is True, f"{t.name} should have readOnlyHint=True"
            assert t.annotations.destructive_hint is False
        else:
            assert t.annotations.read_only_hint is False, f"{t.name} should have readOnlyHint=False"


@pytest.mark.asyncio
async def test_tool_profile_and_group_filtering() -> None:
    """Verify read-only, core, and group filtering via public MCPServer APIs."""
    from mcp.server.mcpserver.exceptions import ToolError

    from ovirt_mcp.server import mcp
    from ovirt_mcp.tool_metadata import CORE_TOOLS, READ_ONLY_TOOLS

    try:
        ro_count = mcp.set_tool_filter(profile="read-only")
        assert ro_count == len(READ_ONLY_TOOLS) == 65
        listed_ro = await mcp.list_tools()
        assert len(listed_ro) == 65
        with pytest.raises(ToolError, match="disabled under profile 'read-only'"):
            await mcp.call_tool("ovirt_cluster_update", {"name_or_id": "Default"})

        core_count = mcp.set_tool_filter(profile="core")
        assert core_count == len(CORE_TOOLS)
        assert len(await mcp.list_tools()) == len(CORE_TOOLS)
        assert core_count < 70

        grp_count = mcp.set_tool_filter(profile="full", groups="cluster")
        assert grp_count > 0
        listed_grp = await mcp.list_tools()
        assert all(
            t.name.startswith(("ovirt_cluster_", "ovirt_scheduling_policy_"))
            or t.name == "ovirt_test_connection"
            for t in listed_grp
        )
    finally:
        restored = mcp.set_tool_filter(profile="full")
        assert restored == 197
        assert len(await mcp.list_tools()) == 197


@pytest.mark.asyncio
async def test_mcp_resources_and_prompts_registered() -> None:
    """Verify standard MCP resources and guided workflow prompts are exposed and readable."""
    from mcp.server.lowlevel.helper_types import ReadResourceContents
    from mcp.types import GetPromptResult

    from ovirt_mcp.server import mcp

    resources = await mcp.list_resources()
    uris = {str(r.uri) for r in resources}
    assert {
        "ovirt://server/config",
        "ovirt://docs/status-guards",
        "ovirt://docs/scheduling-properties",
        "ovirt://inventory/summary",
    }.issubset(uris)

    cfg_contents = list(await mcp.read_resource("ovirt://server/config"))
    assert isinstance(cfg_contents[0], ReadResourceContents)
    assert "mcp_safe_mode" in str(cfg_contents[0].content)
    assert "ovirt_password" not in str(cfg_contents[0].content)

    specs_contents = list(await mcp.read_resource("ovirt://docs/scheduling-properties"))
    assert isinstance(specs_contents[0], ReadResourceContents)
    assert "HighUtilization" in str(specs_contents[0].content)

    prompts = await mcp.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert {
        "ovirt_host_maintenance_workflow",
        "ovirt_power_saving_tuning",
        "ovirt_vm_troubleshooting",
    }.issubset(prompt_names)

    prompt_result = await mcp.get_prompt(
        "ovirt_power_saving_tuning",
        arguments={"cluster_name": "DefaultCluster"},
    )
    assert isinstance(prompt_result, GetPromptResult)
    assert "DefaultCluster" in str(prompt_result.messages[0].content)


@pytest.mark.asyncio
async def test_ovirt_test_connection_raises_tool_error_on_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify ovirt_test_connection surfaces connection errors via MCP ToolError."""
    from unittest.mock import MagicMock

    from mcp.server.mcpserver.exceptions import ToolError

    from ovirt_mcp.server import mcp

    mock_client = MagicMock()
    mock_client.test_connection.side_effect = RuntimeError("Engine unreachable")
    monkeypatch.setattr("ovirt_mcp.server.get_client", lambda: mock_client)

    with pytest.raises(ToolError, match="Connection test failed: Engine unreachable"):
        await mcp.call_tool("ovirt_test_connection", {})


@pytest.mark.asyncio
async def test_progress_context_reporting_and_async_resource(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify instrumented progress notifications on wait=True and non-blocking inventory resource."""
    from unittest.mock import AsyncMock, MagicMock

    from ovirt_mcp.server import OvirtMCPServer, mcp

    srv = OvirtMCPServer(name="progress_test_srv")
    observed_calls: list[str] = []

    @srv.tool(name="ovirt_dummy_wait_op")
    def dummy_wait_op(wait: bool = False) -> str:
        observed_calls.append("ran")
        return "ok"

    from mcp.types import CallToolResult

    mock_ctx = MagicMock()
    mock_ctx.report_progress = AsyncMock()
    res = await srv.call_tool("ovirt_dummy_wait_op", {"wait": True}, context=mock_ctx)
    assert isinstance(res, CallToolResult)
    assert res.is_error is False
    assert observed_calls == ["ran"]
    assert mock_ctx.report_progress.await_count == 2

    from mcp.server.lowlevel.helper_types import ReadResourceContents

    monkeypatch.setattr("ovirt_mcp.server.list_clusters_tool", lambda: [])
    monkeypatch.setattr("ovirt_mcp.server.list_hosts_tool", lambda: [])
    monkeypatch.setattr("ovirt_mcp.server.list_vms_tool", lambda max_results=200: [])
    inv_contents = list(await mcp.read_resource("ovirt://inventory/summary"))
    assert isinstance(inv_contents[0], ReadResourceContents)
    assert '"clusters_count": 0' in str(inv_contents[0].content)
