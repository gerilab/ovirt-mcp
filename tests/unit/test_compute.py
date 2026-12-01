"""Unit tests for VM compute resource updating and console ticket tools."""

from unittest.mock import MagicMock, patch

import pytest

from ovirt_mcp.client.exceptions import OvirtPermissionError, OvirtValidationError
from ovirt_mcp.config import OvirtConfig
from ovirt_mcp.models.compute import (
    VmConsoleFileInfo,
    VmConsoleTicket,
    VmGraphicsConsoleInfo,
    VmUpdateResult,
)
from ovirt_mcp.tools.compute import (
    get_vm_console_file_tool,
    get_vm_console_ticket_tool,
    list_vm_graphics_consoles_tool,
    update_vm_tool,
)


def _setup_mock_vm(
    vm_id: str = "vm-uuid-1",
    vm_name: str = "test-vm",
    status_str: str = "down",
) -> tuple[MagicMock, MagicMock, MagicMock]:
    mock_client = MagicMock()
    mock_conn = MagicMock()
    mock_system = MagicMock()
    mock_vms_service = MagicMock()
    mock_vm_service = MagicMock()

    mock_vm = MagicMock()
    mock_vm.id = vm_id
    mock_vm.name = vm_name
    mock_status = MagicMock()
    mock_status.value = status_str
    mock_vm.status = mock_status

    mock_vms_service.vm_service.return_value = mock_vm_service
    mock_system.vms_service.return_value = mock_vms_service
    mock_conn.system_service.return_value = mock_system
    mock_client.get_connection.return_value = mock_conn
    mock_client.find_resource_by_id_or_name.return_value = mock_vm

    return mock_client, mock_vm_service, mock_vm


# ── UPDATE VM TESTS ───────────────────────────────────────────────────────────


def test_update_vm_read_only_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=True, mcp_safe_mode=False),
    )
    with pytest.raises(OvirtPermissionError) as exc_info:
        update_vm_tool("test-vm", memory_mb=2048)
    assert "read-only mode" in str(exc_info.value)


def test_update_vm_safe_mode_unconfirmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    with pytest.raises(OvirtValidationError) as exc_info:
        update_vm_tool("test-vm", memory_mb=4096, confirm=False)
    assert "confirm=True" in str(exc_info.value)


def test_update_vm_no_params(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_vm()

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            update_vm_tool("test-vm", confirm=True)
        assert "No resource parameters" in str(exc_info.value)


def test_update_vm_invalid_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_vm()

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            update_vm_tool("test-vm", memory_mb=-10, confirm=True)
        assert "Memory must be greater than 0 MB" in str(exc_info.value)


def test_update_vm_invalid_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, _, _ = _setup_mock_vm()

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            update_vm_tool("test-vm", cpu_cores=0, confirm=True)
        assert "positive integers" in str(exc_info.value)


def test_update_vm_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_vm_service, _ = _setup_mock_vm()

    mock_updated = MagicMock()
    mock_updated.memory = 4096 * (1024**2)
    mock_updated.cpu.topology.cores = 4
    mock_updated.cpu.topology.sockets = 1
    mock_updated.high_availability.enabled = True
    mock_vm_service.update.return_value = mock_updated

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = update_vm_tool(
            "test-vm",
            memory_mb=4096,
            cpu_cores=4,
            ha_enabled=True,
            confirm=True,
        )

    assert isinstance(res, VmUpdateResult)
    assert res.success is True
    assert res.memory_mb == 4096
    assert res.cpu_cores == 4
    assert res.ha_enabled is True
    mock_vm_service.update.assert_called_once()


def test_update_vm_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    mock_client, mock_vm_service, _ = _setup_mock_vm()

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = update_vm_tool(
            "test-vm",
            memory_mb=4096,
            cpu_cores=4,
            dry_run=True,
        )

    assert isinstance(res, VmUpdateResult)
    assert res.success is True
    assert res.dry_run is True
    assert "[DRY RUN]" in res.message
    mock_vm_service.update.assert_not_called()


def test_update_vm_extended_parameters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=False),
    )
    mock_client, mock_vm_service, _ = _setup_mock_vm()
    mock_updated = MagicMock()
    mock_updated.name = "renamed-vm"
    mock_updated.description = "New description"
    mock_updated.comment = "New comment"
    mock_updated.delete_protected = True
    mock_updated.memory = 4096 * (1024**2)
    mock_updated.cpu.topology.cores = 2
    mock_updated.cpu.topology.sockets = 1
    mock_updated.high_availability.enabled = False
    mock_vm_service.update.return_value = mock_updated

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = update_vm_tool(
            "test-vm",
            name="renamed-vm",
            description="New description",
            comment="New comment",
            delete_protected=True,
            memory_guaranteed_mb=2048,
            memory_max_mb=8192,
            custom_cpu_model="Haswell-noTSX",
        )

    assert res.vm_name == "renamed-vm"
    assert res.description == "New description"
    assert res.comment == "New comment"
    assert res.delete_protected is True
    mock_vm_service.update.assert_called_once()
    called_spec = mock_vm_service.update.call_args[0][0]
    assert called_spec.name == "renamed-vm"
    assert called_spec.description == "New description"
    assert called_spec.comment == "New comment"
    assert called_spec.delete_protected is True
    assert called_spec.memory_policy.guaranteed == 2048 * (1024**2)
    assert called_spec.memory_policy.max == 8192 * (1024**2)
    assert called_spec.custom_cpu_model == "Haswell-noTSX"


def test_update_vm_cluster_migration_running_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=False),
    )
    mock_client, _, _ = _setup_mock_vm(status_str="up")

    with (
        patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client),
        pytest.raises(OvirtValidationError, match=r"Current status is 'up'.*states: 'down'"),
    ):
        update_vm_tool("test-vm", cluster="TargetCluster")


def test_update_vm_cluster_migration_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=False),
    )
    mock_client, mock_vm_service, mock_vm = _setup_mock_vm(status_str="down")
    mock_cl = MagicMock(id="cl-uuid-2")
    mock_cl.name = "TargetCluster"
    mock_client.find_resource_by_id_or_name.side_effect = lambda svc, name_or_id, kind: (
        mock_cl if kind == "cluster" else mock_vm
    )
    mock_updated = MagicMock()
    mock_updated.name = "test-vm"
    mock_updated.memory = 2048 * (1024**2)
    mock_updated.cpu.topology.cores = 1
    mock_updated.cpu.topology.sockets = 1
    mock_updated.high_availability.enabled = False
    mock_vm_service.update.return_value = mock_updated

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = update_vm_tool("test-vm", cluster="TargetCluster")

    assert res.cluster == "TargetCluster"
    mock_vm_service.update.assert_called_once()
    called_spec = mock_vm_service.update.call_args[0][0]
    assert called_spec.cluster.id == "cl-uuid-2"


def test_update_vm_guaranteed_memory_exceeds_memory_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=False),
    )
    mock_client, _, _ = _setup_mock_vm()
    with (
        patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client),
        pytest.raises(
            OvirtValidationError, match=r"Guaranteed memory.*cannot exceed assigned VM memory"
        ),
    ):
        update_vm_tool("test-vm", memory_mb=2048, memory_guaranteed_mb=4096)


def test_update_vm_max_memory_less_than_memory_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=False),
    )
    mock_client, _, _ = _setup_mock_vm()
    with (
        patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client),
        pytest.raises(
            OvirtValidationError, match=r"Max memory.*cannot be less than assigned VM memory"
        ),
    ):
        update_vm_tool("test-vm", memory_mb=4096, memory_max_mb=2048)


def test_update_vm_max_vcpus_exceeded_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=False),
    )
    mock_client, _, _ = _setup_mock_vm()
    with (
        patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client),
        pytest.raises(
            OvirtValidationError,
            match=r"exceeds the maximum supported topology limit of 512 vCPUs",
        ),
    ):
        update_vm_tool("test-vm", cpu_cores=32, cpu_sockets=32)


# ── GRAPHICS CONSOLES TESTS ───────────────────────────────────────────────────


def test_list_vm_graphics_consoles_success() -> None:
    mock_client, mock_vm_service, _ = _setup_mock_vm()

    mock_c1 = MagicMock()
    mock_c1.id = "vnc-1"
    mock_c1.protocol.value = "vnc"
    mock_c1.port = 5900
    mock_c1.tls_port = 5901

    mock_vm_service.graphics_consoles_service().list.return_value = [mock_c1]

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = list_vm_graphics_consoles_tool("test-vm")

    assert len(res) == 1
    assert isinstance(res[0], VmGraphicsConsoleInfo)
    assert res[0].id == "vnc-1"
    assert res[0].protocol == "vnc"
    assert res[0].port == 5900
    assert res[0].tls_port == 5901


# ── CONSOLE TICKET TESTS ──────────────────────────────────────────────────────


def test_get_vm_console_ticket_read_only_blocked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=True, mcp_safe_mode=False),
    )
    with pytest.raises(OvirtPermissionError) as exc_info:
        get_vm_console_ticket_tool("test-vm")
    assert "read-only mode" in str(exc_info.value)


def test_get_vm_console_ticket_vm_down() -> None:
    mock_client, _, _ = _setup_mock_vm(status_str="down")

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            get_vm_console_ticket_tool("test-vm")
        assert "oVirt requires the VM to be in one of the following states: 'up'" in str(
            exc_info.value
        )


def test_get_vm_console_ticket_success() -> None:
    mock_client, mock_vm_service, _ = _setup_mock_vm(status_str="up")

    mock_ticket = MagicMock()
    mock_ticket.value = "s3cr3tT1ck3t!"
    mock_vm_service.ticket.return_value = mock_ticket

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = get_vm_console_ticket_tool("test-vm", expiry_seconds=300)

    assert isinstance(res, VmConsoleTicket)
    assert res.ticket_value == "s3cr3tT1ck3t!"
    assert res.expiry_seconds == 300
    mock_vm_service.ticket.assert_called_once()


def test_get_vm_console_file_vm_down() -> None:
    mock_client, _, _ = _setup_mock_vm(status_str="down")

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        with pytest.raises(OvirtValidationError) as exc_info:
            get_vm_console_file_tool("test-vm")
        assert "oVirt requires the VM to be in one of the following states: 'up'" in str(
            exc_info.value
        )


def test_get_vm_console_file_success() -> None:
    mock_client, mock_vm_service, _ = _setup_mock_vm(status_str="up")

    mock_console = MagicMock()
    mock_console.protocol.value = "vnc"
    mock_console.address = "10.0.0.100"
    mock_console.port = 5901
    mock_console.tls_port = None
    mock_vm_service.graphics_consoles_service().list.return_value = [mock_console]

    mock_ticket = MagicMock()
    mock_ticket.value = "one-time-pwd"
    mock_vm_service.ticket.return_value = mock_ticket

    with patch("ovirt_mcp.tools.compute.get_client", return_value=mock_client):
        res = get_vm_console_file_tool("test-vm", protocol="vnc", expiry_seconds=180)

    assert isinstance(res, VmConsoleFileInfo)
    assert res.protocol == "vnc"
    assert res.host == "10.0.0.100"
    assert res.port == 5901
    assert res.ticket_value == "one-time-pwd"
    assert "[virt-viewer]" in res.vv_content
    assert "type=vnc" in res.vv_content
    assert "port=5901" in res.vv_content
    assert "password=one-time-pwd" in res.vv_content
