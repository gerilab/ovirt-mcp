"""Unit tests for oVirt / OLVM Clusters tools."""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ovirt_mcp.client.exceptions import OvirtValidationError
from ovirt_mcp.config import OvirtConfig
from ovirt_mcp.models.cluster import (
    ClusterDetail,
    ClusterSummary,
    SchedulingPolicyDetail,
    SchedulingPolicySummary,
)
from ovirt_mcp.tools.clusters import (
    get_cluster_tool,
    get_scheduling_policy_property_specs,
    get_scheduling_policy_tool,
    list_clusters_tool,
    list_scheduling_policies_tool,
    update_cluster_tool,
    validate_scheduling_policy_properties,
)


def _setup_mock_cluster_context() -> dict[str, Any]:
    mock_client = MagicMock()
    mock_conn = MagicMock()
    mock_sys = MagicMock()
    mock_clusters_svc = MagicMock()
    mock_dcs_svc = MagicMock()

    mock_client.get_connection.return_value = mock_conn
    mock_conn.system_service.return_value = mock_sys
    mock_sys.clusters_service.return_value = mock_clusters_svc
    mock_sys.data_centers_service.return_value = mock_dcs_svc

    mock_dc = MagicMock(id="dc-1")
    mock_dc.name = "DefaultDC"
    mock_dcs_svc.list.return_value = [mock_dc]

    mock_c1 = MagicMock(id="c-1")
    mock_c1.name = "ProdCluster"
    mock_c1.description = "Production cluster"
    mock_c1.comment = "Primary compute tier"
    mock_c1.data_center = MagicMock(id="dc-1", name="DefaultDC")
    mock_c1.cpu.type = "Intel SandyBridge Family"
    mock_c1.cpu.architecture.value = "x86_64"
    mock_c1.version.full_version = "4.7"
    mock_c1.ballooning_enabled = True
    mock_c1.ha_reservation = True
    mock_c1.memory_policy.over_commit.percent = 150
    mock_c1.fips_mode.value = "disabled"
    mock_c1.bios_type.value = "q35_secure_boot"
    mock_c1.threads_as_cores = True

    # Live migration settings
    mock_c1.migration.encrypted = True
    mock_c1.migration.auto_converge = "true"
    mock_c1.migration.compressed = "false"
    mock_c1.migration.bandwidth.assignment_method = "custom"
    mock_c1.migration.bandwidth.custom_value = 2048
    mock_c1.migration.parallel_migrations_policy.value = "auto_parallel"
    mock_c1.migration.custom_parallel_migrations = 4
    mock_c1.migration.policy.id = "mp-001"
    mock_c1.migration.policy.name = "Minimal downtime"

    # Scheduling policy
    mock_prop = MagicMock()
    mock_prop.name = "HighUtilization"
    mock_prop.value = "85"
    mock_c1.scheduling_policy.id = "sp-001"
    mock_c1.scheduling_policy.name = "evenly_distributed"
    mock_c1.scheduling_policy.description = "Balances virtual machines across hosts evenly"
    mock_c1.scheduling_policy.properties = [mock_prop]

    # Fencing
    mock_c1.fencing_policy.enabled = True
    mock_c1.fencing_policy.skip_if_connectivity_broken = True
    mock_c1.fencing_policy.skip_if_sd_active = True

    mock_c1.ksm.enabled = True
    mock_c1.switch_type.value = "legacy"
    mock_c1.firewall_type.value = "nftables"
    mock_c1.management_network.id = "net-1"
    mock_c1.management_network.name = "ovirtmgmt"

    mock_clusters_svc.list.return_value = [mock_c1]
    mock_cluster_svc = MagicMock()
    mock_clusters_svc.cluster_service.return_value = mock_cluster_svc
    mock_client.find_resource_by_id_or_name.return_value = mock_c1

    return {
        "client": mock_client,
        "clusters_svc": mock_clusters_svc,
        "cluster_svc": mock_cluster_svc,
        "sys": mock_sys,
        "dcs_svc": mock_dcs_svc,
        "cluster": mock_c1,
        "dc": mock_dc,
    }


def test_list_clusters_tool() -> None:
    ctx = _setup_mock_cluster_context()

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = list_clusters_tool()

    assert len(res) == 1
    assert isinstance(res[0], ClusterSummary)
    assert res[0].id == "c-1"
    assert res[0].name == "ProdCluster"
    assert res[0].cpu_type == "Intel SandyBridge Family"
    assert res[0].cpu_architecture == "x86_64"
    assert res[0].ballooning_enabled is True


def test_list_clusters_tool_with_filter() -> None:
    ctx = _setup_mock_cluster_context()

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = list_clusters_tool(search="name=Prod*")

    assert len(res) == 1
    ctx["clusters_svc"].list.assert_called_once_with(search="name=Prod*")


def test_get_cluster_tool_success() -> None:
    ctx = _setup_mock_cluster_context()

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = get_cluster_tool("ProdCluster")

    assert isinstance(res, ClusterDetail)
    assert res.id == "c-1"
    assert res.name == "ProdCluster"
    assert res.comment == "Primary compute tier"
    assert res.memory_overcommit_percent == 150
    assert res.bios_type == "q35_secure_boot"
    assert res.migration_encrypted is True
    assert res.fencing_enabled is True

    # Detailed migration policy assertions
    assert res.migration is not None
    assert res.migration.auto_converge == "true"
    assert res.migration.compressed == "false"
    assert res.migration.bandwidth_assignment_method == "custom"
    assert res.migration.bandwidth_custom_value == 2048
    assert res.migration.parallel_migrations_policy == "auto_parallel"
    assert res.migration.custom_parallel_migrations == 4
    assert res.migration.policy_name == "Minimal downtime"

    # Scheduling policy assertions
    assert res.scheduling_policy is not None
    assert res.scheduling_policy.id == "sp-001"
    assert res.scheduling_policy.name == "evenly_distributed"
    assert res.scheduling_policy.properties.get("HighUtilization") == "85"

    # Fencing policy assertions
    assert res.fencing_policy is not None
    assert res.fencing_policy.enabled is True
    assert res.fencing_policy.skip_if_connectivity_broken is True

    # Network & management assertions
    assert res.management_network_name == "ovirtmgmt"
    assert res.firewall_type == "nftables"


def test_get_cluster_tool_not_found() -> None:
    ctx = _setup_mock_cluster_context()
    ctx["client"].find_resource_by_id_or_name.return_value = None

    with (
        patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]),
        pytest.raises(OvirtValidationError),
    ):
        get_cluster_tool("NonExistentCluster")


def test_update_cluster_tool_success() -> None:
    ctx = _setup_mock_cluster_context()

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = update_cluster_tool(
            name_or_id="ProdCluster",
            name="ProdClusterUpdated",
            description="Updated cluster description",
            comment="Updated cluster comment",
            migration_auto_converge="true",
            migration_compressed="false",
            migration_encrypted="inherit",
            migration_bandwidth_method="custom",
            migration_bandwidth_custom_value=1024,
            migration_parallel_policy="auto_parallel",
            migration_custom_parallel=2,
            migration_policy_id="mp-002",
            scheduling_policy_id="sp-002",
            fencing_enabled=True,
            skip_fencing_if_connectivity_broken=True,
            skip_fencing_if_sd_active=True,
            firewall_type="firewalld",
        )

    assert isinstance(res, ClusterDetail)
    ctx["cluster_svc"].update.assert_called_once()
    called_obj = ctx["cluster_svc"].update.call_args[0][0]
    assert called_obj.name == "ProdClusterUpdated"
    assert called_obj.description == "Updated cluster description"
    assert called_obj.comment == "Updated cluster comment"
    assert called_obj.migration.bandwidth.custom_value == 1024
    assert called_obj.migration.custom_parallel_migrations == 2
    assert called_obj.migration.policy.id == "mp-002"
    assert called_obj.scheduling_policy.id == "sp-002"
    assert called_obj.fencing_policy.enabled is True
    assert called_obj.fencing_policy.skip_if_connectivity_broken.enabled is True
    assert called_obj.fencing_policy.skip_if_sd_active.enabled is True


def test_update_cluster_tool_resolve_scheduling_policy_name() -> None:
    ctx = _setup_mock_cluster_context()

    mock_sp = MagicMock()
    mock_sp.id = "sp-ps-01"
    mock_sp.name = "power_saving"
    ctx["sys"].scheduling_policies_service().list.return_value = [mock_sp]

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = update_cluster_tool(
            name_or_id="ProdCluster",
            scheduling_policy_name="power_saving",
        )

    assert isinstance(res, ClusterDetail)
    ctx["cluster_svc"].update.assert_called_once()
    called_obj = ctx["cluster_svc"].update.call_args[0][0]
    assert called_obj.scheduling_policy.id == "sp-ps-01"


def test_update_cluster_tool_no_fields_error() -> None:
    ctx = _setup_mock_cluster_context()

    with (
        patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]),
        pytest.raises(OvirtValidationError, match="At least one cluster attribute"),
    ):
        update_cluster_tool(name_or_id="ProdCluster")


def test_update_cluster_tool_not_found() -> None:
    ctx = _setup_mock_cluster_context()
    ctx["client"].find_resource_by_id_or_name.return_value = None

    with (
        patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]),
        pytest.raises(OvirtValidationError, match="not found"),
    ):
        update_cluster_tool(name_or_id="NonExistentCluster", description="test")


def test_update_cluster_tool_scheduling_policy_properties() -> None:
    ctx = _setup_mock_cluster_context()

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = update_cluster_tool(
            name_or_id="ProdCluster",
            scheduling_policy_properties={
                "HighUtilization": "85",
                "CpuOverCommitDurationMinutes": "5",
            },
            ballooning_enabled=True,
            ha_reservation=True,
            ksm_enabled=True,
            memory_overcommit_percent=120,
            switch_type="ovs",
            error_handling="migrate",
            mac_pool_id="mac-pool-01",
        )

    assert isinstance(res, ClusterDetail)
    ctx["cluster_svc"].update.assert_called_once()
    called_obj = ctx["cluster_svc"].update.call_args[0][0]
    assert called_obj.ballooning_enabled is True
    assert called_obj.ha_reservation is True
    assert called_obj.ksm.enabled is True
    assert called_obj.memory_policy.over_commit.percent == 120
    assert len(called_obj.custom_scheduling_policy_properties) == 2
    prop_names = {p.name for p in called_obj.custom_scheduling_policy_properties}
    assert "HighUtilization" in prop_names
    assert "CpuOverCommitDurationMinutes" in prop_names


def test_list_scheduling_policies_tool() -> None:
    mock_client = MagicMock()
    mock_sp1 = MagicMock(id="sp-1", description="Even balance", locked=False)
    mock_sp1.name = "evenly_distributed"
    mock_sp2 = MagicMock(id="sp-2", description="Power save", locked=True)
    mock_sp2.name = "power_saving"
    mock_sp_svc = (
        mock_client.get_connection().system_service().scheduling_policies_service.return_value
    )
    mock_sp_svc.list.return_value = [mock_sp1, mock_sp2]

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=mock_client):
        res = list_scheduling_policies_tool()

    assert len(res) == 2
    assert isinstance(res[0], SchedulingPolicySummary)
    assert res[0].name == "evenly_distributed"
    assert res[1].name == "power_saving"
    assert res[1].is_locked is True


def test_get_scheduling_policy_tool() -> None:
    mock_client = MagicMock()
    mock_sp = MagicMock(id="sp-1", description="Even balance", locked=False)
    mock_sp.name = "evenly_distributed"
    mock_prop = MagicMock()
    mock_prop.name = "HighUtilization"
    mock_prop.value = "80"
    mock_sp.properties = [mock_prop]
    mock_sp.filters = []
    mock_sp.weights = []
    mock_sp.balances = []

    mock_sp_svc = (
        mock_client.get_connection().system_service().scheduling_policies_service.return_value
    )
    mock_sp_svc.list.return_value = [mock_sp]
    mock_sp_svc.policy_service.return_value.get.return_value = mock_sp

    with patch("ovirt_mcp.tools.clusters.get_client", return_value=mock_client):
        res = get_scheduling_policy_tool("evenly_distributed")

    assert isinstance(res, SchedulingPolicyDetail)
    assert res.id == "sp-1"
    assert res.name == "evenly_distributed"
    assert res.properties == {"HighUtilization": "80"}
    assert "HighUtilization" in res.property_specs
    assert res.property_specs["VCpuToPhysicalCpuRatio"]["unit"] == "ratio (vCPU / pCPU)"


def test_get_scheduling_policy_property_specs() -> None:
    specs = get_scheduling_policy_property_specs()
    assert "HighUtilization" in specs
    assert "LowUtilization" in specs
    assert "VCpuToPhysicalCpuRatio" in specs
    assert "CpuOverCommitDurationMinutes" in specs
    assert specs["HighUtilization"]["unit"] == "percentage"
    assert specs["VCpuToPhysicalCpuRatio"]["unit"] == "ratio (vCPU / pCPU)"


def test_validate_scheduling_policy_properties_valid() -> None:
    props = {
        "HighUtilization": "85",
        "LowUtilization": "20",
        "CpuOverCommitDurationMinutes": "5",
        "VCpuToPhysicalCpuRatio": "1.5",
        "MinFreeMemoryForUnderUtilized": "2048",
    }
    result = validate_scheduling_policy_properties(props)
    assert len(result) == 5
    res_dict = {p.name: p.value for p in result}
    assert res_dict["HighUtilization"] == "85"
    assert res_dict["LowUtilization"] == "20"
    assert res_dict["VCpuToPhysicalCpuRatio"] == "1.5"


def test_validate_scheduling_policy_properties_alias_normalization() -> None:
    props = {
        "high_utilization": "75",
        "low_utilization": "15",
        "duration_minutes": "3",
        "vcpu_to_physical_cpu_ratio": "2.0",
    }
    result = validate_scheduling_policy_properties(props)
    res_dict = {p.name: p.value for p in result}
    assert "HighUtilization" in res_dict
    assert res_dict["HighUtilization"] == "75"
    assert "LowUtilization" in res_dict
    assert res_dict["LowUtilization"] == "15"
    assert "CpuOverCommitDurationMinutes" in res_dict
    assert res_dict["CpuOverCommitDurationMinutes"] == "3"
    assert "VCpuToPhysicalCpuRatio" in res_dict
    assert res_dict["VCpuToPhysicalCpuRatio"] == "2.0"


def test_validate_scheduling_policy_properties_invalid_high_utilization() -> None:
    with pytest.raises(
        OvirtValidationError,
        match=r"HighUtilization must be an integer CPU percentage between 50 and 99%",
    ):
        validate_scheduling_policy_properties({"HighUtilization": "40"})

    with pytest.raises(
        OvirtValidationError,
        match=r"HighUtilization must be an integer CPU percentage between 50 and 99%",
    ):
        validate_scheduling_policy_properties({"HighUtilization": "100"})


def test_validate_scheduling_policy_properties_invalid_low_utilization() -> None:
    with pytest.raises(
        OvirtValidationError,
        match=r"LowUtilization must be an integer CPU percentage between 0 and 49%",
    ):
        validate_scheduling_policy_properties({"LowUtilization": "55"})


def test_validate_scheduling_policy_properties_disjoint_ranges() -> None:
    # LowUtilization must be 0-49, HighUtilization must be 50-99
    with pytest.raises(
        OvirtValidationError,
        match=r"LowUtilization must be an integer CPU percentage between 0 and 49%",
    ):
        validate_scheduling_policy_properties({"LowUtilization": "50"})

    # Valid boundary cases: LowUtilization=49, HighUtilization=50
    result = validate_scheduling_policy_properties(
        {"LowUtilization": "49", "HighUtilization": "50"}
    )
    res_dict = {p.name: p.value for p in result}
    assert res_dict["LowUtilization"] == "49"
    assert res_dict["HighUtilization"] == "50"


def test_validate_scheduling_policy_properties_invalid_vcpu_ratio() -> None:
    with pytest.raises(
        OvirtValidationError, match=r"VCpuToPhysicalCpuRatio is a decimal ratio.*NOT a percentage"
    ):
        validate_scheduling_policy_properties({"VCpuToPhysicalCpuRatio": "150"})


def test_validate_scheduling_policy_properties_invalid_duration() -> None:
    with pytest.raises(
        OvirtValidationError,
        match=r"CpuOverCommitDurationMinutes must be a positive integer in minutes",
    ):
        validate_scheduling_policy_properties({"CpuOverCommitDurationMinutes": "0"})


def test_update_cluster_tool_safe_mode_unconfirmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ovirt_mcp.tools.guards.get_config",
        lambda: OvirtConfig(mcp_read_only=False, mcp_safe_mode=True),
    )
    ctx = _setup_mock_cluster_context()
    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        with pytest.raises(OvirtValidationError) as exc:
            update_cluster_tool(name_or_id="ProdCluster", description="test", confirm=False)
        assert "safe mode is enabled" in str(exc.value)


def test_update_cluster_tool_dry_run() -> None:
    ctx = _setup_mock_cluster_context()
    with patch("ovirt_mcp.tools.clusters.get_client", return_value=ctx["client"]):
        res = update_cluster_tool(
            name_or_id="ProdCluster",
            description="Simulated description",
            dry_run=True,
            confirm=False,
        )
        assert res.description == "Simulated description"
        ctx["cluster_svc"].update.assert_not_called()
