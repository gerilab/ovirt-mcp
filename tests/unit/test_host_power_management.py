"""Unit tests for Hypervisor Host Power Management, Lifecycle, and Fencing tools."""

from unittest.mock import MagicMock, patch

import pytest

from ovirt_mcp.client.exceptions import (
    OvirtPermissionError,
    OvirtValidationError,
)
from ovirt_mcp.config import OvirtConfig
from ovirt_mcp.tools.hosts import (
    create_host_fence_agent_tool,
    delete_host_fence_agent_tool,
    list_host_fence_agents_tool,
    probe_host_fence_tool,
    restart_host_tool,
    start_host_tool,
    stop_host_tool,
    update_host_power_management_tool,
)


def _setup_mock_host(
    host_id: str = "host-uuid-1",
    host_name: str = "olvmhost002.example.com",
    status_str: str = "maintenance",
    power_mgmt_enabled: bool = False,
    is_vmware: bool = True,
    active_vms: list[str] | None = None,
) -> tuple[MagicMock, MagicMock, MagicMock]:
    mock_client = MagicMock()
    mock_conn = MagicMock()
    mock_system = MagicMock()
    mock_hosts_service = MagicMock()
    mock_host_service = MagicMock()
    mock_vms_service = MagicMock()
    mock_fence_agents_service = MagicMock()

    mock_host = MagicMock()
    mock_host.id = host_id
    mock_host.name = host_name
    mock_status = MagicMock()
    mock_status.value = status_str
    mock_host.status = mock_status

    mock_cluster = MagicMock()
    mock_cluster.name = "DefaultCluster"
    mock_cluster.id = "cluster-uuid-1"
    mock_host.cluster = mock_cluster
    mock_host.address = "192.0.2.12"
    mock_host.port = 54321

    hw_info = MagicMock()
    hw_info.manufacturer = "VMware, Inc." if is_vmware else "Dell Inc."
    hw_info.product_name = "VMware20,1" if is_vmware else "PowerEdge R740"
    mock_host.hardware_information = hw_info

    pm = MagicMock()
    pm.enabled = power_mgmt_enabled
    pm.type.value = "ipmilan"
    pm.address = "192.0.2.112"
    pm.username = "root"
    pm.automatic_pm_enabled = False
    pm.kdump_detection = False
    mock_host.power_management = pm

    # Mock VMs for active VMs check
    vm_mocks = []
    if active_vms:
        for vm_name in active_vms:
            vm = MagicMock()
            vm.name = vm_name
            vm_host = MagicMock()
            vm_host.id = host_id
            vm_host.name = host_name
            vm.host = vm_host
            vm_st = MagicMock()
            vm_st.value = "up"
            vm.status = vm_st
            vm_mocks.append(vm)

    mock_vms_service.list.return_value = vm_mocks
    mock_host_service.fence_agents_service.return_value = mock_fence_agents_service
    mock_hosts_service.host_service.return_value = mock_host_service
    mock_hosts_service.list.return_value = [mock_host]

    mock_system.hosts_service.return_value = mock_hosts_service
    mock_system.vms_service.return_value = mock_vms_service
    mock_conn.system_service.return_value = mock_system
    mock_client.get_connection.return_value = mock_conn
    mock_client.find_resource_by_id_or_name.return_value = mock_host

    return mock_client, mock_host_service, mock_host


# ── Stop Host Tool Tests ──────────────────────────────────────────────────────


def test_stop_host_safe_mode_unconfirmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    with pytest.raises(OvirtValidationError) as exc_info:
        stop_host_tool("olvmhost002.example.com", confirm=False)
    assert "confirm=True" in str(exc_info.value)


def test_stop_host_read_only_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=True, mcp_safe_mode=False),
    )
    with pytest.raises(OvirtPermissionError) as exc_info:
        stop_host_tool("olvmhost002.example.com", confirm=True)
    assert "read-only mode" in str(exc_info.value)


def test_stop_host_blocked_when_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_host(status_str="up")
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            stop_host_tool("olvmhost002.example.com", confirm=True)
        assert "currently active ('up')" in str(exc_info.value)
        assert "ovirt_host_maintenance" in str(exc_info.value)


def test_stop_host_blocked_when_preparing_for_maintenance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_host(status_str="preparing_for_maintenance")
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            stop_host_tool("olvmhost002.example.com", confirm=True)
        assert "preparing_for_maintenance" in str(exc_info.value)


def test_stop_host_blocked_with_running_vms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_host(status_str="maintenance", active_vms=["vm-guest-01"])
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            stop_host_tool("olvmhost002.example.com", confirm=True)
        assert "1 virtual machine(s) are still running" in str(exc_info.value)
        assert "vm-guest-01" in str(exc_info.value)


def test_stop_host_already_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_host(status_str="down")
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = stop_host_tool("olvmhost002.example.com", confirm=True)
        assert result.success is True
        assert result.current_status == "down"
        assert "already stopped" in result.message


def test_stop_host_blocked_when_pm_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host(
        status_str="maintenance", power_mgmt_enabled=False
    )
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            stop_host_tool("olvmhost002.example.com", confirm=True)
        assert "Power management (fencing / IPMI) is not enabled" in str(exc_info.value)
        assert "SSH Management -> Stop" in str(exc_info.value)
        mock_host_service.fence.assert_not_called()


def test_stop_host_dry_run_with_pm_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host(
        status_str="maintenance", power_mgmt_enabled=True
    )
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = stop_host_tool("olvmhost002.example.com", dry_run=True)
        assert result.success is True
        assert result.dry_run is True
        assert "meets all enterprise safety criteria for stop" in result.message
        mock_host_service.fence.assert_not_called()


def test_stop_host_success_with_pm_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host(
        status_str="maintenance", power_mgmt_enabled=True
    )
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = stop_host_tool("olvmhost002.example.com", confirm=True, wait=False)
        assert result.success is True
        assert result.action == "stop"
        mock_host_service.fence.assert_called_once_with(fence_type="stop")


# ── Start Host Tool Tests ─────────────────────────────────────────────────────


def test_start_host_safe_mode_unconfirmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    with pytest.raises(OvirtValidationError) as exc_info:
        start_host_tool("olvmhost002.example.com", confirm=False)
    assert "confirm=True" in str(exc_info.value)


def test_start_host_already_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_host(status_str="up")
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = start_host_tool("olvmhost002.example.com", confirm=True)
        assert result.success is True
        assert "already active ('up')" in result.message


def test_start_host_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host(status_str="down")
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = start_host_tool("olvmhost002.example.com", dry_run=True)
        assert result.success is True
        assert result.dry_run is True
        mock_host_service.fence.assert_not_called()


def test_start_host_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host(status_str="down")
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = start_host_tool("olvmhost002.example.com", confirm=True, wait=False)
        assert result.success is True
        assert result.action == "start"
        mock_host_service.fence.assert_called_once_with(fence_type="start")


# ── Fence Test Tool Tests ─────────────────────────────────────────────────────


def test_test_host_fence_success() -> None:
    mock_client, mock_host_service, _ = _setup_mock_host()
    mock_status_obj = MagicMock()
    mock_status_obj.value = "on"
    mock_res = MagicMock()
    mock_res.power_status = mock_status_obj
    mock_host_service.fence.return_value = mock_res

    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = probe_host_fence_tool("olvmhost002.example.com")
        assert result.success is True
        assert result.power_status == "on"
        mock_host_service.fence.assert_called_once_with(fence_type="status")


def test_test_host_fence_failure() -> None:
    mock_client, mock_host_service, _ = _setup_mock_host()
    mock_host_service.fence.side_effect = Exception("Invalid fence agents defined for host")

    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = probe_host_fence_tool("olvmhost002.example.com")
        assert result.success is False
        assert result.power_status == "unknown"
        assert "Invalid fence agents defined" in result.message


# ── Power Management Configuration Tests ──────────────────────────────────────


def test_update_host_power_management_read_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=True, mcp_safe_mode=False),
    )
    with pytest.raises(OvirtPermissionError) as exc_info:
        update_host_power_management_tool("olvmhost002.example.com", enabled=True)
    assert "read-only mode" in str(exc_info.value)


def test_update_host_power_management_dry_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host()
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = update_host_power_management_tool(
            "olvmhost002.example.com",
            enabled=True,
            automatic_pm_enabled=True,
            dry_run=True,
        )
        assert result.success is True
        assert result.dry_run is True
        assert result.enabled is True
        assert result.automatic_pm_enabled is True
        mock_host_service.update.assert_not_called()


def test_update_host_power_management_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host()
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = update_host_power_management_tool(
            "olvmhost002.example.com",
            enabled=True,
            automatic_pm_enabled=True,
            kdump_detection=True,
            confirm=True,
            dry_run=False,
        )
        assert result.success is True
        assert result.enabled is True
        mock_host_service.update.assert_called_once()


# ── Fence Agent CRUD Tests ────────────────────────────────────────────────────


def test_list_host_fence_agents_success() -> None:
    mock_client, mock_host_service, _ = _setup_mock_host()
    mock_agent = MagicMock()
    mock_agent.id = "agent-uuid-1"
    mock_agent.order = 1
    mock_agent.type = "ipmilan"
    mock_agent.address = "192.0.2.112"
    mock_agent.username = "root"
    mock_agent.port = 623
    mock_agent.options = "lanplus=1"
    mock_agent.concurrent = False
    mock_agent.encrypt_options = False

    mock_host_service.fence_agents_service().list.return_value = [mock_agent]

    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        agents = list_host_fence_agents_tool("olvmhost002.example.com")
        assert len(agents) == 1
        assert agents[0].id == "agent-uuid-1"
        assert agents[0].type == "ipmilan"
        assert agents[0].address == "192.0.2.112"


def test_create_host_fence_agent_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host()
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = create_host_fence_agent_tool(
            "olvmhost002.example.com",
            type="ipmilan",
            address="192.0.2.112",
            username="root",
            password="secretpassword",
            dry_run=True,
        )
        assert result.success is True
        assert result.dry_run is True
        mock_host_service.fence_agents_service().add.assert_not_called()


def test_create_host_fence_agent_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host()
    created_agent = MagicMock()
    created_agent.id = "new-agent-uuid"
    mock_host_service.fence_agents_service().add.return_value = created_agent

    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = create_host_fence_agent_tool(
            "olvmhost002.example.com",
            type="ipmilan",
            address="192.0.2.112",
            username="root",
            password="secretpassword",
            order=1,
            port=623,
            options="lanplus=1",
            confirm=True,
            dry_run=False,
        )
        assert result.success is True
        assert result.agent_id == "new-agent-uuid"
        mock_host_service.fence_agents_service().add.assert_called_once()


def test_delete_host_fence_agent_safe_mode_unconfirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    with pytest.raises(OvirtValidationError) as exc_info:
        delete_host_fence_agent_tool("olvmhost002.example.com", "agent-uuid-1", confirm=False)
    assert "confirm=True" in str(exc_info.value)


def test_delete_host_fence_agent_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host()
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = delete_host_fence_agent_tool(
            "olvmhost002.example.com", "agent-uuid-1", dry_run=True
        )
        assert result.success is True
        assert result.dry_run is True
        mock_host_service.fence_agents_service().agent_service().remove.assert_not_called()


def test_delete_host_fence_agent_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host()
    mock_agent_service = MagicMock()
    mock_host_service.fence_agents_service().agent_service.return_value = mock_agent_service

    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = delete_host_fence_agent_tool(
            "olvmhost002.example.com", "agent-uuid-1", confirm=True, dry_run=False
        )
        assert result.success is True
        assert result.action == "delete"
        mock_agent_service.remove.assert_called_once()


# ── Restart Host String Fix Test ──────────────────────────────────────────────


def test_restart_host_passes_string_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_host_service, _ = _setup_mock_host(
        status_str="maintenance", power_mgmt_enabled=True, is_vmware=False
    )
    with patch("ovirt_mcp.tools.hosts.get_client", return_value=mock_client):
        result = restart_host_tool("olvmhost002.example.com", confirm=True, wait=False)
        assert result.success is True
        # Verify fence was called with str "restart" (not enum)
        mock_host_service.fence.assert_called_once_with(fence_type="restart")
