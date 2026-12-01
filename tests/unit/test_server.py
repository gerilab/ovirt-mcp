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
        main()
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
        main()
        mock_run.assert_called_once_with(
            transport="sse",
            host="0.0.0.0",
            port=8000,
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

    tools = mcp._tool_manager._tools
    read_only_names = {
        "ovirt_affinity_label_list",
        "ovirt_cluster_affinity_group_get",
        "ovirt_cluster_affinity_group_list",
        "ovirt_cluster_get",
        "ovirt_cluster_list",
        "ovirt_datacenter_get",
        "ovirt_datacenter_list",
        "ovirt_disk_get",
        "ovirt_disk_list",
        "ovirt_host_device_list",
        "ovirt_host_events",
        "ovirt_host_fence_agent_list",
        "ovirt_host_fence_test",
        "ovirt_host_get",
        "ovirt_host_iscsi_discover",
        "ovirt_host_label_list",
        "ovirt_host_list",
        "ovirt_host_network_attachment_list",
        "ovirt_host_nic_list",
        "ovirt_host_numa_list",
        "ovirt_host_stats",
        "ovirt_host_storage_list",
        "ovirt_host_upgrade_check",
        "ovirt_job_get",
        "ovirt_job_list",
        "ovirt_network_get",
        "ovirt_network_list",
        "ovirt_network_profile_list",
        "ovirt_permission_list",
        "ovirt_quota_get",
        "ovirt_quota_list",
        "ovirt_role_list",
        "ovirt_scheduling_policy_get",
        "ovirt_scheduling_policy_list",
        "ovirt_storage_domain_get",
        "ovirt_storage_domain_list",
        "ovirt_storage_domain_unregistered_vms_list",
        "ovirt_storage_iso_list",
        "ovirt_system_events",
        "ovirt_tag_list",
        "ovirt_template_get",
        "ovirt_template_list",
        "ovirt_test_connection",
        "ovirt_user_get",
        "ovirt_user_list",
        "ovirt_user_tag_list",
        "ovirt_vm_backup_get",
        "ovirt_vm_backup_list",
        "ovirt_vm_cdrom_list",
        "ovirt_vm_checkpoint_get",
        "ovirt_vm_checkpoint_list",
        "ovirt_vm_console_file",
        "ovirt_vm_events",
        "ovirt_vm_get",
        "ovirt_vm_graphics_consoles",
        "ovirt_vm_host_device_list",
        "ovirt_vm_initialization_get",
        "ovirt_vm_label_list",
        "ovirt_vm_list",
        "ovirt_vm_nic_list",
        "ovirt_vm_pool_get",
        "ovirt_vm_pool_list",
        "ovirt_vm_snapshot_list",
        "ovirt_vm_ticket",
        "ovirt_vm_watchdog_list",
    }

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
